"""Load a scenario bundle from scenarios/<key>/ and seed it into the database idempotently.

Published versions are immutable: the SHA-256 of the canonical content is stored, and a changed file with the
same (key, version) aborts startup instead of silently diverging from what attempts were pinned to.
"""
import hashlib
import json
from datetime import datetime
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import EvidenceItem, Finding, RubricVersion, ScenarioVersion, StakeholderMessage
from app.db.session import Database
from app.scoring.engine import validate_definition

SCENARIO_KEY = "glass-ledger"
# Published versions, oldest first; the last is what new attempts get. Frozen copies of everything that differs from
# the current files live in scenarios/<key>/releases/<version>/ (messages.json), so old attempts stay reproducible.
SCENARIO_VERSIONS = ("1.0.0", "1.0.1")
RUBRIC_FILE = "rubric.v1.json"


def canonical_hash(obj: Any) -> str:
    raw = json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(raw.encode()).hexdigest()


def _read(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _resolve_fields(scenario: dict[str, Any]) -> list[dict[str, Any]]:
    """Expand `enum` references into inline options so each finding's field_schema is self-contained."""
    findings = []
    for order, finding in enumerate(scenario["findings"]):
        fields = []
        for f in finding["fields"]:
            field = {"name": f["name"], "kind": f["kind"]}
            if "enum" in f:
                field["options"] = scenario["enums"][f["enum"]]
            if f["kind"] == "evidence":
                field["max_items"] = 5
            if f["kind"] == "text":
                field["max_length"] = 2000
            fields.append(field)
        findings.append({**{k: finding[k] for k in ("code", "title", "prompt")}, "fields": fields, "sort_order": order})
    return findings


def load_bundle(scenarios_dir: Path, version: str | None = None) -> dict[str, Any]:
    root = scenarios_dir / SCENARIO_KEY
    scenario = _read(root / "scenario.json")
    version = version or scenario["version"]
    frozen = root / "releases" / version  # absent for the current version
    evidence = _read(root / "evidence.json")
    messages = _read((frozen if frozen.is_dir() else root) / "messages.json")
    rubric = _read(root / RUBRIC_FILE)
    validate_definition(rubric)
    findings = _resolve_fields(scenario)
    meta = {"title": scenario["title"], "briefing": scenario["briefing"]}
    return {
        "key": scenario["key"], "version": version, "meta": meta,
        "findings": findings, "evidence": evidence, "messages": messages, "rubric": rubric,
        "content_hash": canonical_hash({"meta": meta, "findings": findings, "evidence": evidence, "messages": messages}),
        "rubric_hash": canonical_hash(rubric),
    }


def _dt(value: str | None) -> datetime | None:
    return datetime.fromisoformat(value) if value else None


def seed(db: Database, scenarios_dir: Path) -> bool:
    """Seed every published version. Returns True when any rows were created."""
    return [_seed_version(db, load_bundle(scenarios_dir, v)) for v in SCENARIO_VERSIONS].count(True) > 0


def _seed_version(db: Database, bundle: dict[str, Any]) -> bool:
    with db.write() as s:  # BEGIN IMMEDIATE: concurrent starters serialize; the loser sees the rows and verifies
        existing = s.scalar(select(ScenarioVersion).where(
            ScenarioVersion.key == bundle["key"], ScenarioVersion.version == bundle["version"]))
        if existing:
            _verify(s, existing, bundle)
            return False
        sv = ScenarioVersion(key=bundle["key"], version=bundle["version"], content_hash=bundle["content_hash"],
                             meta=bundle["meta"])
        s.add(sv)
        s.flush()
        rubric = bundle["rubric"]
        s.add(RubricVersion(scenario_version_id=sv.id, version=rubric["version"], definition=rubric,
                            content_hash=bundle["rubric_hash"], provisional=rubric["provisional"]))
        for order, e in enumerate(bundle["evidence"]):
            s.add(EvidenceItem(scenario_version_id=sv.id, code=e["code"], type=e["type"], title=e["title"],
                               source=e["source"], occurred_at=_dt(e["occurred_at"]), format=e["format"],
                               content=e["content"], sort_order=order))
        for f in bundle["findings"]:
            s.add(Finding(scenario_version_id=sv.id, code=f["code"], title=f["title"], prompt=f["prompt"],
                          field_schema={"fields": f["fields"]}, sort_order=f["sort_order"]))
        for order, m in enumerate(bundle["messages"]):
            s.add(StakeholderMessage(scenario_version_id=sv.id, code=m["code"], sender=m["sender"], role=m["role"],
                                     subject=m["subject"], body=m["body"], sent_at=_dt(m["sent_at"]),
                                     options={"fields": m["fields"]}, sort_order=order))
        return True


def _verify(s: Session, sv: ScenarioVersion, bundle: dict[str, Any]) -> None:
    rubric = s.scalar(select(RubricVersion).where(RubricVersion.scenario_version_id == sv.id,
                                                  RubricVersion.version == bundle["rubric"]["version"]))
    if sv.content_hash != bundle["content_hash"] or rubric is None or rubric.content_hash != bundle["rubric_hash"]:
        raise RuntimeError(
            f"Scenario files for {sv.key}@{sv.version} differ from the published, immutable version. "
            "Publish a new version instead of editing this one."
        )


def check_seed(db: Database, scenarios_dir: Path) -> bool:
    """Readiness probe: the DB holds exactly the scenario content the files describe."""
    with db.read() as s:
        for version in SCENARIO_VERSIONS:
            bundle = load_bundle(scenarios_dir, version)
            sv = s.scalar(select(ScenarioVersion).where(
                ScenarioVersion.key == bundle["key"], ScenarioVersion.version == bundle["version"]))
            try:
                if sv is None:
                    return False
                _verify(s, sv, bundle)
            except RuntimeError:
                return False
        return True

import json
import re
import shutil

import pytest
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from sqlalchemy import func, inspect, select, text
from sqlalchemy.exc import IntegrityError

from app.core.config import REPO_ROOT
from app.db.models import Base, EvidenceItem, Finding, RubricVersion, ScenarioVersion, StakeholderMessage
from app.db.session import Database
from app.main import MIGRATIONS, run_migrations
from app.scenarios.loader import check_seed, seed

SCEN = REPO_ROOT / "scenarios" / "glass-ledger"
# Architecture.md §3 is titled "11 tables" but lists twelve; all twelve listed tables are implemented.
TABLES = {"scenario_versions", "rubric_versions", "evidence_items", "findings", "stakeholder_messages", "attempts",
          "decisions", "evidence_links", "responses", "notes", "action_events", "results"}


def fresh_db(tmp_path, name="m.db") -> Database:
    return Database(f"sqlite:///{(tmp_path / name).as_posix()}")


def test_schema_has_exactly_the_documented_tables(tmp_path):
    db = fresh_db(tmp_path)
    run_migrations(db)
    tables = set(inspect(db.read_engine).get_table_names()) - {"alembic_version"}
    assert tables == TABLES == set(Base.metadata.tables)


def test_sqlite_pragmas_and_foreign_keys_enforced(tmp_path):
    db = fresh_db(tmp_path)
    run_migrations(db)
    with db.write() as s:
        assert s.execute(text("PRAGMA journal_mode")).scalar() == "wal"
        assert s.execute(text("PRAGMA foreign_keys")).scalar() == 1
        assert s.execute(text("PRAGMA busy_timeout")).scalar() == 5000
    with pytest.raises(IntegrityError), db.write() as s:
        s.execute(text("INSERT INTO decisions (attempt_id, finding_code, payload, revision) VALUES ('nope','F1','{}',1)"))


def test_migration_up_down_up_and_models_match_migration(tmp_path):
    db = fresh_db(tmp_path)
    cfg = Config()
    cfg.set_main_option("script_location", str(MIGRATIONS))
    for target in ("head", "base", "head"):
        with db.write_engine.begin() as conn:
            cfg.attributes["connection"] = conn
            (command.upgrade if target == "head" else command.downgrade)(cfg, target)
        names = set(inspect(db.read_engine).get_table_names()) - {"alembic_version"}
        assert (len(names) > 0) == (target == "head")
    with db.read_engine.connect() as conn:
        diff = compare_metadata(MigrationContext.configure(conn, opts={"compare_type": True}), Base.metadata)
        assert diff == []
        triggers = {r[0] for r in conn.execute(text("SELECT name FROM sqlite_master WHERE type='trigger'"))}
    assert "trg_results_update_locked" in triggers and "trg_decisions_update_locked" in triggers


def test_seed_is_idempotent(tmp_path):
    db = fresh_db(tmp_path)
    run_migrations(db)
    assert seed(db, REPO_ROOT / "scenarios") is True
    def counts():  # noqa: ANN202
        with db.read() as s:
            return [s.scalar(select(func.count()).select_from(t)) for t in
                    (ScenarioVersion, RubricVersion, EvidenceItem, Finding, StakeholderMessage)]
    first = counts()
    assert first == [2, 2, 20, 10, 6]  # 1.0.0 and 1.0.1, each with its own evidence/finding/message rows
    assert seed(db, REPO_ROOT / "scenarios") is False and seed(db, REPO_ROOT / "scenarios") is False
    assert counts() == first
    assert check_seed(db, REPO_ROOT / "scenarios")


def test_published_version_is_immutable(tmp_path):
    db = fresh_db(tmp_path)
    run_migrations(db)
    seed(db, REPO_ROOT / "scenarios")
    copy = tmp_path / "scenarios"
    shutil.copytree(REPO_ROOT / "scenarios", copy)
    ev = copy / "glass-ledger" / "evidence.json"
    ev.write_text(ev.read_text(encoding="utf-8").replace("18,400", "18,401"), encoding="utf-8")
    assert check_seed(db, copy) is False
    with pytest.raises(RuntimeError, match="immutable"):
        seed(db, copy)
    rub = copy / "glass-ledger" / "rubric.v1.json"
    shutil.copy(REPO_ROOT / "scenarios" / "glass-ledger" / "evidence.json", ev)
    rub.write_text(rub.read_text(encoding="utf-8").replace('"HIGH": 5', '"HIGH": 4'), encoding="utf-8")
    with pytest.raises(RuntimeError, match="immutable"):
        seed(db, copy)


def load(name):
    return json.loads((SCEN / name).read_text(encoding="utf-8"))


def seconds(t: str) -> int:
    parts = [int(p) for p in t.split(":")]
    return parts[0] * 3600 + parts[1] * 60 + (parts[2] if len(parts) > 2 else 0)


def test_scenario_internal_consistency():
    """ASSESSMENT.md §3 consistency checks, run against the actual seed files."""
    ev = {e["code"]: e for e in load("evidence.json")}
    assert sorted(ev) == [f"EV-{i:03d}" for i in range(1, 11)]
    idp, crm, chg, alerts, asset = (ev[c]["content"] for c in ("EV-001", "EV-003", "EV-005", "EV-008", "EV-007"))
    # sess-7f3a exists only from the 09:18 sign-in; it is the only session in the CRM reads
    sess_times = [seconds(m) for m in re.findall(r"^(\d\d:\d\d:\d\d)\s.*sess-7f3a", idp + "\n" + crm, re.M)]
    assert min(sess_times) >= seconds("09:18:02") and max(sess_times) <= seconds("09:41:15")
    treyes_reads = re.findall(r"^(\d\d:\d\d:\d\d)\s+treyes\s+READ\s+\S+\s+(\d+)\s+NONE\s+203\.0\.113\.77\s+sess-7f3a", crm, re.M)
    assert [seconds(t) for t, _ in treyes_reads] == [seconds("09:23:10"), seconds("09:23:41"), seconds("09:24:02")]
    assert sum(int(n) for _, n in treyes_reads) == 41  # the "41 records" used in the stakeholder options
    # approved change window contains the service-account activity, on the approved host and ticket
    assert "09:00–09:30" in chg and "10.20.4.15" in chg and "ops-batch-02" in chg and "18,400" in chg
    svc = re.findall(r"^(\d\d:\d\d:\d\d)\s+svc-ledger-migrate.*CHG-2291\s+10\.20\.4\.15\s+ops-batch-02", crm, re.M)
    assert seconds("09:00:00") <= seconds(svc[0]) and seconds(svc[-1]) <= seconds("09:30:00")
    # alerts follow the telemetry they derive from and reference the session
    assert "sess-7f3a" in alerts and seconds("09:19:12") > seconds("09:18:02") and seconds("09:24:20") > seconds("09:24:02")
    # every event precedes the 10:00 shift start; asset impact matches the rubric's reasoning
    assert max(seconds(t) for t in re.findall(r"^(\d\d:\d\d:\d\d)\s", idp + "\n" + crm, re.M)) < seconds("10:00:00")
    assert "Impact rating: High" in asset


@pytest.mark.parametrize("messages_file", ["messages.json", "releases/1.0.0/messages.json"])
def test_scenario_files_agree_with_each_other(messages_file):
    evidence = {e["code"] for e in load("evidence.json")}
    rubric, messages = load("rubric.v1.json"), load(messages_file)
    options = {f["name"]: {o["id"] for o in f["options"]} for m in messages for f in m["fields"]}
    assert len(options) == 8 and all(len(v) == 4 for v in options.values())
    used_evidence = set()
    for crit in rubric["criteria"]:
        for atom in crit["atoms"]:
            rule = atom["rule"]
            if rule["type"] == "choice" and rule["source"].startswith("M"):
                assert set(rule["points"]) <= options[rule["source"].split(".")[1]], atom["code"]
            if rule["type"] == "set_match" and rule["source"].endswith("evidence"):
                used_evidence |= set(rule["required"]) | set(rule["extra"])
    assert used_evidence <= evidence and "EV-010" not in used_evidence  # the newsletter is a pure decoy


def full_credit_ids() -> dict[str, str]:
    return {a["rule"]["source"].split(".")[1]: max(a["rule"]["points"], key=a["rule"]["points"].get)
            for c in load("rubric.v1.json")["criteria"] for a in c["atoms"]
            if a["rule"]["type"] == "choice" and a["rule"]["source"].startswith("M")}


def test_v101_options_carry_no_length_cue_and_keep_the_same_ids():
    """The 1.0.0 key was the longest option in 8/8 fields. 1.0.1 keeps option ids (rubric unchanged) but equalises form."""
    old = {f["name"]: f for m in load("releases/1.0.0/messages.json") for f in m["fields"]}
    new = {f["name"]: f for m in load("messages.json") for f in m["fields"]}
    full = full_credit_ids()
    assert old.keys() == new.keys() and len(new) == 8
    longest = 0
    for name, field in new.items():
        assert [o["id"] for o in field["options"]] == [o["id"] for o in old[name]["options"]]
        lengths = {o["id"]: len(o["label"]) for o in field["options"]}
        longest += max(lengths, key=lengths.get) == full[name]
        assert max(lengths.values()) <= 1.25 * min(lengths.values()), name  # no field is visibly lopsided
    assert longest <= 2
    assert all(len({o["label"] for o in f["options"]}) == 4 for f in new.values())


def test_published_1_0_0_messages_are_frozen(tmp_path):
    db = fresh_db(tmp_path)
    run_migrations(db)
    seed(db, REPO_ROOT / "scenarios")
    copy = tmp_path / "scenarios"
    shutil.copytree(REPO_ROOT / "scenarios", copy)
    old = copy / "glass-ledger" / "releases" / "1.0.0" / "messages.json"
    old.write_text(old.read_text(encoding="utf-8").replace("Reimage the laptop.", "Reimage it."), encoding="utf-8")
    with pytest.raises(RuntimeError, match="immutable"):
        seed(db, copy)

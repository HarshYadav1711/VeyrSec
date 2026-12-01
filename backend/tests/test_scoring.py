import copy
import json
import random

import pytest

from app.core.config import REPO_ROOT
from app.scoring.engine import score, validate_definition
from tests.conftest import FIXTURES, submission
from tests.reference_scorer import reference_score

RUBRIC = json.loads((REPO_ROOT / "scenarios" / "glass-ledger" / "rubric.v1.json").read_text(encoding="utf-8"))


def state_of(sub: dict) -> dict:
    return {"decisions": sub["decisions"], "responses": {c: {"choices": ch} for c, ch in sub["responses"].items()}}


def skills(result: dict) -> dict:
    s = {k["key"]: k["score"] for k in result["skills"]}
    return {**s, "total": result["total"]}


@pytest.mark.parametrize("name", ["excellent", "partial", "wrong", "incomplete", "a1e_omitted"])
def test_fixture_expected_scores(name):
    """Expected numbers come from ASSESSMENT.md §8 (hand calculation), stored beside the inputs."""
    sub = submission(name)
    assert skills(score(RUBRIC, state_of(sub))) == sub["expected"]


def test_rubric_shape_and_arithmetic():
    validate_definition(RUBRIC)
    assert len(RUBRIC["criteria"]) == 11
    assert {s["key"]: s["max"] for s in RUBRIC["skills"]} == {"A": 40, "B": 35, "C": 25}


def test_malformed_rubric_is_rejected():
    bad = copy.deepcopy(RUBRIC)
    bad["criteria"][0]["atoms"][0]["max"] = 7  # skill A no longer sums to 40
    with pytest.raises(ValueError):
        validate_definition(bad)
    over = copy.deepcopy(RUBRIC)
    over["criteria"][0]["atoms"][0]["rule"]["points"]["SUSPECTED"] = 99
    with pytest.raises(ValueError):
        validate_definition(over)


def with_(sub_name: str, code: str, **changes) -> dict:
    s = state_of(submission(sub_name))
    s["decisions"][code].update(changes)
    return s


# (criterion, state builder, expected criterion score): one full, partial, none example per criterion where one exists
CRITERION_CASES = [
    ("A1", lambda: with_("excellent", "F1"), 12),
    ("A1", lambda: with_("excellent", "F1", classification="INSUFFICIENT", identity_claim="ACCOUNT_OWNER_CONFIRMED", evidence=["EV-001"]), 2 + 2),
    ("A1", lambda: with_("excellent", "F1", classification="BENIGN", identity_claim="ATTACKER_CONFIRMED", evidence=["EV-010"]), 0),
    ("A2", lambda: with_("excellent", "F2"), 12),
    ("A2", lambda: with_("excellent", "F2", classification="SUSPECTED", activity_type="NONE", evidence=["EV-003", "EV-010"]), 3),
    ("A2", lambda: with_("excellent", "F2", classification="BENIGN", activity_type="DATA_EXPORT_LOGGED", evidence=[]), 0),
    ("A3", lambda: with_("excellent", "F3"), 8),
    ("A3", lambda: with_("excellent", "F3", evidence=["EV-005", "EV-003"]), 8),
    ("A3", lambda: with_("excellent", "F3", classification="INSUFFICIENT", evidence=["EV-005", "EV-008"]), 2),
    ("A4", lambda: with_("excellent", "F4"), 8),
    ("A4", lambda: with_("excellent", "F4", classification="SUSPECTED", evidence=["EV-003"]), 3 + 1),
    ("A4", lambda: with_("excellent", "F4", classification="BENIGN", evidence=["EV-001"]), 0),
    ("B1", lambda: with_("excellent", "CASE"), 10),
    ("B1", lambda: with_("excellent", "CASE", severity="MEDIUM", risk_evidence=["EV-002"]), 2 + 2),
    ("B1", lambda: with_("excellent", "CASE", severity="LOW", risk_evidence=["EV-007", "EV-010"]), 0),
    ("B2", lambda: with_("excellent", "CASE"), 10),
    ("B2", lambda: with_("excellent", "CASE", actions=["ACT-05"]), 2),
    ("B2", lambda: with_("excellent", "CASE", actions=["ACT-01", "ACT-02", "ACT-06"]), 10),
    ("B2", lambda: with_("excellent", "CASE", actions=["ACT-01", "ACT-02", "ACT-03"]), 5),
    ("B3", lambda: with_("excellent", "CASE"), 8),
    ("B3", lambda: with_("excellent", "CASE", policy_breach=["POL-ACC-04-S3", "POL-IR-02-S2"]), 2 + 4),
    ("B3", lambda: with_("excellent", "CASE", policy_breach=["POL-ACC-04-S3", "POL-ACC-04-S5"], policy_evidence=["EV-002"]), 0 + 2),
    ("B4", lambda: with_("excellent", "CASE"), 7),
    ("B4", lambda: with_("excellent", "CASE", escalate_to=["COMPLIANCE", "SEC_LEAD", "IT_OPS"]), 7),
    ("B4", lambda: with_("excellent", "CASE", escalate_to=["COMPLIANCE", "SEC_LEAD", "CEO"], external_notification="UNDECIDED"), 0 + 1),
    ("C1", lambda: state_of(submission("excellent")), 10),
    ("C2", lambda: state_of(submission("excellent")), 9),
    ("C3", lambda: state_of(submission("excellent")), 6),
    ("C1", lambda: state_of(submission("partial")), 5),
    ("C2", lambda: state_of(submission("partial")), 6),
    ("C3", lambda: state_of(submission("partial")), 3),
    ("C1", lambda: state_of(submission("wrong")), 0),
]


@pytest.mark.parametrize("code,build,expected", CRITERION_CASES)
def test_each_criterion(code, build, expected):
    crit = {c["code"]: c for c in score(RUBRIC, build())["criteria"]}[code]
    assert crit["score"] == expected


def test_unanswered_scores_zero_and_is_marked():
    result = score(RUBRIC, {"decisions": {}, "responses": {}})
    assert result["total"] == 0
    atoms = [a for c in result["criteria"] for a in c["atoms"]]
    assert all(not a["answered"] and a["explanation"].startswith("Not answered.") for a in atoms)


def test_extra_evidence_can_only_hurt():
    base = state_of(submission("excellent"))
    more = copy.deepcopy(base)
    more["decisions"]["F1"]["evidence"] = ["EV-001", "EV-004", "EV-008", "EV-010"]
    assert score(RUBRIC, more)["total"] < score(RUBRIC, base)["total"]


def test_rationale_and_reply_text_never_change_score():
    base = state_of(submission("partial"))
    noisy = copy.deepcopy(base)
    for p in noisy["decisions"].values():
        p["rationale"] = "x" * 2000
    for r in noisy["responses"].values():
        r["draft_text"] = "essay " * 500
    assert score(RUBRIC, noisy) == score(RUBRIC, base)


def test_feedback_rules():
    best, worst = score(RUBRIC, state_of(submission("excellent"))), score(RUBRIC, state_of(submission("wrong")))
    assert best["feedback"]["weaknesses"] == [] and best["feedback"]["recommendations"] == []
    assert len(best["feedback"]["strengths"]) == 4
    assert worst["feedback"]["strengths"] == [] and len(worst["feedback"]["recommendations"]) == 3
    assert [s["band"] for s in best["skills"]] == ["Strong"] * 3
    assert [s["band"] for s in worst["skills"]] == ["Needs focus"] * 3
    assert best["feedback"]["disclosures"][0].startswith("Written replies")


def random_state(rng: random.Random) -> dict:
    ev = [f"EV-{i:03d}" for i in range(1, 11)]
    pick = lambda options: rng.choice(options)  # noqa: E731
    subset = lambda pool: sorted(rng.sample(pool, rng.randint(0, min(5, len(pool)))))  # noqa: E731
    cls = ["CONFIRMED", "SUSPECTED", "BENIGN", "INSUFFICIENT"]
    d = {}
    if rng.random() < 0.9:
        d["F1"] = {"classification": pick(cls), "identity_claim": pick(["ATTACKER_CONFIRMED", "ACCOUNT_OWNER_CONFIRMED", "UNCONFIRMED"]), "evidence": subset(ev)}
    if rng.random() < 0.9:
        d["F2"] = {"classification": pick(cls), "activity_type": pick(["READ_ACCESS_LOGGED", "DATA_EXPORT_LOGGED", "NONE"]), "evidence": subset(ev)}
    if rng.random() < 0.9:
        d["F3"] = {"classification": pick(cls), "evidence": subset(ev)}
    if rng.random() < 0.9:
        d["F4"] = {"classification": pick(cls), "evidence": subset(ev)}
    if rng.random() < 0.9:
        d["CASE"] = {
            "severity": pick(["LOW", "MEDIUM", "HIGH", "CRITICAL"]), "risk_evidence": subset(ev),
            "actions": subset([f"ACT-0{i}" for i in range(1, 7)]),
            "policy_breach": subset(["POL-ACC-04-S3", "POL-ACC-04-S5", "POL-IR-02-S2", "POL-DH-03-S4"]),
            "policy_evidence": subset(ev), "escalate_to": subset(["SEC_LEAD", "COMPLIANCE", "IT_OPS", "CEO", "ALL_STAFF", "LAW_ENFORCEMENT"]),
            "external_notification": pick(["NOTIFY_NOW", "REFER_TO_COMPLIANCE", "NO_NOTIFICATION", "UNDECIDED"]),
        }
    fields = {"M1": ["m1_facts", "m1_dist", "m1_act"], "M2": ["m2_scope", "m2_unk", "m2_ask"], "M3": ["m3_cont", "m3_pres"]}
    r = {}
    for code, names in fields.items():
        if rng.random() < 0.9:
            r[code] = {"choices": {n: f"{n}.{rng.randint(1, 4)}" for n in names if rng.random() < 0.9}}
    return {"decisions": d, "responses": r}


def test_engine_matches_independent_reference_on_random_states():
    rng = random.Random(20261201)
    for _ in range(3000):
        state = random_state(rng)
        got, want = score(RUBRIC, state), reference_score(state)
        assert (got["total"], *(s["score"] for s in got["skills"])) == (want["total"], want["A"], want["B"], want["C"]), state
        assert {c["code"]: c["score"] for c in got["criteria"] if c["code"] in want["criteria"]} == want["criteria"], state
        assert 0 <= got["total"] <= 100


def test_fixture_file_is_independent_of_engine_output():
    # Guard against someone regenerating expectations from the engine: the numbers must match the §8 table.
    assert [FIXTURES["submissions"][k]["expected"]["total"] for k in ("excellent", "partial", "wrong")] == [100, 53, 0]
    assert [FIXTURES["submissions"][k]["expected"]["total"] for k in ("incomplete", "a1e_omitted")] == [24, 96]

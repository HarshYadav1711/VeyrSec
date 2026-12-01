"""An independent, deliberately naive implementation of ASSESSMENT.md §6, written atom by atom from the document
(not from rubric.v1.json and not sharing code with the engine). It exists so the data-driven engine can be
cross-checked over thousands of random states: a typo in the rubric file cannot hide behind itself."""

STAR = {  # option id -> points, transcribed from the §4 response table (★ full, partial as marked)
    "m1_facts": {"m1_facts.2": 4, "m1_facts.3": 2}, "m1_dist": {"m1_dist.4": 3, "m1_dist.3": 1},
    "m1_act": {"m1_act.3": 3, "m1_act.1": 1}, "m2_scope": {"m2_scope.1": 3, "m2_scope.4": 1},
    "m2_unk": {"m2_unk.4": 3, "m2_unk.2": 1}, "m2_ask": {"m2_ask.2": 3, "m2_ask.3": 1},
    "m3_cont": {"m3_cont.4": 3, "m3_cont.2": 1}, "m3_pres": {"m3_pres.3": 3, "m3_pres.1": 1},
}


def E(chosen, required, extra, p):
    s, r, allowed = set(chosen), set(required), set(required) | set(extra)
    if r <= s <= allowed:
        return p
    if len(r) > 1 and s <= allowed and s & r:
        return p // 2
    return 0


def reference_score(state: dict) -> dict:
    d, rsp = state["decisions"], state["responses"]
    g = lambda code, field: d.get(code, {}).get(field)  # noqa: E731
    a = {}
    if "F1" in d:
        a["A1"] = {"SUSPECTED": 6, "INSUFFICIENT": 2}.get(g("F1", "classification"), 0) \
            + E(g("F1", "evidence"), ["EV-001", "EV-004"], ["EV-008"], 4) + (2 if g("F1", "identity_claim") == "UNCONFIRMED" else 0)
    if "F2" in d:
        a["A2"] = {"CONFIRMED": 6, "SUSPECTED": 3}.get(g("F2", "classification"), 0) \
            + E(g("F2", "evidence"), ["EV-002", "EV-003"], ["EV-008"], 4) + (2 if g("F2", "activity_type") == "READ_ACCESS_LOGGED" else 0)
    if "F3" in d:
        s3 = set(g("F3", "evidence"))
        a["A3"] = {"BENIGN": 5, "INSUFFICIENT": 2}.get(g("F3", "classification"), 0) + (3 if "EV-005" in s3 and s3 <= {"EV-005", "EV-003"} else 0)
    if "F4" in d:
        a["A4"] = {"INSUFFICIENT": 5, "SUSPECTED": 3}.get(g("F4", "classification"), 0) + E(g("F4", "evidence"), ["EV-003", "EV-008"], ["EV-007"], 3)
    if "CASE" in d:
        acts, pol = set(g("CASE", "actions")), set(g("CASE", "policy_breach"))
        a["B1"] = {"HIGH": 5, "CRITICAL": 2, "MEDIUM": 2}.get(g("CASE", "severity"), 0) + E(g("CASE", "risk_evidence"), ["EV-007", "EV-002"], ["EV-009"], 5)
        c = 5 if "ACT-01" in acts and not acts & {"ACT-03", "ACT-04"} else (2 if "ACT-05" in acts and not acts & {"ACT-01", "ACT-03", "ACT-04"} else 0)
        a["B2"] = c + (5 if "ACT-02" in acts and "ACT-04" not in acts else 0)
        b = 4 if pol == {"POL-ACC-04-S3"} else (2 if "POL-ACC-04-S3" in pol and len(pol) <= 2 and "POL-ACC-04-S5" not in pol else 0)
        a["B3"] = b + E(g("CASE", "policy_evidence"), ["EV-002", "EV-009"], ["EV-003"], 4)
        a["B4"] = E(g("CASE", "escalate_to"), ["SEC_LEAD", "COMPLIANCE"], ["IT_OPS"], 4) \
            + {"REFER_TO_COMPLIANCE": 3, "UNDECIDED": 1}.get(g("CASE", "external_notification"), 0)
    for code, fields in (("M1", ("m1_facts", "m1_dist", "m1_act")), ("M2", ("m2_scope", "m2_unk", "m2_ask")), ("M3", ("m3_cont", "m3_pres"))):
        if code in rsp:
            a["C" + code[1]] = sum(STAR[f].get(rsp[code]["choices"].get(f), 0) for f in fields)
    A = sum(a.get(k, 0) for k in ("A1", "A2", "A3", "A4"))
    B = sum(a.get(k, 0) for k in ("B1", "B2", "B3", "B4"))
    C = sum(a.get(k, 0) for k in ("C1", "C2", "C3"))
    return {"A": A, "B": B, "C": C, "total": A + B + C, "criteria": a}

"""Deterministic scoring engine: pure functions, integer arithmetic, no I/O, no clock, no randomness.

`score(definition, state)` evaluates the rubric (ASSESSMENT.md §6) against a state snapshot:
    state = {"decisions": {"F1": {...payload}}, "responses": {"M1": {"choices": {...}, ...}}}
The rubric is data (scenarios/*/rubric.v*.json). Three rule types express every atom:
    choice     points looked up by the selected option (unlisted option = 0)
    set_match  the evidence-atom rule E(R, X, p): full if R ⊆ S ⊆ R∪X; floor(p/2) if |R|>1, S ⊆ R∪X and S∩R ≠ ∅; else 0
    tiers      first matching tier wins: requires ⊆ S, forbids ∩ S = ∅, optional exact set and max size
Unanswered (no decision/response) scores 0. Activity, text length, number of picks never add points.
"""
from typing import Any

ENGINE_VERSION = "1.0.0"
FULL, PARTIAL, NONE = "FULL", "PARTIAL", "NONE"


def _value(state: dict[str, Any], source: str) -> Any:
    code, _, field = source.partition(".")
    if code in state.get("decisions", {}):
        return state["decisions"][code].get(field)
    if code in state.get("responses", {}):
        return state["responses"][code].get("choices", {}).get(field)
    return None


def _points(rule: dict[str, Any], atom_max: int, value: Any) -> int:
    if value is None:
        return 0
    kind = rule["type"]
    if kind == "choice":
        return int(rule["points"].get(value, 0))
    chosen = set(value)
    if kind == "set_match":
        required, allowed = set(rule["required"]), set(rule["required"]) | set(rule.get("extra", []))
        if not chosen <= allowed:
            return 0
        if required <= chosen:
            return atom_max
        return atom_max // 2 if len(required) > 1 and chosen & required else 0
    if kind == "tiers":
        for tier in rule["tiers"]:
            if "exact" in tier and chosen != set(tier["exact"]):
                continue
            if not set(tier.get("requires", [])) <= chosen or chosen & set(tier.get("forbids", [])):
                continue
            if "max_size" in tier and len(chosen) > tier["max_size"]:
                continue
            return int(tier["points"])
        return 0
    raise ValueError(f"unknown rule type {kind!r}")


def validate_definition(definition: dict[str, Any]) -> None:
    """Fail fast on a malformed rubric: atom maxima must add up to the declared skill and total maxima."""
    per_skill = {s["key"]: 0 for s in definition["skills"]}
    seen: set[str] = set()
    for criterion in definition["criteria"]:
        for atom in criterion["atoms"]:
            if atom["code"] in seen:
                raise ValueError(f"duplicate atom {atom['code']}")
            seen.add(atom["code"])
            per_skill[criterion["skill"]] += atom["max"]
            rule = atom["rule"]
            top = max(rule["points"].values()) if rule["type"] == "choice" else (
                max(t["points"] for t in rule["tiers"]) if rule["type"] == "tiers" else atom["max"])
            if top > atom["max"]:
                raise ValueError(f"atom {atom['code']} can exceed its maximum")
    for skill in definition["skills"]:
        if per_skill[skill["key"]] != skill["max"]:
            raise ValueError(f"skill {skill['key']} atoms sum to {per_skill[skill['key']]}, expected {skill['max']}")
    if sum(per_skill.values()) != definition["max_total"]:
        raise ValueError("skill maxima do not sum to max_total")


def _band(definition: dict[str, Any], score: int, maximum: int) -> str:
    percent = score * 100 // maximum
    return next(b["label"] for b in definition["bands"] if percent >= b["min_percent"])


def _text(atom: dict[str, Any], outcome: str, answered: bool) -> str:
    explain = atom["explain"]
    if outcome == FULL:
        return explain[FULL]
    lead = "Partial credit. " if outcome == PARTIAL else ("Not answered. " if not answered else "")
    return lead + explain.get(outcome, explain[NONE])


def score(definition: dict[str, Any], state: dict[str, Any]) -> dict[str, Any]:
    criteria, skill_totals = [], {s["key"]: 0 for s in definition["skills"]}
    atoms_flat: list[dict[str, Any]] = []
    for order, criterion in enumerate(definition["criteria"]):
        atoms, total, maximum = [], 0, 0
        for atom in criterion["atoms"]:
            value = _value(state, atom["rule"]["source"])
            points = _points(atom["rule"], atom["max"], value)
            outcome = FULL if points == atom["max"] else (PARTIAL if points > 0 else NONE)
            row = {
                "code": atom["code"], "title": atom["title"], "score": points, "max": atom["max"], "outcome": outcome,
                "answered": value is not None, "explanation": _text(atom, outcome, value is not None), "hint": atom["hint"],
            }
            atoms.append(row)
            atoms_flat.append((len(atoms_flat), row))
            total += points
            maximum += atom["max"]
        skill_totals[criterion["skill"]] += total
        criteria.append({"code": criterion["code"], "skill": criterion["skill"], "title": criterion["title"],
                         "score": total, "max": maximum, "atoms": atoms})
    skills = [
        {"key": s["key"], "name": s["name"], "score": skill_totals[s["key"]], "max": s["max"],
         "band": _band(definition, skill_totals[s["key"]], s["max"])}
        for s in definition["skills"]
    ]
    strengths = [a for _, a in sorted(((i, a) for i, a in atoms_flat if a["outcome"] == FULL),
                                      key=lambda t: (-t[1]["score"], t[0]))][:4]
    lost = [a for _, a in sorted(((i, a) for i, a in atoms_flat if a["outcome"] != FULL),
                                 key=lambda t: (-(t[1]["max"] - t[1]["score"]), t[0]))]
    brief = lambda a: {"code": a["code"], "title": a["title"], "score": a["score"], "max": a["max"], "text": a["explanation"]}  # noqa: E731
    return {
        "total": sum(skill_totals.values()),
        "skills": skills,
        "criteria": criteria,
        "feedback": {
            "strengths": [brief(a) for a in strengths],
            "weaknesses": [brief(a) for a in lost[:4]],
            "recommendations": [{"code": a["code"], "text": a["hint"]} for a in lost[:3]],
            "disclosures": definition["disclosures"],
        },
    }

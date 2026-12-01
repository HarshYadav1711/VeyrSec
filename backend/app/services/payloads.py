"""Per-finding payload validation built from the pinned scenario's own field_schema (single source of truth).

Choices become Literals, sets are de-duplicated and sorted (so equal content compares equal), evidence lists are
capped at five, and unknown properties are rejected, which is what stops a client-supplied `score`.
"""
import json
from functools import lru_cache
from typing import Annotated, Any, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, StringConstraints, ValidationError, create_model

from app.core.errors import ApiError

EvidenceCode = Annotated[str, StringConstraints(pattern=r"^EV-\d{3}$")]


def _unique_sorted(values: list[str]) -> list[str]:
    return sorted(set(values))


def _max_five(values: list[str]) -> list[str]:
    if len(values) > 5:
        raise ValueError("at most 5 evidence items may be linked to one field")
    return values


@lru_cache(maxsize=64)
def _model(code: str, schema_json: str) -> type[BaseModel]:
    fields: dict[str, Any] = {}
    for f in json.loads(schema_json)["fields"]:
        values = tuple(o["value"] for o in f.get("options", []))
        if f["kind"] == "choice":
            fields[f["name"]] = (Literal[values], ...)
        elif f["kind"] == "multi":
            fields[f["name"]] = (Annotated[list[Literal[values]], AfterValidator(_unique_sorted)], ...)
        elif f["kind"] == "evidence":
            fields[f["name"]] = (
                Annotated[list[EvidenceCode], AfterValidator(_unique_sorted), AfterValidator(_max_five)],
                Field(default_factory=list),
            )
        elif f["kind"] == "text":
            fields[f["name"]] = (Annotated[str, StringConstraints(max_length=f["max_length"])], "")
    return create_model(f"{code}Payload", __config__=ConfigDict(extra="forbid", strict=True), **fields)


def validate_payload(code: str, field_schema: dict[str, Any], raw: dict[str, Any]) -> dict[str, Any]:
    try:
        return _model(code, json.dumps(field_schema, sort_keys=True)).model_validate(raw).model_dump()
    except ValidationError as exc:
        fields = [{"loc": [str(p) for p in e["loc"]], "message": e["msg"]} for e in exc.errors()]
        raise ApiError(422, "VALIDATION_ERROR", "Decision payload is invalid.", fields=fields) from exc


def evidence_fields(field_schema: dict[str, Any]) -> list[str]:
    return [f["name"] for f in field_schema["fields"] if f["kind"] == "evidence"]


def check_contradictions(finding_code: str, payload: dict[str, Any]) -> None:
    """Rules from ASSESSMENT.md §6 'Invalid saves': a contradictory case decision is rejected, never stored."""
    if finding_code != "CASE":
        return
    if "ACT-01" in payload["actions"] and "ACT-05" in payload["actions"]:
        raise ApiError(422, "CONTRADICTORY_DECISION", "Revoking the session (ACT-01) contradicts monitoring only (ACT-05).")
    if payload["external_notification"] == "REFER_TO_COMPLIANCE" and "COMPLIANCE" not in payload["escalate_to"]:
        raise ApiError(422, "CONTRADICTORY_DECISION",
                       "Referring the notification decision to Compliance requires escalating to COMPLIANCE.")

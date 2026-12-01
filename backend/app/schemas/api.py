"""Request and response models. Requests forbid unknown properties (so a client `score` is a 422); responses are
explicit allow-lists, so rubric data cannot reach a candidate by accident (separate from the ORM models)."""
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


# ---- requests -------------------------------------------------------------------------------------------------
class DecisionIn(Strict):
    payload: dict[str, Any]
    base_revision: int = Field(ge=0)


class ResponseIn(Strict):
    choices: dict[str, str] = Field(max_length=10)
    draft_text: str = Field("", max_length=4000)
    status: Literal["DRAFT", "READY"] = "DRAFT"
    base_revision: int = Field(ge=0)


class NoteIn(Strict):
    text: str = Field(max_length=2000)
    base_revision: int = Field(ge=0)


class SubmitIn(Strict):
    confirm_incomplete: bool = False


# ---- responses ------------------------------------------------------------------------------------------------
class SkillPublic(BaseModel):
    key: str
    name: str
    max: int
    description: str


class EvidenceMeta(BaseModel):
    code: str
    type: str
    title: str
    source: str
    occurred_at: datetime | None
    opened: bool | None = None  # only meaningful inside an attempt


class EvidenceDetail(EvidenceMeta):
    format: str
    content: str


class FindingPublic(BaseModel):
    code: str
    title: str
    prompt: str
    fields: list[dict[str, Any]]


class ScenarioCard(BaseModel):
    key: str
    version: str
    title: str
    briefing: dict[str, Any]
    skills: list[SkillPublic]
    evidence: list[EvidenceMeta]
    findings: list[FindingPublic]


class DecisionOut(BaseModel):
    payload: dict[str, Any]
    revision: int
    updated_at: datetime


class ResponseOut(BaseModel):
    choices: dict[str, str]
    draft_text: str
    status: str
    revision: int
    updated_at: datetime


class NoteOut(BaseModel):
    text: str
    revision: int
    updated_at: datetime


class MissingItem(BaseModel):
    kind: Literal["decision", "response_choices", "response_reply"]
    code: str
    fields: list[str] = []
    message: str


class Completeness(BaseModel):
    complete: bool
    missing: list[MissingItem]


class AttemptState(BaseModel):
    id: str
    status: str
    scenario: str
    rubric: str
    created_at: datetime
    updated_at: datetime
    submitted_at: datetime | None
    opened_evidence: list[str]
    decisions: dict[str, DecisionOut]
    responses: dict[str, ResponseOut]
    notes: dict[str, NoteOut]
    completeness: Completeness


class MessageOption(BaseModel):
    id: str
    label: str


class MessageField(BaseModel):
    name: str
    prompt: str
    options: list[MessageOption]


class MessageOut(BaseModel):
    code: str
    sender: str
    role: str
    subject: str
    body: str
    sent_at: datetime
    fields: list[MessageField]


class ReviewOut(BaseModel):
    status: str
    ready_to_submit: bool
    missing: list[MissingItem]
    notice: str


class AtomOut(BaseModel):
    code: str
    title: str
    score: int
    max: int
    outcome: str
    answered: bool
    explanation: str
    hint: str


class CriterionOut(BaseModel):
    code: str
    skill: str
    title: str
    score: int
    max: int
    atoms: list[AtomOut]


class SkillScoreOut(BaseModel):
    key: str
    name: str
    score: int
    max: int
    band: str


class ResultOut(BaseModel):
    attempt_id: str
    rubric: str
    provisional: bool
    engine_version: str
    total: int
    max_total: int
    skills: list[SkillScoreOut]
    criteria: list[CriterionOut]
    feedback: dict[str, Any]
    unanswered: list[MissingItem]
    snapshot_sha256: str
    finalized_at: datetime

"""The approved eleven-table schema (Architecture.md §3). Constraints live in the database, not only in services."""
from datetime import datetime
from typing import Any

from sqlalchemy import (
    JSON, Boolean, CheckConstraint, DateTime, ForeignKey, Index, Integer, String, Text, UniqueConstraint, func,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

NOW = func.current_timestamp()


class Base(DeclarativeBase):
    pass


class ScenarioVersion(Base):
    __tablename__ = "scenario_versions"
    __table_args__ = (UniqueConstraint("key", "version"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    key: Mapped[str] = mapped_column(String(64))
    version: Mapped[str] = mapped_column(String(32))
    content_hash: Mapped[str] = mapped_column(String(64))
    # Spec gap: the 11-table design had nowhere to keep the title/briefing the API serves. One JSON column.
    meta: Mapped[dict[str, Any]] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=NOW)


class RubricVersion(Base):
    __tablename__ = "rubric_versions"
    __table_args__ = (UniqueConstraint("scenario_version_id", "version"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    scenario_version_id: Mapped[int] = mapped_column(ForeignKey("scenario_versions.id"))
    version: Mapped[str] = mapped_column(String(32))
    definition: Mapped[dict[str, Any]] = mapped_column(JSON)  # server-only; never serialized to candidates
    content_hash: Mapped[str] = mapped_column(String(64))
    provisional: Mapped[bool] = mapped_column(Boolean)


class EvidenceItem(Base):
    __tablename__ = "evidence_items"
    __table_args__ = (UniqueConstraint("scenario_version_id", "code"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    scenario_version_id: Mapped[int] = mapped_column(ForeignKey("scenario_versions.id"))
    code: Mapped[str] = mapped_column(String(16))
    type: Mapped[str] = mapped_column(String(32))
    title: Mapped[str] = mapped_column(String(200))
    source: Mapped[str] = mapped_column(String(120))
    occurred_at: Mapped[datetime | None] = mapped_column(DateTime)
    format: Mapped[str] = mapped_column(String(16))
    content: Mapped[str] = mapped_column(Text)
    sort_order: Mapped[int] = mapped_column(Integer)


class Finding(Base):
    __tablename__ = "findings"
    __table_args__ = (UniqueConstraint("scenario_version_id", "code"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    scenario_version_id: Mapped[int] = mapped_column(ForeignKey("scenario_versions.id"))
    code: Mapped[str] = mapped_column(String(16))
    title: Mapped[str] = mapped_column(String(200))
    prompt: Mapped[str] = mapped_column(Text)
    field_schema: Mapped[dict[str, Any]] = mapped_column(JSON)  # choices only, no scoring data
    sort_order: Mapped[int] = mapped_column(Integer)


class StakeholderMessage(Base):
    __tablename__ = "stakeholder_messages"
    __table_args__ = (UniqueConstraint("scenario_version_id", "code"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    scenario_version_id: Mapped[int] = mapped_column(ForeignKey("scenario_versions.id"))
    code: Mapped[str] = mapped_column(String(16))
    sender: Mapped[str] = mapped_column(String(80))
    role: Mapped[str] = mapped_column(String(80))
    subject: Mapped[str] = mapped_column(String(200))
    body: Mapped[str] = mapped_column(Text)
    sent_at: Mapped[datetime] = mapped_column(DateTime)
    options: Mapped[dict[str, Any]] = mapped_column(JSON)  # {"fields": [...]}: labels and opaque ids, no points
    sort_order: Mapped[int] = mapped_column(Integer)


class Attempt(Base):
    __tablename__ = "attempts"
    __table_args__ = (
        CheckConstraint("status IN ('IN_PROGRESS','SUBMITTED')", name="ck_attempts_status"),
        CheckConstraint("(status = 'SUBMITTED') = (submitted_at IS NOT NULL)", name="ck_attempts_submitted_at"),
        CheckConstraint("candidate_label IS NULL OR length(candidate_label) <= 40", name="ck_attempts_label"),
        Index("ix_attempts_owner_token_hash", "owner_token_hash"),
    )
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    scenario_version_id: Mapped[int] = mapped_column(ForeignKey("scenario_versions.id"))
    rubric_version_id: Mapped[int] = mapped_column(ForeignKey("rubric_versions.id"))
    owner_token_hash: Mapped[str] = mapped_column(String(64))
    candidate_label: Mapped[str | None] = mapped_column(String(40))  # reserved (owner question Q5); never written
    status: Mapped[str] = mapped_column(String(16), server_default="IN_PROGRESS")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=NOW)
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=NOW)
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime)


class Decision(Base):
    __tablename__ = "decisions"
    __table_args__ = (
        UniqueConstraint("attempt_id", "finding_code"),
        CheckConstraint("revision >= 1", name="ck_decisions_revision"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    attempt_id: Mapped[str] = mapped_column(ForeignKey("attempts.id"))
    finding_code: Mapped[str] = mapped_column(String(16))
    payload: Mapped[dict[str, Any]] = mapped_column(JSON)
    revision: Mapped[int] = mapped_column(Integer, server_default="1")
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=NOW)


class EvidenceLink(Base):
    __tablename__ = "evidence_links"
    __table_args__ = (UniqueConstraint("decision_id", "field_name", "evidence_item_id"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    decision_id: Mapped[int] = mapped_column(ForeignKey("decisions.id", ondelete="CASCADE"))
    field_name: Mapped[str] = mapped_column(String(32))
    evidence_item_id: Mapped[int] = mapped_column(ForeignKey("evidence_items.id"))


class Response(Base):
    __tablename__ = "responses"
    __table_args__ = (
        UniqueConstraint("attempt_id", "message_code"),
        CheckConstraint("status IN ('DRAFT','READY')", name="ck_responses_status"),
        CheckConstraint("revision >= 1", name="ck_responses_revision"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    attempt_id: Mapped[str] = mapped_column(ForeignKey("attempts.id"))
    message_code: Mapped[str] = mapped_column(String(16))
    choices: Mapped[dict[str, Any]] = mapped_column(JSON)
    draft_text: Mapped[str] = mapped_column(Text, server_default="")
    status: Mapped[str] = mapped_column(String(8))
    revision: Mapped[int] = mapped_column(Integer, server_default="1")
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=NOW)


class Note(Base):
    __tablename__ = "notes"
    __table_args__ = (
        UniqueConstraint("attempt_id", "evidence_item_id"),
        CheckConstraint("length(text) <= 2000", name="ck_notes_text"),
        CheckConstraint("revision >= 1", name="ck_notes_revision"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    attempt_id: Mapped[str] = mapped_column(ForeignKey("attempts.id"))
    evidence_item_id: Mapped[int] = mapped_column(ForeignKey("evidence_items.id"))
    text: Mapped[str] = mapped_column(Text)
    revision: Mapped[int] = mapped_column(Integer, server_default="1")
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=NOW)


class ActionEvent(Base):
    __tablename__ = "action_events"
    __table_args__ = (
        UniqueConstraint("attempt_id", "seq"),
        CheckConstraint(
            "type IN ('ATTEMPT_STARTED','EVIDENCE_OPENED','DECISION_SAVED','RESPONSE_SAVED',"
            "'NOTE_SAVED','REVIEW_VIEWED','SUBMITTED')",
            name="ck_events_type",
        ),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    attempt_id: Mapped[str] = mapped_column(ForeignKey("attempts.id"))
    seq: Mapped[int] = mapped_column(Integer)
    type: Mapped[str] = mapped_column(String(24))
    ref_code: Mapped[str | None] = mapped_column(String(16))
    detail: Mapped[dict[str, Any]] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=NOW)


class Result(Base):
    __tablename__ = "results"
    __table_args__ = (CheckConstraint("total BETWEEN 0 AND 100", name="ck_results_total"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    attempt_id: Mapped[str] = mapped_column(ForeignKey("attempts.id"), unique=True)
    rubric_version_id: Mapped[int] = mapped_column(ForeignKey("rubric_versions.id"))
    engine_version: Mapped[str] = mapped_column(String(16))
    total: Mapped[int] = mapped_column(Integer)
    skill_scores: Mapped[list[Any]] = mapped_column(JSON)
    criteria: Mapped[list[Any]] = mapped_column(JSON)
    feedback: Mapped[dict[str, Any]] = mapped_column(JSON)
    state_snapshot: Mapped[dict[str, Any]] = mapped_column(JSON)
    snapshot_sha256: Mapped[str] = mapped_column(String(64))
    finalized_at: Mapped[datetime] = mapped_column(DateTime, server_default=NOW)

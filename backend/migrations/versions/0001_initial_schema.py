"""initial schema

Revision ID: 0001
Revises: 
"""
from alembic import op
import sqlalchemy as sa

# Defence in depth for submission integrity (SQLite triggers below; PostgreSQL equivalents in _pg_triggers): once an attempt is SUBMITTED the database itself
# refuses writes to its records and to its result, even from code that forgets the service-level check.
GUARDED = ("decisions", "responses", "notes", "action_events")
SUBMITTED = "(SELECT status FROM attempts WHERE id = {ref}) = 'SUBMITTED'"


def _triggers() -> list[str]:
    stmts = []
    for table in GUARDED:
        for op_name, ref in (("INSERT", "NEW.attempt_id"), ("UPDATE", "OLD.attempt_id"), ("DELETE", "OLD.attempt_id")):
            stmts.append(
                f"CREATE TRIGGER trg_{table}_{op_name.lower()}_locked BEFORE {op_name} ON {table} "
                f"WHEN {SUBMITTED.format(ref=ref)} BEGIN SELECT RAISE(ABORT, 'attempt_submitted'); END"
            )
    for op_name in ("INSERT", "DELETE"):
        ref = "NEW.decision_id" if op_name == "INSERT" else "OLD.decision_id"
        stmts.append(
            f"CREATE TRIGGER trg_evidence_links_{op_name.lower()}_locked BEFORE {op_name} ON evidence_links "
            f"WHEN (SELECT status FROM attempts WHERE id = (SELECT attempt_id FROM decisions WHERE id = {ref})) = 'SUBMITTED' "
            "BEGIN SELECT RAISE(ABORT, 'attempt_submitted'); END"
        )
    stmts += [
        "CREATE TRIGGER trg_attempts_update_locked BEFORE UPDATE ON attempts WHEN OLD.status = 'SUBMITTED' "
        "BEGIN SELECT RAISE(ABORT, 'attempt_submitted'); END",
        "CREATE TRIGGER trg_attempts_delete_locked BEFORE DELETE ON attempts WHEN OLD.status = 'SUBMITTED' "
        "BEGIN SELECT RAISE(ABORT, 'attempt_submitted'); END",
        "CREATE TRIGGER trg_results_update_locked BEFORE UPDATE ON results BEGIN SELECT RAISE(ABORT, 'result_immutable'); END",
        "CREATE TRIGGER trg_results_delete_locked BEFORE DELETE ON results BEGIN SELECT RAISE(ABORT, 'result_immutable'); END",
        "CREATE TRIGGER trg_results_insert_guard BEFORE INSERT ON results "
        "WHEN (SELECT status FROM attempts WHERE id = NEW.attempt_id) != 'IN_PROGRESS' "
        "BEGIN SELECT RAISE(ABORT, 'attempt_submitted'); END",
    ]
    return stmts


def _pg_triggers() -> list[str]:
    """PostgreSQL twin of _triggers(): same rules, same messages ('attempt_submitted', 'result_immutable')."""
    child = ("CREATE FUNCTION veyr_guard_child() RETURNS trigger LANGUAGE plpgsql AS $f$ DECLARE st text; BEGIN "
             "SELECT status INTO st FROM attempts WHERE id = (CASE WHEN TG_OP = 'INSERT' THEN NEW.attempt_id ELSE OLD.attempt_id END); "
             "IF st = 'SUBMITTED' THEN RAISE EXCEPTION 'attempt_submitted'; END IF; "
             "IF TG_OP = 'DELETE' THEN RETURN OLD; END IF; RETURN NEW; END $f$")
    link = ("CREATE FUNCTION veyr_guard_link() RETURNS trigger LANGUAGE plpgsql AS $f$ DECLARE st text; BEGIN "
            "SELECT a.status INTO st FROM decisions d JOIN attempts a ON a.id = d.attempt_id "
            "WHERE d.id = (CASE WHEN TG_OP = 'INSERT' THEN NEW.decision_id ELSE OLD.decision_id END); "
            "IF st = 'SUBMITTED' THEN RAISE EXCEPTION 'attempt_submitted'; END IF; "
            "IF TG_OP = 'DELETE' THEN RETURN OLD; END IF; RETURN NEW; END $f$")
    abort = ("CREATE FUNCTION veyr_abort() RETURNS trigger LANGUAGE plpgsql AS $f$ BEGIN "
             "RAISE EXCEPTION '%', TG_ARGV[0]; END $f$")
    result_insert = ("CREATE FUNCTION veyr_guard_result_insert() RETURNS trigger LANGUAGE plpgsql AS $f$ DECLARE st text; BEGIN "
                     "SELECT status INTO st FROM attempts WHERE id = NEW.attempt_id; "
                     "IF st <> 'IN_PROGRESS' THEN RAISE EXCEPTION 'attempt_submitted'; END IF; RETURN NEW; END $f$")
    stmts = [child, link, abort, result_insert]
    for table in GUARDED:
        stmts.append(f"CREATE TRIGGER trg_{table}_locked BEFORE INSERT OR UPDATE OR DELETE ON {table} "
                     "FOR EACH ROW EXECUTE FUNCTION veyr_guard_child()")
    stmts += [
        "CREATE TRIGGER trg_evidence_links_locked BEFORE INSERT OR DELETE ON evidence_links FOR EACH ROW EXECUTE FUNCTION veyr_guard_link()",
        "CREATE TRIGGER trg_attempts_locked BEFORE UPDATE OR DELETE ON attempts FOR EACH ROW WHEN (OLD.status = 'SUBMITTED') "
        "EXECUTE FUNCTION veyr_abort('attempt_submitted')",
        "CREATE TRIGGER trg_results_locked BEFORE UPDATE OR DELETE ON results FOR EACH ROW EXECUTE FUNCTION veyr_abort('result_immutable')",
        "CREATE TRIGGER trg_results_insert_guard BEFORE INSERT ON results FOR EACH ROW EXECUTE FUNCTION veyr_guard_result_insert()",
    ]
    return stmts


def _trigger_names() -> list[str]:
    return [s.split()[2] for s in _triggers()]


revision = '0001'
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('scenario_versions',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('key', sa.String(length=64), nullable=False),
    sa.Column('version', sa.String(length=32), nullable=False),
    sa.Column('content_hash', sa.String(length=64), nullable=False),
    sa.Column('meta', sa.JSON(), nullable=False),
    sa.Column('created_at', sa.DateTime(), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('key', 'version')
    )
    op.create_table('evidence_items',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('scenario_version_id', sa.Integer(), nullable=False),
    sa.Column('code', sa.String(length=16), nullable=False),
    sa.Column('type', sa.String(length=32), nullable=False),
    sa.Column('title', sa.String(length=200), nullable=False),
    sa.Column('source', sa.String(length=120), nullable=False),
    sa.Column('occurred_at', sa.DateTime(), nullable=True),
    sa.Column('format', sa.String(length=16), nullable=False),
    sa.Column('content', sa.Text(), nullable=False),
    sa.Column('sort_order', sa.Integer(), nullable=False),
    sa.ForeignKeyConstraint(['scenario_version_id'], ['scenario_versions.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('scenario_version_id', 'code')
    )
    op.create_table('findings',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('scenario_version_id', sa.Integer(), nullable=False),
    sa.Column('code', sa.String(length=16), nullable=False),
    sa.Column('title', sa.String(length=200), nullable=False),
    sa.Column('prompt', sa.Text(), nullable=False),
    sa.Column('field_schema', sa.JSON(), nullable=False),
    sa.Column('sort_order', sa.Integer(), nullable=False),
    sa.ForeignKeyConstraint(['scenario_version_id'], ['scenario_versions.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('scenario_version_id', 'code')
    )
    op.create_table('rubric_versions',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('scenario_version_id', sa.Integer(), nullable=False),
    sa.Column('version', sa.String(length=32), nullable=False),
    sa.Column('definition', sa.JSON(), nullable=False),
    sa.Column('content_hash', sa.String(length=64), nullable=False),
    sa.Column('provisional', sa.Boolean(), nullable=False),
    sa.ForeignKeyConstraint(['scenario_version_id'], ['scenario_versions.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('scenario_version_id', 'version')
    )
    op.create_table('stakeholder_messages',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('scenario_version_id', sa.Integer(), nullable=False),
    sa.Column('code', sa.String(length=16), nullable=False),
    sa.Column('sender', sa.String(length=80), nullable=False),
    sa.Column('role', sa.String(length=80), nullable=False),
    sa.Column('subject', sa.String(length=200), nullable=False),
    sa.Column('body', sa.Text(), nullable=False),
    sa.Column('sent_at', sa.DateTime(), nullable=False),
    sa.Column('options', sa.JSON(), nullable=False),
    sa.Column('sort_order', sa.Integer(), nullable=False),
    sa.ForeignKeyConstraint(['scenario_version_id'], ['scenario_versions.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('scenario_version_id', 'code')
    )
    op.create_table('attempts',
    sa.Column('id', sa.String(length=36), nullable=False),
    sa.Column('scenario_version_id', sa.Integer(), nullable=False),
    sa.Column('rubric_version_id', sa.Integer(), nullable=False),
    sa.Column('owner_token_hash', sa.String(length=64), nullable=False),
    sa.Column('candidate_label', sa.String(length=40), nullable=True),
    sa.Column('status', sa.String(length=16), server_default='IN_PROGRESS', nullable=False),
    sa.Column('created_at', sa.DateTime(), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
    sa.Column('updated_at', sa.DateTime(), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
    sa.Column('submitted_at', sa.DateTime(), nullable=True),
    sa.CheckConstraint("(status = 'SUBMITTED') = (submitted_at IS NOT NULL)", name='ck_attempts_submitted_at'),
    sa.CheckConstraint("status IN ('IN_PROGRESS','SUBMITTED')", name='ck_attempts_status'),
    sa.CheckConstraint('candidate_label IS NULL OR length(candidate_label) <= 40', name='ck_attempts_label'),
    sa.ForeignKeyConstraint(['rubric_version_id'], ['rubric_versions.id'], ),
    sa.ForeignKeyConstraint(['scenario_version_id'], ['scenario_versions.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    with op.batch_alter_table('attempts', schema=None) as batch_op:
        batch_op.create_index('ix_attempts_owner_token_hash', ['owner_token_hash'], unique=False)

    op.create_table('action_events',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('attempt_id', sa.String(length=36), nullable=False),
    sa.Column('seq', sa.Integer(), nullable=False),
    sa.Column('type', sa.String(length=24), nullable=False),
    sa.Column('ref_code', sa.String(length=16), nullable=True),
    sa.Column('detail', sa.JSON(), nullable=False),
    sa.Column('created_at', sa.DateTime(), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
    sa.CheckConstraint("type IN ('ATTEMPT_STARTED','EVIDENCE_OPENED','DECISION_SAVED','RESPONSE_SAVED','NOTE_SAVED','REVIEW_VIEWED','SUBMITTED')", name='ck_events_type'),
    sa.ForeignKeyConstraint(['attempt_id'], ['attempts.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('attempt_id', 'seq')
    )
    op.create_table('decisions',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('attempt_id', sa.String(length=36), nullable=False),
    sa.Column('finding_code', sa.String(length=16), nullable=False),
    sa.Column('payload', sa.JSON(), nullable=False),
    sa.Column('revision', sa.Integer(), server_default='1', nullable=False),
    sa.Column('updated_at', sa.DateTime(), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
    sa.CheckConstraint('revision >= 1', name='ck_decisions_revision'),
    sa.ForeignKeyConstraint(['attempt_id'], ['attempts.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('attempt_id', 'finding_code')
    )
    op.create_table('notes',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('attempt_id', sa.String(length=36), nullable=False),
    sa.Column('evidence_item_id', sa.Integer(), nullable=False),
    sa.Column('text', sa.Text(), nullable=False),
    sa.Column('revision', sa.Integer(), server_default='1', nullable=False),
    sa.Column('updated_at', sa.DateTime(), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
    sa.CheckConstraint('length(text) <= 2000', name='ck_notes_text'),
    sa.CheckConstraint('revision >= 1', name='ck_notes_revision'),
    sa.ForeignKeyConstraint(['attempt_id'], ['attempts.id'], ),
    sa.ForeignKeyConstraint(['evidence_item_id'], ['evidence_items.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('attempt_id', 'evidence_item_id')
    )
    op.create_table('responses',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('attempt_id', sa.String(length=36), nullable=False),
    sa.Column('message_code', sa.String(length=16), nullable=False),
    sa.Column('choices', sa.JSON(), nullable=False),
    sa.Column('draft_text', sa.Text(), server_default='', nullable=False),
    sa.Column('status', sa.String(length=8), nullable=False),
    sa.Column('revision', sa.Integer(), server_default='1', nullable=False),
    sa.Column('updated_at', sa.DateTime(), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
    sa.CheckConstraint("status IN ('DRAFT','READY')", name='ck_responses_status'),
    sa.CheckConstraint('revision >= 1', name='ck_responses_revision'),
    sa.ForeignKeyConstraint(['attempt_id'], ['attempts.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('attempt_id', 'message_code')
    )
    op.create_table('results',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('attempt_id', sa.String(length=36), nullable=False),
    sa.Column('rubric_version_id', sa.Integer(), nullable=False),
    sa.Column('engine_version', sa.String(length=16), nullable=False),
    sa.Column('total', sa.Integer(), nullable=False),
    sa.Column('skill_scores', sa.JSON(), nullable=False),
    sa.Column('criteria', sa.JSON(), nullable=False),
    sa.Column('feedback', sa.JSON(), nullable=False),
    sa.Column('state_snapshot', sa.JSON(), nullable=False),
    sa.Column('snapshot_sha256', sa.String(length=64), nullable=False),
    sa.Column('finalized_at', sa.DateTime(), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
    sa.CheckConstraint('total BETWEEN 0 AND 100', name='ck_results_total'),
    sa.ForeignKeyConstraint(['attempt_id'], ['attempts.id'], ),
    sa.ForeignKeyConstraint(['rubric_version_id'], ['rubric_versions.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('attempt_id')
    )
    op.create_table('evidence_links',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('decision_id', sa.Integer(), nullable=False),
    sa.Column('field_name', sa.String(length=32), nullable=False),
    sa.Column('evidence_item_id', sa.Integer(), nullable=False),
    sa.ForeignKeyConstraint(['decision_id'], ['decisions.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['evidence_item_id'], ['evidence_items.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('decision_id', 'field_name', 'evidence_item_id')
    )

    dialect = op.get_bind().dialect.name
    if dialect == "sqlite":
        for stmt in _triggers():
            op.execute(stmt)
    elif dialect == "postgresql":
        for stmt in _pg_triggers():
            op.execute(stmt)


def downgrade() -> None:
    if op.get_bind().dialect.name == "sqlite":
        for name in _trigger_names():
            op.execute(f"DROP TRIGGER IF EXISTS {name}")
    op.drop_table('evidence_links')
    op.drop_table('results')
    op.drop_table('responses')
    op.drop_table('notes')
    op.drop_table('decisions')
    op.drop_table('action_events')
    with op.batch_alter_table('attempts', schema=None) as batch_op:
        batch_op.drop_index('ix_attempts_owner_token_hash')

    op.drop_table('attempts')
    op.drop_table('stakeholder_messages')
    op.drop_table('rubric_versions')
    op.drop_table('findings')
    op.drop_table('evidence_items')
    op.drop_table('scenario_versions')
    if op.get_bind().dialect.name == "postgresql":  # dropping the tables dropped their triggers
        for fn in ("veyr_guard_child", "veyr_guard_link", "veyr_abort", "veyr_guard_result_insert"):
            op.execute(f"DROP FUNCTION IF EXISTS {fn}()")

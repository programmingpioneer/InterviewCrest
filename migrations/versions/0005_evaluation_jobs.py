from alembic import op
import sqlalchemy as sa
revision="0005"
down_revision="0004"
branch_labels=None
depends_on=None

def upgrade():
    op.create_table("ai_evaluation_jobs",
        sa.Column("session_id",sa.Integer(),sa.ForeignKey("interview_sessions.id",ondelete="CASCADE"),primary_key=True),
        sa.Column("provider",sa.String(60),nullable=False),
        sa.Column("model",sa.String(150),nullable=False),
        sa.Column("rubric",sa.String(40),nullable=False),
        sa.Column("context_digest",sa.String(64),nullable=False),
        sa.Column("status",sa.String(16),nullable=False),
        sa.Column("claim_token",sa.String(32),nullable=True),
        sa.Column("created_at",sa.DateTime(),nullable=False),
        sa.Column("claimed_at",sa.DateTime(),nullable=True),
        sa.Column("finished_at",sa.DateTime(),nullable=True),
        sa.CheckConstraint("status IN ('queued','running','completed','failed','uncertain')",name="ck_ai_eval_status"),
        sa.CheckConstraint("(status = 'running' AND claim_token IS NOT NULL AND claimed_at IS NOT NULL) OR (status <> 'running' AND claim_token IS NULL)",name="ck_ai_eval_claim"),
        sa.CheckConstraint("rubric = 'general-practice-v1'",name="ck_ai_eval_rubric"))
    op.create_index("ix_ai_eval_status_claimed","ai_evaluation_jobs",["status","claimed_at"])

def downgrade():
    if op.get_bind().execute(sa.text("SELECT COUNT(*) FROM ai_evaluation_jobs")).scalar_one():
        raise RuntimeError("Cannot remove evaluation provenance while jobs exist")
    op.drop_index("ix_ai_eval_status_claimed",table_name="ai_evaluation_jobs")
    op.drop_table("ai_evaluation_jobs")

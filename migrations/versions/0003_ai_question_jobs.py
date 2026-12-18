from alembic import op
import sqlalchemy as sa
revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None

def upgrade():
    op.create_table("ai_question_jobs",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("session_id", sa.Integer(), sa.ForeignKey("interview_sessions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("sequence", sa.Integer(), nullable=False),
        sa.Column("context_digest", sa.String(64), nullable=False),
        sa.Column("provider", sa.String(60), nullable=False),
        sa.Column("model", sa.String(150), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("claim_token", sa.String(32), nullable=True),
        sa.Column("question", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("claimed_at", sa.DateTime(), nullable=True),
        sa.Column("finished_at", sa.DateTime(), nullable=True),
        sa.UniqueConstraint("session_id","sequence",name="uq_ai_question_sequence"),
        sa.CheckConstraint("sequence IN (0,2,4)",name="ck_ai_question_sequence"),
        sa.CheckConstraint("status IN ('queued','running','ready','failed','uncertain')",name="ck_ai_question_status"),
        sa.CheckConstraint("(status = 'running' AND claim_token IS NOT NULL AND claimed_at IS NOT NULL) OR (status <> 'running' AND claim_token IS NULL)",name="ck_ai_question_claim"),
        sa.CheckConstraint("(status = 'ready' AND question IS NOT NULL) OR (status <> 'ready' AND question IS NULL)",name="ck_ai_question_output"))
    op.create_index("ix_ai_question_status_claimed","ai_question_jobs",["status","claimed_at"])

def downgrade():
    op.drop_index("ix_ai_question_status_claimed",table_name="ai_question_jobs")
    op.drop_table("ai_question_jobs")

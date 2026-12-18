from alembic import op
import sqlalchemy as sa
revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

def upgrade():
    op.create_table("interview_requests",
        sa.Column("operation_key", sa.String(80), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("session_id", sa.Integer(), sa.ForeignKey("interview_sessions.id", ondelete="CASCADE"), nullable=False, unique=True))
    op.create_index("ix_interview_requests_user_id", "interview_requests", ["user_id"])

def downgrade():
    op.drop_index("ix_interview_requests_user_id", table_name="interview_requests")
    op.drop_table("interview_requests")

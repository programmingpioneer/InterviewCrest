"""Durable one-time welcome event after successful account verification."""
from alembic import op
import sqlalchemy as sa
revision="0019"
down_revision="0018"


def upgrade():
    op.create_table("welcome_mail_jobs",
        sa.Column("id",sa.String(32),primary_key=True),
        sa.Column("user_id",sa.Integer,sa.ForeignKey("users.id",ondelete="CASCADE"),nullable=False,unique=True),
        sa.Column("status",sa.String(16),nullable=False),
        sa.Column("attempts",sa.Integer,nullable=False),
        sa.Column("created_at",sa.DateTime,nullable=False),
        sa.Column("next_attempt_at",sa.DateTime,nullable=False),
        sa.Column("lease_token",sa.String(32),nullable=True),
        sa.Column("lease_until",sa.DateTime,nullable=True),
        sa.Column("provider_receipt_hash",sa.String(64),nullable=True),
        sa.CheckConstraint("status IN ('pending','leased','sent','failed','cancelled')",name="ck_welcome_mail_status"),
        sa.CheckConstraint("attempts BETWEEN 0 AND 3",name="ck_welcome_mail_attempts"))
    op.create_index("ix_welcome_mail_due","welcome_mail_jobs",["status","next_attempt_at"])


def downgrade():
    if op.get_bind().execute(sa.text("SELECT 1 FROM welcome_mail_jobs LIMIT 1")).first():
        raise RuntimeError("Preserve welcome mail jobs")
    op.drop_index("ix_welcome_mail_due",table_name="welcome_mail_jobs")
    op.drop_table("welcome_mail_jobs")

"""Durable private mail outbox with bounded retries and worker leases."""
from alembic import op
import sqlalchemy as sa
revision="0018"
down_revision="0017"


def upgrade():
    op.create_table("mail_outbox_jobs",
        sa.Column("id",sa.String(32),primary_key=True),
        sa.Column("challenge_id",sa.Integer,sa.ForeignKey("otp_challenges.id",ondelete="CASCADE"),nullable=False,unique=True),
        sa.Column("status",sa.String(16),nullable=False),
        sa.Column("attempts",sa.Integer,nullable=False),
        sa.Column("created_at",sa.DateTime,nullable=False),
        sa.Column("next_attempt_at",sa.DateTime,nullable=False),
        sa.Column("lease_token",sa.String(32),nullable=True),
        sa.Column("lease_until",sa.DateTime,nullable=True),
        sa.Column("provider_receipt_hash",sa.String(64),nullable=True),
        sa.CheckConstraint("status IN ('pending','leased','sent','failed','cancelled')",name="ck_mail_outbox_status"),
        sa.CheckConstraint("attempts BETWEEN 0 AND 3",name="ck_mail_outbox_attempts"))
    op.create_index("ix_mail_outbox_due","mail_outbox_jobs",["status","next_attempt_at"])


def downgrade():
    if op.get_bind().execute(sa.text("SELECT 1 FROM mail_outbox_jobs LIMIT 1")).first():
        raise RuntimeError("Preserve queued mail jobs")
    op.drop_index("ix_mail_outbox_due",table_name="mail_outbox_jobs")
    op.drop_table("mail_outbox_jobs")

"""Private, expiring guest practice sessions."""
import sqlalchemy as sa
from alembic import op

revision = "0011"
down_revision = "0010"


def upgrade():
    op.create_table(
        "guest_interviews",
        sa.Column("id", sa.String(32), primary_key=True),
        sa.Column("owner_digest", sa.String(64), nullable=False),
        sa.Column("category_id", sa.Integer, sa.ForeignKey("interview_categories.id"), nullable=False),
        sa.Column("created_at", sa.DateTime, nullable=False),
        sa.Column("expires_at", sa.DateTime, nullable=False),
        sa.Column("pending_until", sa.DateTime),
        sa.Column("claimed_session_id", sa.Integer, sa.ForeignKey("interview_sessions.id", ondelete="CASCADE"), unique=True),
        sa.Column("revision", sa.Integer, nullable=False),
        sa.Column("state", sa.Text, nullable=False),
    )
    op.create_index("ix_guest_expiry", "guest_interviews", ["expires_at"])


def downgrade():
    if op.get_bind().execute(sa.text("SELECT 1 FROM guest_interviews LIMIT 1")).first():
        raise RuntimeError("Preserve guest practice and claimed reports")
    op.drop_index("ix_guest_expiry", table_name="guest_interviews")
    op.drop_table("guest_interviews")

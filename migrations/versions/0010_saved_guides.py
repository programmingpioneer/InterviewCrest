"""Account-owned bookmarks for original guides, independent of reviewed questions."""
from alembic import op
import sqlalchemy as sa

revision = "0010"
down_revision = "0009"


def upgrade():
    op.create_table(
        "saved_guides",
        sa.Column("user_id", sa.Integer, sa.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("topic", sa.String(180), primary_key=True),
        sa.Column("saved_at", sa.DateTime, nullable=False),
    )


def downgrade():
    if op.get_bind().execute(sa.text("SELECT 1 FROM saved_guides LIMIT 1")).first():
        raise RuntimeError("Preserve existing guide bookmarks")
    op.drop_table("saved_guides")

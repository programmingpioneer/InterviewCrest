"""Add explicit per-session public sharing, without copying private evidence."""
import sqlalchemy as sa
from alembic import op

revision="0014"
down_revision="0013"

def upgrade():
    op.create_table("workspace_shared_sessions",
        sa.Column("user_id",sa.Integer,sa.ForeignKey("users.id",ondelete="CASCADE"),primary_key=True),
        sa.Column("guest_id",sa.String(32),sa.ForeignKey("guest_interviews.id",ondelete="CASCADE"),primary_key=True))

def downgrade():
    if op.get_bind().execute(sa.text("SELECT 1 FROM workspace_shared_sessions LIMIT 1")).first():
        raise RuntimeError("Preserve public sharing selections")
    if op.get_bind().execute(sa.text("SELECT 1 FROM candidate_workspace_profiles WHERE public_enabled = 1 LIMIT 1")).first():
        raise RuntimeError("Disable public profiles before downgrade")
    op.drop_table("workspace_shared_sessions")

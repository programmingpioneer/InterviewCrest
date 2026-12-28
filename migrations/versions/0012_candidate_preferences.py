"""Add explicitly saved candidate role and experience; account-owned only."""
import sqlalchemy as sa
from alembic import op

revision = "0012"
down_revision = "0011"

def upgrade():
    op.create_table(
        "candidate_preferences",
        sa.Column("user_id", sa.Integer, sa.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("target_role_id", sa.Integer, sa.ForeignKey("interview_categories.id", ondelete="SET NULL"), nullable=True),
        sa.Column("level", sa.String(30), nullable=True),
        sa.CheckConstraint("level IS NULL OR level IN ('student','entry','mid','senior','lead')", name="ck_candidate_preference_level"),
    )

def downgrade():
    if op.get_bind().execute(sa.text("SELECT 1 FROM candidate_preferences LIMIT 1")).first():
        raise RuntimeError("Preserve saved candidate preferences")
    op.drop_table("candidate_preferences")

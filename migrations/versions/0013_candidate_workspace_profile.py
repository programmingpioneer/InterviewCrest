"""Add owner-private workspace profile and bounded stored media."""
import sqlalchemy as sa
from sqlalchemy.dialects.mysql import MEDIUMBLOB
from alembic import op

revision="0013"
down_revision="0012"

def upgrade():
    op.create_table(
        "candidate_workspace_profiles",
        sa.Column("user_id",sa.Integer,sa.ForeignKey("users.id",ondelete="CASCADE"),primary_key=True),
        sa.Column("handle",sa.String(32),nullable=True,unique=True),
        *[sa.Column(key,sa.String(size),nullable=False) for key,size in [
            ("headline",160),("location",120),("linkedin",500),("github",500),
            ("portfolio",500),("twitter",32),("domains",200),("prep_focus",300)]],
        sa.Column("bio",sa.Text,nullable=False),
        sa.Column("weekly_goal",sa.Integer,nullable=False),
        sa.Column("duration",sa.Integer,nullable=False),
        sa.Column("public_enabled",sa.Boolean,nullable=False),
        sa.Column("avatar",sa.LargeBinary().with_variant(MEDIUMBLOB(),"mysql"),nullable=True),
        sa.Column("cover",sa.LargeBinary().with_variant(MEDIUMBLOB(),"mysql"),nullable=True),
        sa.CheckConstraint("weekly_goal BETWEEN 0 AND 14",name="ck_workspace_weekly_goal"),
        sa.CheckConstraint("duration IN (60,300,900)",name="ck_workspace_duration"),
    )

def downgrade():
    if op.get_bind().execute(sa.text("SELECT 1 FROM candidate_workspace_profiles LIMIT 1")).first():
        raise RuntimeError("Preserve saved workspace profiles")
    op.drop_table("candidate_workspace_profiles")

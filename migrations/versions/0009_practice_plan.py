"""Keep the selected lesson and prompts stable across session resumes."""
from alembic import op
import sqlalchemy as sa
revision="0009"
down_revision="0008"

def upgrade():
    op.add_column("interview_sessions",sa.Column("practice_plan",sa.Text(),nullable=True))

def downgrade():
    if op.get_bind().execute(sa.text("SELECT 1 FROM interview_sessions WHERE practice_plan IS NOT NULL LIMIT 1")).first():
        raise RuntimeError("Preserve existing practice plans")
    op.drop_column("interview_sessions","practice_plan")

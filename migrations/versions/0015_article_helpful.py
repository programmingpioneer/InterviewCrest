"""Add explicitly account-owned article helpful reactions."""
import sqlalchemy as sa
from alembic import op

revision="0015"
down_revision="0014"

def upgrade():
    op.create_table("article_helpful",
        sa.Column("slug",sa.String(64),primary_key=True),
        sa.Column("user_id",sa.Integer,sa.ForeignKey("users.id",ondelete="CASCADE"),primary_key=True),
        sa.Column("created_at",sa.DateTime,nullable=False))

def downgrade():
    if op.get_bind().execute(sa.text("SELECT 1 FROM article_helpful LIMIT 1")).first():
        raise RuntimeError("Preserve saved article reactions")
    op.drop_table("article_helpful")

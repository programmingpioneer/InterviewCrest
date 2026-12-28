"""Private support request queue (explicit migration)."""
import sqlalchemy as sa
from alembic import op
revision="0016"
down_revision="0015"

def upgrade():
    op.create_table("support_requests",
        sa.Column("id",sa.String(32),primary_key=True),
        sa.Column("request_key",sa.String(32),nullable=False,unique=True),
        sa.Column("name",sa.String(120),nullable=False),
        sa.Column("email",sa.String(254),nullable=False),
        sa.Column("topic",sa.String(20),nullable=False),
        sa.Column("message",sa.Text,nullable=False),
        sa.Column("created_at",sa.DateTime,nullable=False))

def downgrade():
    if op.get_bind().execute(sa.text("SELECT 1 FROM support_requests LIMIT 1")).first():
        raise RuntimeError("Preserve saved support requests")
    op.drop_table("support_requests")

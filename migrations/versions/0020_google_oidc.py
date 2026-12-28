"""Separate Google identity binding and one-time login attempt."""
from alembic import op
import sqlalchemy as sa
revision="0020"
down_revision="0019"

def upgrade():
    op.create_table("google_identity_links",
        sa.Column("subject",sa.String(255),primary_key=True),
        sa.Column("user_id",sa.Integer,sa.ForeignKey("users.id",ondelete="CASCADE"),nullable=False,unique=True),
        sa.Column("created_at",sa.DateTime,nullable=False))
    op.create_table("google_login_attempts",
        sa.Column("state_digest",sa.String(64),primary_key=True),
        sa.Column("expires_at",sa.DateTime,nullable=False))
    op.create_index("ix_google_login_attempts_expires_at","google_login_attempts",["expires_at"])

def downgrade():
    if op.get_bind().execute(sa.text("SELECT 1 FROM google_identity_links LIMIT 1")).first():
        raise RuntimeError("Preserve existing Google identities")
    op.drop_index("ix_google_login_attempts_expires_at",table_name="google_login_attempts")
    op.drop_table("google_login_attempts")
    op.drop_table("google_identity_links")

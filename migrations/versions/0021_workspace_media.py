"""Versioned private profile media and durable cleanup."""
from alembic import op
import sqlalchemy as sa
revision="0021"
down_revision="0020"

def upgrade():
    op.create_table("workspace_media_objects",
        sa.Column("key",sa.String(120),primary_key=True),
        sa.Column("user_id",sa.Integer,sa.ForeignKey("users.id"),nullable=False),
        sa.Column("owner",sa.String(32),nullable=False),
        sa.Column("kind",sa.String(8),nullable=False),
        sa.Column("size",sa.Integer,nullable=False),
        sa.Column("checksum",sa.String(64),nullable=False),
        sa.Column("state",sa.String(8),nullable=False),
        sa.Column("updated_at",sa.DateTime,nullable=False),
        sa.CheckConstraint("kind IN ('avatar','cover')",name="ck_media_kind"),
        sa.CheckConstraint("state IN ('pending','active','retired')",name="ck_media_state"),
        sa.CheckConstraint("size BETWEEN 1 AND 524288",name="ck_media_size"))
    op.create_index("ix_media_user_kind_state","workspace_media_objects",["user_id","kind","state"])
    op.create_index("ix_media_cleanup","workspace_media_objects",["state","updated_at"])

def downgrade():
    if op.get_bind().execute(sa.text("SELECT 1 FROM workspace_media_objects LIMIT 1")).first():
        raise RuntimeError("Preserve existing media references and cleanup records")
    op.drop_index("ix_media_cleanup",table_name="workspace_media_objects")
    op.drop_index("ix_media_user_kind_state",table_name="workspace_media_objects")
    op.drop_table("workspace_media_objects")

"""Durable, shared fixed-window rate-limit buckets."""
from alembic import op
import sqlalchemy as sa
revision="0017"
down_revision="0016"


def upgrade():
    op.create_table("rate_limit_buckets",
        sa.Column("bucket_id",sa.String(64),primary_key=True),
        sa.Column("count",sa.Integer,nullable=False),
        sa.Column("expires_at",sa.BigInteger,nullable=False),
        sa.CheckConstraint("count >= 1",name="ck_rate_limit_count"))
    op.create_index("ix_rate_limit_buckets_expires_at","rate_limit_buckets",["expires_at"])


def downgrade():
    if op.get_bind().execute(sa.text("SELECT 1 FROM rate_limit_buckets LIMIT 1")).first():
        raise RuntimeError("Preserve active quota history")
    op.drop_index("ix_rate_limit_buckets_expires_at",table_name="rate_limit_buckets")
    op.drop_table("rate_limit_buckets")

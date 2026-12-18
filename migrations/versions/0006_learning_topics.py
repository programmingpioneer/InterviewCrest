"""Add stable learning topic identities; no category changes or content seed."""
from alembic import op
import sqlalchemy as sa
revision="0006"
down_revision="0005"
branch_labels=None
depends_on=None

def upgrade():
    op.create_table("learning_topics",
        sa.Column("id",sa.Integer(),primary_key=True),
        sa.Column("category_id",sa.Integer(),sa.ForeignKey("interview_categories.id",ondelete="RESTRICT"),nullable=False),
        sa.Column("parent_id",sa.Integer(),nullable=True),
        sa.Column("slug",sa.String(100),nullable=False),
        sa.Column("title",sa.String(150),nullable=False),
        sa.Column("sort_order",sa.Integer(),nullable=False),
        sa.Column("created_at",sa.DateTime(),nullable=False),
        sa.UniqueConstraint("category_id","id",name="uq_learning_topic_category_id"),
        sa.UniqueConstraint("category_id","slug",name="uq_learning_topic_slug"),
        sa.ForeignKeyConstraint(["category_id","parent_id"],["learning_topics.category_id","learning_topics.id"],name="fk_learning_topic_parent",ondelete="RESTRICT"),
        sa.CheckConstraint("sort_order >= 0 AND sort_order <= 1000000",name="ck_learning_topic_order"))
    op.create_index("ix_learning_topic_children","learning_topics",["category_id","parent_id","sort_order","id"])

def downgrade():
    if op.get_bind().execute(sa.text("SELECT COUNT(*) FROM learning_topics")).scalar_one():
        raise RuntimeError("Cannot remove nonempty learning topic hierarchy")
    op.drop_index("ix_learning_topic_children",table_name="learning_topics")
    op.drop_table("learning_topics")

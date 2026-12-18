"""Owner-scoped saved questions and latest self-reported studied revision."""
from alembic import op
import sqlalchemy as sa
revision="0008"
down_revision="0007"
branch_labels=None
depends_on=None

def upgrade():
    op.create_table("saved_learning_questions",
        sa.Column("user_id",sa.Integer(),sa.ForeignKey("users.id",ondelete="CASCADE"),primary_key=True),
        sa.Column("question_id",sa.Integer(),sa.ForeignKey("learning_questions.id",ondelete="RESTRICT"),primary_key=True),
        sa.Column("saved_at",sa.DateTime(),nullable=False))
    op.create_table("studied_learning_questions",
        sa.Column("user_id",sa.Integer(),sa.ForeignKey("users.id",ondelete="CASCADE"),primary_key=True),
        sa.Column("question_id",sa.Integer(),primary_key=True),
        sa.Column("version",sa.Integer(),nullable=False),
        sa.Column("studied_at",sa.DateTime(),nullable=False),
        sa.ForeignKeyConstraint(["question_id","version"],["learning_question_revisions.question_id","learning_question_revisions.version"],name="fk_slq_revision",ondelete="RESTRICT"))

def downgrade():
    tables=("studied_learning_questions","saved_learning_questions")
    for table in tables:
        if op.get_bind().execute(sa.text("SELECT COUNT(*) FROM "+table)).scalar_one():
            raise RuntimeError("Cannot remove nonempty personal learning records")
    for table in tables:op.drop_table(table)

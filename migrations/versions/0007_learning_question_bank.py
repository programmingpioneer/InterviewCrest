"""Add reviewed learning Q&A identities, revisions, sources and publication pointers."""
from alembic import op
import sqlalchemy as sa
revision="0007"
down_revision="0006"
branch_labels=None
depends_on=None

def upgrade():
    op.create_table("learning_questions",
        sa.Column("id",sa.Integer(),primary_key=True),
        sa.Column("topic_id",sa.Integer(),sa.ForeignKey("learning_topics.id",ondelete="RESTRICT"),nullable=False),
        sa.Column("slug",sa.String(100),nullable=False),
        sa.Column("created_at",sa.DateTime(),nullable=False),
        sa.UniqueConstraint("topic_id","slug",name="uq_lq_topic_slug"))
    op.create_index("ix_lq_topic_id","learning_questions",["topic_id","id"])
    op.create_table("learning_question_revisions",
        sa.Column("question_id",sa.Integer(),sa.ForeignKey("learning_questions.id",ondelete="RESTRICT"),primary_key=True),
        sa.Column("version",sa.Integer(),primary_key=True),
        *[sa.Column(name,sa.Text(),nullable=False) for name in ("prompt","sample_answer","explanation","example","follow_up","common_mistake")],
        sa.Column("difficulty",sa.String(16),nullable=False),
        sa.Column("origin",sa.String(24),nullable=False),
        sa.Column("state",sa.String(16),nullable=False),
        sa.Column("author_id",sa.Integer(),sa.ForeignKey("users.id",ondelete="RESTRICT"),nullable=False),
        sa.Column("reviewer_id",sa.Integer(),sa.ForeignKey("users.id",ondelete="RESTRICT"),nullable=True),
        sa.Column("review_note",sa.Text(),nullable=True),
        sa.Column("reviewed_at",sa.DateTime(),nullable=True),
        sa.Column("created_at",sa.DateTime(),nullable=False),
        sa.CheckConstraint("version > 0",name="ck_lqr_version"),
        sa.CheckConstraint("difficulty IN ('beginner','intermediate','advanced')",name="ck_lqr_difficulty"),
        sa.CheckConstraint("origin IN ('original_practice','reported_experience','official_sample','ai_assisted_practice')",name="ck_lqr_origin"),
        sa.CheckConstraint("state IN ('draft','review','approved','rejected','published','superseded','withdrawn')",name="ck_lqr_state"),
        sa.CheckConstraint("(state IN ('draft','review') AND reviewed_at IS NULL AND review_note IS NULL) OR (state NOT IN ('draft','review') AND reviewed_at IS NOT NULL AND review_note IS NOT NULL)",name="ck_lqr_review"))
    op.create_index("ix_lqr_state_created","learning_question_revisions",["state","created_at"])
    op.create_table("learning_question_sources",
        sa.Column("question_id",sa.Integer(),primary_key=True),
        sa.Column("version",sa.Integer(),primary_key=True),
        sa.Column("position",sa.Integer(),primary_key=True),
        sa.Column("kind",sa.String(32),nullable=False),
        sa.Column("title",sa.String(250),nullable=False),
        sa.Column("url",sa.String(2048),nullable=False),
        sa.Column("attribution",sa.String(500),nullable=False),
        sa.Column("evidence_note",sa.Text(),nullable=False),
        sa.ForeignKeyConstraint(["question_id","version"],["learning_question_revisions.question_id","learning_question_revisions.version"],name="fk_lqs_revision",ondelete="RESTRICT"),
        sa.CheckConstraint("position >= 1 AND position <= 5",name="ck_lqs_position"),
        sa.CheckConstraint("kind IN ('official_technical','official_admission','public_employer','candidate_report','behavioral_framework','reviewed_scenario')",name="ck_lqs_kind"))
    op.create_table("learning_question_publications",
        sa.Column("question_id",sa.Integer(),primary_key=True),
        sa.Column("version",sa.Integer(),nullable=False),
        sa.Column("published_at",sa.DateTime(),nullable=False),
        sa.ForeignKeyConstraint(["question_id","version"],["learning_question_revisions.question_id","learning_question_revisions.version"],name="fk_lqp_revision",ondelete="RESTRICT"))

def downgrade():
    tables=("learning_question_publications","learning_question_sources","learning_question_revisions","learning_questions")
    for table in tables:
        if op.get_bind().execute(sa.text("SELECT COUNT(*) FROM "+table)).scalar_one():
            raise RuntimeError("Cannot remove nonempty reviewed question bank")
    for table in tables:op.drop_table(table)

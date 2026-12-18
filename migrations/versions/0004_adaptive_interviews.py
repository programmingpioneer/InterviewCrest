from alembic import op
import sqlalchemy as sa
revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None

def upgrade():
    op.create_table("adaptive_interviews",
        sa.Column("session_id", sa.Integer(), sa.ForeignKey("interview_sessions.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("provider", sa.String(60), nullable=False),
        sa.Column("model", sa.String(150), nullable=False))

def downgrade():
    # Test-only rollback. Never remove mode markers from existing adaptive sessions.
    connection=op.get_bind()
    if connection.execute(sa.text("SELECT COUNT(*) FROM adaptive_interviews")).scalar_one():
        raise RuntimeError("Cannot downgrade while adaptive sessions exist")
    op.drop_table("adaptive_interviews")

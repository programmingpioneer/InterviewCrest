"""V2 schema draft; independent of legacy tables. No automatic DDL."""
from datetime import datetime, timezone
from sqlalchemy import String, Text, Integer, BigInteger, DateTime, Boolean, LargeBinary, ForeignKey, ForeignKeyConstraint, UniqueConstraint, CheckConstraint, Index
from sqlalchemy.dialects.mysql import MEDIUMBLOB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

def utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)

class Base(DeclarativeBase):
    pass

class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(254), unique=True)
    name: Mapped[str] = mapped_column(String(120))
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(20), default="candidate")
    verified_at: Mapped[datetime | None] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    __table_args__ = (CheckConstraint("role IN ('candidate','admin')", name="ck_user_role"),)

class AuthSession(Base):
    __tablename__ = "auth_sessions"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    token_digest: Mapped[str] = mapped_column(String(64), unique=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime)

class OTPChallenge(Base):
    __tablename__ = "otp_challenges"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    purpose: Mapped[str] = mapped_column(String(30))
    digest: Mapped[str] = mapped_column(String(64))
    attempts: Mapped[int] = mapped_column(default=0)
    expires_at: Mapped[datetime] = mapped_column(DateTime)
    consumed_at: Mapped[datetime | None] = mapped_column(DateTime)
    __table_args__ = (CheckConstraint("attempts >= 0", name="ck_otp_attempts"),)

class Category(Base):
    __tablename__ = "interview_categories"
    id: Mapped[int] = mapped_column(primary_key=True)
    slug: Mapped[str] = mapped_column(String(100), unique=True)
    name: Mapped[str] = mapped_column(String(150))

class CandidatePreference(Base):
    __tablename__ = "candidate_preferences"
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    target_role_id: Mapped[int | None] = mapped_column(ForeignKey("interview_categories.id", ondelete="SET NULL"))
    level: Mapped[str | None] = mapped_column(String(30))
    __table_args__ = (CheckConstraint("level IS NULL OR level IN ('student','entry','mid','senior','lead')", name="ck_candidate_preference_level"),)


class InterviewSession(Base):
    practice_plan: Mapped[str | None] = mapped_column(Text, nullable=True)
    __tablename__ = "interview_sessions"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    category_id: Mapped[int] = mapped_column(ForeignKey("interview_categories.id"))
    status: Mapped[str] = mapped_column(String(24), default="created")
    level: Mapped[str] = mapped_column(String(30))
    language: Mapped[str] = mapped_column(String(10))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    __table_args__ = (Index("ix_interview_owner_created", "user_id", "created_at"),
        CheckConstraint("status IN ('created','in_progress','submitted','evaluating','completed','evaluation_failed')", name="ck_interview_status"))

class InterviewTurn(Base):
    __tablename__ = "interview_turns"
    id: Mapped[int] = mapped_column(primary_key=True)
    session_id: Mapped[int] = mapped_column(ForeignKey("interview_sessions.id", ondelete="CASCADE"))
    sequence: Mapped[int] = mapped_column(Integer)
    speaker: Mapped[str] = mapped_column(String(12))
    content: Mapped[str] = mapped_column(Text)
    __table_args__ = (UniqueConstraint("session_id","sequence", name="uq_turn_sequence"),
        CheckConstraint("sequence >= 0", name="ck_turn_sequence"),
        CheckConstraint("speaker IN ('ai','candidate')", name="ck_turn_speaker"))

class Evaluation(Base):
    __tablename__ = "evaluations"
    id: Mapped[int] = mapped_column(primary_key=True)
    session_id: Mapped[int] = mapped_column(ForeignKey("interview_sessions.id", ondelete="CASCADE"))
    version: Mapped[int] = mapped_column(default=1)
    score: Mapped[int] = mapped_column(Integer)
    feedback: Mapped[str] = mapped_column(Text)
    __table_args__ = (UniqueConstraint("session_id","version", name="uq_evaluation_version"),
        CheckConstraint("score BETWEEN 0 AND 100", name="ck_evaluation_score"))

class Question(Base):
    __tablename__ = "question_bank"
    id: Mapped[int] = mapped_column(primary_key=True)
    category_id: Mapped[int] = mapped_column(ForeignKey("interview_categories.id"), index=True)
    prompt: Mapped[str] = mapped_column(Text)
    guidance: Mapped[str] = mapped_column(Text)
    level: Mapped[str] = mapped_column(String(30))
    published: Mapped[bool] = mapped_column(default=False)

class Article(Base):
    __tablename__ = "articles"
    id: Mapped[int] = mapped_column(primary_key=True)
    slug: Mapped[str] = mapped_column(String(180), unique=True)
    title: Mapped[str] = mapped_column(String(250))
    content: Mapped[str] = mapped_column(Text)
    published: Mapped[bool] = mapped_column(default=False)

class LearningProgress(Base):
    __tablename__ = "learning_progress"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    article_id: Mapped[int] = mapped_column(ForeignKey("articles.id", ondelete="CASCADE"))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime)
    __table_args__ = (UniqueConstraint("user_id","article_id", name="uq_learning_progress"),)

class UsageLedger(Base):
    __tablename__ = "usage_ledger"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    operation_key: Mapped[str] = mapped_column(String(100), unique=True)
    units: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    __table_args__ = (CheckConstraint("units > 0", name="ck_usage_units"),)

class AuditEvent(Base):
    __tablename__ = "audit_events"
    id: Mapped[int] = mapped_column(primary_key=True)
    actor_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    action: Mapped[str] = mapped_column(String(100))
    target: Mapped[str] = mapped_column(String(150))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)

class InterviewRequest(Base):
    __tablename__ = "interview_requests"
    operation_key: Mapped[str] = mapped_column(String(80), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    session_id: Mapped[int] = mapped_column(ForeignKey("interview_sessions.id", ondelete="CASCADE"), unique=True)

class AIQuestionJob(Base):
    __tablename__ = "ai_question_jobs"
    id: Mapped[int] = mapped_column(primary_key=True)
    session_id: Mapped[int] = mapped_column(ForeignKey("interview_sessions.id", ondelete="CASCADE"))
    sequence: Mapped[int] = mapped_column(Integer)
    context_digest: Mapped[str] = mapped_column(String(64))
    provider: Mapped[str] = mapped_column(String(60))
    model: Mapped[str] = mapped_column(String(150))
    status: Mapped[str] = mapped_column(String(16), default="queued")
    claim_token: Mapped[str | None] = mapped_column(String(32))
    question: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    claimed_at: Mapped[datetime | None] = mapped_column(DateTime)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime)
    __table_args__ = (
        UniqueConstraint("session_id","sequence",name="uq_ai_question_sequence"),
        CheckConstraint("sequence IN (0,2,4)",name="ck_ai_question_sequence"),
        CheckConstraint("status IN ('queued','running','ready','failed','uncertain')",name="ck_ai_question_status"),
        CheckConstraint("(status = 'running' AND claim_token IS NOT NULL AND claimed_at IS NOT NULL) OR (status <> 'running' AND claim_token IS NULL)",name="ck_ai_question_claim"),
        CheckConstraint("(status = 'ready' AND question IS NOT NULL) OR (status <> 'ready' AND question IS NULL)",name="ck_ai_question_output"),
        Index("ix_ai_question_status_claimed","status","claimed_at"))

class AdaptiveInterview(Base):
    """Presence indicates adaptive mode; legacy sessions remain scripted."""
    __tablename__ = "adaptive_interviews"
    session_id: Mapped[int] = mapped_column(ForeignKey("interview_sessions.id", ondelete="CASCADE"), primary_key=True)
    provider: Mapped[str] = mapped_column(String(60))
    model: Mapped[str] = mapped_column(String(150))

class AIEvaluationJob(Base):
    __tablename__ = "ai_evaluation_jobs"
    session_id: Mapped[int] = mapped_column(ForeignKey("interview_sessions.id", ondelete="CASCADE"), primary_key=True)
    provider: Mapped[str] = mapped_column(String(60))
    model: Mapped[str] = mapped_column(String(150))
    rubric: Mapped[str] = mapped_column(String(40))
    context_digest: Mapped[str] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(16),default="queued")
    claim_token: Mapped[str | None] = mapped_column(String(32))
    created_at: Mapped[datetime] = mapped_column(DateTime,default=utcnow)
    claimed_at: Mapped[datetime | None] = mapped_column(DateTime)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime)
    __table_args__ = (
        CheckConstraint("status IN ('queued','running','completed','failed','uncertain')",name="ck_ai_eval_status"),
        CheckConstraint("(status = 'running' AND claim_token IS NOT NULL AND claimed_at IS NOT NULL) OR (status <> 'running' AND claim_token IS NULL)",name="ck_ai_eval_claim"),
        CheckConstraint("rubric = 'general-practice-v1'",name="ck_ai_eval_rubric"),
        Index("ix_ai_eval_status_claimed","status","claimed_at"))

class LearningTopic(Base):
    """Stable category-scoped topic identity; parent changes not supported yet."""
    __tablename__ = "learning_topics"
    id: Mapped[int] = mapped_column(primary_key=True)
    category_id: Mapped[int] = mapped_column(ForeignKey("interview_categories.id", ondelete="RESTRICT"))
    parent_id: Mapped[int | None] = mapped_column(Integer)
    slug: Mapped[str] = mapped_column(String(100))
    title: Mapped[str] = mapped_column(String(150))
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    __table_args__ = (
        UniqueConstraint("category_id","id",name="uq_learning_topic_category_id"),
        UniqueConstraint("category_id","slug",name="uq_learning_topic_slug"),
        ForeignKeyConstraint(["category_id","parent_id"],["learning_topics.category_id","learning_topics.id"],name="fk_learning_topic_parent",ondelete="RESTRICT"),
        CheckConstraint("sort_order >= 0 AND sort_order <= 1000000",name="ck_learning_topic_order"),
        Index("ix_learning_topic_children","category_id","parent_id","sort_order","id"))

class LearningQuestion(Base):
    """Stable question identity, separate from legacy question_bank."""
    __tablename__ = "learning_questions"
    id: Mapped[int] = mapped_column(primary_key=True)
    topic_id: Mapped[int] = mapped_column(ForeignKey("learning_topics.id", ondelete="RESTRICT"))
    slug: Mapped[str] = mapped_column(String(100))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    __table_args__ = (UniqueConstraint("topic_id","slug",name="uq_lq_topic_slug"),Index("ix_lq_topic_id","topic_id","id"))

class LearningQuestionRevision(Base):
    __tablename__ = "learning_question_revisions"
    question_id: Mapped[int] = mapped_column(ForeignKey("learning_questions.id",ondelete="RESTRICT"),primary_key=True)
    version: Mapped[int] = mapped_column(Integer,primary_key=True)
    prompt: Mapped[str] = mapped_column(Text)
    sample_answer: Mapped[str] = mapped_column(Text)
    explanation: Mapped[str] = mapped_column(Text)
    example: Mapped[str] = mapped_column(Text)
    follow_up: Mapped[str] = mapped_column(Text)
    common_mistake: Mapped[str] = mapped_column(Text)
    difficulty: Mapped[str] = mapped_column(String(16))
    origin: Mapped[str] = mapped_column(String(24))
    state: Mapped[str] = mapped_column(String(16),default="draft")
    author_id: Mapped[int] = mapped_column(ForeignKey("users.id",ondelete="RESTRICT"))
    reviewer_id: Mapped[int | None] = mapped_column(ForeignKey("users.id",ondelete="RESTRICT"))
    review_note: Mapped[str | None] = mapped_column(Text)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(DateTime,default=utcnow)
    __table_args__ = (
        CheckConstraint("version > 0",name="ck_lqr_version"),
        CheckConstraint("difficulty IN ('beginner','intermediate','advanced')",name="ck_lqr_difficulty"),
        CheckConstraint("origin IN ('original_practice','reported_experience','official_sample','ai_assisted_practice')",name="ck_lqr_origin"),
        CheckConstraint("state IN ('draft','review','approved','rejected','published','superseded','withdrawn')",name="ck_lqr_state"),
        CheckConstraint("(state IN ('draft','review') AND reviewed_at IS NULL AND review_note IS NULL) OR (state NOT IN ('draft','review') AND reviewed_at IS NOT NULL AND review_note IS NOT NULL)",name="ck_lqr_review"),
        Index("ix_lqr_state_created","state","created_at"))

class LearningQuestionSource(Base):
    __tablename__ = "learning_question_sources"
    question_id: Mapped[int] = mapped_column(Integer,primary_key=True)
    version: Mapped[int] = mapped_column(Integer,primary_key=True)
    position: Mapped[int] = mapped_column(Integer,primary_key=True)
    kind: Mapped[str] = mapped_column(String(32))
    title: Mapped[str] = mapped_column(String(250))
    url: Mapped[str] = mapped_column(String(2048))
    attribution: Mapped[str] = mapped_column(String(500))
    evidence_note: Mapped[str] = mapped_column(Text)
    __table_args__ = (
        ForeignKeyConstraint(["question_id","version"],["learning_question_revisions.question_id","learning_question_revisions.version"],name="fk_lqs_revision",ondelete="RESTRICT"),
        CheckConstraint("position >= 1 AND position <= 5",name="ck_lqs_position"),
        CheckConstraint("kind IN ('official_technical','official_admission','public_employer','candidate_report','behavioral_framework','reviewed_scenario')",name="ck_lqs_kind"))

class LearningQuestionPublication(Base):
    """Single current public revision per question; identity enforced by composite FK."""
    __tablename__ = "learning_question_publications"
    question_id: Mapped[int] = mapped_column(Integer,primary_key=True)
    version: Mapped[int] = mapped_column(Integer)
    published_at: Mapped[datetime] = mapped_column(DateTime,default=utcnow)
    __table_args__ = (
        ForeignKeyConstraint(["question_id","version"],["learning_question_revisions.question_id","learning_question_revisions.version"],name="fk_lqp_revision",ondelete="RESTRICT"),)

class SavedLearningQuestion(Base):
    __tablename__ = "saved_learning_questions"
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id",ondelete="CASCADE"),primary_key=True)
    question_id: Mapped[int] = mapped_column(ForeignKey("learning_questions.id",ondelete="RESTRICT"),primary_key=True)
    saved_at: Mapped[datetime] = mapped_column(DateTime,default=utcnow)

class StudiedLearningQuestion(Base):
    __tablename__ = "studied_learning_questions"
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id",ondelete="CASCADE"),primary_key=True)
    question_id: Mapped[int] = mapped_column(Integer,primary_key=True)
    version: Mapped[int] = mapped_column(Integer)
    studied_at: Mapped[datetime] = mapped_column(DateTime,default=utcnow)
    __table_args__ = (ForeignKeyConstraint(["question_id","version"],["learning_question_revisions.question_id","learning_question_revisions.version"],name="fk_slq_revision",ondelete="RESTRICT"),)

class SavedGuide(Base):
    __tablename__ = "saved_guides"
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    topic: Mapped[str] = mapped_column(String(180), primary_key=True)
    saved_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

class GuestInterview(Base):
    __tablename__ = "guest_interviews"
    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    owner_digest: Mapped[str] = mapped_column(String(64))
    category_id: Mapped[int] = mapped_column(ForeignKey("interview_categories.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    expires_at: Mapped[datetime] = mapped_column(DateTime, index=True)
    pending_until: Mapped[datetime | None] = mapped_column(DateTime)
    claimed_session_id: Mapped[int | None] = mapped_column(
        ForeignKey("interview_sessions.id", ondelete="CASCADE"), unique=True
    )
    revision: Mapped[int] = mapped_column(Integer, default=0)
    state: Mapped[str] = mapped_column(Text)


class CandidateWorkspaceProfile(Base):
    """Private editable portfolio fields; no automatic public visibility."""
    __tablename__ = "candidate_workspace_profiles"
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    handle: Mapped[str | None] = mapped_column(String(32), unique=True, nullable=True)
    headline: Mapped[str] = mapped_column(String(160), default="")
    location: Mapped[str] = mapped_column(String(120), default="")
    bio: Mapped[str] = mapped_column(Text, default="")
    linkedin: Mapped[str] = mapped_column(String(500), default="")
    github: Mapped[str] = mapped_column(String(500), default="")
    portfolio: Mapped[str] = mapped_column(String(500), default="")
    twitter: Mapped[str] = mapped_column(String(32), default="")
    domains: Mapped[str] = mapped_column(String(200), default="")
    weekly_goal: Mapped[int] = mapped_column(Integer, default=0)
    prep_focus: Mapped[str] = mapped_column(String(300), default="")
    duration: Mapped[int] = mapped_column(Integer, default=900)
    public_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    avatar: Mapped[bytes | None] = mapped_column(LargeBinary().with_variant(MEDIUMBLOB(), "mysql"), nullable=True)
    cover: Mapped[bytes | None] = mapped_column(LargeBinary().with_variant(MEDIUMBLOB(), "mysql"), nullable=True)
    __table_args__ = (
        CheckConstraint("weekly_goal BETWEEN 0 AND 14", name="ck_workspace_weekly_goal"),
        CheckConstraint("duration IN (60,300,900)", name="ck_workspace_duration"),
    )


class WorkspaceMediaObject(Base):
    """Private immutable R2 versions with durable pending/retired cleanup."""
    __tablename__ = "workspace_media_objects"
    key: Mapped[str] = mapped_column(String(120), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    owner: Mapped[str] = mapped_column(String(32), nullable=False)
    kind: Mapped[str] = mapped_column(String(8), nullable=False)
    size: Mapped[int] = mapped_column(Integer, nullable=False)
    checksum: Mapped[str] = mapped_column(String(64), nullable=False)
    state: Mapped[str] = mapped_column(String(8), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    __table_args__ = (
        CheckConstraint("kind IN ('avatar','cover')", name="ck_media_kind"),
        CheckConstraint("state IN ('pending','active','retired')", name="ck_media_state"),
        CheckConstraint("size BETWEEN 1 AND 524288", name="ck_media_size"),
        Index("ix_media_user_kind_state","user_id","kind","state"),
        Index("ix_media_cleanup","state","updated_at"),
    )


class WorkspaceSharedSession(Base):
    """Explicit owner-selected public highlight; never a transcript copy."""
    __tablename__ = "workspace_shared_sessions"
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    guest_id: Mapped[str] = mapped_column(ForeignKey("guest_interviews.id", ondelete="CASCADE"), primary_key=True)

class ArticleHelpful(Base):
    """One reversible helpful reaction per verified account and actual guide."""
    __tablename__ = "article_helpful"
    slug: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class SupportRequest(Base):
    """Private local support queue; never exposed through a public read API."""
    __tablename__ = "support_requests"
    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    request_key: Mapped[str] = mapped_column(String(32), unique=True)
    name: Mapped[str] = mapped_column(String(120))
    email: Mapped[str] = mapped_column(String(254))
    topic: Mapped[str] = mapped_column(String(20))
    message: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class RateLimitBucket(Base):
    """Shared staging quotas; no raw client identifiers are stored."""
    __tablename__ = "rate_limit_buckets"
    bucket_id: Mapped[str] = mapped_column(String(64),primary_key=True)
    count: Mapped[int] = mapped_column(Integer,nullable=False)
    expires_at: Mapped[int] = mapped_column(BigInteger,nullable=False,index=True)
    __table_args__ = (CheckConstraint("count >= 1", name="ck_rate_limit_count"),)


class MailOutboxJob(Base):
    """Durable transactional mail job; credentials/codes are never stored here."""
    __tablename__ = "mail_outbox_jobs"
    id: Mapped[str] = mapped_column(String(32),primary_key=True)
    challenge_id: Mapped[int] = mapped_column(ForeignKey("otp_challenges.id",ondelete="CASCADE"),unique=True)
    status: Mapped[str] = mapped_column(String(16),nullable=False)
    attempts: Mapped[int] = mapped_column(Integer,nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime,nullable=False)
    next_attempt_at: Mapped[datetime] = mapped_column(DateTime,nullable=False)
    lease_token: Mapped[str | None] = mapped_column(String(32),nullable=True)
    lease_until: Mapped[datetime | None] = mapped_column(DateTime,nullable=True)
    provider_receipt_hash: Mapped[str | None] = mapped_column(String(64),nullable=True)
    __table_args__ = (
        CheckConstraint("status IN ('pending','leased','sent','failed','cancelled')",name="ck_mail_outbox_status"),
        CheckConstraint("attempts BETWEEN 0 AND 3",name="ck_mail_outbox_attempts"),
        Index("ix_mail_outbox_due","status","next_attempt_at"),
    )


class WelcomeMailJob(Base):
    """One durable welcome event per verified account; no credential payload."""
    __tablename__ = "welcome_mail_jobs"
    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True)
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    attempts: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    next_attempt_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    lease_token: Mapped[str | None] = mapped_column(String(32), nullable=True)
    lease_until: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    provider_receipt_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    __table_args__ = (
        CheckConstraint("status IN ('pending','leased','sent','failed','cancelled')", name="ck_welcome_mail_status"),
        CheckConstraint("attempts BETWEEN 0 AND 3", name="ck_welcome_mail_attempts"),
        Index("ix_welcome_mail_due", "status", "next_attempt_at"),
    )


class GoogleIdentityLink(Base):
    __tablename__="google_identity_links"
    subject: Mapped[str] = mapped_column(String(255),primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id",ondelete="CASCADE"),unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime,nullable=False)


class GoogleLoginAttempt(Base):
    __tablename__="google_login_attempts"
    state_digest: Mapped[str] = mapped_column(String(64),primary_key=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime,index=True,nullable=False)

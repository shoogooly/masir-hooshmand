from __future__ import annotations

from datetime import datetime, timezone
from uuid import uuid4
from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.db.session import Base


def uid() -> str:
    return str(uuid4())


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class TimeMixin:
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class User(Base, TimeMixin):
    __tablename__ = "users"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    phone: Mapped[str] = mapped_column(String(16), unique=True, index=True)
    full_name: Mapped[str] = mapped_column(String(120), default="کاربر مهیاد")
    role: Mapped[str] = mapped_column(String(32), default="student", index=True)
    status: Mapped[str] = mapped_column(String(20), default="active")
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    restore_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    deleted_phone: Mapped[str | None] = mapped_column(String(16), nullable=True, index=True)
    status_before_deletion: Mapped[str | None] = mapped_column(String(20), nullable=True)
    password_hash: Mapped[str] = mapped_column(String(255), default="")
    profile_photo_json: Mapped[str] = mapped_column(Text, default="")
    pending_profile_photo_json: Mapped[str] = mapped_column(Text, default="")
    onboarding_step: Mapped[str] = mapped_column(String(40), default="completed")
    is_admin_mfa_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    totp_secret: Mapped[str | None] = mapped_column(String(64), nullable=True)
    profile: Mapped[StudentProfile | None] = relationship(back_populates="user", uselist=False, cascade="all, delete-orphan", foreign_keys="StudentProfile.user_id")
    advisor_profile: Mapped[AdvisorProfile | None] = relationship(back_populates="user", uselist=False, cascade="all, delete-orphan", foreign_keys="AdvisorProfile.user_id")
    referred_by_advisor_id: Mapped[str | None] = mapped_column(ForeignKey("users.id"), nullable=True, index=True)
    renewal_billing_mode: Mapped[str | None] = mapped_column(String(16), nullable=True)
    terms_accepted_version: Mapped[int] = mapped_column(Integer, default=0)

    @property
    def effective_renewal_billing_mode(self) -> str:
        return self.renewal_billing_mode or ("site_only" if self.referred_by_advisor_id else "full")


class PasswordChallenge(Base):
    __tablename__ = 'password_challenges'
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    phone: Mapped[str] = mapped_column(String(16), index=True)
    user_id: Mapped[str | None] = mapped_column(ForeignKey('users.id'), nullable=True)
    ip_hash: Mapped[str] = mapped_column(String(64), index=True)
    code_hash: Mapped[str] = mapped_column(String(64))
    credential_tag: Mapped[str] = mapped_column(String(64))
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    consumed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class RefreshToken(Base):
    __tablename__ = "refresh_tokens"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class StudentProfile(Base, TimeMixin):
    __tablename__ = "student_profiles"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), unique=True)
    education_level: Mapped[str] = mapped_column(String(20), default="upper_secondary", index=True)
    grade: Mapped[str] = mapped_column(String(40), default="دوازدهم")
    major: Mapped[str] = mapped_column(String(40), default="تجربی")
    school: Mapped[str] = mapped_column(String(120), default="دبیرستان نمونه")
    goal: Mapped[str] = mapped_column(String(200), default="قبولی در رشته پزشکی")
    national_code: Mapped[str] = mapped_column(String(10), default="")
    birth_date: Mapped[str] = mapped_column(String(10), default="")
    parent_name: Mapped[str] = mapped_column(String(120), default="")
    parent_phone: Mapped[str] = mapped_column(String(16), default="")
    address: Mapped[str] = mapped_column(Text, default="")
    average_grade9: Mapped[float | None] = mapped_column(Float, nullable=True)
    average_grade7: Mapped[float | None] = mapped_column(Float, nullable=True)
    average_grade8: Mapped[float | None] = mapped_column(Float, nullable=True)
    average_grade10: Mapped[float | None] = mapped_column(Float, nullable=True)
    average_grade11: Mapped[float | None] = mapped_column(Float, nullable=True)
    average_grade12: Mapped[float | None] = mapped_column(Float, nullable=True)
    school_schedule_json: Mapped[str] = mapped_column(Text, default="{}")
    extra_classes_json: Mapped[str] = mapped_column(Text, default="{}")
    advisor_selection_mode: Mapped[str] = mapped_column(String(20), default="admin")
    preferred_advisor_id: Mapped[str | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    strengths: Mapped[str] = mapped_column(Text, default='["زیست‌شناسی","شیمی"]')
    registration_review_status: Mapped[str] = mapped_column(String(20), default="not_reviewed", index=True)
    registration_review_note: Mapped[str] = mapped_column(Text, default="")
    registration_reviewed_by: Mapped[str | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    advisor_approval_status: Mapped[str] = mapped_column(String(20), default="pending", index=True)
    admin_approval_status: Mapped[str] = mapped_column(String(20), default="pending", index=True)
    advisor_reviewed_by: Mapped[str | None] = mapped_column(String(36), nullable=True)
    advisor_reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    admin_reviewed_by: Mapped[str | None] = mapped_column(String(36), nullable=True)
    admin_reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    approval_note: Mapped[str] = mapped_column(Text, default="")
    registration_reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    correction_return_step: Mapped[str] = mapped_column(String(40), default="selection")
    weaknesses: Mapped[str] = mapped_column(Text, default='["فیزیک","مدیریت زمان"]')
    user: Mapped[User] = relationship(back_populates="profile", foreign_keys=[user_id])


class AdvisorProfile(Base, TimeMixin):
    __tablename__ = "advisor_profiles"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), unique=True, index=True)
    national_code: Mapped[str] = mapped_column(String(10), default="")
    birth_date: Mapped[str] = mapped_column(String(10), default="")
    address: Mapped[str] = mapped_column(Text, default="")
    education_degree: Mapped[str] = mapped_column(String(80), default="")
    education_field: Mapped[str] = mapped_column(String(120), default="")
    experience_years: Mapped[int] = mapped_column(Integer, default=0)
    education_level: Mapped[str] = mapped_column(String(20), default="upper_secondary", index=True)
    work_levels_json: Mapped[str] = mapped_column(Text, default='["upper_secondary"]')
    bio: Mapped[str] = mapped_column(Text, default="")
    support_capacity: Mapped[int] = mapped_column(Integer, default=20)
    academic_year: Mapped[str] = mapped_column(String(20), default="1405-1406")
    documents_json: Mapped[str] = mapped_column(Text, default="[]")
    documents_count: Mapped[int] = mapped_column(Integer, default=0)
    pending_changes_json: Mapped[str] = mapped_column(Text, default="{}", server_default="{}")
    pending_changes_requested_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    approval_status: Mapped[str] = mapped_column(String(20), default="pending", index=True)
    lead_approval_status: Mapped[str] = mapped_column(String(20), default="pending", index=True)
    lead_reviewed_by: Mapped[str | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    lead_reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    admin_approval_status: Mapped[str] = mapped_column(String(20), default="pending", index=True)
    admin_reviewed_by: Mapped[str | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    admin_reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    reviewed_by: Mapped[str | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    review_note: Mapped[str] = mapped_column(Text, default="")
    user: Mapped[User] = relationship(back_populates="advisor_profile", foreign_keys=[user_id])




class AdvisorAssignment(Base, TimeMixin):
    __tablename__ = "advisor_assignments"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    advisor_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    student_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    __table_args__ = (UniqueConstraint("advisor_id", "student_id"),
                      Index("ix_advisor_assignments_advisor_active", "advisor_id", "active"))
    approval_status: Mapped[str] = mapped_column(String(24), default="approved", index=True)
    assignment_source: Mapped[str] = mapped_column(String(20), default="admin")
    assigned_by: Mapped[str | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class WeeklyPlan(Base, TimeMixin):
    __tablename__ = "weekly_plans"
    __table_args__ = (
        Index("ix_weekly_plans_summary", "status", "advisor_id", "student_id", "published_at"),
        Index("ix_weekly_plans_expiry_lookup", "status", "advisor_expiry_notified_at", "ends_at"),
    )
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    student_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    advisor_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    title: Mapped[str] = mapped_column(String(160))
    week_label: Mapped[str] = mapped_column(String(60))
    schedule_days_json: Mapped[str] = mapped_column(Text, default="[]")
    time_slots_json: Mapped[str] = mapped_column(Text, default="[]")
    day_start_time: Mapped[str] = mapped_column(String(5), default="08:00")
    day_end_time: Mapped[str] = mapped_column(String(5), default="24:00")
    weekly_mission: Mapped[str] = mapped_column(Text, default="")
    motivational_quote: Mapped[str] = mapped_column(String(240), default="", server_default="")
    plan_mode: Mapped[str] = mapped_column(String(20), default="timed", server_default="timed")
    draft_state_json: Mapped[str] = mapped_column(Text, default="{}", server_default="{}")
    version: Mapped[int] = mapped_column(Integer, default=1)
    publication_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="draft")
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    activities: Mapped[list[Activity]] = relationship(back_populates="plan", cascade="all, delete-orphan")
    ends_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    student_viewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    advisor_expiry_notified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class Activity(Base, TimeMixin):
    __tablename__ = "activities"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    plan_id: Mapped[str] = mapped_column(ForeignKey("weekly_plans.id"), index=True)
    day: Mapped[str] = mapped_column(String(20))
    subject: Mapped[str] = mapped_column(String(80))
    book_topic_id: Mapped[str] = mapped_column(String(36), default="")
    book_allocations_json: Mapped[str] = mapped_column(Text, default="[]", server_default="[]")
    book_question_count: Mapped[int] = mapped_column(Integer, default=0)
    calendar_topic_ids_json: Mapped[str] = mapped_column(Text, default="[]", server_default="[]")
    color: Mapped[str] = mapped_column(String(7), default="")
    title: Mapped[str] = mapped_column(String(180))
    start_time: Mapped[str] = mapped_column(String(5), default="08:00")
    end_time: Mapped[str] = mapped_column(String(5), default="09:00")
    planned_minutes: Mapped[int] = mapped_column(Integer, default=60)
    actual_minutes: Mapped[int] = mapped_column(Integer, default=0)
    test_count: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(20), default="pending")
    note: Mapped[str] = mapped_column(Text, default="")
    idempotency_key: Mapped[str | None] = mapped_column(String(80), unique=True, nullable=True)
    plan: Mapped[WeeklyPlan] = relationship(back_populates="activities")


class StudyReport(Base, TimeMixin):
    __tablename__ = "study_reports"
    plan_id: Mapped[str] = mapped_column(ForeignKey("weekly_plans.id", ondelete="CASCADE"), primary_key=True)
    scope: Mapped[str] = mapped_column(String(80), primary_key=True)
    data_json: Mapped[str] = mapped_column(Text, default="{}")
    version: Mapped[int] = mapped_column(Integer, default=1)


class ExternalExamResult(Base, TimeMixin):
    __tablename__ = "external_exam_results"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    student_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    created_by: Mapped[str] = mapped_column(ForeignKey("users.id"))
    updated_by: Mapped[str] = mapped_column(ForeignKey("users.id"))
    title: Mapped[str] = mapped_column(String(180))
    exam_date: Mapped[str] = mapped_column(String(10), index=True)
    details_json: Mapped[str] = mapped_column(Text, default="{}")
    version: Mapped[int] = mapped_column(Integer, default=1)


class AcademicCalendar(Base, TimeMixin):
    __tablename__ = "academic_calendars"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    grade: Mapped[str] = mapped_column(String(40), index=True)
    major: Mapped[str] = mapped_column(String(40), index=True)
    title: Mapped[str] = mapped_column(String(180))
    designer_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    designer_name: Mapped[str] = mapped_column(String(120))
    designer_role: Mapped[str] = mapped_column(String(32))
    source_student_id: Mapped[str | None] = mapped_column(ForeignKey("users.id"), nullable=True, index=True)
    version: Mapped[int] = mapped_column(Integer, default=1)
    items: Mapped[list[AcademicCalendarItem]] = relationship(cascade="all, delete-orphan", order_by="AcademicCalendarItem.sort_order")
    nodes: Mapped[list[AcademicCalendarNode]] = relationship(cascade="all, delete-orphan", order_by="AcademicCalendarNode.sort_order")


class AcademicCalendarNode(Base):
    __tablename__ = "academic_calendar_nodes"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    calendar_id: Mapped[str] = mapped_column(ForeignKey("academic_calendars.id", ondelete="CASCADE"), index=True)
    parent_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    subject: Mapped[str] = mapped_column(String(120))
    title: Mapped[str] = mapped_column(String(180))
    depth: Mapped[int] = mapped_column(Integer)
    sort_order: Mapped[int] = mapped_column(Integer)
    month: Mapped[int | None] = mapped_column(Integer, nullable=True)
    day: Mapped[int | None] = mapped_column(Integer, nullable=True)


class AcademicCalendarItem(Base):
    __tablename__ = "academic_calendar_items"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    calendar_id: Mapped[str] = mapped_column(ForeignKey("academic_calendars.id", ondelete="CASCADE"), index=True)
    sort_order: Mapped[int] = mapped_column(Integer)
    month: Mapped[int] = mapped_column(Integer)
    day: Mapped[int] = mapped_column(Integer)
    subject: Mapped[str] = mapped_column(String(120))
    topics: Mapped[str] = mapped_column(Text)


class StudentAcademicCalendar(Base, TimeMixin):
    __tablename__ = "student_academic_calendars"
    student_id: Mapped[str] = mapped_column(ForeignKey("users.id"), primary_key=True)
    calendar_id: Mapped[str] = mapped_column(ForeignKey("academic_calendars.id"), index=True)
    selected_by: Mapped[str] = mapped_column(ForeignKey("users.id"))
    override_nodes_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    override_items_json: Mapped[str | None] = mapped_column(Text, nullable=True)


class Message(Base, TimeMixin):
    __tablename__ = "messages"
    __table_args__ = (Index("ix_messages_unread_summary", "recipient_id", "read_at", "internal_note", "sender_id"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    sender_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    recipient_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    body: Mapped[str] = mapped_column(Text)
    attachment_url: Mapped[str | None] = mapped_column(String(255), nullable=True)
    internal_note: Mapped[bool] = mapped_column(Boolean, default=False)
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

class ChatLock(Base, TimeMixin):
    __tablename__ = "chat_locks"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    admin_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    locked: Mapped[bool] = mapped_column(Boolean, default=True)
    __table_args__ = (UniqueConstraint("admin_id", "user_id", name="uq_chat_lock_admin_user"),)




class ChatAccessRequest(Base, TimeMixin):
    __tablename__ = "chat_access_requests"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    student_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    admin_id: Mapped[str] = mapped_column(ForeignKey("users.id"))
    request_day: Mapped[str] = mapped_column(String(10))
    __table_args__ = (UniqueConstraint("student_id", "request_day", name="uq_student_chat_request_day"),)


class Notification(Base, TimeMixin):
    __tablename__ = "notifications"
    __table_args__ = (Index("ix_notifications_unread_summary", "user_id", "read_at", "kind"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    actor_id: Mapped[str | None] = mapped_column(ForeignKey("users.id"), nullable=True, index=True)
    kind: Mapped[str] = mapped_column(String(40), index=True)
    title: Mapped[str] = mapped_column(String(160))
    body: Mapped[str] = mapped_column(Text, default="")
    link: Mapped[str] = mapped_column(String(255), default="")
    related_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class Article(Base, TimeMixin):
    __tablename__ = "articles"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    author_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    title: Mapped[str] = mapped_column(String(180), index=True)
    body: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20), default="pending", index=True)
    reviewed_by: Mapped[str | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, index=True)

class Question(Base, TimeMixin):
    __tablename__ = "questions"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    author_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    text: Mapped[str] = mapped_column(Text)
    subject: Mapped[str] = mapped_column(String(80), index=True)
    topic: Mapped[str] = mapped_column(String(120), index=True)
    difficulty: Mapped[str] = mapped_column(String(20), default="medium")
    options_json: Mapped[str] = mapped_column(Text)
    correct_index: Mapped[int] = mapped_column(Integer)
    explanation: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(20), default="draft")
    version: Mapped[int] = mapped_column(Integer, default=1)


class Exam(Base, TimeMixin):
    __tablename__ = "exams"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    title: Mapped[str] = mapped_column(String(160))
    duration_minutes: Mapped[int] = mapped_column(Integer, default=30)
    status: Mapped[str] = mapped_column(String(20), default="published")
    version: Mapped[int] = mapped_column(Integer, default=1)
    question_ids_json: Mapped[str] = mapped_column(Text, default="[]")
    audience_json: Mapped[str] = mapped_column(Text, default="[]")


class AssignedExam(Base, TimeMixin):
    __tablename__ = "assigned_exams"
    __table_args__ = (Index("ix_assigned_exams_batch_student", "batch_id", "student_id", unique=True),)
    batch_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    advisor_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    student_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    title: Mapped[str] = mapped_column(String(180))
    duration_minutes: Mapped[int] = mapped_column(Integer)
    instructions: Mapped[str] = mapped_column(Text, default="")
    question_filename: Mapped[str] = mapped_column(String(255))
    question_content_type: Mapped[str] = mapped_column(String(80), default="application/pdf")
    question_base64: Mapped[str] = mapped_column(Text)
    question_downloaded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    answer_filename: Mapped[str | None] = mapped_column(String(255), nullable=True)
    answer_content_type: Mapped[str | None] = mapped_column(String(80), nullable=True)
    answer_base64: Mapped[str | None] = mapped_column(Text, nullable=True)
    student_notes: Mapped[str] = mapped_column(Text, default="")
    answer_uploaded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    analysis_text: Mapped[str] = mapped_column(Text, default="")
    resources_json: Mapped[str] = mapped_column(Text, default="[]")
    lesson_filename: Mapped[str | None] = mapped_column(String(255), nullable=True)
    lesson_content_type: Mapped[str | None] = mapped_column(String(80), nullable=True)
    lesson_base64: Mapped[str | None] = mapped_column(Text, nullable=True)
    analyzed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(String(24), default="assigned", index=True)

class AssignedExamSheet(Base, TimeMixin):
    __tablename__ = "assigned_exam_sheets"
    exam_id: Mapped[str] = mapped_column(ForeignKey("assigned_exams.id"), primary_key=True)
    sections_json: Mapped[str] = mapped_column(Text)
    answers_json: Mapped[str] = mapped_column(Text, default="[]")
    result_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    negative_marking: Mapped[bool] = mapped_column(Boolean, default=False)
    version: Mapped[int] = mapped_column(Integer, default=0)
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class ExamSession(Base, TimeMixin):
    __tablename__ = "exam_sessions"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    exam_id: Mapped[str] = mapped_column(ForeignKey("exams.id"), index=True)
    student_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    status: Mapped[str] = mapped_column(String(20), default="active")
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    score: Mapped[float | None] = mapped_column(Float, nullable=True)
    correct_count: Mapped[int] = mapped_column(Integer, default=0)
    wrong_count: Mapped[int] = mapped_column(Integer, default=0)
    unanswered_count: Mapped[int] = mapped_column(Integer, default=0)


class ExamAnswer(Base, TimeMixin):
    __tablename__ = "exam_answers"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    session_id: Mapped[str] = mapped_column(ForeignKey("exam_sessions.id"), index=True)
    question_id: Mapped[str] = mapped_column(ForeignKey("questions.id"), index=True)
    selected_index: Mapped[int | None] = mapped_column(Integer, nullable=True)
    elapsed_seconds: Mapped[int] = mapped_column(Integer, default=0)
    client_version: Mapped[int] = mapped_column(Integer, default=1)
    idempotency_key: Mapped[str] = mapped_column(String(80), unique=True)
    __table_args__ = (UniqueConstraint("session_id", "question_id"),)


class Insight(Base, TimeMixin):
    __tablename__ = "insights"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    student_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    kind: Mapped[str] = mapped_column(String(40))
    title: Mapped[str] = mapped_column(String(160))
    evidence: Mapped[str] = mapped_column(Text)
    recommendation: Mapped[str] = mapped_column(Text)
    confidence: Mapped[float] = mapped_column(Float, default=0.75)
    status: Mapped[str] = mapped_column(String(20), default="pending_review")
    reviewer_id: Mapped[str | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    review_reason: Mapped[str] = mapped_column(Text, default="")


class SubscriptionPlan(Base, TimeMixin):
    __tablename__ = "subscription_plans"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    name: Mapped[str] = mapped_column(String(80))
    period: Mapped[str] = mapped_column(String(20))
    price: Mapped[int] = mapped_column(Integer)
    features_json: Mapped[str] = mapped_column(Text)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    referral_price: Mapped[int] = mapped_column(Integer, default=0)
    duration_days: Mapped[int | None] = mapped_column(Integer, nullable=True)


class Order(Base, TimeMixin):
    __tablename__ = "orders"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    plan_id: Mapped[str] = mapped_column(ForeignKey("subscription_plans.id"))
    amount: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(20), default="pending")
    idempotency_key: Mapped[str] = mapped_column(String(80), unique=True)
    provider_reference: Mapped[str | None] = mapped_column(String(100), nullable=True)
    custom_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class Subscription(Base, TimeMixin):
    __tablename__ = "subscriptions"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    plan_id: Mapped[str] = mapped_column(ForeignKey("subscription_plans.id"))
    order_id: Mapped[str] = mapped_column(ForeignKey("orders.id"), unique=True)
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(String(20), default="active")


class WebPresence(Base):
    __tablename__ = "web_presence"
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)


class SiteSetting(Base, TimeMixin):
    __tablename__ = "site_settings"
    key: Mapped[str] = mapped_column(String(80), primary_key=True)
    value: Mapped[str] = mapped_column(Text, default="")
    version: Mapped[int] = mapped_column(Integer, default=1)
    updated_by: Mapped[str | None] = mapped_column(ForeignKey("users.id"), nullable=True)


class BaleAccountLink(Base, TimeMixin):
    __tablename__ = "bale_account_links"
    chat_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), unique=True, nullable=True, index=True)
    state: Mapped[str] = mapped_column(String(24), default="await_phone")
    pending_phone: Mapped[str] = mapped_column(String(16), default="")
    failed_attempts: Mapped[int] = mapped_column(Integer, default=0)
    locked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    linked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    access_role: Mapped[str] = mapped_column(String(20), default="")
    student_id: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    context_json: Mapped[str] = mapped_column(Text, default="{}", server_default="{}")


class BaleAccessGrant(Base):
    __tablename__ = "bale_access_grants"
    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(20), index=True)
    resource_id: Mapped[str] = mapped_column(String(36), default="")
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class BaleProcessedUpdate(Base):
    __tablename__ = "bale_processed_updates"
    update_id: Mapped[str] = mapped_column(String(80), primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class OTPChallenge(Base):
    __tablename__ = "otp_challenges"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    phone: Mapped[str] = mapped_column(String(16), index=True)
    purpose: Mapped[str] = mapped_column(String(24), index=True)
    code_hash: Mapped[str] = mapped_column(String(64))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    consumed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

class AuditLog(Base):
    __tablename__ = "audit_logs"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    actor_id: Mapped[str | None] = mapped_column(ForeignKey("users.id"), nullable=True, index=True)
    action: Mapped[str] = mapped_column(String(100), index=True)
    resource_type: Mapped[str] = mapped_column(String(80))
    resource_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    reason: Mapped[str] = mapped_column(Text, default="")
    before_json: Mapped[str] = mapped_column(Text, default="{}")
    after_json: Mapped[str] = mapped_column(Text, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)


class SchoolExam(Base):
    __tablename__ = "school_exams"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    student_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    exam_date: Mapped[str] = mapped_column(String(10))
    subject: Mapped[str] = mapped_column(String(100))

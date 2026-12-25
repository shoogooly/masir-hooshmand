from app.pricing import annual_name, last_day, pricing, quote, rates, order_name, purchase_expiry, persian_date, academic_end, today
import re
from app.account_deletion import WINDOW, deadline as deletion_deadline, expired
from app.chat_access import chat_locked
from app.study_reporting import IRAN, aware, ensure_report_editable, report_bounds, report_day_key, schedule_date
from app.models import StudyReport, WebPresence
from datetime import datetime, time, timedelta, timezone
from math import ceil
import json
import base64
from fastapi import APIRouter, Query, Cookie, Depends, File, Form, HTTPException, Response, UploadFile
from fastapi.responses import RedirectResponse
from pydantic import ValidationError
from sqlalchemy import case, func, literal, or_, select, union_all
from sqlalchemy.orm import Session, defer
from app.core.config import settings
from app.core.security import active_subscription, subscription_state, create_token, current_account, current_user, hash_password, hash_token, new_csrf, new_refresh_token, roles, verify_password, verify_totp
from app.db.session import get_db
from app.models import Activity, AdvisorAssignment, AdvisorProfile, AuditLog, ChatLock, Exam, ExamAnswer, ExamSession, Insight, Message, Notification, Order, Question, RefreshToken, SiteSetting, StudentProfile, Subscription, SubscriptionPlan, User, WeeklyPlan, utcnow
from app.api.accounts_ext import finalize_student_registration
from app.api.onboarding_flow import ensure_editable, reset_student_reviews, request_advisor, latest_order, paid_registration, approved_assignment, advance_student
from app.schemas import AccountRegistration, ActivityUpdate, AdvisorAssign, AdvisorOnboardingProfile, AdvisorReferralCreate, AdvisorRegistration, AdvisorReview, AnswerUpdate, AssignmentDecision, ExamCreate, ExpertAdvisorUpdate, FreeSubscriptionCreate, InsightReview, MessageCreate, OrderCreate, OTPRequest, OTPVerify, PasswordLogin, PasswordReset, PaymentCallback, PaymentStart, PlanCreate, ProfileUpdate, QuestionCreate, SCHOOL_DAYS, SchoolScheduleUpdate, StaffAccessUpdate, StaffCreate, StaffOTPVerify, StudentOnboardingProfile, StudentOnboardingSelection, StudentRegistration, SubscriptionPlanUpdate, TermsAccept, TermsUpdate, UserStatusUpdate
from app.services import ai_provider, audit, otp_provider, payment_provider
from app.schemas import RenewalBillingUpdate
from app.integration_service import create_zarinpal, get as integration_get, send_otp, verify_otp as verify_sms_otp, verify_zarinpal, zarinpal_ready
from app.staff_access import ACCESS_AREAS, access_matrix, expert_advisor_ids, expert_can_view_advisor, expert_can_view_student, require_access, save_access_matrix, save_expert_advisors


router = APIRouter()


def ok(data=None, meta=None):
    return {"success": True, "data": data, "meta": meta or {}}

def issue_session(response: Response, user: User, db: Session):
    csrf = new_csrf()
    raw_refresh = new_refresh_token()
    db.add(RefreshToken(user_id=user.id, token_hash=hash_token(raw_refresh),
        expires_at=utcnow() + timedelta(days=settings.refresh_token_days)))
    response.set_cookie("access_token", create_token(user, "access"), httponly=True, samesite="lax",
        secure=settings.env == "production", max_age=settings.access_token_minutes * 60)
    response.set_cookie("refresh_token", raw_refresh, httponly=True, samesite="lax",
        secure=settings.env == "production", max_age=settings.refresh_token_days * 86400)
    response.set_cookie("csrf_cookie", csrf, httponly=False, samesite="lax",
        secure=settings.env == "production", max_age=settings.access_token_minutes * 60)
    return csrf


def user_dict(user: User):
    data = {"id": user.id, "phone": user.phone, "full_name": user.full_name, "role": user.role, "status": user.status, "onboarding_step": user.onboarding_step, "referred_by_advisor_id": user.referred_by_advisor_id, "profile_photo": json_value(user.profile_photo_json, None), "pending_profile_photo": json_value(user.pending_profile_photo_json, None), "profile_photo_pending": bool(user.pending_profile_photo_json)}
    if user.role == "student":
        data["renewal_billing_mode"] = user.effective_renewal_billing_mode
    return data


def admin_user_dict(user: User):
    aware_deadline = deletion_deadline(user)
    return user_dict(user) | {
        "phone": user.deleted_phone if user.status == "deleted" and user.deleted_phone else user.phone,
        "deleted_at": user.deleted_at,
        "restore_until": aware_deadline,
        "can_restore": bool(user.status == "deleted" and aware_deadline and aware_deadline > utcnow()),
        "is_protected": bool(
            user.phone == settings.bootstrap_admin_phone
            or user.deleted_phone == settings.bootstrap_admin_phone
        ),
    }

def add_notification(db: Session, user_id: str, kind: str, title: str, body: str = "", link: str = "", actor_id: str | None = None, related_id: str | None = None):
    item = Notification(user_id=user_id, actor_id=actor_id, kind=kind, title=title, body=body, link=link, related_id=related_id)
    db.add(item)
    return item

def json_value(value: str | None, fallback):
    try:
        return json.loads(value or "")
    except (TypeError, json.JSONDecodeError):
        return fallback


def advisor_capacity(db: Session, advisor_id: str):
    profile = db.scalar(select(AdvisorProfile).options(defer(AdvisorProfile.documents_json)).where(
        AdvisorProfile.user_id == advisor_id))
    assigned = db.scalar(select(func.count(AdvisorAssignment.id)).where(
        AdvisorAssignment.advisor_id == advisor_id, AdvisorAssignment.active.is_(True))) or 0
    capacity = profile.support_capacity if profile else 0
    return profile, assigned, max(capacity - assigned, 0)


def student_profile_dict(profile: StudentProfile | None):
    if not profile:
        return {}
    return {
        "grade": profile.grade, "major": profile.major, "school": profile.school, "goal": profile.goal,
        "education_level": profile.education_level,
        "national_code": profile.national_code, "birth_date": profile.birth_date,
        "parent_name": profile.parent_name, "parent_phone": profile.parent_phone, "address": profile.address,
        "average_grade9": profile.average_grade9, "average_grade10": profile.average_grade10,
        "average_grade7": profile.average_grade7, "average_grade8": profile.average_grade8,
        "average_grade11": profile.average_grade11, "average_grade12": profile.average_grade12,
        "strengths": profile.strengths, "weaknesses": profile.weaknesses,
        "school_schedule": json_value(profile.school_schedule_json, {}),
        "extra_classes": json_value(profile.extra_classes_json, {}),
        "advisor_selection_mode": profile.advisor_selection_mode,
        "preferred_advisor_id": profile.preferred_advisor_id,
        "registration_review_status": profile.registration_review_status,
        "registration_review_note": profile.registration_review_note,
        "registration_reviewed_by": profile.registration_reviewed_by,
        "registration_reviewed_at": profile.registration_reviewed_at,
        "correction_return_step": profile.correction_return_step,
        "advisor_approval_status": profile.advisor_approval_status,
        "admin_approval_status": profile.admin_approval_status,
        "approval_note": profile.approval_note,
    }

def advisor_profile_dict(db: Session, profile: AdvisorProfile | None, include_documents: bool = False,
                         assigned_count: int | None = None):
    if not profile:
        return {}
    if assigned_count is None:
        _, assigned, remaining = advisor_capacity(db, profile.user_id)
    else:
        assigned = assigned_count
        remaining = max(profile.support_capacity - assigned, 0)
    data = {
        "national_code": profile.national_code, "birth_date": profile.birth_date, "address": profile.address,
        "education_degree": profile.education_degree, "education_field": profile.education_field,
        "experience_years": profile.experience_years, "bio": profile.bio,
        "support_capacity": profile.support_capacity, "academic_year": profile.academic_year,
        "education_level": profile.education_level, "work_levels": advisor_levels(profile),
        "lead_approval_status": profile.lead_approval_status,
        "admin_approval_status": profile.admin_approval_status,
        "lead_reviewed_by": profile.lead_reviewed_by,
        "admin_reviewed_by": profile.admin_reviewed_by,
        "approval_status": profile.approval_status, "review_note": profile.review_note,
        "reviewed_by": profile.reviewed_by, "reviewed_at": profile.reviewed_at,
        "assigned_students": assigned, "remaining_capacity": remaining, "is_full": remaining <= 0,
        "documents_count": profile.documents_count,
        "profile_changes_pending": bool(json_value(profile.pending_changes_json, {}).get("new")),
        "pending_changes": json_value(profile.pending_changes_json, {}),
        "pending_changes_requested_at": profile.pending_changes_requested_at,
    }
    if include_documents:
        data["documents"] = json_value(profile.documents_json, [])
    return data


def advisor_levels(profile: AdvisorProfile | None):
    if not profile:
        return []
    levels = json_value(profile.work_levels_json, [])
    return levels if levels else [profile.education_level]

def advisor_student_profile_dict(profile: StudentProfile | None):
    if not profile:
        return {}
    return {
        "grade": profile.grade, "major": profile.major, "school": profile.school, "goal": profile.goal,
        "education_level": profile.education_level,
        "national_code": profile.national_code, "birth_date": profile.birth_date,
        "parent_name": profile.parent_name, "parent_phone": profile.parent_phone,
        "address": profile.address,
        "average_grade9": profile.average_grade9, "average_grade10": profile.average_grade10,
        "average_grade7": profile.average_grade7, "average_grade8": profile.average_grade8,
        "average_grade11": profile.average_grade11, "average_grade12": profile.average_grade12,
        "school_schedule": json_value(profile.school_schedule_json, {}),
        "extra_classes": json_value(profile.extra_classes_json, {}),
        "registration_review_status": profile.registration_review_status,
        "registration_review_note": profile.registration_review_note,
    }


def activity_dict(item: Activity):
    day_label = item.day
    if item.day.startswith("day-"):
        days = json_value(item.plan.schedule_days_json, []) if item.plan else []
        day_label = next((day["label"] for day in days if day.get("key") == item.day), item.day)
    return {"id": item.id, "day": item.day, "day_label": day_label, "subject": item.subject, "title": item.title, "color": item.color,"book_topic_id":item.book_topic_id,"book_question_count":item.book_question_count,
            "book_allocations": json_value(item.book_allocations_json, []),
            "calendar_topic_ids": json_value(item.calendar_topic_ids_json, []),
            "start_time": item.start_time, "end_time": item.end_time, "planned_minutes": item.planned_minutes,
            "actual_minutes": item.actual_minutes, "test_count": item.test_count, "status": item.status, "note": item.note}

DEFAULT_PLAN_DAYS = [{"label": day, "date": ""} for day in ["شنبه", "یکشنبه", "دوشنبه", "سه‌شنبه", "چهارشنبه", "پنجشنبه", "جمعه"]]
DEFAULT_TIME_SLOTS = [{"start": start, "end": end} for start, end in [("08:00", "10:00"), ("10:00", "12:00"), ("12:00", "14:00"), ("14:00", "16:00"), ("16:00", "18:00"), ("18:00", "20:00")]]


def plan_dict(plan: WeeklyPlan):
    days = json.loads(plan.schedule_days_json or "[]")
    slots = json.loads(plan.time_slots_json or "[]")
    if not days:
        known = {activity.day for activity in plan.activities}
        days = [item.copy() for item in DEFAULT_PLAN_DAYS]
        days.extend({"label": day, "date": ""} for day in known if day not in {item["label"] for item in days})
    if not slots:
        activity_slots = {(activity.start_time, activity.end_time) for activity in plan.activities}
        slots = [{"start": start, "end": end} for start, end in sorted(activity_slots)] or [item.copy() for item in DEFAULT_TIME_SLOTS]
    return {"id": plan.id, "student_id": plan.student_id, "title": plan.title, "week_label": plan.week_label,
        "version": plan.version, "publication_number": plan.publication_number, "status": plan.status, "published_at": plan.published_at,
        "day_start_time": plan.day_start_time, "day_end_time": plan.day_end_time,
        "weekly_mission": plan.weekly_mission, "motivational_quote": plan.motivational_quote, "plan_mode": plan.plan_mode,
        "draft_state": json.loads(plan.draft_state_json or "{}") if plan.status == "draft" else None,
        "days": days, "time_slots": slots, "activities": [activity_dict(activity) for activity in plan.activities]}




def assignment_for(db: Session, advisor_id: str, student_id: str):
    return db.scalar(select(AdvisorAssignment).where(AdvisorAssignment.advisor_id == advisor_id,
        AdvisorAssignment.student_id == student_id, AdvisorAssignment.active.is_(True)))


def user_education_level(db: Session, user: User):
    if user.role == "student":
        profile = db.scalar(select(StudentProfile).where(StudentProfile.user_id == user.id))
    elif user.role == "advisor":
        profile = db.scalar(select(AdvisorProfile).options(defer(AdvisorProfile.documents_json)).where(
            AdvisorProfile.user_id == user.id))
    else:
        return None
    return profile.education_level if profile else None


def manager_level(user: User):
    return "upper_secondary" if user.role == "upper_secondary_manager" else "lower_secondary" if user.role == "lower_secondary_manager" else None


def can_view_student(db: Session, viewer: User, student_id: str):
    if viewer.role in {"super_admin", "operations_admin"}:
        return True
    if viewer.role in {"expert", "secretary"}:
        return expert_can_view_student(db, viewer, student_id)
    level = manager_level(viewer)
    student = db.get(User, student_id)
    return bool(level and student and student.role == "student" and user_education_level(db, student) == level)


def can_communicate(db: Session, sender: User, recipient: User):
    if sender.role == "super_admin" or recipient.role == "super_admin":
        return True
    if sender.role == "student" and recipient.role == "advisor": return bool(assignment_for(db, recipient.id, sender.id))
    if sender.role == "advisor" and recipient.role == "student": return bool(assignment_for(db, sender.id, recipient.id))
    if sender.role == "secretary":
        return recipient.role in {"advisor", "super_admin"} and bool(require_access(db, sender, "messages", edit=True) is None)
    if recipient.role == "secretary": return sender.role in {"advisor", "super_admin"}
    if sender.role == "expert":
        require_access(db, sender, "messages", edit=True)
        return ((recipient.role == "advisor" and expert_can_view_advisor(db, sender, recipient.id)) or
                (recipient.role == "student" and expert_can_view_student(db, sender, recipient.id)) or recipient.role == "super_admin")
    if recipient.role == "expert":
        return ((sender.role == "advisor" and expert_can_view_advisor(db, recipient, sender.id)) or
                (sender.role == "student" and expert_can_view_student(db, recipient, sender.id)) or sender.role == "super_admin")
    sender_level, recipient_level = manager_level(sender), manager_level(recipient)
    if sender_level and recipient.role == "advisor": return user_education_level(db, recipient) == sender_level
    if recipient_level and sender.role == "advisor": return user_education_level(db, sender) == recipient_level
    return False


def report_data(db: Session, student_id: str):
    plans = db.scalars(select(WeeklyPlan).where(WeeklyPlan.student_id == student_id).order_by(WeeklyPlan.created_at.desc())).all()
    plan_ids = [p.id for p in plans]
    activities = db.scalars(select(Activity).where(Activity.plan_id.in_(plan_ids)).order_by(Activity.created_at)).all() if plan_ids else []
    sessions = db.scalars(select(ExamSession).where(ExamSession.student_id == student_id, ExamSession.status == "submitted").order_by(ExamSession.submitted_at.desc())).all()
    exam_ids = [s.exam_id for s in sessions]
    exams = {x.id: x for x in db.scalars(select(Exam).where(Exam.id.in_(exam_ids))).all()} if exam_ids else {}
    completed = sum(a.status == "completed" for a in activities)
    by_subject: dict[str, dict] = {}
    for a in activities:
        item = by_subject.setdefault(a.subject, {"subject": a.subject, "planned_minutes": 0, "actual_minutes": 0, "tests": 0, "completed": 0, "total": 0})
        item["planned_minutes"] += a.planned_minutes; item["actual_minutes"] += a.actual_minutes
        item["tests"] += a.test_count; item["completed"] += a.status == "completed"; item["total"] += 1
    insights = db.scalars(select(Insight).where(Insight.student_id == student_id, Insight.status == "approved").order_by(Insight.created_at.desc())).all()
    return {"summary": {"progress": round(completed / len(activities) * 100) if activities else 0,
        "planned_minutes": sum(a.planned_minutes for a in activities), "actual_minutes": sum(a.actual_minutes for a in activities),
        "test_count": sum(a.test_count for a in activities), "completed": completed, "total": len(activities)},
        "subjects": list(by_subject.values()), "activities": [activity_dict(a) for a in activities[-50:]],
        "results": [{"id": s.id, "exam_id": s.exam_id, "title": exams[s.exam_id].title if s.exam_id in exams else "آزمون", "score": s.score,
            "correct": s.correct_count, "wrong": s.wrong_count, "unanswered": s.unanswered_count, "submitted_at": s.submitted_at} for s in sessions],
        "insights": [{"id": i.id, "title": i.title, "recommendation": i.recommendation, "confidence": i.confidence} for i in insights]}



@router.get("/registrations/options")
def registration_options(education_level: str | None = None, db: Session = Depends(get_db)):
    if education_level not in {None, "lower_secondary", "upper_secondary"}:
        raise HTTPException(422, "مقطع تحصیلی معتبر نیست")
    plans = db.scalars(select(SubscriptionPlan).where(SubscriptionPlan.period != "referral_free").order_by(SubscriptionPlan.price)).all()
    advisor_profiles = db.scalars(select(AdvisorProfile).options(defer(AdvisorProfile.documents_json)).where(
        AdvisorProfile.approval_status == "approved")).all()
    matching_profiles = [profile for profile in advisor_profiles
                         if not education_level or education_level in advisor_levels(profile)]
    advisor_ids = [profile.user_id for profile in matching_profiles]
    active_advisors = {advisor.id: advisor for advisor in db.scalars(select(User).where(
        User.id.in_(advisor_ids), User.status == "active")).all()} if advisor_ids else {}
    assigned_counts = dict(db.execute(select(AdvisorAssignment.advisor_id, func.count(AdvisorAssignment.id)).where(
        AdvisorAssignment.advisor_id.in_(advisor_ids), AdvisorAssignment.active.is_(True)
    ).group_by(AdvisorAssignment.advisor_id)).all()) if advisor_ids else {}
    advisors = []
    for profile in matching_profiles:
        advisor = active_advisors.get(profile.user_id)
        if not advisor:
            continue
        advisors.append(user_dict(advisor) | advisor_profile_dict(
            db, profile, assigned_count=assigned_counts.get(profile.user_id, 0)))
    return ok({
        "plans": [{"id": item.id, "period": item.period, **pricing(db, item),
                   "duration_days": item.duration_days, "features": json_value(item.features_json, [])} for item in plans],
        "advisors": advisors,
        "school_days": SCHOOL_DAYS,
    })


@router.get("/onboarding/student/options")
def student_registration_options(education_level: str | None = None,
                                 user: User = Depends(current_account), db: Session = Depends(get_db)):
    result = registration_options(education_level, db)
    if user.role == "student" and not user.referred_by_advisor_id:
        result["data"]["advisors"] = []
    if user.role == "student" and user.referred_by_advisor_id:
        for option in result["data"]["plans"]:
            option.update(name=option["referral_name"], active=option["referral_active"], price=option["referral_price"])
        plan = db.get(SubscriptionPlan, "referral-free")
        used = db.scalar(select(Subscription.id).where(
            Subscription.user_id == user.id, Subscription.plan_id == "referral-free"))
        if plan and plan.active and not used:
            result["data"]["plans"].append({"id": plan.id, "name": plan.name, "period": plan.period,
                "price": 0, "referral_price": 0, "active": True, "duration_days": plan.duration_days,
                "features": json_value(plan.features_json, [])})
    return result


@router.post("/registrations/student")
def register_student(payload: StudentRegistration, db: Session = Depends(get_db)):
    if db.scalar(select(User).where(User.phone == payload.phone)):
        raise HTTPException(409, "این شماره موبایل قبلاً ثبت شده است")
    if db.scalar(select(StudentProfile).where(StudentProfile.national_code == payload.national_code)):
        raise HTTPException(409, "این کد ملی قبلاً ثبت شده است")
    plan = db.get(SubscriptionPlan, payload.plan_id)
    if not plan or not plan.active or plan.period == "referral_free":
        raise HTTPException(404, "طرح انتخابی فعال نیست")
    student = User(phone=payload.phone, full_name=payload.full_name, role="student", status="pending_assignment", onboarding_step="advisor_assignment",
                   profile_photo_json=json.dumps(payload.profile_photo.model_dump(), ensure_ascii=False) if payload.profile_photo else "")
    db.add(student)
    db.flush()
    db.add(StudentProfile(
        user_id=student.id, education_level="lower_secondary" if payload.grade in {"هفتم", "هشتم", "نهم"} else "upper_secondary", grade=payload.grade, major=payload.major, school=payload.school, goal=payload.goal,
        national_code=payload.national_code, birth_date=payload.birth_date, parent_name=payload.parent_name,
        parent_phone=payload.parent_phone, address=payload.address, average_grade9=payload.average_grade9,
        average_grade7=payload.average_grade7, average_grade8=payload.average_grade8,
        average_grade10=payload.average_grade10, average_grade11=payload.average_grade11,
        average_grade12=payload.average_grade12,
        school_schedule_json=json.dumps(payload.school_schedule, ensure_ascii=False),
        extra_classes_json=json.dumps(payload.extra_classes, ensure_ascii=False),
        advisor_selection_mode="admin", preferred_advisor_id=None,
    ))
    order = Order(user_id=student.id, plan_id=plan.id, **quote(db, plan, False),
        idempotency_key=f"registration:{student.id}:{plan.id}")
    db.add(order)
    db.flush()
    order.status = "awaiting_advisor"
    audit(db, student.id, "registration.student_created", "user", student.id,
        after={"plan_id": plan.id, "advisor_mode": "admin"})
    db.commit()
    return ok({"user_id": student.id, "status": student.status, "order_id": order.id, "amount": order.amount, "next_step": student.onboarding_step})


@router.post("/registrations/advisor")
def register_advisor(payload: AdvisorRegistration, db: Session = Depends(get_db)):
    if db.scalar(select(User).where(User.phone == payload.phone)):
        raise HTTPException(409, "این شماره موبایل قبلاً ثبت شده است")
    if db.scalar(select(AdvisorProfile).where(AdvisorProfile.national_code == payload.national_code)):
        raise HTTPException(409, "این کد ملی قبلاً ثبت شده است")
    advisor = User(phone=payload.phone, full_name=payload.full_name, role="advisor", status="pending_approval",
                   profile_photo_json=json.dumps(payload.profile_photo.model_dump(), ensure_ascii=False))
    db.add(advisor)
    db.flush()
    profile = AdvisorProfile(
        user_id=advisor.id, national_code=payload.national_code, birth_date=payload.birth_date,
        address=payload.address, education_degree=payload.education_degree,
        education_field=payload.education_field, experience_years=payload.experience_years,
        education_level=payload.work_levels[0], work_levels_json=json.dumps(payload.work_levels, ensure_ascii=False),
        bio=payload.bio, support_capacity=payload.support_capacity, academic_year=payload.academic_year,
        documents_json=json.dumps([item.model_dump() for item in payload.documents], ensure_ascii=False),
        documents_count=len(payload.documents),
        approval_status="pending",
    )
    db.add(profile)
    audit(db, advisor.id, "registration.advisor_created", "advisor_profile", profile.id,
        after={"capacity": profile.support_capacity, "documents": len(payload.documents)})
    db.commit()
    return ok({"user_id": advisor.id, "status": advisor.status,
        "message": "مدارک ثبت شد و پس از بررسی مدیریت نتیجه اعلام می‌شود."})

@router.post("/auth/register")
def register_account(payload: AccountRegistration, db: Session = Depends(get_db)):
    verify_sms_otp(db, payload.phone, payload.sms_code, "registration")
    existing = db.scalar(select(User).where(User.phone == payload.phone))
    if existing and not (existing.role == "student" and payload.role == "student" and existing.status == "invited" and not existing.password_hash):
        raise HTTPException(409, "این شماره موبایل قبلاً ثبت شده است")
    user = existing or User(phone=payload.phone, full_name="دانش‌آموز جدید" if payload.role == "student" else "مشاور جدید", role=payload.role)
    user.status = "onboarding_profile"
    user.onboarding_step = "profile"
    user.password_hash = hash_password(payload.password)
    if not existing:
        db.add(user)
    db.flush()
    audit(db, user.id, "auth.account_registered", "user", user.id, after={"role": user.role})
    db.commit()
    return ok({"user": user_dict(user), "message": "حساب ساخته شد؛ اکنون با شماره موبایل و رمز وارد شوید."})


@router.post("/auth/login")
def password_login(payload: PasswordLogin, response: Response, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.phone == payload.phone))
    if user and user.role in {"super_admin", "operations_admin", "expert", "secretary", "upper_secondary_manager", "lower_secondary_manager"}:
        raise HTTPException(403, "ورود مدیریت و کارکنان فقط با کد یک‌بارمصرف انجام می‌شود")
    if not user or not user.password_hash or not verify_password(payload.password, user.password_hash):
        raise HTTPException(401, "شماره موبایل یا رمز ورود صحیح نیست")
    if user.status == "suspended":
        raise HTTPException(403, "حساب کاربری غیرفعال است")
    csrf = issue_session(response, user, db)
    audit(db, user.id, "auth.password_login", "user", user.id)
    db.commit()
    return ok({"user": user_dict(user) | subscription_state(db, user), "csrf_token": csrf})

@router.post("/auth/request-otp")
def request_otp(payload: OTPRequest, db: Session = Depends(get_db)):
    code = send_otp(db, payload.phone)
    data={"sent": True, "expires_in": 120}
    if code is not None:data["dev_code"]=code
    return ok(data)


@router.post("/auth/verify-otp")
def verify_otp(payload: OTPVerify, response: Response, db: Session = Depends(get_db)):
    verify_sms_otp(db, payload.phone, payload.code, "registration")
    allowed = {"student", "advisor", "content_editor", "reviewer", "exam_designer", "support", "finance", "operations_admin", "super_admin"}
    if payload.role not in allowed:
        raise HTTPException(400, "نقش معتبر نیست")
    user = db.scalar(select(User).where(User.phone == payload.phone))
    if not user:
        raise HTTPException(404, "ابتدا از صفحه ثبت‌نام حساب کاربری خود را تکمیل کنید")
    if user.role != payload.role:
        raise HTTPException(403, "نقش انتخاب‌شده با حساب شما مطابقت ندارد")
    if user.status != "active":
        messages = {"pending_payment": "پرداخت ثبت‌نام هنوز تکمیل نشده است", "pending_approval": "مدارک مشاور هنوز توسط مدیریت تأیید نشده است", "pending_assignment": "ثبت‌نام تکمیل شده و در انتظار تخصیص مشاور است", "suspended": "حساب کاربری غیرفعال است"}
        raise HTTPException(403, messages.get(user.status, "حساب کاربری هنوز فعال نشده است"))
    if user.is_admin_mfa_enabled:
        mfa_valid = bool(user.totp_secret and payload.mfa_code and verify_totp(user.totp_secret, payload.mfa_code))
        if not mfa_valid:
            raise HTTPException(401, "کد احراز هویت دومرحله‌ای مدیر معتبر نیست")
    csrf = new_csrf()
    raw_refresh = new_refresh_token()
    db.add(RefreshToken(user_id=user.id, token_hash=hash_token(raw_refresh), expires_at=utcnow() + timedelta(days=settings.refresh_token_days)))
    response.set_cookie("access_token", create_token(user, "access"), httponly=True, samesite="lax", secure=settings.env == "production", max_age=settings.access_token_minutes * 60)
    response.set_cookie("refresh_token", raw_refresh, httponly=True, samesite="lax", secure=settings.env == "production", max_age=settings.refresh_token_days * 86400)
    response.set_cookie("csrf_cookie", csrf, httponly=False, samesite="lax", secure=settings.env == "production", max_age=settings.access_token_minutes * 60)
    audit(db, user.id, "auth.login", "user", user.id)
    db.commit()
    return ok({"user": user_dict(user) | subscription_state(db, user), "csrf_token": csrf})


@router.post("/auth/refresh")
def refresh_session(response: Response, refresh_token: str | None = Cookie(default=None), db: Session = Depends(get_db)):
    if not refresh_token:
        raise HTTPException(401, "نشست قابل تمدید نیست")
    token = db.scalar(select(RefreshToken).where(RefreshToken.token_hash == hash_token(refresh_token), RefreshToken.revoked_at.is_(None)))
    if not token:
        raise HTTPException(401, "نشست قابل تمدید نیست")
    expires_at = token.expires_at if token.expires_at.tzinfo else token.expires_at.replace(tzinfo=timezone.utc)
    if expires_at <= utcnow():
        raise HTTPException(401, "نشست منقضی شده است")
    user = db.get(User, token.user_id)
    if not user or user.status in {"suspended", "deleted"}:
        token.revoked_at = utcnow()
        db.commit()
        raise HTTPException(401, "حساب کاربری در دسترس نیست")
    token.revoked_at = utcnow()
    raw_refresh = new_refresh_token()
    db.add(RefreshToken(user_id=user.id, token_hash=hash_token(raw_refresh), expires_at=utcnow() + timedelta(days=settings.refresh_token_days)))
    csrf = new_csrf()
    response.set_cookie("access_token", create_token(user, "access"), httponly=True, samesite="lax", secure=settings.env == "production", max_age=settings.access_token_minutes * 60)
    response.set_cookie("refresh_token", raw_refresh, httponly=True, samesite="lax", secure=settings.env == "production", max_age=settings.refresh_token_days * 86400)
    response.set_cookie("csrf_cookie", csrf, httponly=False, samesite="lax", secure=settings.env == "production", max_age=settings.access_token_minutes * 60)
    db.commit()
    return ok({"user": user_dict(user) | subscription_state(db, user), "csrf_token": csrf})


@router.get("/auth/me")
def me(user: User = Depends(current_account), db: Session = Depends(get_db)):
    return ok(user_dict(user) | subscription_state(db, user))


@router.post("/auth/logout")
def logout(response: Response, refresh_token: str | None = Cookie(default=None), user: User = Depends(current_account), db: Session = Depends(get_db)):
    response.delete_cookie("access_token")
    response.delete_cookie("csrf_cookie")
    response.delete_cookie("refresh_token")
    if refresh_token:
        token = db.scalar(select(RefreshToken).where(RefreshToken.token_hash == hash_token(refresh_token), RefreshToken.revoked_at.is_(None)))
        if token:
            token.revoked_at = utcnow()
    audit(db, user.id, "auth.logout", "user", user.id)
    db.commit()
    return ok({"logged_out": True})


@router.get("/students/dashboard")
def student_dashboard(user: User = Depends(roles("student")), db: Session = Depends(get_db)):
    profile = db.scalar(select(StudentProfile).where(StudentProfile.user_id == user.id))
    plan = db.scalar(select(WeeklyPlan).where(WeeklyPlan.student_id == user.id, WeeklyPlan.status == 'published').order_by(WeeklyPlan.published_at.desc(), WeeklyPlan.created_at.desc()))
    activities = db.scalars(select(Activity).where(Activity.plan_id == plan.id).order_by(Activity.created_at) if plan else select(Activity).where(False)).all()
    exams = db.scalars(select(Exam).where(Exam.status == "published").limit(5)).all()
    insights = db.scalars(select(Insight).where(Insight.student_id == user.id).order_by(Insight.created_at.desc())).all()
    completed = sum(1 for item in activities if item.status == "completed")
    progress = round(completed / len(activities) * 100) if activities else 0
    today = utcnow().astimezone(IRAN).date()
    week_start = today - timedelta(days=(today.weekday()+2)%7)
    history = {}
    plans = db.scalars(select(WeeklyPlan).where(WeeklyPlan.student_id == user.id, WeeklyPlan.status == 'published').order_by(WeeklyPlan.published_at.desc())).all()
    dated = {}
    for published in plans:
        for offset in range(56):
            date = today - timedelta(days=offset)
            if date not in dated and (key := report_day_key(published, date)):
                dated[date] = (published.id, key)
    plan_ids = [p.id for p in plans]
    all_items = db.scalars(select(Activity).where(Activity.plan_id.in_(plan_ids))).all() if plan_ids else []
    for date, (plan_id, key) in sorted(dated.items()):
        items = [a for a in all_items if a.plan_id == plan_id and a.day == key]
        history[date] = {'date':date.isoformat(), 'total':len(items), 'completed':sum(a.status=='completed' for a in items), 'actual_minutes':sum(a.actual_minutes for a in items)}
    week = [point for date, point in history.items() if date >= week_start]
    weekly_total = sum(point['total'] for point in week)
    progress = round(sum(point['completed'] for point in week)/weekly_total*100) if weekly_total else 0
    return ok({
        "user": user_dict(user),
        "profile": {"grade": profile.grade, "major": profile.major, "goal": profile.goal} if profile else {},
        "progress": progress,
        "study_minutes": sum(point['actual_minutes'] for point in week),
        "today_activity_count": history.get(today, {}).get('total', 0),
        "progress_history": list(history.values()),
        "activities": [activity_dict(x) for x in activities],
        "exams": [{"id": x.id, "title": x.title, "duration_minutes": x.duration_minutes} for x in exams],
        "insights": [{"id": x.id, "kind": x.kind, "title": x.title, "evidence": x.evidence, "recommendation": x.recommendation, "confidence": x.confidence, "status": x.status} for x in insights if x.status == "approved"],
    })


def advisor_plan_progress(db: Session, student_ids: list[str], advisor_id: str | None):
    if not student_ids:
        return {}, [], set()
    now = utcnow()
    today = now.astimezone(IRAN).date()
    yesterday = today - timedelta(days=1)
    yesterday_start = datetime.combine(yesterday, time.min, IRAN).astimezone(timezone.utc)
    first_week = today - timedelta(days=(today.weekday() + 2) % 7 + 49)
    published = [WeeklyPlan.student_id.in_(student_ids), WeeklyPlan.status == "published"]
    if advisor_id:
        published.append(WeeklyPlan.advisor_id == advisor_id)

    plan_date = func.coalesce(WeeklyPlan.published_at, WeeklyPlan.created_at)
    latest = select(
        WeeklyPlan.id,
        func.row_number().over(
            partition_by=WeeklyPlan.student_id, order_by=(plan_date.desc(), WeeklyPlan.id.desc()),
        ).label("rank"),
    ).where(*published).subquery()
    plans = select(WeeklyPlan, latest.c.rank).join(latest, latest.c.id == WeeklyPlan.id).where(
        or_(latest.c.rank == 1, WeeklyPlan.ends_at > yesterday_start, WeeklyPlan.ends_at.is_(None)),
    ).order_by(latest.c.rank)
    days_left = {}
    yesterday_days = {}
    for plan, rank in db.execute(plans):
        if rank == 1:
            end = aware(plan.ends_at) if plan.ends_at else report_bounds(plan)[1]
            days_left[plan.student_id] = max(0, ceil((end - now).total_seconds() / 86400))
        if plan.student_id not in yesterday_days and (key := report_day_key(plan, yesterday)):
            yesterday_days[plan.student_id] = (plan.id, key)

    reported_students = set()
    if yesterday_days:
        plan_ids = [plan_id for plan_id, _ in yesterday_days.values()]
        summary_days = select(StudyReport.plan_id, func.substr(StudyReport.scope, 5)).where(
            StudyReport.plan_id.in_(plan_ids), StudyReport.scope.like("day:%"),
        )
        activity_days = select(Activity.plan_id, Activity.day).outerjoin(StudyReport, (
            (StudyReport.plan_id == Activity.plan_id) & (StudyReport.scope == literal("activity:") + Activity.id)
        )).where(Activity.plan_id.in_(plan_ids), or_(
            StudyReport.scope.is_not(None), Activity.status != "pending", Activity.note != "",
            Activity.actual_minutes != 0, Activity.test_count != 0,
        ))
        reported_days = set(db.execute(union_all(summary_days, activity_days)).tuples())
        reported_students = {student_id for student_id, day in yesterday_days.items() if day in reported_days}

    weeks = {}
    for published_at, total, done in db.execute(
        select(plan_date, func.count(Activity.id), func.sum(case((Activity.status == "completed", 1), else_=0)))
        .join(Activity, Activity.plan_id == WeeklyPlan.id)
        .where(*published, plan_date >= datetime.combine(first_week, time.min, IRAN).astimezone(timezone.utc),
               plan_date <= now)
        .group_by(WeeklyPlan.id, plan_date)
    ):
        day = aware(published_at).astimezone(IRAN).date()
        week = day - timedelta(days=(day.weekday() + 2) % 7)
        counts = weeks.setdefault(week, {"total": 0, "completed": 0})
        counts["total"] += total
        counts["completed"] += done or 0
    return days_left, [
        {"week_start": datetime.combine(week, time.min, IRAN).isoformat(), **counts}
        for week, counts in sorted(weeks.items())
    ], reported_students


@router.get("/advisors/dashboard")
def advisor_dashboard(user: User = Depends(roles("advisor", "super_admin")), db: Session = Depends(get_db)):
    assignments = db.scalars(select(AdvisorAssignment).where(AdvisorAssignment.advisor_id == user.id, AdvisorAssignment.active.is_(True))).all() if user.role == "advisor" else db.scalars(select(AdvisorAssignment)).all()
    students = db.scalars(select(User).where(User.id.in_([a.student_id for a in assignments]), User.status != "deleted")).all()
    student_ids = [student.id for student in students]
    from app.ai_models import AIAnalysis
    pending = db.scalar(select(func.count(func.distinct(AIAnalysis.student_id))).where(
        AIAnalysis.student_id.in_(student_ids), AIAnalysis.advisor_id == user.id, AIAnalysis.status == "completed")) if student_ids else 0
    progress_by_student = {}
    last_activities = {}
    last_messages = {}
    if student_ids:
        progress_by_student = {student_id: (total, completed or 0) for student_id, total, completed in db.execute(
            select(WeeklyPlan.student_id, func.count(Activity.id),
                   func.sum(case((Activity.status == "completed", 1), else_=0)))
            .join(Activity, Activity.plan_id == WeeklyPlan.id)
            .where(WeeklyPlan.student_id.in_(student_ids)).group_by(WeeklyPlan.student_id)
        )}
        activity_ranks = select(
            WeeklyPlan.student_id.label("student_id"), Activity.title.label("title"),
            func.row_number().over(partition_by=WeeklyPlan.student_id,
                                   order_by=(Activity.created_at.desc(), Activity.id.desc())).label("rank"),
        ).join(Activity, Activity.plan_id == WeeklyPlan.id).where(WeeklyPlan.student_id.in_(student_ids)).subquery()
        last_activities = dict(db.execute(select(activity_ranks.c.student_id, activity_ranks.c.title)
                                          .where(activity_ranks.c.rank == 1)).all())
        message_participants = union_all(
            select(Message.sender_id.label("student_id"), Message.body, Message.created_at, Message.id)
            .where(Message.sender_id.in_(student_ids)),
            select(Message.recipient_id.label("student_id"), Message.body, Message.created_at, Message.id)
            .where(Message.recipient_id.in_(student_ids)),
        ).subquery()
        message_ranks = select(
            message_participants.c.student_id, message_participants.c.body, message_participants.c.created_at,
            func.row_number().over(partition_by=message_participants.c.student_id,
                                   order_by=(message_participants.c.created_at.desc(),
                                             message_participants.c.id.desc())).label("rank"),
        ).subquery()
        last_messages = {student_id: (body, created_at) for student_id, body, created_at in db.execute(
            select(message_ranks.c.student_id, message_ranks.c.body, message_ranks.c.created_at)
            .where(message_ranks.c.rank == 1))}
    days_left, progress_history, reported_students = advisor_plan_progress(
        db, student_ids, user.id if user.role == "advisor" else None,
    )
    student_rows = []
    for x in students:
        total, completed = progress_by_student.get(x.id, (0, 0))
        progress = round(completed / total * 100) if total else 0
        last_message = last_messages.get(x.id)
        student_rows.append(user_dict(x) | {"risk": "بالا" if progress < 50 else "عادی", "progress": progress,
            "plan_days_remaining": days_left.get(x.id),
            "yesterday_report_submitted": x.id in reported_students,
            "last_activity": last_activities.get(x.id),
            "last_message": last_message[0] if last_message else None,
            "last_message_at": last_message[1] if last_message else None})
    return ok({"user": user_dict(user), "students": student_rows, "pending_insights": pending or 0,
        "progress_history": progress_history,
        "alerts": sum(x["risk"] == "بالا" for x in student_rows), "weekly_plans": len(student_ids)})



@router.get("/onboarding/status")
def onboarding_status(user: User = Depends(current_account), db: Session = Depends(get_db)):
    data = {"user": user_dict(user), "step": user.onboarding_step}
    if user.role == "student":
        profile = db.scalar(select(StudentProfile).where(StudentProfile.user_id == user.id))
        order = latest_order(db, user.id)
        if user.onboarding_step == "manager_review" and profile and profile.advisor_approval_status == "approved":
            advance_student(db, user, profile)
            db.commit()
            data.update(user=user_dict(user), step=user.onboarding_step)
        if user.onboarding_step == "dual_approval" or (user.onboarding_step == "payment" and profile and profile.advisor_approval_status != "approved"):
            if profile and profile.advisor_approval_status == "rejected":
                user.status, user.onboarding_step = "onboarding_selection", "selection"
            elif profile and profile.advisor_approval_status != "approved":
                reset_student_reviews(db, user, profile)
                if profile.preferred_advisor_id:
                    request_advisor(db, user, profile, profile.preferred_advisor_id)
                else:
                    user.status, user.onboarding_step = "pending_assignment", "advisor_assignment"
            else:
                advance_student(db, user, profile)
            db.commit()
            data.update(user=user_dict(user), step=user.onboarding_step)
        data["selection"] = {"plan_id": order.plan_id, "advisor_selection_mode": profile.advisor_selection_mode if profile else "admin", "advisor_id": profile.preferred_advisor_id if profile else None} if order else None
        registered_subscription = paid_registration(db, user.id)
        data["paid"] = registered_subscription is not None
        if data["paid"] and order:
            paid_plan = db.get(SubscriptionPlan, order.plan_id)
            data["paid_plan"] = {"id": paid_plan.id, "name": order_name(paid_plan, order), "period": paid_plan.period, "duration_days": paid_plan.duration_days, "price": order.amount, "referral_price": order.amount, "features": []}
            if paid_plan.period == "referral_free":
                data["paid_plan"]["duration_days"] = (registered_subscription.expires_at - registered_subscription.starts_at).days
        data["rejected_advisor_ids"] = list(db.scalars(select(AdvisorAssignment.advisor_id).where(AdvisorAssignment.student_id == user.id, AdvisorAssignment.approval_status == "rejected")).all())
        data["profile"] = student_profile_dict(profile)
        if user.referred_by_advisor_id:
            referred_advisor = db.get(User, user.referred_by_advisor_id)
            data["referred_advisor"] = user_dict(referred_advisor) if referred_advisor else None
        if order and order.status in {"pending", "failed"} and user.onboarding_step == "payment" and profile and profile.advisor_approval_status == "approved":
            selected = db.get(SubscriptionPlan, order.plan_id)
            offer = pricing(db, selected, bool(user.referred_by_advisor_id))
            amount = offer["referral_price"] if user.referred_by_advisor_id else offer["price"]
            data["payment"] = {"order_id": order.id, "amount": amount if selected.period == "yearly" else order.amount,
                               "name": offer["name"], "active": offer["active"], "signature": order.provider_reference}
    elif user.role == "advisor":
        stmt = select(AdvisorProfile).where(AdvisorProfile.user_id == user.id)
        if user.onboarding_step not in {"profile", "rejected"}:
            stmt = stmt.options(defer(AdvisorProfile.documents_json))
        profile = db.scalar(stmt)
        data["profile"] = advisor_profile_dict(db, profile, include_documents=user.onboarding_step in {"profile", "rejected"}) if profile else {}
    return ok(data)


@router.post("/onboarding/student/profile")
def onboarding_student_profile(payload: StudentOnboardingProfile,
                               user: User = Depends(current_account), db: Session = Depends(get_db)):
    ensure_editable(user)
    if user.role != "student":
        raise HTTPException(403, "این مرحله فقط برای دانش‌آموز است")
    duplicate = db.scalar(select(StudentProfile).where(
        StudentProfile.national_code == payload.national_code, StudentProfile.user_id != user.id))
    if duplicate:
        raise HTTPException(409, "این کد ملی قبلاً ثبت شده است")
    profile = db.scalar(select(StudentProfile).where(StudentProfile.user_id == user.id))
    if not profile:
        profile = StudentProfile(user_id=user.id)
        db.add(profile)
    was_correction = profile.registration_review_status == "rejected"
    return_step = "terms"
    reset_student_reviews(db, user, profile)
    user.full_name = payload.full_name
    if payload.profile_photo is not None:
        user.profile_photo_json = json.dumps(payload.profile_photo.model_dump(), ensure_ascii=False)
    for field in ("national_code", "birth_date", "parent_name", "parent_phone", "address", "grade",
                  "major", "school", "goal", "average_grade7", "average_grade8", "average_grade9", "average_grade10", "average_grade11", "average_grade12"):
        setattr(profile, field, getattr(payload, field))
    profile.education_level = "lower_secondary" if payload.grade in {"هفتم", "هشتم", "نهم"} else "upper_secondary"
    profile.school_schedule_json = json.dumps(payload.school_schedule, ensure_ascii=False)
    profile.extra_classes_json = json.dumps(payload.extra_classes, ensure_ascii=False)
    profile.registration_review_status = "corrected" if was_correction else profile.registration_review_status
    if was_correction:
        profile.registration_review_note = ""
    user.onboarding_step = return_step
    user.status = "active" if return_step == "completed" else "pending_assignment" if return_step in {"advisor_confirmation", "advisor_assignment"} else "pending_payment" if return_step == "payment" else "onboarding_profile" if return_step == "terms" else "onboarding_selection"
    audit(db, user.id, "onboarding.student_profile_corrected" if was_correction else "onboarding.student_profile_completed", "student_profile", profile.id)
    db.commit()
    return ok({"user": user_dict(user), "next_step": return_step})


@router.post("/onboarding/student/selection")
def onboarding_student_selection(payload: StudentOnboardingSelection,
                                 user: User = Depends(current_account), db: Session = Depends(get_db)):
    db.refresh(user, with_for_update=True)
    ensure_editable(user)
    if user.onboarding_step != "selection" or not user.terms_accepted_version:
        raise HTTPException(409, "ابتدا اطلاعات و شرایط ثبت‌نام را تکمیل کنید")
    if user.role != "student":
        raise HTTPException(403, "این مرحله فقط برای دانش‌آموز است")
    profile = db.scalar(select(StudentProfile).where(StudentProfile.user_id == user.id))
    if not profile:
        raise HTTPException(409, "ابتدا اطلاعات فردی و تحصیلی را تکمیل کنید")
    plan = db.get(SubscriptionPlan, payload.plan_id)
    paid = paid_registration(db, user.id)
    if not plan or (not plan.active and (not paid or paid.plan_id != plan.id)):
        raise HTTPException(404, "طرح انتخابی فعال نیست")
    if plan.period == "referral_free" and not user.referred_by_advisor_id:
        raise HTTPException(403, "این طرح فقط برای دانش‌آموز معرفی‌شده توسط مشاور است")
    preferred = None
    selection_mode = payload.advisor_selection_mode if user.referred_by_advisor_id else "admin"
    rejected_ids = set(db.scalars(select(AdvisorAssignment.advisor_id).where(AdvisorAssignment.student_id == user.id, AdvisorAssignment.approval_status == "rejected")).all())
    if payload.advisor_id in rejected_ids:
        raise HTTPException(409, "لطفاً مشاور دیگری انتخاب کنید")
    referral_locked = bool(user.referred_by_advisor_id and user.referred_by_advisor_id not in rejected_ids)
    if referral_locked:
        selection_mode = "self"
        preferred = db.get(User, user.referred_by_advisor_id)
        advisor_profile, _, _ = advisor_capacity(db, user.referred_by_advisor_id)
        if not preferred or preferred.role != "advisor" or preferred.status != "active" or not advisor_profile or advisor_profile.approval_status != "approved":
            raise HTTPException(409, "مشاور معرفی‌کننده در حال حاضر فعال نیست؛ با پشتیبانی تماس بگیرید")
        if profile.education_level not in advisor_levels(advisor_profile):
            raise HTTPException(409, "مقطع تحصیلی شما با حوزه فعالیت مشاور معرفی‌کننده سازگار نیست")
    elif selection_mode == "self":
        preferred = db.get(User, payload.advisor_id)
        advisor_profile, _, remaining = advisor_capacity(db, payload.advisor_id or "")
        if not preferred or preferred.role != "advisor" or preferred.status != "active" or not advisor_profile or advisor_profile.approval_status != "approved":
            raise HTTPException(404, "مشاور انتخابی در دسترس نیست")
        if profile.education_level not in advisor_levels(advisor_profile):
            raise HTTPException(409, "مشاور انتخابی مربوط به مقطع تحصیلی شما نیست")
        if remaining <= 0:
            raise HTTPException(409, "ظرفیت این مشاور تکمیل شده است")
    profile.advisor_selection_mode = selection_mode
    profile.preferred_advisor_id = preferred.id if preferred else None
    paid = paid_registration(db, user.id)
    if paid and paid.plan_id != plan.id:
        raise HTTPException(409, "طرح پرداخت‌شده قابل تغییر نیست؛ اطلاعات و مشاور را می‌توانید تغییر دهید")
    reset_student_reviews(db, user, profile)
    profile.approval_note = ""
    if paid:
        order = db.get(Order, paid.order_id)
    else:
        for old in db.scalars(select(Order).where(Order.user_id == user.id, Order.status.in_(["pending", "failed", "awaiting_advisor"]))).all():
            old.status = "cancelled"
            old.provider_reference = None
        order = Order(user_id=user.id, plan_id=plan.id, **quote(db, plan, bool(user.referred_by_advisor_id)),
            status="awaiting_advisor", idempotency_key=f"onboarding:{user.id}:{utcnow().timestamp()}")
        db.add(order)
    if plan.period == "referral_free" and not paid:
        if not plan.duration_days or plan.duration_days < 1:
            raise HTTPException(409, "مدت طرح رایگان تنظیم نشده است")
        if db.scalar(select(Subscription.id).where(Subscription.user_id == user.id, Subscription.plan_id == plan.id)):
            raise HTTPException(409, "اشتراک رایگان ثبت‌نام قبلاً استفاده شده است")
        order.amount = 0
        order.status = "paid"
        db.flush()
        starts_at = utcnow()
        db.add(Subscription(user_id=user.id, plan_id=plan.id, order_id=order.id,
            starts_at=starts_at, expires_at=starts_at + timedelta(days=plan.duration_days), status="pending_activation"))
    if preferred:
        request_advisor(db, user, profile, preferred.id)
    else:
        user.status, user.onboarding_step = "pending_assignment", "advisor_assignment"
    audit(db, user.id, "onboarding.student_selection_completed", "user", user.id,
        after={"plan_id": plan.id, "advisor_mode": selection_mode, "advisor_id": preferred.id if preferred else None})
    db.commit()
    return ok({"order_id": order.id, "amount": order.amount, "next_step": user.onboarding_step})



@router.post("/onboarding/advisor/profile")
def onboarding_advisor_profile(payload: AdvisorOnboardingProfile,
                               user: User = Depends(current_account), db: Session = Depends(get_db)):
    return save_onboarding_advisor_profile(payload, user, db)


@router.post("/onboarding/advisor/profile-files")
async def onboarding_advisor_profile_files(payload: str = Form(...), files: list[UploadFile] | None = File(None),
                                           user: User = Depends(current_account), db: Session = Depends(get_db)):
    ensure_editable(user)
    if user.role != "advisor":
        raise HTTPException(403, "این مرحله فقط برای مشاور است")
    try:
        fields = json.loads(payload)
        indices = fields.pop("existing_document_indices", [])
        if not isinstance(indices, list) or any(type(index) is not int or index < 0 for index in indices):
            raise ValueError("فهرست مدارک معتبر نیست")
        profile = db.scalar(select(AdvisorProfile).where(AdvisorProfile.user_id == user.id))
        existing = json_value(profile.documents_json, []) if profile else []
        if len(set(indices)) != len(indices) or any(index >= len(existing) for index in indices):
            raise ValueError("فهرست مدارک معتبر نیست")
        documents = [existing[index] for index in indices]
        uploads = files or []
        if len(documents) + len(uploads) > 8:
            raise ValueError("حداکثر ۸ مدرک مجاز است")
        for upload in uploads:
            content = await upload.read(4 * 1024 * 1024 + 1)
            if len(content) > 4 * 1024 * 1024:
                raise ValueError("حجم هر مدرک باید کمتر از ۴ مگابایت باشد")
            documents.append({"kind": "مدرک هویتی یا تحصیلی", "name": upload.filename,
                              "content_type": upload.content_type,
                              "content_base64": base64.b64encode(content).decode("ascii")})
        fields["documents"] = documents
        data = AdvisorOnboardingProfile.model_validate(fields)
    except (ValueError, TypeError, ValidationError) as exc:
        raise HTTPException(422, "اطلاعات یا مدارک مشاور معتبر نیست") from exc
    return save_onboarding_advisor_profile(data, user, db)


def save_onboarding_advisor_profile(payload: AdvisorOnboardingProfile, user: User, db: Session):
    ensure_editable(user)
    if user.role != "advisor":
        raise HTTPException(403, "این مرحله فقط برای مشاور است")
    duplicate = db.scalar(select(AdvisorProfile.id).where(
        AdvisorProfile.national_code == payload.national_code, AdvisorProfile.user_id != user.id))
    if duplicate:
        raise HTTPException(409, "این کد ملی قبلاً ثبت شده است")
    profile = db.scalar(select(AdvisorProfile).options(defer(AdvisorProfile.documents_json)).where(
        AdvisorProfile.user_id == user.id))
    if not profile:
        profile = AdvisorProfile(user_id=user.id)
        db.add(profile)
    user.full_name = payload.full_name
    user.profile_photo_json = json.dumps(payload.profile_photo.model_dump(), ensure_ascii=False)
    profile.work_levels_json = json.dumps(payload.work_levels, ensure_ascii=False)
    profile.education_level = payload.work_levels[0]
    for field in ("national_code", "birth_date", "address", "education_degree", "education_field",
                  "experience_years", "bio", "support_capacity", "academic_year"):
        setattr(profile, field, getattr(payload, field))
    profile.documents_json = json.dumps([item.model_dump() for item in payload.documents], ensure_ascii=False)
    profile.documents_count = len(payload.documents)
    profile.approval_status = "pending"
    profile.lead_approval_status = "pending"
    profile.admin_approval_status = "pending"
    profile.review_note = ""
    user.status = "onboarding_profile"
    user.onboarding_step = "terms"
    audit(db, user.id, "onboarding.advisor_profile_submitted", "advisor_profile", profile.id,
        after={"documents": len(payload.documents), "capacity": payload.support_capacity, "work_levels": payload.work_levels})
    db.commit()
    return ok({"user": user_dict(user), "next_step": "terms"})

@router.get("/profile")
def get_profile(user: User = Depends(current_user), db: Session = Depends(get_db)):
    if user.role == "student":
        profile = db.scalar(select(StudentProfile).where(StudentProfile.user_id == user.id))
        return ok(user_dict(user) | student_profile_dict(profile))
    if user.role == "advisor":
        profile = db.scalar(select(AdvisorProfile).where(AdvisorProfile.user_id == user.id))
        return ok(user_dict(user) | advisor_profile_dict(db, profile))
    return ok(user_dict(user))


@router.patch("/profile")
def update_profile(payload: ProfileUpdate, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if payload.profile_photo is not None and user.role in {"student", "advisor"}:
        user.pending_profile_photo_json = json.dumps(payload.profile_photo.model_dump(), ensure_ascii=False)
        admins = db.scalars(select(User).where(User.role == "super_admin", User.status == "active")).all()
        for admin in admins:
            add_notification(db, admin.id, "profile_photo_review", "درخواست تغییر عکس پرسنلی",
                             f"{user.full_name} درخواست تغییر عکس پرسنلی خود را ثبت کرده است.",
                             "/app/admin/photo-reviews", actor_id=user.id, related_id=user.id)
    if user.role == "student":
        user.full_name = payload.full_name
        profile = db.scalar(select(StudentProfile).where(StudentProfile.user_id == user.id))
        if not profile:
            profile = StudentProfile(user_id=user.id)
            db.add(profile)
        for field in ("grade", "major", "school", "goal", "national_code", "birth_date", "parent_name",
                      "parent_phone", "address", "average_grade7", "average_grade8", "average_grade9", "average_grade10", "average_grade11", "average_grade12", "strengths", "weaknesses"):
            value = getattr(payload, field)
            if value is not None:
                setattr(profile, field, value)
        if payload.school_schedule is not None:
            profile.school_schedule_json = json.dumps(payload.school_schedule, ensure_ascii=False)
        if payload.extra_classes is not None:
            profile.extra_classes_json = json.dumps(payload.extra_classes, ensure_ascii=False)
    elif user.role == "advisor":
        profile = db.scalar(select(AdvisorProfile).where(AdvisorProfile.user_id == user.id))
        if not profile:
            raise HTTPException(404, "پروفایل مشاور یافت نشد")
        _, assigned, _ = advisor_capacity(db, user.id)
        if payload.support_capacity is not None and payload.support_capacity < assigned:
            raise HTTPException(409, "ظرفیت نمی‌تواند از تعداد دانش‌آموزان فعال کمتر باشد")
        current = {
            "full_name": user.full_name, "national_code": profile.national_code,
            "birth_date": profile.birth_date, "address": profile.address,
            "education_degree": profile.education_degree, "education_field": profile.education_field,
            "experience_years": profile.experience_years, "bio": profile.bio,
            "support_capacity": profile.support_capacity, "academic_year": profile.academic_year,
            "work_levels": advisor_levels(profile),
        }
        pending = json_value(profile.pending_changes_json, {})
        proposed = dict(pending.get("new") or {})
        proposed["full_name"] = payload.full_name
        for field in ("national_code", "birth_date", "address", "education_degree", "education_field",
                      "experience_years", "bio", "support_capacity", "academic_year", "work_levels"):
            value = getattr(payload, field)
            if value is not None:
                proposed[field] = value
        proposed = {key: value for key, value in proposed.items() if value != current.get(key)}
        profile.pending_changes_json = json.dumps(
            {"old": {key: current.get(key) for key in proposed}, "new": proposed}, ensure_ascii=False)
        profile.pending_changes_requested_at = utcnow() if proposed else None
        if proposed or payload.profile_photo is not None:
            admins = db.scalars(select(User).where(User.role.in_({"super_admin", "operations_admin"}), User.status == "active")).all()
            for admin in admins:
                add_notification(db, admin.id, "profile_change_review", "درخواست تغییر اطلاعات مشاور",
                                 f"{user.full_name} درخواست تغییر اطلاعات پروفایل خود را ثبت کرده است.",
                                 "/app/admin/photo-reviews", actor_id=user.id, related_id=user.id)
    audit(db, user.id, "profile.updated", "user", user.id,
          after={"work_levels": payload.work_levels, "profile_photo_requested": payload.profile_photo is not None})
    db.commit()
    return ok({"updated": True, "pending_review": user.role == "advisor"})


@router.get("/students/advisor")
def my_advisor(user: User = Depends(roles("student")), db: Session = Depends(get_db)):
    assignment = db.scalar(select(AdvisorAssignment).where(AdvisorAssignment.student_id == user.id, AdvisorAssignment.active.is_(True)))
    advisor = db.get(User, assignment.advisor_id) if assignment else None
    if not advisor:
        return ok(None)
    profile = db.scalar(select(AdvisorProfile).options(defer(AdvisorProfile.documents_json)).where(AdvisorProfile.user_id == advisor.id))
    return ok(user_dict(advisor) | ({'education_degree':profile.education_degree, 'education_field':profile.education_field, 'experience_years':profile.experience_years, 'bio':profile.bio} if profile else {}))


@router.get("/students/report")
def my_report(user: User = Depends(roles("student")), db: Session = Depends(get_db)):
    return ok(report_data(db, user.id))


@router.get("/advisors/students/{student_id}/report")
def advisor_student_report(student_id: str, user: User = Depends(roles("advisor", "super_admin")), db: Session = Depends(get_db)):
    if user.role == "advisor" and not assignment_for(db, user.id, student_id):
        raise HTTPException(403, "دانش‌آموز به شما تخصیص داده نشده است")
    student = db.get(User, student_id)
    if not student or student.role != "student": raise HTTPException(404, "دانش‌آموز یافت نشد")
    profile = db.scalar(select(StudentProfile).where(StudentProfile.user_id == student_id))
    return ok({"student": user_dict(student), "profile": advisor_student_profile_dict(profile), **report_data(db, student_id)})


@router.put("/advisors/students/{student_id}/renewal-billing")
def update_renewal_billing(student_id: str, payload: RenewalBillingUpdate,
                           user: User = Depends(roles("advisor")), db: Session = Depends(get_db)):
    if not assignment_for(db, user.id, student_id):
        raise HTTPException(403, "دانش‌آموز به شما تخصیص داده نشده است")
    student = db.get(User, student_id)
    if not student or student.role != "student" or student.status in {"deleted", "purging"}:
        raise HTTPException(404, "دانش‌آموز یافت نشد")
    before = student.effective_renewal_billing_mode
    student.renewal_billing_mode = payload.mode
    if before != payload.mode:
        audit(db, user.id, "student.renewal_billing_updated", "user", student_id,
              before={"mode": before}, after={"mode": payload.mode})
    db.commit()
    return ok({"mode": payload.mode})


@router.put("/advisors/students/{student_id}/school-schedule")
def update_student_school_schedule(student_id: str, payload: SchoolScheduleUpdate,
                                   user: User = Depends(roles("advisor", "super_admin")), db: Session = Depends(get_db)):
    if user.role == "advisor" and not assignment_for(db, user.id, student_id):
        raise HTTPException(403, "دانش‌آموز به شما تخصیص داده نشده است")
    student = db.get(User, student_id)
    profile = db.scalar(select(StudentProfile).where(StudentProfile.user_id == student_id))
    if not student or student.role != "student" or not profile:
        raise HTTPException(404, "پرونده دانش‌آموز یافت نشد")
    before = {"school_schedule": json_value(profile.school_schedule_json, {}),
              "extra_classes": json_value(profile.extra_classes_json, {})}
    profile.school_schedule_json = json.dumps(payload.school_schedule, ensure_ascii=False)
    profile.extra_classes_json = json.dumps(payload.extra_classes, ensure_ascii=False)
    audit(db, user.id, "student.school_schedule_updated", "user", student_id, before=before,
          after={"school_schedule": payload.school_schedule, "extra_classes": payload.extra_classes})
    db.commit()
    return ok(advisor_student_profile_dict(profile))


@router.get("/advisors/{advisor_id}/students")
def advisor_students(advisor_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if user.role == "advisor" and user.id != advisor_id:
        raise HTTPException(403, "دسترسی به دانش‌آموزان مشاور دیگر مجاز نیست")
    assignments = db.scalars(select(AdvisorAssignment).where(AdvisorAssignment.advisor_id == advisor_id, AdvisorAssignment.active.is_(True))).all()
    students = db.scalars(select(User).where(User.id.in_([a.student_id for a in assignments]), User.status != "deleted")).all() if assignments else []
    return ok([user_dict(x) for x in students])


@router.get("/plans")
def list_plans(user: User = Depends(current_user), db: Session = Depends(get_db)):
    stmt = select(WeeklyPlan).order_by(WeeklyPlan.created_at.desc())
    if user.role == "student": stmt = stmt.where(WeeklyPlan.student_id == user.id, WeeklyPlan.status == "published")
    elif user.role == "advisor": stmt = stmt.where(WeeklyPlan.advisor_id == user.id)
    elif user.role == "expert":
        require_access(db, user, "plans")
        stmt = stmt.where(WeeklyPlan.advisor_id.in_(expert_advisor_ids(db, user.id)))
    elif manager_level(user):
        profiles = db.scalars(select(StudentProfile).where(StudentProfile.education_level == manager_level(user))).all()
        stmt = stmt.where(WeeklyPlan.student_id.in_([profile.user_id for profile in profiles]))
    elif user.role == "secretary":
        require_access(db, user, "plans")
        from sqlalchemy.orm import aliased
        advisor, student = aliased(User), aliased(User)
        rows = db.execute(select(WeeklyPlan.id, WeeklyPlan.title, WeeklyPlan.week_label,
            WeeklyPlan.publication_number, WeeklyPlan.published_at, advisor.full_name.label("advisor_name"),
            student.full_name.label("student_name"))
            .join(advisor, advisor.id == WeeklyPlan.advisor_id)
            .join(student, student.id == WeeklyPlan.student_id)
            .where(WeeklyPlan.status == "published", WeeklyPlan.advisor_id.in_(expert_advisor_ids(db, user.id)))
            .order_by(WeeklyPlan.published_at.desc()))
        return ok([dict(row) for row in rows.mappings()])
    elif user.role not in {"super_admin", "operations_admin"}:
        raise HTTPException(403, "دسترسی به برنامه‌ها مجاز نیست")
    plans = db.scalars(stmt).all()
    return ok([plan_dict(plan) for plan in plans])


@router.get("/plans/{plan_id}")
def get_plan(plan_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    plan = db.get(WeeklyPlan, plan_id)
    if not plan: raise HTTPException(404, "برنامه یافت نشد")
    if user.role in {"expert", "secretary"}:
        require_access(db, user, "plans")
    allowed = ((user.role == "student" and plan.student_id == user.id and plan.status == "published") or
        (user.role == "advisor" and plan.advisor_id == user.id) or
        (user.role == "expert" and expert_can_view_advisor(db, user, plan.advisor_id)) or
        (user.role == "secretary" and plan.status == "published" and expert_can_view_advisor(db, user, plan.advisor_id)) or
        user.role in {"super_admin", "operations_admin"} or
        (manager_level(user) is not None and can_view_student(db, user, plan.student_id)))
    if not allowed: raise HTTPException(403, "دسترسی به برنامه مجاز نیست")
    return ok(plan_dict(plan))


@router.post("/plans")
def create_plan(payload: PlanCreate, user: User = Depends(roles("advisor", "super_admin")), db: Session = Depends(get_db)):
    if user.role == "advisor" and not db.scalar(select(AdvisorAssignment).where(AdvisorAssignment.advisor_id == user.id, AdvisorAssignment.student_id == payload.student_id, AdvisorAssignment.active.is_(True))):
        raise HTTPException(403, "دانش‌آموز به شما تخصیص داده نشده است")
    from app.book_service import validate_allocations
    validate_allocations(db,payload.student_id,payload.activities)
    from app.api.academic_calendars import selected_topic_ids
    topic_ids = selected_topic_ids(db, payload.student_id, payload.activities)
    previous = db.scalar(select(WeeklyPlan).where(WeeklyPlan.student_id == payload.student_id).order_by(WeeklyPlan.version.desc()))
    plan = WeeklyPlan(student_id=payload.student_id, advisor_id=user.id, title=payload.title, week_label=payload.week_label,
        schedule_days_json=json.dumps(payload.days, ensure_ascii=False), time_slots_json=json.dumps(payload.time_slots, ensure_ascii=False),
        day_start_time=payload.day_start_time, day_end_time=payload.day_end_time,
        weekly_mission=payload.weekly_mission, plan_mode=payload.plan_mode,
        version=(previous.version + 1 if previous else 1))
    db.add(plan); db.flush()
    for item, selected_ids in zip(payload.activities, topic_ids):
        color=item.get("color","")
        if not isinstance(color,str) or (color and not re.fullmatch(r"[#@][0-9a-fA-F]{6}",color)):
            raise HTTPException(422,"رنگ بازه معتبر نیست")
        start, end = item.get("start_time", "08:00"), item.get("end_time", "09:00")
        sh, sm = map(int, start.split(":")); eh, em = map(int, end.split(":"))
        db.add(Activity(plan_id=plan.id, day=item.get("day", "شنبه"), subject=item.get("subject", "عمومی"), title=item.get("title", "فعالیت"),
            book_topic_id=item.get("book_topic_id") or "",book_question_count=item.get("book_question_count",0),
            book_allocations_json=json.dumps(item.get("book_allocations",[])),
            calendar_topic_ids_json=json.dumps(selected_ids),color=color, start_time=start, end_time=end, planned_minutes=(eh * 60 + em) - (sh * 60 + sm)))
    audit(db, user.id, "plan.created", "weekly_plan", plan.id, after={"version": plan.version})
    db.commit()
    return ok({"id": plan.id, "version": plan.version, "status": plan.status})


def next_plan_number(db: Session, student_id: str):
    numbers = select(WeeklyPlan.publication_number).where(
        WeeklyPlan.student_id == student_id, WeeklyPlan.publication_number.is_not(None))
    last = db.scalar(numbers.where(WeeklyPlan.status == "published").order_by(
        WeeklyPlan.published_at.desc(), WeeklyPlan.created_at.desc()).limit(1)) or 0
    candidate = last + 1
    for used in db.scalars(numbers.where(WeeklyPlan.publication_number >= candidate)
                            .order_by(WeeklyPlan.publication_number)):
        if used != candidate:
            break
        candidate += 1
    return candidate


@router.get("/advisors/students/{student_id}/next-plan-number")
def suggested_number(student_id: str, user: User = Depends(roles("advisor")), db: Session = Depends(get_db)):
    if not assignment_for(db, user.id, student_id):
        raise HTTPException(403, "دانش‌آموز به شما تخصیص داده نشده است")
    return ok({"number": next_plan_number(db, student_id)})


def assign_plan_number(db: Session, plan: WeeklyPlan, number: int | None):
    db.scalar(select(User.id).where(User.id == plan.student_id).with_for_update())
    if number is None:
        number = next_plan_number(db, plan.student_id)
    elif db.scalar(select(WeeklyPlan.id).where(
            WeeklyPlan.student_id == plan.student_id, WeeklyPlan.id != plan.id,
            WeeklyPlan.publication_number == number)):
        raise HTTPException(409, "این شماره برنامه قبلاً برای این دانش‌آموز استفاده شده است.")
    plan.publication_number = number


@router.post("/plans/{plan_id}/publish")
def publish_plan(plan_id: str, publication_number: int | None = Query(None, ge=1, le=2147483647), user: User = Depends(roles("advisor", "super_admin")), db: Session = Depends(get_db)):
    plan = db.scalar(select(WeeklyPlan).where(WeeklyPlan.id == plan_id).with_for_update())
    if not plan or (user.role == "advisor" and plan.advisor_id != user.id): raise HTTPException(404, "برنامه یافت نشد")
    if plan.status == "published":
        return ok({"id":plan.id,"status":plan.status,"publication_number":plan.publication_number})
    from app.book_service import validate_allocations
    validate_allocations(db,plan.student_id,[{"book_topic_id":a.book_topic_id,"book_question_count":a.book_question_count,"book_allocations":json.loads(a.book_allocations_json or "[]")} for a in plan.activities],lock=True)
    if not plan.activities or any(not a.title.strip() for a in plan.activities):
        raise HTTPException(422, "برنامه پیش از انتشار باید حداقل یک بازه کامل داشته باشد")
    from app.api.motivational_quotes import quote_for_publication
    assign_plan_number(db, plan, publication_number)
    before = plan.status; now = utcnow(); plan.status = "published"; plan.published_at = now
    plan.motivational_quote = quote_for_publication(db, now)
    plan.draft_state_json = "{}"
    plan.ends_at = now + timedelta(days=7)
    plan.ends_at = report_bounds(plan)[1]
    plan.student_viewed_at = None
    plan.advisor_expiry_notified_at = None
    add_notification(db, plan.student_id, "plan_published", "برنامه هفتگی جدید", f"برنامه جدید شما توسط {user.full_name} منتشر شد.", "/app/student/plan", user.id, plan.id)
    audit(db, user.id, "plan.published", "weekly_plan", plan.id, before={"status": before}, after={"status": plan.status})
    db.commit(); return ok({"id": plan.id, "status": plan.status, "publication_number": plan.publication_number})


@router.patch("/activities/{activity_id}")
def update_activity(activity_id: str, payload: ActivityUpdate, user: User = Depends(roles("student")), db: Session = Depends(get_db)):
    activity = db.get(Activity, activity_id)
    if not activity: raise HTTPException(404, "فعالیت یافت نشد")
    plan = db.get(WeeklyPlan, activity.plan_id)
    if not plan or plan.student_id != user.id: raise HTTPException(403, "این فعالیت متعلق به شما نیست")
    ensure_report_editable(plan)
    if db.get(StudyReport,(plan.id,'activity:'+activity.id)):
        raise HTTPException(409,"برای تغییر این گزارش از فرم جدید گزارش کار استفاده کنید")
    duplicate = db.scalar(select(Activity).where(Activity.idempotency_key == payload.idempotency_key))
    if duplicate and duplicate.id != activity.id: return ok({"id": duplicate.id, "duplicate": True})
    activity.status, activity.actual_minutes, activity.test_count, activity.note, activity.idempotency_key = payload.status, payload.actual_minutes, payload.test_count, payload.note, payload.idempotency_key
    db.commit(); return ok({"id": activity.id, "status": activity.status, "synced": True})


@router.get("/messages")
def list_messages(counterpart_id: str, before: str | None = None, limit: int = 50, user: User = Depends(current_user), db: Session = Depends(get_db)):
    counterpart = db.get(User, counterpart_id)
    if not counterpart or not can_communicate(db, user, counterpart):
        raise HTTPException(403, "این گفت‌وگو مجاز نیست")
    stmt = select(Message).where(or_(
        (Message.sender_id == user.id) & (Message.recipient_id == counterpart_id),
        (Message.sender_id == counterpart_id) & (Message.recipient_id == user.id)), Message.internal_note.is_(False))
    if before:
        cursor = db.get(Message, before)
        if cursor: stmt = stmt.where(Message.created_at < cursor.created_at)
    items = list(reversed(db.scalars(stmt.order_by(Message.created_at.desc()).limit(min(max(limit, 1), 100))).all()))
    return ok([{"id": x.id, "sender_id": x.sender_id, "recipient_id": x.recipient_id, "body": x.body,
        "created_at": x.created_at, "read_at": x.read_at} for x in items], {"has_more": len(items) == min(max(limit, 1), 100)})


@router.post("/messages")
def send_message(payload: MessageCreate, user: User = Depends(current_user), db: Session = Depends(get_db)):
    recipient = db.get(User, payload.recipient_id)
    if not recipient or not can_communicate(db, user, recipient):
        raise HTTPException(403, "ارسال پیام به این کاربر مجاز نیست")
    if user.role != "super_admin" and recipient.role == "super_admin":
        if chat_locked(db, recipient.id, user):
            raise HTTPException(403, "گفت‌وگو با مدیریت قفل است؛ ابتدا درخواست فعال‌سازی ارسال کنید")
    msg = Message(sender_id=user.id, recipient_id=payload.recipient_id, body=payload.body, internal_note=payload.internal_note and user.role == "advisor")
    db.add(msg); db.flush()
    link = "/app/student/chat" if recipient.role == "student" else "/app/advisor/messages" if recipient.role == "advisor" else "/app/admin/messages" if recipient.role == "super_admin" else "/app/management/messages"
    add_notification(db, recipient.id, "message", "پیام جدید", f"{user.full_name}: {payload.body[:100]}", link, user.id, msg.id)
    db.commit(); return ok({"id": msg.id, "sent": True, "created_at": msg.created_at})


@router.post("/messages/{counterpart_id}/read")
def read_messages(counterpart_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    counterpart = db.get(User, counterpart_id)
    if not counterpart or not can_communicate(db, user, counterpart): raise HTTPException(403, "این گفت‌وگو مجاز نیست")
    items = db.scalars(select(Message).where(Message.sender_id == counterpart_id, Message.recipient_id == user.id, Message.read_at.is_(None))).all()
    now = utcnow()
    for item in items: item.read_at = now
    notes = db.scalars(select(Notification).where(Notification.user_id == user.id, Notification.kind == "message", Notification.actor_id == counterpart_id, Notification.read_at.is_(None))).all()
    for note in notes: note.read_at = now
    db.commit(); return ok({"read": len(items)})


@router.get("/questions")
def list_questions(user: User = Depends(roles("content_editor", "reviewer", "exam_designer", "super_admin")), db: Session = Depends(get_db)):
    items = db.scalars(select(Question).order_by(Question.created_at.desc())).all()
    return ok([{"id": x.id, "text": x.text, "subject": x.subject, "topic": x.topic, "difficulty": x.difficulty, "options": json.loads(x.options_json), "status": x.status, "version": x.version} for x in items])


@router.post("/questions")
def create_question(payload: QuestionCreate, user: User = Depends(roles("content_editor", "super_admin")), db: Session = Depends(get_db)):
    if payload.correct_index >= len(payload.options): raise HTTPException(422, "پاسخ صحیح خارج از محدوده گزینه‌هاست")
    q = Question(author_id=user.id, text=payload.text, subject=payload.subject, topic=payload.topic, difficulty=payload.difficulty, options_json=json.dumps(payload.options, ensure_ascii=False), correct_index=payload.correct_index, explanation=payload.explanation)
    db.add(q); audit(db, user.id, "question.created", "question", q.id); db.commit(); return ok({"id": q.id, "status": q.status, "version": q.version})


@router.post("/questions/{question_id}/approve")
def approve_question(question_id: str, user: User = Depends(roles("reviewer", "super_admin")), db: Session = Depends(get_db)):
    q = db.get(Question, question_id)
    if not q: raise HTTPException(404, "سؤال یافت نشد")
    q.status = "approved"; audit(db, user.id, "question.approved", "question", q.id); db.commit(); return ok({"id": q.id, "status": q.status})


@router.get("/exams")
def list_exams(user: User = Depends(current_user), db: Session = Depends(get_db)):
    if user.role == "secretary":
        raise HTTPException(403, "فقط آزمون‌های ارسالی مشاوران تحت نظر در دسترس است")
    exams = db.scalars(select(Exam).where(Exam.status == "published").order_by(Exam.created_at.desc())).all()
    if user.role == "student": exams = [x for x in exams if not json.loads(x.audience_json) or user.id in json.loads(x.audience_json)]
    sessions = db.scalars(select(ExamSession).where(ExamSession.student_id == user.id)).all() if user.role == "student" else []
    session_by_exam = {s.exam_id: s for s in sessions}
    return ok([{"id": x.id, "title": x.title, "duration_minutes": x.duration_minutes, "version": x.version,
        "question_count": len(json.loads(x.question_ids_json)), "session": ({"id": session_by_exam[x.id].id,
        "status": session_by_exam[x.id].status, "score": session_by_exam[x.id].score} if x.id in session_by_exam else None)} for x in exams])


@router.post("/exams")
def create_exam(payload: ExamCreate, user: User = Depends(roles("exam_designer", "super_admin")), db: Session = Depends(get_db)):
    questions = db.scalars(select(Question).where(Question.id.in_(payload.question_ids))).all()
    if len(questions) != len(payload.question_ids) or any(q.status != "approved" for q in questions): raise HTTPException(422, "فقط سؤال‌های تاییدشده قابل انتشارند")
    exam = Exam(title=payload.title, duration_minutes=payload.duration_minutes, question_ids_json=json.dumps(payload.question_ids), audience_json=json.dumps(payload.audience))
    db.add(exam); audit(db, user.id, "exam.created", "exam", exam.id); db.commit(); return ok({"id": exam.id, "status": exam.status})


@router.post("/exam-sessions/{exam_id}/start")
def start_exam(exam_id: str, user: User = Depends(roles("student")), db: Session = Depends(get_db)):
    exam = db.get(Exam, exam_id)
    if not exam or exam.status != "published": raise HTTPException(404, "آزمون فعال نیست")
    audience = json.loads(exam.audience_json)
    if audience and user.id not in audience: raise HTTPException(403, "این آزمون برای شما تعریف نشده است")
    session = db.scalar(select(ExamSession).where(ExamSession.exam_id == exam_id, ExamSession.student_id == user.id, ExamSession.status == "active"))
    if not session: db.add(session := ExamSession(exam_id=exam_id, student_id=user.id)); db.commit()
    questions = db.scalars(select(Question).where(Question.id.in_(json.loads(exam.question_ids_json)))).all()
    return ok({"session_id": session.id, "server_time": utcnow(), "duration_minutes": exam.duration_minutes, "questions": [{"id": q.id, "text": q.text, "options": json.loads(q.options_json)} for q in questions]})


@router.put("/exam-sessions/{session_id}/answers")
def save_answer(session_id: str, payload: AnswerUpdate, user: User = Depends(roles("student")), db: Session = Depends(get_db)):
    session = db.get(ExamSession, session_id)
    if not session or session.student_id != user.id or session.status != "active": raise HTTPException(409, "جلسه آزمون قابل ویرایش نیست")
    duplicate = db.scalar(select(ExamAnswer).where(ExamAnswer.idempotency_key == payload.idempotency_key))
    if duplicate: return ok({"answer_id": duplicate.id, "saved": True, "duplicate": True})
    answer = db.scalar(select(ExamAnswer).where(ExamAnswer.session_id == session_id, ExamAnswer.question_id == payload.question_id))
    if answer and payload.client_version <= answer.client_version: return ok({"answer_id": answer.id, "saved": True, "stale": True})
    if not answer:
        answer = ExamAnswer(session_id=session_id, question_id=payload.question_id, selected_index=payload.selected_index, elapsed_seconds=payload.elapsed_seconds, client_version=payload.client_version, idempotency_key=payload.idempotency_key); db.add(answer)
    else:
        answer.selected_index, answer.elapsed_seconds, answer.client_version, answer.idempotency_key = payload.selected_index, payload.elapsed_seconds, payload.client_version, payload.idempotency_key
    db.commit(); return ok({"answer_id": answer.id, "saved": True, "server_time": utcnow()})


@router.post("/exam-sessions/{session_id}/submit")
def submit_exam(session_id: str, user: User = Depends(roles("student")), db: Session = Depends(get_db)):
    session = db.get(ExamSession, session_id)
    if not session or session.student_id != user.id: raise HTTPException(404, "جلسه یافت نشد")
    if session.status == "submitted": return ok({"session_id": session.id, "score": session.score, "duplicate": True})
    exam = db.get(Exam, session.exam_id); question_ids = json.loads(exam.question_ids_json)
    questions = {q.id: q for q in db.scalars(select(Question).where(Question.id.in_(question_ids))).all()}
    answers = {a.question_id: a for a in db.scalars(select(ExamAnswer).where(ExamAnswer.session_id == session.id)).all()}
    correct = sum(1 for qid, ans in answers.items() if ans.selected_index == questions[qid].correct_index)
    wrong = sum(1 for qid, ans in answers.items() if ans.selected_index is not None and ans.selected_index != questions[qid].correct_index)
    session.correct_count, session.wrong_count, session.unanswered_count = correct, wrong, len(question_ids) - correct - wrong
    session.score = round(correct / len(question_ids) * 100, 2) if question_ids else 0; session.status = "submitted"; session.submitted_at = utcnow()
    db.commit(); return ok({"session_id": session.id, "score": session.score, "correct": correct, "wrong": wrong, "unanswered": session.unanswered_count})


@router.get("/results")
def results(user: User = Depends(current_user), db: Session = Depends(get_db)):
    if user.role == "secretary":
        raise HTTPException(403, "فقط نتایج آزمون‌های مشاوران تحت نظر در دسترس است")
    stmt = select(ExamSession).where(ExamSession.status == "submitted").order_by(ExamSession.submitted_at.desc())
    if user.role == "student": stmt = stmt.where(ExamSession.student_id == user.id)
    items = db.scalars(stmt.limit(50)).all()
    return ok([{"id": x.id, "exam_id": x.exam_id, "student_id": x.student_id, "score": x.score, "correct": x.correct_count, "wrong": x.wrong_count, "unanswered": x.unanswered_count} for x in items])


@router.get("/insights")
def insights(user: User = Depends(current_user), db: Session = Depends(get_db)):
    stmt = select(Insight).order_by(Insight.created_at.desc())
    if user.role == "student": stmt = stmt.where(Insight.student_id == user.id, Insight.status == "approved")
    elif user.role == "advisor":
        ids = db.scalars(select(AdvisorAssignment.student_id).where(AdvisorAssignment.advisor_id == user.id)).all(); stmt = stmt.where(Insight.student_id.in_(ids))
    items = db.scalars(stmt).all()
    return ok([{"id": x.id, "student_id": x.student_id, "kind": x.kind, "title": x.title, "evidence": x.evidence, "recommendation": x.recommendation, "confidence": x.confidence, "status": x.status} for x in items])


@router.post("/ai-suggestions/{student_id}")
def create_suggestion(student_id: str, user: User = Depends(roles("advisor", "super_admin")), db: Session = Depends(get_db)):
    from app.ai_service import require_student
    from app.ai_jobs import run_analysis, analysis_dict
    require_student(db, student_id, user)
    if user.role != "advisor":
        raise HTTPException(403, "بررسی دانش‌آموز از پنل مشاور انجام می‌شود")
    return ok(analysis_dict(run_analysis(db, student_id, user.id)))


@router.patch("/ai-suggestions/{insight_id}")
def review_suggestion(insight_id: str, payload: InsightReview, user: User = Depends(roles("advisor", "super_admin")), db: Session = Depends(get_db)):
    insight = db.get(Insight, insight_id)
    if not insight: raise HTTPException(404, "پیشنهاد یافت نشد")
    from app.ai_service import require_student
    require_student(db, insight.student_id, user)
    insight.status, insight.reviewer_id, insight.review_reason = payload.status, user.id, payload.reason
    if payload.recommendation: insight.recommendation = payload.recommendation
    audit(db, user.id, "ai.reviewed", "insight", insight.id, after={"status": payload.status}, reason=payload.reason); db.commit(); return ok({"id": insight.id, "status": insight.status})


@router.get("/subscriptions/plans")
def subscription_plans(db: Session = Depends(get_db)):
    items = db.scalars(select(SubscriptionPlan).where(SubscriptionPlan.period != "referral_free")).all()
    return ok([{"id": x.id, "period": x.period, **pricing(db, x), "features": json.loads(x.features_json)} for x in items])


@router.post("/payments/orders")
def create_order(payload: OrderCreate, user: User = Depends(current_account), db: Session = Depends(get_db)):
    if user.role == "student" and user.status != "active":
        raise HTTPException(409, "پرداخت ثبت‌نام فقط پس از تأیید مشاور و از مرحله پرداخت انجام می‌شود")
    duplicate = db.scalar(select(Order).where(Order.idempotency_key == payload.idempotency_key))
    if duplicate:
        if duplicate.user_id != user.id:
            raise HTTPException(409, "شناسه درخواست قبلاً استفاده شده است")
        return ok({"order_id": duplicate.id, "status": duplicate.status, "signature": duplicate.provider_reference, "duplicate": True})
    plan = db.get(SubscriptionPlan, payload.plan_id)
    if not plan or not plan.active or plan.period == "referral_free": raise HTTPException(404, "پلن فعال نیست")
    terms = quote(db, plan, user.effective_renewal_billing_mode == "site_only")
    amount = terms["amount"]
    if plan.period == "yearly" and payload.expected_plan_name and payload.expected_plan_name != annual_name(last_day(terms["custom_expires_at"])):
        raise HTTPException(409, "تاریخ پایان اشتراک تغییر کرده است. تاریخ جدید را بررسی کنید.")
    if terms["custom_expires_at"] and db.scalar(select(Subscription.id).where(
        Subscription.user_id == user.id, Subscription.status == "active",
        Subscription.expires_at >= terms["custom_expires_at"])):
        raise HTTPException(409, "اشتراک فعلی شما تا این تاریخ اعتبار دارد")
    if payload.expected_amount is not None and payload.expected_amount != amount:
        raise HTTPException(409, "تعرفه تمدید تغییر کرده است. مبلغ جدید را بررسی کنید و دوباره تلاش کنید.")
    order = Order(user_id=user.id, plan_id=plan.id, **terms, idempotency_key=payload.idempotency_key)
    db.add(order); db.flush()
    real_gateway = zarinpal_ready(db) or settings.env not in {"development", "test"}
    payment = create_zarinpal(db, order, user) if real_gateway else payment_provider.create(order.id, order.amount)
    if not real_gateway: order.provider_reference = payment["signature"]
    audit(db, user.id, "payment.order_created", "order", order.id, after={"amount": order.amount}); db.commit(); return ok({"order_id": order.id, **payment})


@router.post("/payments/start")
def start_payment(payload: PaymentStart, user: User = Depends(current_account), db: Session = Depends(get_db)):
    order=db.get(Order,payload.order_id)
    if not order or order.user_id!=user.id: raise HTTPException(404,"سفارش یافت نشد")
    if order.status not in {"pending","failed"}: raise HTTPException(409,"این سفارش قابل پرداخت نیست")
    plan=db.get(SubscriptionPlan,order.plan_id)
    if not plan or not plan.active or plan.period == "referral_free": raise HTTPException(409,"این طرح فعلاً در دسترس نیست")
    if plan.period == "yearly" and user.status != "active" and order.idempotency_key.startswith(("registration:", "onboarding:")):
        terms = quote(db, plan, bool(user.referred_by_advisor_id))
        if payload.expected_plan_name and payload.expected_plan_name != annual_name(last_day(terms["custom_expires_at"])):
            raise HTTPException(409, "تاریخ پایان اشتراک تغییر کرده است. تاریخ جدید را بررسی کنید.")
        if payload.expected_amount is not None and terms["amount"] != payload.expected_amount:
            raise HTTPException(409, "تعرفه تغییر کرده است. مبلغ جدید را بررسی کنید.")
        order.amount = terms["amount"]
        order.custom_expires_at = terms["custom_expires_at"]
    real_gateway=zarinpal_ready(db) or settings.env not in {"development", "test"}
    payment=create_zarinpal(db,order,user) if real_gateway else payment_provider.create(order.id,order.amount)
    if not real_gateway:order.provider_reference=payment["signature"]
    order.status="pending";db.commit();return ok({"order_id":order.id,**payment})


def activate_verified_order(db,order,reference=""):
    existing=db.scalar(select(Subscription).where(Subscription.order_id==order.id))
    if existing:return existing
    plan=db.get(SubscriptionPlan,order.plan_id);order.status="paid"
    if reference:order.provider_reference=reference
    current=db.scalar(select(Subscription).where(Subscription.user_id==order.user_id).order_by(Subscription.expires_at.desc()))
    current_end=current.expires_at if current else utcnow();current_end=current_end if current_end.tzinfo else current_end.replace(tzinfo=timezone.utc)
    expiry = purchase_expiry(order, plan, max(utcnow(), current_end))
    registered=db.get(User,order.user_id)
    sub=Subscription(user_id=order.user_id,plan_id=plan.id,order_id=order.id,starts_at=utcnow(),expires_at=expiry)
    if registered and registered.role=="student" and registered.status!="active":sub.status="pending_activation"
    db.add(sub);db.flush()
    if registered and registered.role=="student" and registered.status!="active":advance_student(db,registered)
    audit(db,order.user_id,"payment.verified","order",order.id,after={"subscription":sub.id,"provider":"zarinpal"})
    return sub


@router.get("/payments/zarinpal/callback")
def zarinpal_callback(order_id:str,Authority:str="",Status:str="",db:Session=Depends(get_db)):
    base=(integration_get(db,"public_url") or settings.frontend_origin).rstrip("/")
    order=db.get(Order,order_id)
    if not order or Status!="OK":return RedirectResponse(base+"/payment-result?status=failed")
    existing=db.scalar(select(Subscription).where(Subscription.order_id==order.id))
    if existing:return RedirectResponse(base+f"/payment-result?status=success&subscription_id={existing.id}")
    valid,ref_id=verify_zarinpal(db,order,Authority)
    if not valid:
        order.status="failed";db.commit();return RedirectResponse(base+"/payment-result?status=failed")
    sub=activate_verified_order(db,order,ref_id);db.commit()
    return RedirectResponse(base+f"/payment-result?status=success&ref_id={ref_id}&subscription_id={sub.id}")


@router.post("/payments/callback")
def payment_callback(payload: PaymentCallback, db: Session = Depends(get_db)):
    if zarinpal_ready(db):
        raise HTTPException(409,"تأیید پرداخت واقعی فقط از مسیر امن زرین‌پال انجام می‌شود")
    if settings.env not in {"development", "test"}:
        raise HTTPException(503,"درگاه زرین‌پال فعال نیست؛ پرداخت آزمایشی در سایت اصلی مجاز نیست")
    order = db.get(Order, payload.order_id)
    if not order:
        raise HTTPException(404, "سفارش یافت نشد")
    existing = db.scalar(select(Subscription).where(Subscription.order_id == order.id))
    if existing:
        registered_user = db.get(User, order.user_id)
        return ok({"order_id": order.id, "subscription_id": existing.id, "duplicate": True,
            "user_status": registered_user.status if registered_user else None})
    registered_user = db.get(User, order.user_id)
    if order.status not in {"pending", "failed"}:
        raise HTTPException(409, "این سفارش دیگر قابل پرداخت نیست")
    if registered_user and registered_user.role == "student" and registered_user.status != "active":
        profile = db.scalar(select(StudentProfile).where(StudentProfile.user_id == registered_user.id))
        if registered_user.onboarding_step != "payment" or not profile or profile.advisor_approval_status != "approved" or not approved_assignment(db, registered_user):
            raise HTTPException(409, "ابتدا مشاور باید درخواست ثبت‌نام را تأیید کند")
    if not payment_provider.verify(order.id, payload.success, payload.signature):
        order.status = "failed"
        db.commit()
        raise HTTPException(400, "تایید پرداخت ناموفق بود")
    plan = db.get(SubscriptionPlan, order.plan_id)
    order.status = "paid"
    current_sub = db.scalar(select(Subscription).where(Subscription.user_id == order.user_id).order_by(Subscription.expires_at.desc()))
    current_end = current_sub.expires_at if current_sub else utcnow()
    current_end = current_end if current_end.tzinfo else current_end.replace(tzinfo=timezone.utc)
    starts_from = max(utcnow(), current_end)
    target_expiry = purchase_expiry(order, plan, starts_from)
    sub = Subscription(user_id=order.user_id, plan_id=plan.id, order_id=order.id,
        starts_at=utcnow(), expires_at=target_expiry)
    registered_user = db.get(User, order.user_id)
    if registered_user and registered_user.role == "student" and registered_user.status != "active":
        sub.status = "pending_activation"
    db.add(sub)
    if registered_user and registered_user.role == "student" and registered_user.status != "active":
        db.flush()
        advance_student(db, registered_user)
    audit(db, order.user_id, "payment.verified", "order", order.id,
        after={"subscription": sub.id, "user_status": registered_user.status if registered_user else None})
    db.commit()
    return ok({"order_id": order.id, "subscription_id": sub.id, "status": sub.status,
        "user_status": registered_user.status if registered_user else None})


@router.post("/auth/presence")
def web_presence(user: User = Depends(current_account), db: Session = Depends(get_db)):
    # An atomic upsert keeps simultaneous tabs and different server workers in sync.
    if db.get_bind().dialect.name == "sqlite":
        from sqlalchemy.dialects.sqlite import insert
    else:
        from sqlalchemy.dialects.postgresql import insert
    now = utcnow()
    stmt = insert(WebPresence).values(user_id=user.id, seen_at=now)
    db.execute(stmt.on_conflict_do_update(
        index_elements=[WebPresence.user_id], set_={"seen_at": now},
        where=WebPresence.seen_at < now - timedelta(seconds=20)))
    data = {}
    if user.role in {"super_admin", "operations_admin"}:
        data["online_users"] = db.scalar(select(func.count()).select_from(WebPresence)
            .join(User, User.id == WebPresence.user_id)
            .where(WebPresence.seen_at > now - timedelta(seconds=90),
                   User.status.notin_(["deleted", "suspended"])))
    db.commit()
    return ok(data)


@router.get("/admin/dashboard")
def admin_dashboard(user: User = Depends(roles("support", "finance", "operations_admin", "super_admin", "content_editor")), db: Session = Depends(get_db)):
    counts = {
        "users": db.scalar(select(func.count(User.id))),
        "students": db.scalar(select(func.count(User.id)).where(User.role == "student")),
        "advisors": db.scalar(select(func.count(User.id)).where(User.role == "advisor")),
        "pending_advisors": db.scalar(select(func.count(AdvisorProfile.id)).where(AdvisorProfile.approval_status == "pending")),
        "pending_assignment": db.scalar(select(func.count(User.id)).where(User.role == "student", User.status == "pending_assignment")),
        "questions": db.scalar(select(func.count(Question.id))),
        "exams": db.scalar(select(func.count(Exam.id))),
        "orders": db.scalar(select(func.count(Order.id))),
        "paid_orders": db.scalar(select(func.count(Order.id)).where(Order.status == "paid")),
        "audits": db.scalar(select(func.count(AuditLog.id))),
    }
    return ok({"user": user_dict(user), "counts": counts,
        "service": {"status": "سالم", "database": "SQLite WAL", "jobs": "فعال"}})


@router.get("/admin/users")
def admin_users(user: User = Depends(roles("operations_admin", "super_admin")), db: Session = Depends(get_db)):
    items = db.scalars(select(User).where(or_(User.status != "deleted", ~expired(utcnow()))).order_by(User.created_at.desc()).limit(500)).all()
    return ok([admin_user_dict(item) | {"created_at": item.created_at} for item in items])


@router.patch("/admin/users/{user_id}/status")
def admin_update_user_status(user_id: str, payload: UserStatusUpdate,
                             user: User = Depends(roles("super_admin")), db: Session = Depends(get_db)):
    target = db.get(User, user_id)
    if not target:
        raise HTTPException(404, "کاربر یافت نشد")
    if target.phone == settings.bootstrap_admin_phone and payload.status != "active":
        raise HTTPException(403, "حساب مدیر اصلی قابل غیرفعال‌سازی نیست")
    if target.id == user.id and target.role == "super_admin" and payload.status != "active":
        raise HTTPException(409, "نمی‌توانید حساب مدیریتی فعلی خود را غیرفعال کنید")
    if target.status == "deleted":
        raise HTTPException(409, "برای فعال‌کردن حساب حذف‌شده از گزینه بازگردانی استفاده کنید")
    if target.role == "student" and target.status == "pending_payment" and payload.status == "active":
        raise HTTPException(409, "دانش‌آموز پیش از فعال‌سازی باید پرداخت را تکمیل کند")
    if target.role == "advisor" and payload.status == "active":
        profile = db.scalar(select(AdvisorProfile).where(AdvisorProfile.user_id == target.id))
        if not profile or profile.admin_approval_status != "approved":
            raise HTTPException(409, "مشاور را از بخش «مشاوران و تأیید» بررسی و تأیید کنید")
    before = target.status
    target.status = payload.status
    audit(db, user.id, "admin.user_status_updated", "user", target.id,
        before={"status": before}, after={"status": target.status})
    db.commit()
    return ok(user_dict(target))


@router.delete("/admin/users/{user_id}")
def admin_delete_user(user_id: str, user: User = Depends(roles("super_admin")), db: Session = Depends(get_db)):
    target = db.scalar(select(User).where(User.id == user_id).with_for_update())
    if not target or target.role not in {"student", "advisor", "expert", "super_admin"}:
        raise HTTPException(404, "حساب قابل حذف یافت نشد")
    if target.phone == settings.bootstrap_admin_phone or target.deleted_phone == settings.bootstrap_admin_phone:
        raise HTTPException(403, "حساب مدیر اصلی قابل حذف نیست")
    if target.id == user.id:
        raise HTTPException(409, "برای امنیت سامانه نمی‌توانید حساب مدیریتی فعلی خود را حذف کنید")
    if target.status == "deleted":
        raise HTTPException(409, "این حساب قبلاً حذف شده است")
    now = utcnow()
    target.deleted_phone = target.phone
    target.phone = "~" + target.id.replace("-", "")[:15]
    target.status_before_deletion = target.status
    target.status = "deleted"
    target.deleted_at = now
    target.restore_until = now + WINDOW
    for token in db.scalars(select(RefreshToken).where(
        RefreshToken.user_id == target.id, RefreshToken.revoked_at.is_(None))).all():
        token.revoked_at = now
    audit(db, user.id, "admin.user_deleted", "user", target.id,
        before={"status": target.status_before_deletion}, after={"status": "deleted", "restore_until": target.restore_until.isoformat()})
    db.commit()
    return ok(admin_user_dict(target))


@router.post("/admin/users/{user_id}/restore")
def admin_restore_user(user_id: str, user: User = Depends(roles("super_admin")), db: Session = Depends(get_db)):
    target = db.scalar(select(User).where(User.id == user_id).with_for_update())
    if not target or target.role not in {"student", "advisor", "expert", "super_admin"} or target.status != "deleted":
        raise HTTPException(404, "حساب حذف‌شده یافت نشد")
    deadline = deletion_deadline(target)
    if not deadline or deadline <= utcnow():
        raise HTTPException(410, "مهلت ۲۴ ساعته بازگردانی این حساب تمام شده است")
    if not target.deleted_phone:
        raise HTTPException(409, "شماره اصلی حساب برای بازگردانی موجود نیست")
    duplicate = db.scalar(select(User.id).where(User.phone == target.deleted_phone, User.id != target.id))
    if duplicate:
        raise HTTPException(409, "با این شماره حساب تازه‌ای ثبت شده و بازگردانی حساب قبلی ممکن نیست")
    restored_phone = target.deleted_phone
    target.phone = restored_phone
    target.status = target.status_before_deletion or "active"
    target.deleted_phone = None
    target.deleted_at = None
    target.restore_until = None
    target.status_before_deletion = None
    audit(db, user.id, "admin.user_restored", "user", target.id, after={"status": target.status})
    db.commit()
    return ok(admin_user_dict(target))


def admin_student_data(db: Session, student: User):
    profile = db.scalar(select(StudentProfile).where(StudentProfile.user_id == student.id))
    assignment = db.scalar(select(AdvisorAssignment).where(
        AdvisorAssignment.student_id == student.id, AdvisorAssignment.active.is_(True)))
    advisor = db.get(User, assignment.advisor_id) if assignment else None
    subscription = db.scalar(select(Subscription).where(
        Subscription.user_id == student.id, Subscription.status == "active").order_by(Subscription.created_at.desc()))
    subscription_plan = db.get(SubscriptionPlan, subscription.plan_id) if subscription else None
    return user_dict(student) | {
        "created_at": student.created_at,
        "profile": student_profile_dict(profile),
        "advisor": user_dict(advisor) if advisor else None,
        "subscription": {"id": subscription.id, "plan_name": order_name(subscription_plan, None, subscription.expires_at),
            "expires_at": subscription.expires_at, "status": subscription.status} if subscription and subscription_plan else None,
    }


@router.get("/admin/students")
def admin_students(user: User = Depends(roles("operations_admin", "super_admin")), db: Session = Depends(get_db)):
    students = db.scalars(select(User).where(User.role == "student", User.status != "deleted").order_by(User.created_at.desc())).all()
    return ok([admin_student_data(db, item) for item in students])


@router.get("/admin/students/{student_id}")
def admin_student(student_id: str, user: User = Depends(roles("operations_admin", "super_admin")),
                  db: Session = Depends(get_db)):
    student = db.get(User, student_id)
    if not student or student.role != "student":
        raise HTTPException(404, "دانش‌آموز یافت نشد")
    return ok(admin_student_data(db, student) | {"report": report_data(db, student.id)})


@router.get("/admin/advisors")
def admin_advisors(user: User = Depends(roles("operations_admin", "super_admin")), db: Session = Depends(get_db)):
    advisors = db.scalars(select(User).where(User.role == "advisor", User.status != "deleted").order_by(User.created_at.desc())).all()
    advisor_ids = [item.id for item in advisors]
    profiles = {profile.user_id: profile for profile in db.scalars(select(AdvisorProfile).options(
        defer(AdvisorProfile.documents_json)).where(
        AdvisorProfile.user_id.in_(advisor_ids))).all()} if advisor_ids else {}
    counts = dict(db.execute(select(AdvisorAssignment.advisor_id, func.count(AdvisorAssignment.id)).where(
        AdvisorAssignment.advisor_id.in_(advisor_ids), AdvisorAssignment.active.is_(True)
    ).group_by(AdvisorAssignment.advisor_id)).all()) if advisor_ids else {}
    return ok([user_dict(item) | {"created_at": item.created_at,
        "profile": advisor_profile_dict(db, profiles.get(item.id), assigned_count=counts.get(item.id, 0))}
        for item in advisors])


@router.get("/admin/advisors/{advisor_id}")
def admin_advisor(advisor_id: str, user: User = Depends(roles("operations_admin", "super_admin")),
                  db: Session = Depends(get_db)):
    advisor = db.get(User, advisor_id)
    if not advisor or advisor.role != "advisor":
        raise HTTPException(404, "مشاور یافت نشد")
    profile = db.scalar(select(AdvisorProfile).where(AdvisorProfile.user_id == advisor.id))
    assignments = db.scalars(select(AdvisorAssignment).where(
        AdvisorAssignment.advisor_id == advisor.id, AdvisorAssignment.active.is_(True))).all()
    students = [db.get(User, item.student_id) for item in assignments]
    return ok(user_dict(advisor) | {"profile": advisor_profile_dict(db, profile, include_documents=True),
        "students": [user_dict(item) for item in students if item]})


@router.patch("/admin/students/{student_id}/profile")
def admin_update_student_profile(student_id: str, payload: dict,
        user: User = Depends(roles("operations_admin", "super_admin")), db: Session = Depends(get_db)):
    student = db.get(User, student_id)
    if not student or student.role != "student":
        raise HTTPException(404, "دانش‌آموز یافت نشد")
    profile = db.scalar(select(StudentProfile).where(StudentProfile.user_id == student.id))
    if not profile:
        raise HTTPException(404, "پرونده دانش‌آموز یافت نشد")
    before = {"full_name": student.full_name, "phone": student.phone, **student_profile_dict(profile)}
    before["renewal_billing_mode"] = student.effective_renewal_billing_mode
    if "renewal_billing_mode" in payload:
        mode = payload["renewal_billing_mode"]
        if mode not in ("full", "site_only"):
            raise HTTPException(422, "نوع محاسبه هزینه معتبر نیست")
        if mode != student.effective_renewal_billing_mode:
            student.renewal_billing_mode = mode
    user_fields = {"full_name": (student, "full_name"), "phone": (student, "phone")}
    if "status" in payload:
        if payload["status"] not in {"active", "suspended", "pending_approval", "pending_assignment"}:
            raise HTTPException(422, "وضعیت حساب معتبر نیست")
        student.status = payload["status"]
    profile_fields = {"education_level", "grade", "major", "school", "goal", "national_code", "birth_date",
        "parent_name", "parent_phone", "address", "average_grade7", "average_grade8", "average_grade9",
        "average_grade10", "average_grade11", "average_grade12", "strengths", "weaknesses", "registration_review_status",
        "registration_review_note", "advisor_approval_status", "admin_approval_status", "approval_note"}
    for key, (obj, attr) in user_fields.items():
        if key in payload:
            value = str(payload[key]).strip()
            if key == "phone" and (not re.fullmatch(r"09\d{9}", value) or db.scalar(select(User.id).where(User.phone == value, User.id != student.id))):
                raise HTTPException(422, "شماره موبایل معتبر یا یکتا نیست")
            setattr(obj, attr, value)
    for key in profile_fields & payload.keys():
        value = payload[key]
        if key.startswith("average_grade"):
            try: value = None if value in (None, "") else float(value)
            except (TypeError, ValueError): raise HTTPException(422, "معدل باید عددی باشد")
            if value is not None and not 0 <= value <= 20: raise HTTPException(422, "معدل باید بین صفر تا ۲۰ باشد")
        setattr(profile, key, value)
    if "school_schedule" in payload: profile.school_schedule_json = json.dumps(payload["school_schedule"], ensure_ascii=False)
    if "extra_classes" in payload: profile.extra_classes_json = json.dumps(payload["extra_classes"], ensure_ascii=False)
    after = {"full_name": student.full_name, "phone": student.phone, **student_profile_dict(profile)}
    after["renewal_billing_mode"] = student.effective_renewal_billing_mode
    audit(db, user.id, "admin.student_profile_updated", "student_profile", profile.id, before=before, after=after)
    db.commit()
    return ok(admin_student_data(db, student))


@router.patch("/admin/advisors/{advisor_id}/profile")
def admin_update_advisor_profile(advisor_id: str, payload: dict,
        user: User = Depends(roles("operations_admin", "super_admin")), db: Session = Depends(get_db)):
    advisor = db.get(User, advisor_id)
    profile = db.scalar(select(AdvisorProfile).where(AdvisorProfile.user_id == advisor_id))
    if not advisor or advisor.role != "advisor" or not profile:
        raise HTTPException(404, "پرونده مشاور یافت نشد")
    before = {"full_name": advisor.full_name, "phone": advisor.phone, **advisor_profile_dict(db, profile)}
    for key in ("full_name", "phone"):
        if key in payload:
            value = str(payload[key]).strip()
            if key == "phone" and (not re.fullmatch(r"09\d{9}", value) or db.scalar(select(User.id).where(User.phone == value, User.id != advisor.id))):
                raise HTTPException(422, "شماره موبایل معتبر یا یکتا نیست")
            setattr(advisor, key, value)
    if "status" in payload:
        if payload["status"] not in {"active", "suspended", "pending_approval", "pending_assignment"}:
            raise HTTPException(422, "وضعیت حساب معتبر نیست")
        advisor.status = payload["status"]
    allowed = {"national_code", "birth_date", "address", "education_degree", "education_field", "experience_years",
        "education_level", "work_levels", "bio", "support_capacity", "academic_year", "approval_status",
        "lead_approval_status", "admin_approval_status", "review_note"}
    for key in allowed & payload.keys():
        value = payload[key]
        if key == "work_levels":
            if not isinstance(value, list) or any(v not in {"lower_secondary", "upper_secondary"} for v in value):
                raise HTTPException(422, "مقاطع تحصیلی معتبر نیست")
            profile.work_levels_json = json.dumps(value, ensure_ascii=False)
            profile.education_level = value[0] if value else "upper_secondary"
        elif key in {"experience_years", "support_capacity"}:
            try: value = int(value)
            except (TypeError, ValueError): raise HTTPException(422, "مقدار ظرفیت یا سابقه معتبر نیست")
            if value < 0: raise HTTPException(422, "مقدار نمی‌تواند منفی باشد")
            setattr(profile, key, value)
        else:
            setattr(profile, key, str(value).strip() if value is not None else "")
    after = {"full_name": advisor.full_name, "phone": advisor.phone, **advisor_profile_dict(db, profile)}
    audit(db, user.id, "admin.advisor_profile_updated", "advisor_profile", profile.id, before=before, after=after)
    db.commit()
    return ok(user_dict(advisor) | {"profile": advisor_profile_dict(db, profile, include_documents=True)})


@router.patch("/admin/settings/display-name")
def admin_update_display_name(payload: dict, user: User = Depends(roles("operations_admin", "super_admin")), db: Session = Depends(get_db)):
    name = str(payload.get("full_name", "")).strip()
    if not name or len(name) > 120:
        raise HTTPException(422, "نام مدیر باید بین ۱ تا ۱۲۰ نویسه باشد")
    before = {"full_name": user.full_name}
    user.full_name = name
    audit(db, user.id, "admin.display_name_updated", "user", user.id, before=before, after={"full_name": name})
    db.commit()
    return ok(user_dict(user))


@router.patch("/admin/advisors/{advisor_id}/review")
def admin_review_advisor(advisor_id: str, payload: AdvisorReview,
                         user: User = Depends(roles("super_admin")),
                         db: Session = Depends(get_db)):
    advisor = db.get(User, advisor_id)
    profile = db.scalar(select(AdvisorProfile).where(AdvisorProfile.user_id == advisor_id))
    if not advisor or advisor.role != "advisor" or not profile:
        raise HTTPException(404, "پرونده مشاور یافت نشد")
    if payload.status == "rejected" and not payload.note.strip():
        raise HTTPException(422, "برای رد پرونده وارد کردن دلیل الزامی است")
    if advisor.status != "active" and advisor.onboarding_step not in {"manager_review", "lead_review"}:
        raise HTTPException(409, "پرونده مشاور هنوز برای تأیید مدیر ارسال نشده است")
    before = profile.approval_status
    profile.admin_approval_status = payload.status
    profile.review_note = payload.note
    profile.reviewed_by = user.id
    profile.reviewed_at = utcnow()
    profile.admin_reviewed_by = user.id
    profile.admin_reviewed_at = utcnow()
    if payload.status == "rejected":
        profile.approval_status = "rejected"
        advisor.status = "pending_approval"
        advisor.onboarding_step = "rejected"
    else:
        profile.approval_status = "approved"
        advisor.status = "active"
        advisor.onboarding_step = "completed"
    audit(db, user.id, "admin.advisor_reviewed", "advisor_profile", profile.id,
        before={"status": before}, after={"status": payload.status}, reason=payload.note)
    db.commit()
    return ok(user_dict(advisor) | {"profile": advisor_profile_dict(db, profile)})


@router.post("/admin/students/{student_id}/assign-advisor")
def admin_assign_advisor(student_id: str, payload: AdvisorAssign,
                         user: User = Depends(roles("operations_admin", "super_admin")),
                         db: Session = Depends(get_db)):
    student = db.get(User, student_id)
    advisor = db.get(User, payload.advisor_id)
    advisor_profile, _, remaining = advisor_capacity(db, payload.advisor_id)
    if not student or student.role != "student":
        raise HTTPException(404, "دانش‌آموز یافت نشد")
    if not advisor or advisor.role != "advisor" or advisor.status != "active" or not advisor_profile or advisor_profile.approval_status != "approved":
        raise HTTPException(404, "مشاور تأییدشده یافت نشد")
    student_profile = db.scalar(select(StudentProfile).where(StudentProfile.user_id == student.id))
    if not student_profile or student_profile.education_level not in advisor_levels(advisor_profile):
        raise HTTPException(409, "مشاور و دانش‌آموز باید متعلق به یک مقطع باشند")
    if student.status != "active":
        if student.onboarding_step not in {"advisor_assignment", "advisor_confirmation", "selection", "dual_approval"}:
            raise HTTPException(409, "دانش‌آموز در مرحله انتخاب مشاور نیست")
        if db.scalar(select(AdvisorAssignment).where(AdvisorAssignment.student_id == student.id, AdvisorAssignment.advisor_id == advisor.id, AdvisorAssignment.approval_status == "rejected")):
            raise HTTPException(409, "لطفاً مشاور دیگری انتخاب کنید")
        if remaining <= 0:
            raise HTTPException(409, "ظرفیت مشاور تکمیل است")
        if not latest_order(db, student.id):
            raise HTTPException(409, "ابتدا دانش‌آموز باید طرح ثبت‌نام را انتخاب کند")
        reset_student_reviews(db, student, student_profile)
        student_profile.advisor_selection_mode = "admin"
        request_advisor(db, student, student_profile, advisor.id, source="admin")
        db.commit()
        return ok({"student": user_dict(student), "advisor": user_dict(advisor)})
    current = db.scalar(select(AdvisorAssignment).where(
        AdvisorAssignment.student_id == student.id, AdvisorAssignment.active.is_(True)))
    if (not current or current.advisor_id != advisor.id) and remaining <= 0:
        raise HTTPException(409, "ظرفیت مشاور تکمیل شده است")
    assignments = db.scalars(select(AdvisorAssignment).where(AdvisorAssignment.student_id == student.id)).all()
    for item in assignments:
        item.active = False
    target = next((item for item in assignments if item.advisor_id == advisor.id), None)
    if target:
        target.active = True
        target.approval_status = "approved"
        target.assignment_source = "admin"
        target.assigned_by = user.id
        target.decided_at = utcnow()
    else:
        db.add(AdvisorAssignment(advisor_id=advisor.id, student_id=student.id, active=True,
            approval_status="approved", assignment_source="admin", assigned_by=user.id, decided_at=utcnow()))
    profile = db.scalar(select(StudentProfile).where(StudentProfile.user_id == student.id))
    if profile:
        profile.preferred_advisor_id = advisor.id
        profile.advisor_selection_mode = "admin"
    if profile:
        profile.advisor_approval_status = "approved"
        profile.advisor_reviewed_by = user.id
        profile.advisor_reviewed_at = utcnow()
        finalize_student_registration(db, student, profile)
    audit(db, user.id, "admin.advisor_assigned", "user", student.id,
        after={"advisor_id": advisor.id})
    db.commit()
    return ok({"student": user_dict(student), "advisor": user_dict(advisor)})


@router.get("/admin/finance")
def admin_finance(user: User = Depends(roles("finance", "operations_admin", "super_admin")),
                  db: Session = Depends(get_db)):
    plans = db.scalars(select(SubscriptionPlan).order_by(SubscriptionPlan.price)).all()
    orders = db.scalars(select(Order).order_by(Order.created_at.desc()).limit(300)).all()
    users = {item.id: item for item in db.scalars(select(User).where(
        User.id.in_([order.user_id for order in orders]))).all()} if orders else {}
    return ok({
        "plans": [{"id": item.id, "name": item.name, "period": item.period, "price": item.price, "referral_price": item.referral_price,
            "annual_rates": rates(db, item), "fixed_end_label": persian_date(academic_end(today())) if item.period == "yearly" else None,
            "active": item.active, "duration_days": item.duration_days, "features": json_value(item.features_json, [])} for item in plans],
        "orders": [{"id": item.id, "user_id": item.user_id,
            "user_name": users[item.user_id].full_name if item.user_id in users else "—",
            "amount": item.amount, "status": item.status, "created_at": item.created_at} for item in orders],
    })


@router.get("/admin/audits")
def audit_logs(user: User = Depends(roles("operations_admin", "super_admin")), db: Session = Depends(get_db)):
    items = db.scalars(select(AuditLog).order_by(AuditLog.created_at.desc()).limit(100)).all()
    return ok([{"id": x.id, "actor_id": x.actor_id, "action": x.action, "resource_type": x.resource_type, "resource_id": x.resource_id, "reason": x.reason, "created_at": x.created_at} for x in items])


STAFF_ROLES = {"secretary", "expert"}
OTP_ONLY_ROLES = STAFF_ROLES | {"super_admin", "operations_admin"}


@router.post("/auth/staff-login")
def staff_login(payload: StaffOTPVerify, response: Response, db: Session = Depends(get_db)):
    verify_sms_otp(db, payload.phone, payload.code, "staff")
    user = db.scalar(select(User).where(User.phone == payload.phone))
    if not user or user.role not in OTP_ONLY_ROLES:
        raise HTTPException(403, "این شماره به عنوان مدیر، کارشناس یا منشی ثبت نشده است")
    if user.status != "active":
        raise HTTPException(403, "دسترسی این حساب توسط مدیر بسته شده است")
    csrf = issue_session(response, user, db)
    audit(db, user.id, "auth.staff_otp_login", "user", user.id)
    db.commit()
    return ok({"user": user_dict(user) | subscription_state(db, user), "csrf_token": csrf})


@router.get("/admin/staff")
def admin_staff(user: User = Depends(roles("super_admin")), db: Session = Depends(get_db)):
    items = db.scalars(select(User).where(
        User.role.in_(STAFF_ROLES | {"super_admin"}), User.status != "deleted"
    ).order_by(User.created_at.desc())).all()
    return ok([user_dict(item) | {"created_at": item.created_at} for item in items])


@router.post("/admin/staff")
def admin_create_staff(payload: StaffCreate, user: User = Depends(roles("super_admin")), db: Session = Depends(get_db)):
    if db.scalar(select(User).where(User.phone == payload.phone)):
        raise HTTPException(409, "این شماره موبایل قبلاً ثبت شده است")
    staff = User(phone=payload.phone, full_name=payload.full_name, role=payload.role,
        status="active", onboarding_step="completed")
    db.add(staff); db.flush()
    audit(db, user.id, "admin.staff_created", "user", staff.id, after={"role": staff.role})
    db.commit()
    return ok(user_dict(staff))


@router.get("/admin/staff-access")
def admin_staff_access(user: User = Depends(roles("super_admin")), db: Session = Depends(get_db)):
    return ok({"areas": ACCESS_AREAS, "matrix": access_matrix(db)})


@router.put("/admin/staff-access")
def admin_update_staff_access(payload: StaffAccessUpdate, user: User = Depends(roles("super_admin")),
                              db: Session = Depends(get_db)):
    matrix = save_access_matrix(db, payload.matrix, user.id)
    audit(db, user.id, "admin.staff_access_updated", "site_setting", "staff_access_matrix", after=matrix)
    db.commit()
    return ok({"areas": ACCESS_AREAS, "matrix": matrix})


@router.get("/admin/experts/{expert_id}/advisors")
def admin_expert_advisors(expert_id: str, user: User = Depends(roles("super_admin")),
                          db: Session = Depends(get_db)):
    expert = db.get(User, expert_id)
    if not expert or expert.role not in STAFF_ROLES:
        raise HTTPException(404, "کارشناس یا منشی یافت نشد")
    selected = expert_advisor_ids(db, expert.id)
    advisors = db.scalars(select(User).where(User.role == "advisor").order_by(User.full_name)).all()
    return ok({"expert": user_dict(expert), "selected_ids": list(selected), "advisors": [user_dict(item) for item in advisors]})


@router.put("/admin/experts/{expert_id}/advisors")
def admin_update_expert_advisors(expert_id: str, payload: ExpertAdvisorUpdate,
                                 user: User = Depends(roles("super_admin")),
                                 db: Session = Depends(get_db)):
    expert = db.get(User, expert_id)
    if not expert or expert.role not in STAFF_ROLES:
        raise HTTPException(404, "کارشناس یا منشی یافت نشد")
    selected = save_expert_advisors(db, expert.id, payload.advisor_ids, user.id)
    audit(db, user.id, f"admin.{expert.role}_advisors_updated", "user", expert.id, after={"advisor_ids": selected})
    db.commit()
    return ok({"expert_id": expert.id, "advisor_ids": selected})


@router.get("/management/access")
def management_access(user: User = Depends(roles("secretary", "expert", "super_admin")),
                      db: Session = Depends(get_db)):
    role = "expert" if user.role == "expert" else user.role
    levels = {area: ("edit" if user.role == "super_admin" else access_matrix(db).get(role, {}).get(area, "none"))
              for area in ACCESS_AREAS}
    return ok({"areas": ACCESS_AREAS, "levels": levels})


@router.get("/management/contacts")
def management_contacts(user: User = Depends(roles("secretary", "expert", "super_admin")), db: Session = Depends(get_db)):
    require_access(db, user, "messages", edit=True)
    if user.role == "super_admin":
        items = db.scalars(select(User).where(User.id != user.id, User.status == "active").order_by(User.full_name)).all()
    elif user.role == "secretary":
        items = db.scalars(select(User).where(User.role.in_(["advisor", "super_admin"]), User.status == "active").order_by(User.full_name)).all()
    else:
        advisor_ids = expert_advisor_ids(db, user.id)
        student_ids = db.scalars(select(AdvisorAssignment.student_id).where(
            AdvisorAssignment.advisor_id.in_(advisor_ids), AdvisorAssignment.active.is_(True))).all() if advisor_ids else []
        items = db.scalars(select(User).where(
            or_(User.id.in_(advisor_ids), User.id.in_(student_ids), User.role == "super_admin"),
            User.status == "active").order_by(User.full_name)).all()
    return ok([user_dict(item) for item in items])


@router.get("/management/conversations")
def management_conversations(user: User = Depends(roles("secretary", "expert", "super_admin")), db: Session = Depends(get_db)):
    require_access(db, user, "chats")
    assignments = db.scalars(select(AdvisorAssignment).where(AdvisorAssignment.active.is_(True))).all()
    rows = []
    for assignment in assignments:
        student, advisor = db.get(User, assignment.student_id), db.get(User, assignment.advisor_id)
        if not student or not advisor or not can_view_student(db, user, student.id):
            continue
        last = db.scalar(select(Message).where(or_(
            (Message.sender_id == student.id) & (Message.recipient_id == advisor.id),
            (Message.sender_id == advisor.id) & (Message.recipient_id == student.id))).order_by(Message.created_at.desc()))
        rows.append({"student": user_dict(student), "advisor": user_dict(advisor),
            "last_message": last.body if last else None, "last_message_at": last.created_at if last else None})
    return ok(rows)


@router.get("/management/messages")
def management_messages(first_id: str, second_id: str,
                        user: User = Depends(roles("secretary", "expert", "super_admin")),
                        db: Session = Depends(get_db)):
    require_access(db, user, "chats")
    first, second = db.get(User, first_id), db.get(User, second_id)
    if not first or not second:
        raise HTTPException(404, "کاربر یافت نشد")
    student = first if first.role == "student" else second if second.role == "student" else None
    if user.role != "super_admin" and (not student or not can_view_student(db, user, student.id)):
        raise HTTPException(403, "مشاهده این گفت‌وگو مجاز نیست")
    items = db.scalars(select(Message).where(or_(
        (Message.sender_id == first.id) & (Message.recipient_id == second.id),
        (Message.sender_id == second.id) & (Message.recipient_id == first.id)),
        Message.internal_note.is_(False)).order_by(Message.created_at)).all()
    return ok([{"id": item.id, "sender_id": item.sender_id, "recipient_id": item.recipient_id,
        "body": item.body, "created_at": item.created_at, "read_at": item.read_at} for item in items])


@router.get("/management/advisors")
def management_advisors(user: User = Depends(roles("secretary", "expert", "super_admin")), db: Session = Depends(get_db)):
    require_access(db, user, "advisors")
    if user.role == "secretary":
        rows = db.execute(select(User.id, User.full_name).where(
            User.role == "advisor", User.status == "active",
            User.id.in_(expert_advisor_ids(db, user.id))).order_by(User.full_name))
        return ok([dict(row) for row in rows.mappings()])
    stmt = select(AdvisorProfile).order_by(AdvisorProfile.created_at.desc())
    profiles = db.scalars(stmt).all()
    if user.role == "expert":
        selected = expert_advisor_ids(db, user.id)
        profiles = [profile for profile in profiles if profile.user_id in selected]
    rows = []
    for profile in profiles:
        advisor = db.get(User, profile.user_id)
        if advisor and advisor.status == "active":
            rows.append(user_dict(advisor) | {"profile": advisor_profile_dict(db, profile, include_documents=True)})
    return ok(rows)


@router.get("/advisors/assignment-requests")
def advisor_assignment_requests(user: User = Depends(roles("advisor")), db: Session = Depends(get_db)):
    assignments = db.scalars(select(AdvisorAssignment).where(
        AdvisorAssignment.advisor_id == user.id, AdvisorAssignment.approval_status == "pending").order_by(AdvisorAssignment.created_at)).all()
    rows = []
    for assignment in assignments:
        student = db.get(User, assignment.student_id)
        profile = db.scalar(select(StudentProfile).where(StudentProfile.user_id == assignment.student_id))
        if student and student.status != "deleted":
            rows.append({"id": assignment.id, "student": user_dict(student), "profile": advisor_student_profile_dict(profile),
                "created_at": assignment.created_at})
    return ok(rows)


@router.patch("/advisors/assignment-requests/{assignment_id}")
def advisor_assignment_decision(assignment_id: str, payload: AssignmentDecision,
                                user: User = Depends(roles("advisor")), db: Session = Depends(get_db)):
    assignment = db.get(AdvisorAssignment, assignment_id)
    if not assignment or assignment.advisor_id != user.id or assignment.approval_status != "pending":
        raise HTTPException(404, "درخواست تخصیص یافت نشد")
    student = db.get(User, assignment.student_id)
    if student.status != "active" and student.onboarding_step not in {"advisor_confirmation", "advisor_assignment", "dual_approval"}:
        raise HTTPException(409, "دانش‌آموز در حال ویرایش درخواست است")
    if payload.decision == "approved":
        _, _, remaining = advisor_capacity(db, user.id)
        if remaining <= 0:
            raise HTTPException(409, "ظرفیت پذیرش شما تکمیل است")
        for current in db.scalars(select(AdvisorAssignment).where(AdvisorAssignment.student_id == assignment.student_id, AdvisorAssignment.active.is_(True))).all():
            current.active = False
        assignment.active = True
        assignment.approval_status = "approved"
        profile = db.scalar(select(StudentProfile).where(StudentProfile.user_id == student.id))
        if profile:
            profile.advisor_approval_status = "approved"
            profile.advisor_reviewed_by = user.id
            profile.advisor_reviewed_at = utcnow()
            finalize_student_registration(db, student, profile)
    else:
        assignment.active = False
        assignment.approval_status = "rejected"
        profile = db.scalar(select(StudentProfile).where(StudentProfile.user_id == student.id))
        if profile:
            profile.advisor_approval_status = "rejected"
            profile.approval_note = payload.note
        student.status = "onboarding_selection"
        student.onboarding_step = "selection"
    assignment.decided_at = utcnow()
    audit(db, user.id, "advisor.assignment_decided", "advisor_assignment", assignment.id,
        after={"decision": payload.decision}, reason=payload.note)
    db.commit()
    return ok({"assignment_id": assignment.id, "decision": payload.decision, "student": user_dict(student)})


@router.get("/management/students")
def management_students(user: User = Depends(roles("secretary", "expert", "super_admin")), db: Session = Depends(get_db)):
    require_access(db, user, "students")
    if user.role == "secretary":
        require_access(db, user, "advisors")
        rows = db.execute(select(User.id, User.full_name, AdvisorAssignment.advisor_id)
            .join(AdvisorAssignment, AdvisorAssignment.student_id == User.id)
            .where(User.role == "student", User.status != "deleted", AdvisorAssignment.active.is_(True),
                   AdvisorAssignment.approval_status == "approved",
                   AdvisorAssignment.advisor_id.in_(expert_advisor_ids(db, user.id))).order_by(User.full_name))
        return ok([dict(row) for row in rows.mappings()])
    students = db.scalars(select(User).where(User.role == "student", User.status != "deleted").order_by(User.full_name)).all()
    rows = []
    for student in students:
        if user.role == "expert" and not can_view_student(db, user, student.id):
            continue
        profile = db.scalar(select(StudentProfile).where(StudentProfile.user_id == student.id))
        assignment = db.scalar(select(AdvisorAssignment).where(AdvisorAssignment.student_id == student.id, AdvisorAssignment.active.is_(True)))
        advisor = db.get(User, assignment.advisor_id) if assignment else None
        rows.append(user_dict(student) | {"profile": advisor_student_profile_dict(profile), "advisor": user_dict(advisor) if advisor else None})
    return ok(rows)


@router.patch("/management/students/{student_id}/review")
def review_student_registration(student_id: str, payload: AdvisorReview,
                                user: User = Depends(roles("secretary", "expert", "super_admin")),
                                db: Session = Depends(get_db)):
    require_access(db, user, "students", edit=True)
    student = db.get(User, student_id)
    profile = db.scalar(select(StudentProfile).where(StudentProfile.user_id == student_id))
    if not student or student.role != "student" or not profile:
        raise HTTPException(404, "پرونده دانش‌آموز یافت نشد")
    if user.role != "super_admin" and not can_view_student(db, user, student_id):
        raise HTTPException(403, "این دانش‌آموز متعلق به مقطع شما نیست")
    if payload.status == "rejected" and not payload.note.strip():
        raise HTTPException(422, "برای رد اطلاعات وارد کردن دلیل الزامی است")
    before = {"status": profile.registration_review_status, "step": student.onboarding_step}
    profile.registration_review_status = payload.status
    profile.registration_review_note = payload.note.strip()
    profile.registration_reviewed_by = user.id
    profile.registration_reviewed_at = utcnow()
    if payload.status == "rejected":
        if student.onboarding_step != "profile_correction":
            profile.correction_return_step = student.onboarding_step or "selection"
        student.status = "onboarding_profile"
        student.onboarding_step = "profile_correction"
    audit(db, user.id, "management.student_registration_reviewed", "student_profile", profile.id,
        before=before, after={"status": payload.status, "step": student.onboarding_step}, reason=payload.note)
    db.commit()
    return ok(user_dict(student) | {"profile": student_profile_dict(profile)})

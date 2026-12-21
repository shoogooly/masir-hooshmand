import json
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session, defer

from app.ai_models import AIAnalysis
from app.ai_service import unread_analyses
from app.core.security import current_account, current_user, roles
from app.api.onboarding_flow import ensure_editable
from app.db.session import get_db
from app.models import AdvisorAssignment, AdvisorProfile, AssignedExam, AssignedExamSheet, Exam, ExamSession, Message, Notification, Order, SiteSetting, Subscription, SubscriptionPlan, User, WeeklyPlan, utcnow
from app.schemas import AdvisorReferralCreate, FreeSubscriptionCreate, SubscriptionPlanUpdate, TermsAccept, TermsUpdate
from app.services import audit

router = APIRouter()


def ok(data=None):
    return {"success": True, "data": data, "meta": {}}


def advisor_capacity(db: Session, advisor_id: str):
    profile = db.scalar(select(AdvisorProfile).options(defer(AdvisorProfile.documents_json)).where(
        AdvisorProfile.user_id == advisor_id))
    assigned = db.scalar(select(func.count(AdvisorAssignment.id)).where(
        AdvisorAssignment.advisor_id == advisor_id, AdvisorAssignment.active.is_(True))) or 0
    capacity = profile.support_capacity if profile else 0
    return profile, assigned, max(capacity - assigned, 0)

def notify(db: Session, user_id: str, kind: str, title: str, body: str = "", link: str = "", actor_id: str | None = None, related_id: str | None = None):
    db.add(Notification(user_id=user_id, actor_id=actor_id, kind=kind, title=title, body=body, link=link, related_id=related_id))


def sync_expired_plans(db: Session, user: User):
    if user.role not in {"advisor", "super_admin"}:
        return
    now = utcnow()
    cutoff = now - timedelta(days=7)
    stmt = select(WeeklyPlan).where(
        WeeklyPlan.status == "published",
        WeeklyPlan.advisor_expiry_notified_at.is_(None),
        or_(WeeklyPlan.ends_at <= now,
            and_(WeeklyPlan.ends_at.is_(None), func.coalesce(WeeklyPlan.published_at, WeeklyPlan.created_at) <= cutoff)),
    )
    if user.role == "advisor":
        stmt = stmt.where(WeeklyPlan.advisor_id == user.id)
    changed = False
    expired = db.scalars(stmt).all()
    student_names = dict(db.execute(select(User.id, User.full_name).where(
        User.id.in_({plan.student_id for plan in expired}))).all()) if expired else {}
    for plan in expired:
        end = plan.ends_at or ((plan.published_at or plan.created_at) + timedelta(days=7))
        end = end if end.tzinfo else end.replace(tzinfo=timezone.utc)
        if end <= now:
            notify(db, plan.advisor_id, "plan_expired", "برنامه دانش‌آموز تمام شد", f"برنامه {student_names.get(plan.student_id, 'دانش‌آموز')} تمام شده و نیازمند برنامه جدید است.", f"/app/advisor/students/{plan.student_id}/plan", related_id=plan.id)
            plan.advisor_expiry_notified_at = now
            changed = True
    if changed:
        db.commit()


@router.get("/notifications/summary")
def notification_summary(user: User = Depends(current_user), db: Session = Depends(get_db)):
    sync_expired_plans(db, user)
    by_sender = dict(db.execute(select(Message.sender_id, func.count(Message.id)).where(
        Message.recipient_id == user.id, Message.read_at.is_(None), Message.internal_note.is_(False)
    ).group_by(Message.sender_id)).all())
    unread_notes = db.scalar(select(func.count(Notification.id)).where(Notification.user_id == user.id, Notification.read_at.is_(None))) or 0
    latest_student_plan = db.scalar(select(WeeklyPlan).where(WeeklyPlan.student_id == user.id, WeeklyPlan.status == "published").order_by(WeeklyPlan.published_at.desc())) if user.role == "student" else None
    unseen_exams = db.scalar(select(func.count(Notification.id)).where(
        Notification.user_id == user.id, Notification.kind == "exam_assigned", Notification.read_at.is_(None))) or 0
    if user.role == "student":
        unanswered_assigned = db.scalar(select(func.count(AssignedExam.id)).outerjoin(
            AssignedExamSheet, AssignedExamSheet.exam_id == AssignedExam.id).where(
            AssignedExam.student_id == user.id,
            AssignedExam.answer_uploaded_at.is_(None),
            AssignedExamSheet.submitted_at.is_(None))) or 0
        completed_exam_ids = set(db.scalars(select(ExamSession.exam_id).where(
            ExamSession.student_id == user.id, ExamSession.status == "submitted")).all())
        available_exams = db.scalars(select(Exam).where(Exam.status == "published")).all()
        unanswered_online = sum(1 for exam in available_exams if exam.id not in completed_exam_ids
            and (not (audience := json.loads(exam.audience_json or "[]")) or user.id in audience))
        unseen_exams = unanswered_assigned + unanswered_online
    unseen = 1 if latest_student_plan and latest_student_plan.student_viewed_at is None else 0
    expired_ids: list[str] = []
    if user.role in {"advisor", "super_admin"}:
        stmt = select(
            WeeklyPlan.student_id,
            WeeklyPlan.ends_at,
            WeeklyPlan.published_at,
            WeeklyPlan.created_at,
            func.row_number().over(
                partition_by=WeeklyPlan.student_id,
                order_by=(WeeklyPlan.published_at.desc(), WeeklyPlan.id.desc()),
            ).label("rank"),
        ).where(WeeklyPlan.status == "published")
        if user.role == "advisor":
            stmt = stmt.where(WeeklyPlan.advisor_id == user.id)
        latest = stmt.subquery()
        now = utcnow()
        for student_id, ends_at, published_at, created_at in db.execute(select(
            latest.c.student_id, latest.c.ends_at, latest.c.published_at, latest.c.created_at,
        ).where(latest.c.rank == 1)):
            end = ends_at or ((published_at or created_at) + timedelta(days=7))
            end = end if end.tzinfo else end.replace(tzinfo=timezone.utc)
            if end <= now:
                expired_ids.append(student_id)
    pending_requests = db.scalar(select(func.count(AdvisorAssignment.id)).where(
        AdvisorAssignment.advisor_id == user.id, AdvisorAssignment.approval_status == "pending",
    )) if user.role == "advisor" else 0
    unread_ai = db.scalar(unread_analyses(user.id).with_only_columns(func.count(AIAnalysis.id))) if user.role == "advisor" else 0
    return ok({"unread_messages": sum(by_sender.values()), "unread_by_sender": by_sender, "unread_notifications": unread_notes, "unseen_plans": unseen or 0, "unseen_exams": unseen_exams, "expired_student_ids": expired_ids, "pending_advisor_requests": pending_requests or 0, "unread_ai_analyses": unread_ai or 0})


@router.get("/notifications")
def list_notifications(user: User = Depends(current_user), db: Session = Depends(get_db)):
    sync_expired_plans(db, user)
    items = db.scalars(select(Notification).where(Notification.user_id == user.id).order_by(Notification.created_at.desc()).limit(40)).all()
    return ok([{"id": x.id, "kind": x.kind, "title": x.title, "body": x.body, "link": x.link, "actor_id": x.actor_id, "related_id": x.related_id, "read_at": x.read_at, "created_at": x.created_at} for x in items])


@router.post("/notifications/exams/read")
def read_exam_notifications(user: User = Depends(roles("student")), db: Session = Depends(get_db)):
    items = db.scalars(select(Notification).where(
        Notification.user_id == user.id, Notification.kind == "exam_assigned", Notification.read_at.is_(None))).all()
    now = utcnow()
    for item in items:
        item.read_at = now
    db.commit()
    return ok({"read": len(items)})

@router.post("/notifications/{notification_id}/read")
def read_notification(notification_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    item = db.get(Notification, notification_id)
    if not item or item.user_id != user.id:
        raise HTTPException(404, "اعلان یافت نشد")
    item.read_at = item.read_at or utcnow()
    db.commit()
    return ok({"read": True})




@router.post("/notifications/read-all")
def read_all_notifications(user: User = Depends(current_user), db: Session = Depends(get_db)):
    items = db.scalars(select(Notification).where(Notification.user_id == user.id, Notification.read_at.is_(None))).all()
    now = utcnow()
    for item in items:
        item.read_at = now
    db.commit()
    return ok({"read": len(items)})


@router.post("/plans/{plan_id}/view")
def view_plan(plan_id: str, user: User = Depends(roles("student")), db: Session = Depends(get_db)):
    plan = db.get(WeeklyPlan, plan_id)
    if not plan or plan.student_id != user.id or plan.status != "published":
        raise HTTPException(404, "برنامه یافت نشد")
    plan.student_viewed_at = utcnow()
    notes = db.scalars(select(Notification).where(Notification.user_id == user.id, Notification.kind == "plan_published", Notification.related_id == plan.id, Notification.read_at.is_(None))).all()
    for item in notes:
        item.read_at = plan.student_viewed_at
    db.commit()
    return ok({"viewed": True})


@router.post("/advisors/referrals")
def advisor_referral(payload: AdvisorReferralCreate, user: User = Depends(roles("advisor")), db: Session = Depends(get_db)):
    existing = db.scalar(select(User).where(User.phone == payload.phone))
    if existing and (existing.role != "student" or existing.password_hash):
        raise HTTPException(409, "این شماره قبلاً در سایت ثبت شده است")
    if existing and existing.referred_by_advisor_id and existing.referred_by_advisor_id != user.id:
        raise HTTPException(409, "این شماره قبلاً توسط مشاور دیگری معرفی شده است")
    advisor_profile, _, remaining = advisor_capacity(db, user.id)
    if not advisor_profile or user.status != "active" or advisor_profile.approval_status != "approved":
        raise HTTPException(403, "حساب مشاور برای معرفی دانش‌آموز فعال نیست")
    if remaining <= 0:
        raise HTTPException(409, "ظرفیت پذیرش دانش‌آموز شما تکمیل شده است")
    student = existing or User(phone=payload.phone, full_name="دانش‌آموز معرفی‌شده", role="student", status="invited", onboarding_step="account")
    student.referred_by_advisor_id = user.id
    if not existing:
        db.add(student)
    db.commit()
    return ok({"id": student.id, "phone": student.phone, "advisor_id": user.id, "advisor_name": user.full_name, "message": "دانش‌آموز معرفی شد؛ اکنون می‌تواند با همین شماره ثبت‌نام کند و مشاور او قابل تغییر نخواهد بود."})


@router.patch("/admin/subscription-plans/{plan_id}")
def update_subscription_plan(plan_id: str, payload: SubscriptionPlanUpdate, user: User = Depends(roles("super_admin", "finance")), db: Session = Depends(get_db)):
    plan = db.get(SubscriptionPlan, plan_id)
    if not plan:
        raise HTTPException(404, "طرح یافت نشد")
    if plan.period == "referral_free":
        if payload.price != 0 or payload.referral_price != 0:
            raise HTTPException(422, "مبلغ طرح رایگان باید صفر باشد")
        if payload.duration_days is None:
            raise HTTPException(422, "مدت طرح رایگان را به روز وارد کنید")
        plan.duration_days = payload.duration_days
    elif plan.period == "yearly":
        from app.pricing import save_rates
        save_rates(db, plan, payload, user.id)
    elif payload.active and (payload.price <= 0 or payload.referral_price <= 0):
        raise HTTPException(422, "برای فعال‌کردن طرح، هر دو مبلغ عادی و معرفی مشاور باید بیشتر از صفر باشند")
    plan.price, plan.referral_price, plan.active = payload.price, payload.referral_price, payload.active
    audit(db, user.id, "subscription_plan.updated", "subscription_plan", plan.id, after={"price": plan.price, "referral_price": plan.referral_price, "active": plan.active, "duration_days": plan.duration_days})
    db.commit()
    return ok({"id": plan.id, "price": plan.price, "referral_price": plan.referral_price, "active": plan.active, "duration_days": plan.duration_days})


@router.post("/admin/subscriptions/free")
def grant_free_subscription(payload: FreeSubscriptionCreate, user: User = Depends(roles("super_admin", "finance")), db: Session = Depends(get_db)):
    student = db.get(User, payload.student_id)
    if not student or student.role != "student":
        raise HTTPException(404, "دانش‌آموز یافت نشد")
    plan = db.scalar(select(SubscriptionPlan).where(SubscriptionPlan.active.is_(True)).order_by(SubscriptionPlan.period.desc()))
    if not plan:
        raise HTTPException(409, "ابتدا یک طرح اشتراک فعال ایجاد کنید")
    try:
        expires = datetime.fromisoformat(payload.expires_at.replace("Z", "+00:00"))
    except ValueError as exc:
        raise HTTPException(422, "تاریخ پایان معتبر نیست") from exc
    if expires.tzinfo is None:
        expires = expires.replace(tzinfo=timezone.utc)
    if expires <= utcnow():
        raise HTTPException(422, "تاریخ پایان باید در آینده باشد")
    order = Order(user_id=student.id, plan_id=plan.id, amount=0, status="paid", idempotency_key=f"free:{student.id}:{utcnow().timestamp()}", provider_reference="admin-free")
    db.add(order)
    db.flush()
    sub = Subscription(user_id=student.id, plan_id=plan.id, order_id=order.id, starts_at=utcnow(), expires_at=expires)
    db.add(sub)
    notify(db, student.id, "subscription", "اشتراک رایگان فعال شد", "اشتراک شما تا تاریخ تعیین‌شده توسط مدیریت فعال شد؛ تاریخ پایان در پنل به‌صورت شمسی نمایش داده می‌شود.", "/app/student/overview", user.id, sub.id)
    db.commit()
    return ok({"id": sub.id, "expires_at": sub.expires_at})


def terms_setting(db: Session, role: str):
    key = "terms_advisor" if role == "advisor" else "terms_student"
    item = db.get(SiteSetting, key)
    if not item:
        item = SiteSetting(key=key, value="با ثبت‌نام در مهیاد، صحت اطلاعات و رعایت قوانین آموزشی و حریم خصوصی را می‌پذیرم.", version=1)
        db.add(item)
        db.commit()
        db.refresh(item)
    return item


@router.get("/terms/{role}")
def get_terms(role: str, db: Session = Depends(get_db)):
    if role not in {"student", "advisor"}:
        raise HTTPException(404, "نقش معتبر نیست")
    item = terms_setting(db, role)
    return ok({"role": role, "text": item.value, "version": item.version})


@router.post("/onboarding/terms/accept")
def accept_terms(payload: TermsAccept, user: User = Depends(current_account), db: Session = Depends(get_db)):
    ensure_editable(user)
    if user.onboarding_step != "terms":
        raise HTTPException(409, "ابتدا اطلاعات پرونده را تکمیل کنید")
    if not payload.accepted:
        raise HTTPException(422, "پذیرش شرایط برای ادامه الزامی است")
    item = terms_setting(db, user.role)
    if payload.version != item.version:
        raise HTTPException(409, "شرایط تغییر کرده است؛ متن جدید را مطالعه کنید")
    user.terms_accepted_version = item.version
    user.onboarding_step = "selection" if user.role == "student" else "manager_review"
    user.status = "onboarding_selection" if user.role == "student" else "pending_approval"
    if user.role == "advisor":
        for manager in db.scalars(select(User).where(User.role == "super_admin", User.status == "active")):
            notify(db, manager.id, "advisor_review", "درخواست تأیید مشاور",
                   f"پرونده {user.full_name} برای بررسی و تأیید آماده است.",
                   "/app/admin/advisors", user.id, user.id)
    db.commit()
    return ok({"next_step": user.onboarding_step})


@router.get("/admin/terms")
def admin_terms(user: User = Depends(roles("super_admin")), db: Session = Depends(get_db)):
    student, advisor = terms_setting(db, "student"), terms_setting(db, "advisor")
    return ok({"student_text": student.value, "student_version": student.version, "advisor_text": advisor.value, "advisor_version": advisor.version})


@router.patch("/admin/terms")
def update_terms(payload: TermsUpdate, user: User = Depends(roles("super_admin")), db: Session = Depends(get_db)):
    student, advisor = terms_setting(db, "student"), terms_setting(db, "advisor")
    if student.value != payload.student_text:
        student.value, student.version, student.updated_by = payload.student_text, student.version + 1, user.id
    if advisor.value != payload.advisor_text:
        advisor.value, advisor.version, advisor.updated_by = payload.advisor_text, advisor.version + 1, user.id
    db.commit()
    return ok({"saved": True})

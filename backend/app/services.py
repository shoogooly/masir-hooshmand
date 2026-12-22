from __future__ import annotations
from abc import ABC, abstractmethod
from datetime import timedelta
import hashlib
import hmac
import json
from fastapi import HTTPException
from fastapi.encoders import jsonable_encoder
from sqlalchemy import select, update
from sqlalchemy.orm import Session
from app.core.config import settings
from app.curriculum_catalog import ensure_curriculum_catalog
from app.models import Activity, AdvisorAssignment, AdvisorProfile, AuditLog, Exam, Insight, Question, StudentProfile, SubscriptionPlan, User, WeeklyPlan, utcnow


class OTPProvider(ABC):
    @abstractmethod
    def send(self, phone: str) -> str: ...


class DevelopmentOTPProvider(OTPProvider):
    def send(self, phone: str) -> str:
        if settings.env not in {'development', 'test'}:
            raise HTTPException(503, 'سرویس پیامک واقعی هنوز پیکربندی نشده است')
        return "123456"


class AIProvider(ABC):
    @abstractmethod
    def suggest(self, metrics: dict) -> dict: ...


class MockAIProvider(AIProvider):
    def suggest(self, metrics: dict) -> dict:
        completion = metrics.get("completion", 0)
        return {
            "title": "تمرکز روی ثبات برنامه",
            "evidence": f"درصد اجرای برنامه در این هفته {completion}٪ بوده است.",
            "recommendation": "دو بازه ۴۵ دقیقه‌ای برای درس ضعیف‌تر اضافه و مرور شبانه کوتاه حفظ شود.",
            "confidence": 0.84,
            "provider": "mock-explainable-v1",
        }


class PaymentProvider(ABC):
    @abstractmethod
    def create(self, order_id: str, amount: int) -> dict: ...

    @abstractmethod
    def verify(self, order_id: str, success: bool, signature: str) -> bool: ...


class MockPaymentProvider(PaymentProvider):
    def require_development(self):
        if settings.env not in {"development", "test"}:
            raise HTTPException(503, "درگاه پرداخت واقعی هنوز پیکربندی نشده است")

    def create(self, order_id: str, amount: int) -> dict:
        self.require_development()
        signature = hmac.new(settings.secret_key.encode(), order_id.encode(), hashlib.sha256).hexdigest()
        return {"redirect_url": f"/mock-payment/{order_id}", "signature": signature, "amount": amount}

    def verify(self, order_id: str, success: bool, signature: str) -> bool:
        self.require_development()
        expected = hmac.new(settings.secret_key.encode(), order_id.encode(), hashlib.sha256).hexdigest()
        return success and hmac.compare_digest(expected, signature)


otp_provider = DevelopmentOTPProvider()
ai_provider = MockAIProvider()
payment_provider = MockPaymentProvider()


def audit(db: Session, actor_id: str | None, action: str, resource_type: str, resource_id: str | None = None, before: dict | None = None, after: dict | None = None, reason: str = ""):
    db.add(AuditLog(
        actor_id=actor_id, action=action, resource_type=resource_type, resource_id=resource_id,
        before_json=json.dumps(jsonable_encoder(before or {}), ensure_ascii=False),
        after_json=json.dumps(jsonable_encoder(after or {}), ensure_ascii=False),
        reason=reason,
    ))


def seed_database(db: Session):
    if not db.get(SubscriptionPlan, "referral-free"):
        db.add(SubscriptionPlan(id="referral-free", name="اشتراک رایگان معرفی مشاور",
            period="referral_free", price=0, referral_price=0, duration_days=7,
            active=False, features_json="[]"))
        db.commit()
    renamed = db.execute(update(SubscriptionPlan).where(
        SubscriptionPlan.period == "yearly",
        SubscriptionPlan.name != "اشتراک از اکنون تا پایان سال تحصیلی",
    ).values(name="اشتراک از اکنون تا پایان سال تحصیلی"))
    if renamed.rowcount:
        db.commit()
    if settings.env == "production":
        primary_admin = db.scalar(select(User).where(User.phone == "09399506609"))
        if not primary_admin:
            primary_admin = User(phone="09399506609", full_name="فرید رضازاده", role="super_admin",
                                 status="active", onboarding_step="completed", is_admin_mfa_enabled=False)
            db.add(primary_admin)
        else:
            primary_admin.full_name = "فرید رضازاده"
            primary_admin.role = "super_admin"
            primary_admin.status = "active"
            primary_admin.deleted_at = None
            primary_admin.restore_until = None
            primary_admin.onboarding_step = "completed"
            primary_admin.is_admin_mfa_enabled = False
        default_plans = (
            ("monthly", "اشتراک ماهانه", ["برنامه هفتگی", "آزمون‌های هفتگی", "تحلیل هوشمند"]),
            ("quarterly", "اشتراک سه‌ماهه", ["برنامه هفتگی", "آزمون‌های هفتگی", "گزارش پیشرفت"]),
            ("yearly", "اشتراک از اکنون تا پایان سال تحصیلی", ["همه امکانات", "مشاور اختصاصی", "گزارش پیشرفته"]),
        )
        existing_periods = set(db.scalars(select(SubscriptionPlan.period)).all())
        for period, name, features in default_plans:
            if period not in existing_periods:
                db.add(SubscriptionPlan(name=name, period=period, price=0, referral_price=0,
                                        features_json=json.dumps(features, ensure_ascii=False), active=False))
        db.commit()
        ensure_curriculum_catalog(db, primary_admin)
        return
    if db.scalar(select(User.id).limit(1)):
        changed = False
        primary_admin = db.scalar(select(User).where(User.phone == "09399506609"))
        if not primary_admin:
            db.add(User(phone="09399506609", full_name="فرید رضازاده", role="super_admin",
                        status="active", onboarding_step="completed", is_admin_mfa_enabled=False))
            changed = True
        elif primary_admin.role != "super_admin" or primary_admin.status != "active" or primary_admin.full_name != "فرید رضازاده":
            primary_admin.full_name = "فرید رضازاده"
            primary_admin.role = "super_admin"
            primary_admin.status = "active"
            primary_admin.onboarding_step = "completed"
            primary_admin.is_admin_mfa_enabled = False
            changed = True
        advisors = db.scalars(select(User).where(User.role == "advisor")).all()
        for advisor in advisors:
            if not db.scalar(select(AdvisorProfile).where(AdvisorProfile.user_id == advisor.id)):
                db.add(AdvisorProfile(user_id=advisor.id, support_capacity=20,
                    approval_status="approved" if advisor.status == "active" else "pending",
                    lead_approval_status="approved" if advisor.status == "active" else "pending",
                    admin_approval_status="approved" if advisor.status == "active" else "pending",
                    review_note="پروفایل منتقل‌شده از نسخه قبلی سامانه"))
                changed = True
        if changed:
            db.commit()
        return
    student = User(phone="09120000001", full_name="پارسا رضایی", role="student")
    advisor = User(phone="09120000002", full_name="دکتر آرمان بهرامی", role="advisor")
    admin = User(phone="09120000003", full_name="مدیر مهیاد", role="super_admin", is_admin_mfa_enabled=True, totp_secret="JBSWY3DPEHPK3PXP")
    primary_admin = User(phone="09399506609", full_name="فرید رضازاده", role="super_admin",
                         status="active", onboarding_step="completed", is_admin_mfa_enabled=False)
    editor = User(phone="09120000004", full_name="سارا محتوایی", role="content_editor")
    db.add_all([student, advisor, admin, primary_admin, editor])
    db.flush()
    db.add(StudentProfile(user_id=student.id, advisor_approval_status="approved", admin_approval_status="approved"))
    db.add(AdvisorAssignment(advisor_id=advisor.id, student_id=student.id))
    plan = WeeklyPlan(student_id=student.id, advisor_id=advisor.id, title="برنامه آمادگی هفتگی", week_label="۲۰ تا ۲۶ مرداد",
        schedule_days_json=json.dumps([{"label": day, "date": ""} for day in ["شنبه", "یکشنبه", "دوشنبه", "سه‌شنبه", "چهارشنبه", "پنجشنبه", "جمعه"]], ensure_ascii=False),
        time_slots_json=json.dumps([{"start": start, "end": end} for start, end in [("08:00", "10:00"), ("10:00", "12:00"), ("12:00", "14:00"), ("14:00", "16:00"), ("16:00", "18:00"), ("18:00", "20:00")]]),
        status="published", published_at=utcnow(), publication_number=1)
    db.add(plan)
    db.add(AdvisorProfile(user_id=advisor.id, national_code="0012345678", education_degree="کارشناسی ارشد", education_field="مشاوره تحصیلی", experience_years=8, bio="مشاور تحصیلی مهیاد با سابقه برنامه‌ریزی کنکور", support_capacity=30, approval_status="approved", lead_approval_status="approved", admin_approval_status="approved", reviewed_by=admin.id, reviewed_at=utcnow()))
    db.flush()
    db.add_all([
        Activity(plan_id=plan.id, day="شنبه", subject="زیست‌شناسی", title="فصل گردش مواد + ۳۰ تست", start_time="08:00", end_time="09:30", planned_minutes=90, actual_minutes=85, test_count=30, status="completed"),
        Activity(plan_id=plan.id, day="یکشنبه", subject="شیمی", title="استوکیومتری و مرور نکات", start_time="16:00", end_time="17:15", planned_minutes=75, status="in_progress"),
        Activity(plan_id=plan.id, day="دوشنبه", subject="فیزیک", title="حرکت‌شناسی + آزمونک", start_time="18:00", end_time="19:00", planned_minutes=60, status="pending"),
    ])
    q1 = Question(author_id=editor.id, text="کدام گزینه درباره گردش خون صحیح است؟", subject="زیست‌شناسی", topic="گردش مواد", options_json=json.dumps(["الف", "ب", "ج", "د"], ensure_ascii=False), correct_index=2, explanation="گزینه ج با ساختار گردش خون سازگار است.", status="approved")
    q2 = Question(author_id=editor.id, text="حاصل واکنش موازنه‌شده کدام است؟", subject="شیمی", topic="استوکیومتری", options_json=json.dumps(["۱", "۲", "۳", "۴"], ensure_ascii=False), correct_index=1, status="approved")
    db.add_all([q1, q2])
    db.flush()
    db.add(Exam(title="آزمون جامع هفتگی", duration_minutes=45, question_ids_json=json.dumps([q1.id, q2.id]), audience_json=json.dumps([student.id])))
    db.add_all([
        Insight(student_id=student.id, kind="progress", title="روند مثبت در زیست", evidence="دقت پاسخ‌گویی طی سه آزمون ۱۲٪ رشد کرده است.", recommendation="مرور فاصله‌دار فصل گردش مواد ادامه پیدا کند.", confidence=0.91, status="approved", reviewer_id=advisor.id),
        Insight(student_id=student.id, kind="risk", title="نیاز به تثبیت فیزیک", evidence="دو فعالیت فیزیک با تاخیر ثبت شده است.", recommendation="حجم هر جلسه کمتر و تعداد مرورها بیشتر شود.", confidence=0.78),
    ])
    db.add_all([
        SubscriptionPlan(name="اشتراک ماهانه", period="monthly", price=200000, referral_price=160000, features_json=json.dumps(["برنامه هفتگی", "آزمون‌های هفتگی", "تحلیل هوشمند"], ensure_ascii=False)),
        SubscriptionPlan(name="اشتراک سه‌ماهه", period="quarterly", price=540000, referral_price=450000, features_json=json.dumps(["برنامه هفتگی", "آزمون‌های هفتگی", "گزارش پیشرفت"], ensure_ascii=False)),
        SubscriptionPlan(name="اشتراک از اکنون تا پایان سال تحصیلی", period="yearly", price=1920000, referral_price=1500000, features_json=json.dumps(["همه امکانات", "مشاور اختصاصی", "گزارش پیشرفته"], ensure_ascii=False)),
    ])
    audit(db, admin.id, "seed.created", "system", reason="داده نمایشی اولیه")
    db.commit()

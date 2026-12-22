from datetime import date
from typing import Any, Literal
import base64
from pydantic import BaseModel, Field, field_validator, model_validator


class OTPRequest(BaseModel):
    phone: str = Field(pattern=r"^09\d{9}$")


class OTPVerify(OTPRequest):
    code: str = Field(min_length=5, max_length=8)
    role: str = "student"
    mfa_code: str | None = None

SCHOOL_DAYS = ["شنبه", "یکشنبه", "دوشنبه", "سه‌شنبه", "چهارشنبه"]


class RegistrationDocument(BaseModel):
    kind: str = Field(min_length=2, max_length=60)
    name: str = Field(min_length=2, max_length=160)
    content_type: str = Field(pattern=r"^(application/pdf|image/(jpeg|png|webp))$")
    content_base64: str = Field(min_length=16, max_length=5_600_000)


class ProfilePhoto(BaseModel):
    content_type: Literal["image/jpeg", "image/png", "image/webp"]
    content_base64: str = Field(min_length=32, max_length=1_700_000)

    @model_validator(mode="after")
    def validate_image(self):
        try:
            raw = base64.b64decode(self.content_base64, validate=True)
        except Exception as exc:
            raise ValueError("تصویر پرسنلی معتبر نیست") from exc
        if len(raw) > 1_250_000:
            raise ValueError("حجم تصویر پرسنلی بیش از حد مجاز است")
        signatures = {
            "image/jpeg": raw.startswith(b"\xff\xd8\xff"),
            "image/png": raw.startswith(b"\x89PNG\r\n\x1a\n"),
            "image/webp": raw.startswith(b"RIFF") and raw[8:12] == b"WEBP",
        }
        if not signatures[self.content_type]:
            raise ValueError("نوع واقعی تصویر با فایل انتخابی سازگار نیست")
        return self


class StudentRegistration(OTPRequest):
    profile_photo: ProfilePhoto | None = None
    full_name: str = Field(min_length=3, max_length=120)
    national_code: str = Field(pattern=r"^\d{10}$")
    birth_date: str = Field(min_length=8, max_length=10)
    parent_name: str = Field(min_length=3, max_length=120)
    parent_phone: str = Field(pattern=r"^09\d{9}$")
    address: str = Field(min_length=10, max_length=1000)
    grade: Literal["هفتم", "هشتم", "نهم", "دهم", "یازدهم", "دوازدهم", "پشت کنکوری"]
    major: str = Field(default="عمومی", max_length=40)
    school: str = Field(min_length=2, max_length=120)
    goal: str = Field(default="", max_length=200)
    average_grade7: float | None = Field(default=None, ge=0, le=20)
    average_grade8: float | None = Field(default=None, ge=0, le=20)
    average_grade9: float | None = Field(default=None, ge=0, le=20)
    average_grade10: float | None = Field(default=None, ge=0, le=20)
    average_grade11: float | None = Field(default=None, ge=0, le=20)
    average_grade12: float | None = Field(default=None, ge=0, le=20)
    school_schedule: dict[str, list[str]] = Field(default_factory=dict)
    extra_classes: dict[str, str] = Field(default_factory=dict)
    plan_id: str
    advisor_selection_mode: Literal["self", "admin"] = "admin"
    advisor_id: str | None = None

    @model_validator(mode="after")
    def validate_student_registration(self):
        if self.grade == "پشت کنکوری" and self.average_grade11 is None:
            raise ValueError("معدل پایه یازدهم برای پشت کنکوری الزامی است")
        required_average = {"هشتم": self.average_grade7, "نهم": self.average_grade8,
            "دهم": self.average_grade9, "یازدهم": self.average_grade10,
            "دوازدهم": self.average_grade11, "پشت کنکوری": self.average_grade12}
        if self.grade in required_average and required_average[self.grade] is None:
            raise ValueError("معدل سال تحصیلی الزامی وارد نشده است")

        if self.advisor_selection_mode == "self" and not self.advisor_id:
            raise ValueError("مشاور مورد نظر را انتخاب کنید")
        return self


class AdvisorRegistration(OTPRequest):
    work_levels: list[Literal["lower_secondary", "upper_secondary"]] = Field(min_length=1, max_length=2)
    profile_photo: ProfilePhoto
    full_name: str = Field(min_length=3, max_length=120)
    national_code: str = Field(pattern=r"^\d{10}$")
    birth_date: str = Field(min_length=8, max_length=10)
    address: str = Field(min_length=10, max_length=1000)
    education_degree: str = Field(min_length=2, max_length=80)
    education_field: str = Field(min_length=2, max_length=120)
    experience_years: int = Field(ge=0, le=60)
    bio: str = Field(min_length=20, max_length=2000)
    support_capacity: int = Field(ge=1, le=500)
    academic_year: str = Field(min_length=7, max_length=20)
    documents: list[RegistrationDocument] = Field(min_length=2, max_length=8)


class AdvisorReview(BaseModel):
    status: Literal["approved", "rejected"]
    note: str = Field(default="", max_length=1000)

class StaffCreate(BaseModel):
    phone: str = Field(pattern=r"^09\d{9}$")
    full_name: str = Field(min_length=3, max_length=120)
    role: Literal["secretary", "expert", "super_admin"]


class StaffAccessUpdate(BaseModel):
    matrix: dict[str, dict[str, Literal["none", "view", "edit"]]]


class ExpertAdvisorUpdate(BaseModel):
    advisor_ids: list[str] = Field(default_factory=list, max_length=1000)


class StaffOTPVerify(OTPRequest):
    code: str = Field(pattern=r"^\d{6}$")


class AssignmentDecision(BaseModel):
    decision: Literal["approved", "rejected"]
    note: str = Field(default="", max_length=500)

    @model_validator(mode="after")
    def rejection_reason(self):
        self.note = self.note.strip()
        if self.decision == "rejected" and not self.note:
            raise ValueError("وارد کردن دلیل رد دانش‌آموز الزامی است")
        return self




class AdvisorAssign(BaseModel):
    advisor_id: str


class UserStatusUpdate(BaseModel):
    status: Literal["active", "suspended", "onboarding_profile", "onboarding_selection", "pending_payment", "pending_approval", "pending_assignment"]


class AccountRegistration(OTPRequest):
    role: Literal["student", "advisor"]
    sms_code: str = Field(pattern=r"^\d{6}$")
    password: str = Field(min_length=8, max_length=128)
    password_confirm: str = Field(min_length=8, max_length=128)

    @model_validator(mode="after")
    def passwords_match(self):
        if self.password != self.password_confirm:
            raise ValueError("رمز و تکرار رمز یکسان نیستند")
        return self


class PasswordLogin(OTPRequest):
    password: str = Field(min_length=8, max_length=128)


class PasswordReset(OTPRequest):
    sms_code: str = Field(pattern=r"^\d{6}$")
    password: str = Field(min_length=8, max_length=128)
    password_confirm: str = Field(min_length=8, max_length=128)

    @model_validator(mode="after")
    def passwords_match(self):
        if self.password != self.password_confirm:
            raise ValueError("رمز و تکرار رمز یکسان نیستند")
        return self


class StudentOnboardingProfile(BaseModel):
    profile_photo: ProfilePhoto | None = None
    full_name: str = Field(min_length=3, max_length=120)
    national_code: str = Field(pattern=r"^\d{10}$")
    birth_date: str = Field(min_length=8, max_length=10)
    parent_name: str = Field(min_length=3, max_length=120)
    parent_phone: str = Field(pattern=r"^09\d{9}$")
    address: str = Field(min_length=10, max_length=1000)
    grade: Literal["هفتم", "هشتم", "نهم", "دهم", "یازدهم", "دوازدهم", "پشت کنکوری"]
    major: str = Field(default="عمومی", max_length=40)
    school: str = Field(min_length=2, max_length=120)
    goal: str = Field(default="", max_length=200)
    average_grade7: float | None = Field(default=None, ge=0, le=20)
    average_grade8: float | None = Field(default=None, ge=0, le=20)
    average_grade9: float | None = Field(default=None, ge=0, le=20)
    average_grade10: float | None = Field(default=None, ge=0, le=20)
    average_grade11: float | None = Field(default=None, ge=0, le=20)
    average_grade12: float | None = Field(default=None, ge=0, le=20)
    school_schedule: dict[str, list[str]] = Field(default_factory=dict)
    extra_classes: dict[str, str] = Field(default_factory=dict)

    @model_validator(mode="after")
    def validate_profile(self):
        if self.grade == "پشت کنکوری" and self.average_grade11 is None:
            raise ValueError("معدل پایه یازدهم برای پشت کنکوری الزامی است")
        required_average = {"هشتم": self.average_grade7, "نهم": self.average_grade8,
            "دهم": self.average_grade9, "یازدهم": self.average_grade10,
            "دوازدهم": self.average_grade11, "پشت کنکوری": self.average_grade12}
        if self.grade in required_average and required_average[self.grade] is None:
            raise ValueError("معدل سال تحصیلی الزامی وارد نشده است")

        return self


class StudentOnboardingSelection(BaseModel):
    plan_id: str
    advisor_selection_mode: Literal["self", "admin"] = "admin"
    advisor_id: str | None = None

    @model_validator(mode="after")
    def validate_advisor(self):
        if self.advisor_selection_mode == "self" and not self.advisor_id:
            raise ValueError("مشاور مورد نظر را انتخاب کنید")
        return self


class AdvisorOnboardingProfile(BaseModel):
    work_levels: list[Literal["lower_secondary", "upper_secondary"]] = Field(min_length=1, max_length=2)
    profile_photo: ProfilePhoto
    full_name: str = Field(min_length=3, max_length=120)
    national_code: str = Field(pattern=r"^\d{10}$")
    birth_date: str = Field(min_length=8, max_length=10)
    address: str = Field(min_length=10, max_length=1000)
    education_degree: str = Field(min_length=2, max_length=80)
    education_field: str = Field(min_length=2, max_length=120)
    experience_years: int = Field(ge=0, le=60)
    bio: str = Field(min_length=20, max_length=2000)
    support_capacity: int = Field(ge=1, le=500)
    academic_year: str = Field(min_length=7, max_length=20)
    documents: list[RegistrationDocument] = Field(min_length=2, max_length=8)

    @field_validator("work_levels")
    @classmethod
    def unique_work_levels(cls, levels):
        if len(levels) != len(set(levels)):
            raise ValueError("مقطع‌های فعالیت باید یکتا باشند")
        return levels

    @field_validator("work_levels")
    @classmethod
    def unique_levels(cls, levels):
        if len(levels) != len(set(levels)):
            raise ValueError("مقطع‌های فعالیت باید یکتا باشند")
        return levels



def time_minutes(value: str) -> int:
    if not isinstance(value, str) or len(value) != 5 or value[2] != ":":
        raise ValueError("فرمت ساعت معتبر نیست")
    hour_text, minute_text = value.split(":")
    if not hour_text.isdigit() or not minute_text.isdigit():
        raise ValueError("فرمت ساعت معتبر نیست")
    hour, minute = int(hour_text), int(minute_text)
    if hour == 24 and minute == 0:
        return 24 * 60
    if hour > 23 or minute > 59:
        raise ValueError("ساعت واردشده معتبر نیست")
    return hour * 60 + minute

class PlanCreate(BaseModel):
    publication_number: int | None = Field(default=None, ge=1, le=2147483647, strict=True)
    plan_mode: Literal["timed", "volume"] = "timed"
    student_id: str
    title: str = Field(min_length=2, max_length=160)
    week_label: str = Field(min_length=2, max_length=60)
    days: list[dict[str, Any]] = Field(default_factory=list, min_length=1, max_length=14)
    time_slots: list[dict[str, Any]] = Field(default_factory=list, max_length=64)
    day_start_time: str = "08:00"
    day_end_time: str = "24:00"
    weekly_mission: str = Field(default="", max_length=2000)
    activities: list[dict[str, Any]] = Field(default_factory=list)

    @model_validator(mode="before")
    @classmethod
    def normalize_volume(cls, values):
        if isinstance(values, dict) and values.get("plan_mode") == "volume":
            values = dict(values)
            cursors = {}
            activities = []
            for raw in values.get("activities", []):
                item = dict(raw)
                duration = item.get("planned_minutes")
                if duration is None:
                    duration = time_minutes(item.get("end_time", "")) - time_minutes(item.get("start_time", ""))
                if not isinstance(duration, int) or isinstance(duration, bool) or not 1 <= duration <= 1440:
                    raise ValueError("مدت هر بازه باید بین ۱ تا ۱۴۴۰ دقیقه باشد")
                day = item.get("day", "")
                start = cursors.get(day, 0)
                end = start + duration
                if end > 1440:
                    raise ValueError("مجموع برنامه هر روز نباید از ۱۴۴۰ دقیقه بیشتر شود")
                item.update(start_time=f"{start // 60:02}:{start % 60:02}", end_time=f"{end // 60:02}:{end % 60:02}")
                cursors[day] = end
                activities.append(item)
            values.update(activities=activities, day_start_time="00:00", day_end_time="24:00")
        return values

    @field_validator("activities")
    @classmethod
    def validate_activities(cls, items: list[dict[str, Any]]):
        occupied: dict[str, list[tuple[int, int]]] = {}
        for item in items:
            if len(str(item.get("title", "")).split("\n")) > 3:
                raise ValueError("توضیحات هر بازه حداکثر سه خط است")
            start, end = item.get("start_time", "08:00"), item.get("end_time", "09:00")
            start_minute, end_minute = time_minutes(start), time_minutes(end)
            if start_minute >= end_minute:
                raise ValueError("بازه زمانی فعالیت معتبر نیست")
            day = str(item.get("day", "")).strip()
            if any(start_minute < other_end and end_minute > other_start for other_start, other_end in occupied.setdefault(day, [])):
                raise ValueError("بازه‌های برنامه هم‌پوشانی دارند")
            occupied[day].append((start_minute, end_minute))
        return items

    @model_validator(mode="after")
    def validate_table(self):
        day_labels = [str(day.get("label", "")).strip() for day in self.days]
        day_keys = []
        for index, (day, label) in enumerate(zip(self.days, day_labels)):
            key = day.get("key", label)
            if not label or ("key" in day and key != f"day-{index}"):
                raise ValueError("شناسه یا عنوان روز برنامه معتبر نیست")
            day_keys.append(key)
        if len(day_keys) != len(set(day_keys)):
            raise ValueError("نام روزهای جدول باید کامل و یکتا باشد")
        range_start, range_end = time_minutes(self.day_start_time), time_minutes(self.day_end_time)
        if range_start >= range_end:
            raise ValueError("بازه کلی روز معتبر نیست")
        for item in self.activities:
            if str(item.get("day", "")).strip() not in day_keys:
                raise ValueError("روز فعالیت در جدول وجود ندارد")
            start, end = time_minutes(item.get("start_time", "")), time_minutes(item.get("end_time", ""))
            if start < range_start or end > range_end:
                raise ValueError("فعالیت خارج از بازه کلی روز است")
        return self



class ActivityUpdate(BaseModel):
    status: str
    actual_minutes: int = 0
    test_count: int = 0
    note: str = ""
    idempotency_key: str


class MessageCreate(BaseModel):
    recipient_id: str
    body: str = Field(min_length=1, max_length=3000)
    internal_note: bool = False


class ProfileUpdate(BaseModel):
    full_name: str = Field(min_length=2, max_length=120)
    profile_photo: ProfilePhoto | None = None
    work_levels: list[Literal["lower_secondary", "upper_secondary"]] | None = Field(default=None, min_length=1, max_length=2)
    grade: str | None = Field(default=None, max_length=40)
    major: str | None = Field(default=None, max_length=40)
    school: str | None = Field(default=None, max_length=120)
    goal: str | None = Field(default=None, max_length=200)
    national_code: str | None = Field(default=None, pattern=r"^(?:\d{10})?$")
    birth_date: str | None = Field(default=None, max_length=10)
    parent_name: str | None = Field(default=None, max_length=120)
    parent_phone: str | None = Field(default=None, pattern=r"^(?:09\d{9})?$")
    address: str | None = Field(default=None, max_length=1000)
    average_grade9: float | None = Field(default=None, ge=0, le=20)
    average_grade10: float | None = Field(default=None, ge=0, le=20)
    average_grade7: float | None = Field(default=None, ge=0, le=20)
    average_grade8: float | None = Field(default=None, ge=0, le=20)
    average_grade11: float | None = Field(default=None, ge=0, le=20)
    average_grade12: float | None = Field(default=None, ge=0, le=20)
    school_schedule: dict[str, list[str]] | None = None
    extra_classes: dict[str, str] | None = None
    education_degree: str | None = Field(default=None, max_length=80)
    education_field: str | None = Field(default=None, max_length=120)
    experience_years: int | None = Field(default=None, ge=0, le=60)
    bio: str | None = Field(default=None, max_length=2000)
    support_capacity: int | None = Field(default=None, ge=1, le=500)
    academic_year: str | None = Field(default=None, max_length=20)
    strengths: str | None = Field(default=None, max_length=2000)
    weaknesses: str | None = Field(default=None, max_length=2000)

    @field_validator("work_levels")
    @classmethod
    def unique_profile_levels(cls, levels):
        if levels is not None and len(levels) != len(set(levels)):
            raise ValueError("مقطع‌های فعالیت باید یکتا باشند")
        return levels


class SchoolScheduleUpdate(BaseModel):
    school_schedule: dict[str, list[str]]
    extra_classes: dict[str, str] = Field(default_factory=dict)

    @field_validator("school_schedule")
    @classmethod
    def valid_schedule(cls, value):
        allowed = {"شنبه", "یکشنبه", "دوشنبه", "سه‌شنبه", "چهارشنبه", "پنجشنبه", "جمعه"}
        if set(value) - allowed:
            raise ValueError("روز برنامه مدرسه معتبر نیست")
        if any(len(periods) > 10 or any(len(str(item)) > 120 for item in periods) for periods in value.values()):
            raise ValueError("برنامه مدرسه بیش از حد مجاز است")
        return value

    @field_validator("extra_classes")
    @classmethod
    def valid_extras(cls, value):
        if any(len(str(item)) > 16000 for item in value.values()):
            raise ValueError("توضیحات کلاس‌ها بیش از حد مجاز است")
        return value


class QuestionCreate(BaseModel):
    text: str
    subject: str
    topic: str
    difficulty: str = "medium"
    options: list[str] = Field(min_length=2, max_length=6)
    correct_index: int
    explanation: str = ""


class ExamCreate(BaseModel):
    title: str
    duration_minutes: int = Field(default=30, ge=5, le=300)
    question_ids: list[str]
    audience: list[str] = []


class AnswerUpdate(BaseModel):
    question_id: str
    selected_index: int | None = None
    elapsed_seconds: int = 0
    client_version: int = 1
    idempotency_key: str


class InsightReview(BaseModel):
    status: str = Field(pattern="^(approved|rejected|edited)$")
    reason: str = ""
    recommendation: str | None = None


class OrderCreate(BaseModel):
    expected_plan_name: str | None = Field(default=None, max_length=150)
    plan_id: str
    idempotency_key: str
    expected_amount: int | None = Field(default=None, ge=0)


class RenewalBillingUpdate(BaseModel):
    mode: Literal["full", "site_only"]


class PaymentCallback(BaseModel):
    order_id: str
    success: bool
    signature: str

class PaymentStart(BaseModel):
    expected_plan_name: str | None = Field(default=None, max_length=150)
    expected_amount: int | None = None
    order_id: str = Field(min_length=36, max_length=36)

class AdvisorReferralCreate(BaseModel):
    phone: str = Field(pattern=r"^09\d{9}$")

class AnnualRate(BaseModel):
    mode: Literal["fixed", "daily"] = "fixed"
    daily: int = Field(default=0, ge=0, le=2_000_000_000)
    end: date | None = None


class AnnualRates(BaseModel):
    regular: AnnualRate
    referral: AnnualRate


class SubscriptionPlanUpdate(BaseModel):
    annual_rates: AnnualRates | None = None
    price: int = Field(ge=0, le=2_000_000_000)
    referral_price: int = Field(ge=0, le=2_000_000_000)
    active: bool = True
    duration_days: int | None = Field(default=None, ge=1, le=3650)

class FreeSubscriptionCreate(BaseModel):
    student_id: str
    expires_at: str

class TermsUpdate(BaseModel):
    student_text: str = Field(min_length=10, max_length=20000)
    advisor_text: str = Field(min_length=10, max_length=20000)

class TermsAccept(BaseModel):
    version: int = Field(ge=1)
    accepted: bool

class AdminStudentCreate(BaseModel):
    phone: str = Field(pattern=r"^09\d{9}$")
    advisor_id: str | None = None
    amount: int = Field(default=0, ge=0, le=2_000_000_000)
    expires_at: str | None = None

class SubscriptionAdjust(BaseModel):
    expires_at: str
    amount: int | None = Field(default=None, ge=0, le=2_000_000_000)

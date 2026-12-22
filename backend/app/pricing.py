from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

import jdatetime
from fastapi import HTTPException

from app.models import utcnow
from app.staff_access import _read_json, _write_json

TEHRAN = ZoneInfo("Asia/Tehran")
FIXED_NAME = "اشتراک از الان تا پایان سال تحصیلی"


def today():
    return utcnow().astimezone(TEHRAN).date()


def academic_end(day: date) -> date:
    current = jdatetime.date.fromgregorian(date=day)
    year = current.year + (current.month > 3)
    return jdatetime.date(year, 3, 31).togregorian()


def end_of_day(day: date) -> datetime:
    return datetime.combine(day, time.max, TEHRAN).astimezone(timezone.utc)


def last_day(expiry: datetime) -> date:
    if expiry.tzinfo is None:
        expiry = expiry.replace(tzinfo=timezone.utc)
    # Earlier daily purchases used midnight immediately after the final day.
    return (expiry.astimezone(TEHRAN) - timedelta(microseconds=1)).date()


def persian_date(day: date) -> str:
    months = ("فروردین", "اردیبهشت", "خرداد", "تیر", "مرداد", "شهریور",
              "مهر", "آبان", "آذر", "دی", "بهمن", "اسفند")
    d = jdatetime.date.fromgregorian(date=day)
    label = f"{d.day} {months[d.month - 1]} {d.year}"
    return label.translate(str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹"))


def annual_name(end: date) -> str:
    title = FIXED_NAME if end == academic_end(end) else "اشتراک از الان تا تاریخ"
    return f"{title} ({persian_date(end)})"


def order_name(plan, order, expiry=None):
    if plan.period != "yearly":
        return plan.name
    if order and order.custom_expires_at:
        return annual_name(last_day(order.custom_expires_at))
    if expiry:
        return annual_name(last_day(expiry))
    return FIXED_NAME


def purchase_expiry(order, plan, start):
    if order.custom_expires_at:
        return order.custom_expires_at
    if plan.period == "yearly":
        # Pending orders created before annual purchases stored their cutoff.
        order.custom_expires_at = end_of_day(academic_end(today()))
        return order.custom_expires_at
    days = 90 if plan.period in {"quarterly", "three_months", "3_month"} else 30
    return start + timedelta(days=days)


def rates(db, plan):
    return _read_json(db, "annual_rates:" + plan.id, {}) if plan.period == "yearly" else {}


def calculate(rate, fixed, day):
    if rate.get("mode") != "daily":
        return fixed, None
    end = date.fromisoformat(rate["end"])
    return max(0, (end - day).days + 1) * rate["daily"], end


def save_rates(db, plan, payload, actor):
    config = rates(db, plan)
    if payload.annual_rates:
        config = payload.annual_rates.model_dump(mode="json")
    day = today()
    for group, fixed in [("regular", payload.price), ("referral", payload.referral_price)]:
        rate = config.get(group, {})
        if rate.get("mode") == "daily" and (not rate.get("end") or not rate["daily"]):
            raise HTTPException(422, "مبلغ روزانه و تاریخ پایان را وارد کنید")
        amount, end = calculate(rate, fixed, day)
        if end and (end < day or end.year > 2100):
            raise HTTPException(422, "تاریخ پایان معتبر و از امروز به بعد باشد")
        if amount > 2_000_000_000 or (payload.active and not amount):
            raise HTTPException(422, "مبلغ کل طرح فعال باید بین یک و دو میلیارد تومان باشد")
    _write_json(db, "annual_rates:" + plan.id, config, actor)


def pricing(db, plan, referral=False):
    config = rates(db, plan)
    day = today()
    normal, end = calculate(config.get("regular", {}), plan.price, day)
    special, special_end = calculate(config.get("referral", {}), plan.referral_price or plan.price, day)
    name = annual_name(end or academic_end(day)) if plan.period == "yearly" else plan.name
    special_name = annual_name(special_end or academic_end(day)) if plan.period == "yearly" else plan.name
    regular_active = plan.active and (end is None or normal > 0)
    referral_active = plan.active and (special_end is None or special > 0)
    return dict(price=normal, referral_price=special, name=special_name if referral else name,
                referral_name=special_name, active=referral_active if referral else regular_active,
                referral_active=referral_active)


def quote(db, plan, referral):
    rate = rates(db, plan).get("referral" if referral else "regular", {})
    fixed = (plan.referral_price or plan.price) if referral else plan.price
    day = today()
    amount, end = calculate(rate, fixed, day)
    if end and not amount:
        raise HTTPException(409, "تاریخ پایان این طرح گذشته است. طرح دیگری انتخاب کنید.")
    expiry = end_of_day(end or academic_end(day)) if plan.period == "yearly" else None
    return dict(amount=amount, custom_expires_at=expiry)

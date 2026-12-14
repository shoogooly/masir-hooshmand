import unicodedata
import jdatetime
from datetime import datetime, timedelta, timezone
from typing import Literal
from zoneinfo import ZoneInfo
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, field_validator
from sqlalchemy import select, update, and_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.competition_models import CompetitionMember, CompetitionInterval
from app.core.security import roles
from app.db.session import get_db
from app.models import User, utcnow

router = APIRouter()
student = roles("student")


def aware(value):
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value


def period_start(now: datetime, period: str):
    local = now.astimezone(ZoneInfo("Asia/Tehran"))
    day = local.replace(hour=3, minute=0, second=0, microsecond=0)
    if local < day:
        day -= timedelta(days=1)
    if period == "weekly":
        day -= timedelta(days=(day.weekday() - 4) % 7)
    if period == "monthly":
        jalali = jdatetime.date.fromgregorian(date=day.date())
        day = month_boundary(jalali.year, jalali.month)
    return day.astimezone(timezone.utc) if period != "all" else None


def month_boundary(year, month):
    date = jdatetime.date(year, month, 1).togregorian()
    return datetime(date.year, date.month, date.day, 3, tzinfo=ZoneInfo("Asia/Tehran"))


def previous_boundary(end, period):
    if period == "weekly":
        return end - timedelta(days=7)
    jalali = jdatetime.date.fromgregorian(date=end.astimezone(ZoneInfo("Asia/Tehran")).date())
    year, month = (jalali.year - 1, 12) if jalali.month == 1 else (jalali.year, jalali.month - 1)
    return month_boundary(year, month).astimezone(timezone.utc)


def boundary_label(value):
    return jdatetime.date.fromgregorian(date=value.astimezone(ZoneInfo("Asia/Tehran")).date()).strftime("%Y/%m/%d")


def competition_snapshot(db, boundary):
    condition = CompetitionInterval.user_id == CompetitionMember.user_id
    if boundary:
        condition = and_(condition, CompetitionInterval.ended_at > boundary)
    return db.execute(select(
        CompetitionMember.user_id, CompetitionMember.username, CompetitionMember.running_since,
        CompetitionInterval.started_at, CompetitionInterval.ended_at
    ).select_from(CompetitionMember).join(User, User.id == CompetitionMember.user_id)
      .outerjoin(CompetitionInterval, condition)
      .where(User.role == "student", User.status == "active")).all()


def rank_snapshot(records, boundary, end, viewer):
    totals, identities = {}, {}
    for person, username, running, first, last in records:
        if person not in totals:
            identities[person] = username
            totals[person] = 0.0
            if running:
                start = max(aware(running), boundary) if boundary else aware(running)
                totals[person] += max(0, (end - start).total_seconds())
        if first:
            start = max(aware(first), boundary) if boundary else aware(first)
            totals[person] += max(0, (min(aware(last), end) - start).total_seconds())
    rows = [{"username": name, "seconds": int(totals[person]), "is_me": person == viewer}
            for person, name in identities.items()]
    rows.sort(key=lambda row: (-row["seconds"], row["username"]))
    return rows


class Identity(BaseModel):
    username: str

    @field_validator("username")
    @classmethod
    def normalize(cls, value):
        value = unicodedata.normalize("NFKC", value).strip().casefold().replace("ي", "ی").replace("ك", "ک")
        if not 3 <= len(value) <= 32 or not all(c.isalnum() or c == "_" for c in value):
            raise ValueError("نام کاربری باید ۳ تا ۳۲ حرف، عدد یا زیرخط باشد")
        return value


def member(db, user):
    record = db.get(CompetitionMember, user.id)
    if record is None:
        raise HTTPException(409, "ابتدا نام کاربری رقابت را ثبت کنید")
    return record


def state(db, user, now):
    boundary = period_start(now, "daily")
    records = db.execute(select(
        CompetitionMember.username, CompetitionMember.running_since,
        CompetitionInterval.started_at, CompetitionInterval.ended_at
    ).select_from(CompetitionMember).outerjoin(CompetitionInterval, and_(
        CompetitionInterval.user_id == CompetitionMember.user_id, CompetitionInterval.ended_at > boundary
    )).where(CompetitionMember.user_id == user.id)).all()
    username, running = records[0][:2] if records else ("", None)
    elapsed = 0.0
    for _, _, first, last in records:
        if first:
            elapsed += max(0, (min(aware(last), now) - max(aware(first), boundary)).total_seconds())
    if running:
        elapsed += max(0, (now - max(aware(running), boundary)).total_seconds())
    return {"username": username, "running": running is not None,
            "session_seconds": int(elapsed), "server_time": now}

@router.get("/students/competition")
def status(user=Depends(student), db: Session = Depends(get_db)):
    return {"success": True, "data": state(db, user, utcnow())}


@router.put("/students/competition/username")
def identity(payload: Identity, user=Depends(student), db: Session = Depends(get_db)):
    record = db.get(CompetitionMember, user.id)
    if record:
        record.username = payload.username
    else:
        db.add(CompetitionMember(user_id=user.id, username=payload.username))
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "این نام کاربری قبلاً انتخاب شده است")
    return {"success": True, "data": state(db, user, utcnow())}


@router.post("/students/competition/start")
def start(user=Depends(student), db: Session = Depends(get_db)):
    member(db, user)
    db.execute(update(CompetitionMember).where(
        CompetitionMember.user_id == user.id, CompetitionMember.running_since.is_(None)
    ).values(running_since=utcnow()))
    db.commit()
    db.expire_all()
    return {"success": True, "data": state(db, user, utcnow())}


@router.post("/students/competition/pause")
def pause(user=Depends(student), db: Session = Depends(get_db)):
    record = member(db, user)
    since = record.running_since
    now = utcnow()
    if since is not None:
        result = db.execute(update(CompetitionMember).where(
            CompetitionMember.user_id == user.id, CompetitionMember.running_since == since
        ).values(running_since=None), execution_options={"synchronize_session": False})
        if result.rowcount:
            db.add(CompetitionInterval(user_id=user.id, started_at=aware(since), ended_at=now))
    db.commit()
    db.expire_all()
    return {"success": True, "data": state(db, user, now)}


@router.get("/students/competition/leaderboard")
def leaderboard(period: Literal["daily", "weekly", "monthly", "all"] = "daily",
                user=Depends(student), db: Session = Depends(get_db)):
    now = utcnow()
    boundary = period_start(now, period)
    records = competition_snapshot(db, boundary)
    active = sorted({username for _, username, running, _, _ in records if running})
    rows = rank_snapshot(records, boundary, now, user.id)
    return {"success": True, "data": {"rows": rows, "active_usernames": active, "server_time": now, "period_start": boundary}}


@router.get("/students/competition/history")
def history(period: Literal["weekly", "monthly"] = "weekly",
            user=Depends(student), db: Session = Depends(get_db)):
    now = utcnow()
    current_start = period_start(now, period)
    school_date = jdatetime.date.fromgregorian(date=now.astimezone(ZoneInfo("Asia/Tehran")).date())
    school_year = school_date.year if school_date.month >= 7 else school_date.year - 1
    academic_start = month_boundary(school_year, 7).astimezone(timezone.utc)
    if now < academic_start:
        school_year -= 1
        academic_start = month_boundary(school_year, 7).astimezone(timezone.utc)
    windows = []
    end = current_start
    # Include five complete recent periods and every complete period in this school year.
    while len(windows) < 5 or end > academic_start:
        start = previous_boundary(end, period)
        windows.append((start, end))
        end = start
    snapshot = competition_snapshot(db, windows[-1][0])
    recent, records = [], []
    for index, (start, end) in enumerate(windows):
        label = boundary_label(start) + " تا " + boundary_label(end - timedelta(seconds=1))
        rows = [row for row in rank_snapshot(snapshot, start, end, user.id) if row["seconds"] > 0][:5]
        if index < 5:
            recent.append({"label": label, "start": start, "end": end, "rows": rows})
        if start >= academic_start:
            records.extend({**row, "label": label} for row in rows)
    records.sort(key=lambda row: (-row["seconds"], row["username"], row["label"]))
    return {"success": True, "data": {
        "period": period, "academic_year": str(school_year) + "–" + str(school_year + 1),
        "records": records[:5], "periods": recent}}
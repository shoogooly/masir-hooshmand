import unicodedata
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
    return day.astimezone(timezone.utc) if period != "all" else None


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
def leaderboard(period: Literal["daily", "weekly", "all"] = "daily",
                user=Depends(student), db: Session = Depends(get_db)):
    now = utcnow()
    boundary = period_start(now, period)
    join_condition = CompetitionInterval.user_id == CompetitionMember.user_id
    if boundary:
        join_condition = and_(join_condition, CompetitionInterval.ended_at > boundary)
    records = db.execute(select(
        CompetitionMember.user_id, CompetitionMember.username, CompetitionMember.running_since,
        CompetitionInterval.started_at, CompetitionInterval.ended_at
    ).select_from(CompetitionMember).join(User, User.id == CompetitionMember.user_id).outerjoin(CompetitionInterval, join_condition).where(
        User.role == "student", User.status == "active"))
    totals = {}
    identities = {}
    for person, username, running, first, last in records:
        if person not in totals:
            totals[person] = 0.0
            identities[person] = username
            if running:
                running_start = max(aware(running), boundary) if boundary else aware(running)
                totals[person] += max(0, (now - running_start).total_seconds())
        if first:
            first = max(aware(first), boundary) if boundary else aware(first)
            totals[person] += max(0, (min(aware(last), now) - first).total_seconds())
    rows = [{"username": name, "seconds": int(totals[person]), "is_me": person == user.id}
            for person, name in identities.items()]
    rows.sort(key=lambda row: (-row["seconds"], row["username"]))
    return {"success": True, "data": {"rows": rows, "server_time": now, "period_start": boundary}}

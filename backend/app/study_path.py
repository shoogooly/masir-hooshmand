"""Annual study path, recomputed locally each Tehran day and on advisor requests."""
import json
import logging
from collections import defaultdict
from datetime import datetime, time, timedelta

import jdatetime
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert

from app.advisor_statistics import jalali, upcoming_exams
from app.ai_curriculum import topic_name, weekly_curriculum
from app.ai_models import StudentStudyPath
from app.ai_preparation import normalize, preparation
from app.ai_year import add_year_evidence
from app.book_service import inventory
from app.db.session import SessionLocal
from app.models import (AssignedExam, AssignedExamSheet, ExamSession, ExternalExamResult,
                        StudentProfile, User, utcnow)
from app.study_reporting import IRAN, schedule_date, report_day_key, legacy_report


def academic_year(day):
    d = jdatetime.date.fromgregorian(date=day)
    return d.year - (d.month < 7)


def year_exams(db, student_id, start, end):
    """Aggregate all submitted results without sending answer sheets to the model."""
    lower = datetime.combine(schedule_date(start), time.min, IRAN)
    upper = datetime.combine(end + timedelta(days=1), time.min, IRAN)
    totals = defaultdict(list)
    site = db.scalars(select(AssignedExamSheet.result_json).join(
        AssignedExam, AssignedExam.id == AssignedExamSheet.exam_id).where(
        AssignedExam.student_id == student_id, AssignedExamSheet.submitted_at >= lower,
        AssignedExamSheet.submitted_at < upper)).all()
    external = db.scalars(select(ExternalExamResult.details_json).where(
        ExternalExamResult.student_id == student_id, ExternalExamResult.exam_date >= start,
        ExternalExamResult.exam_date <= jalali(end))).all()
    for raw in site + external:
        data = json.loads(raw or "{}")
        for r in data.get("sections", []) + data.get("subjects", []):
            subject = normalize(r.get("name") or r.get("title") or "")
            count = r.get("total_questions") or r.get("total")
            correct = r.get("correct_count", r.get("correct"))
            if subject and count and correct is not None:
                totals[subject].append((correct, count))
    legacy = db.scalars(select(ExamSession.score).where(
        ExamSession.student_id == student_id, ExamSession.status == "submitted",
        ExamSession.submitted_at >= lower, ExamSession.submitted_at < upper)).all()
    scores = [score for score in legacy if score is not None]
    return dict(site=len(site)+len(legacy), external=len(external),
                legacy_mean=round(sum(scores)/len(scores), 1) if scores else None,
                subjects={s:dict(sections=len(values), correct_pct=round(
                    100*sum(c for c,n in values)/sum(n for c,n in values), 1)) for s,values in totals.items()})


def milestones(ranked, books, year, target):
    """Retain the complete topic order and a compact month-by-month plan for the provider."""
    schedule = defaultdict(lambda: defaultdict(list))
    for subject, rows in ranked.items():
        for row in rows:
            schedule[row["target_date"][:7]][subject].append(dict(
                topic=topic_name(row), due=row["target_date"], dated=row["hard_deadline"],
                reported=row["progress"]=="reported", signal=row.get("year", {}).get("signal","unknown")))
    # A book-only course can still progress in chapter order when no syllabus exists.
    for book in books:
        subject = normalize(book["subject"] or "")
        if not subject or subject in ranked or not book["topics"]:
            continue
        for i, t in enumerate(book["topics"]):
            offset = i*9//len(book["topics"])
            month = f"{year+(offset>=6)}/{(offset+6)%12+1:02d}"
            schedule[month][subject].append(dict(
                topic=" · ".join(filter(None, (book["title"],t.get("chapter"),t["title"],t.get("subtitle")))),
                due=None, dated=False, reported=bool(t.get("year",{}).get("done")),
                signal=t.get("year",{}).get("signal","unknown")))
    checkpoints = {}
    for month in sorted(schedule):
        checkpoints[month] = {}
        for subject, rows in schedule[month].items():
            remaining = [r for r in rows if not r["reported"]]
            checkpoints[month][subject] = dict(total=len(rows), remaining=len(remaining),
                overdue=sum((r["due"] < jalali(target) if r["due"] else month < jalali(target)[:7])
                            for r in remaining),
                review=sum(r["signal"]=="needs_practice" for r in rows),
                next_topic=remaining[0]["topic"][:100] if remaining else None)
    return checkpoints, schedule


def weekly_priorities(schedule, stats, goal, target):
    """Allocate the observed week budget across active courses, with evidence for each priority."""
    capacities = [d["capacity"]["minutes"] for d in stats["preparation"]]
    budget = sum(capacities) if all(m is not None for m in capacities) else None
    current = jalali(target)[:7]
    near = jalali(target + timedelta(days=13))
    grouped = defaultdict(list)
    for month, subjects in schedule.items():
        for subject, rows in subjects.items():
            grouped[subject].extend((month, r) for r in rows)
    for d in stats["preparation"]:
        for task in d["required"]:
            grouped.setdefault(normalize(task["subject"]), [])
    for subject in stats["year"]["subjects"]:
        grouped.setdefault(subject, [])
    priorities = []
    for subject, entries in grouped.items():
        upcoming = [exam for exam in stats["school_exams"] if exam["days_from_start"] <= 14 and
                    f" {subject} " in f" {normalize(exam['subject'])} "]
        school = sum(any(normalize(t["subject"]) == subject and t.get("school_tomorrow")
                         for t in d["required"]) for d in stats["preparation"])
        due = [r for month,r in entries if not r["reported"] and
               (month <= current or (r["due"] and r["due"] <= near))]
        weak = [r for _,r in entries if r["signal"]=="needs_practice"]
        signal = stats["year"]["subjects"].get(subject, {}).get("signal","unknown")
        exam_score = stats["year"]["exam_results"]["subjects"].get(subject, {}).get("correct_pct")
        needs_help = signal == "needs_practice" or (exam_score is not None and exam_score < 60)
        in_goal = f" {subject} " in f" {normalize(goal or '')} "
        if not (due or weak or upcoming or school or needs_help or in_goal):
            continue
        weight = 1 + 3*bool(upcoming) + 2*needs_help + min(3,len(due)) + min(3,school) + in_goal
        focus = list(dict.fromkeys(r["topic"][:100] for r in due+weak))[:3]
        priorities.append(dict(subject=subject, focus=focus, school_days=school, due=len(due),
                               exam=upcoming[0]["exam_date"] if upcoming else None,
                               needs_practice=needs_help, goal_match=in_goal, weight=weight))
    priorities.sort(key=lambda p: -p["weight"])
    total = sum(p["weight"] for p in priorities)
    for row in priorities:
        weight = row.pop("weight")
        row["suggested_minutes"] = budget * weight // total if budget is not None else None
        performance = stats["year"]["subjects"].get(row["subject"], {})
        rate = performance.get("questions_per_hour")
        minutes = row["suggested_minutes"]
        # Keep half the session for learning and corrections. A single sample is insufficient.
        row["suggested_questions"] = (round(minutes*rate/120)
            if minutes is not None and rate and performance.get("pace_samples", 0)>=2 else None)
    return priorities


def build_path(db, student_id, context, calendar, target, now, curriculum=None, *, save=False, draft_advisor_id=None):
    today = now.astimezone(IRAN).date()
    year = academic_year(target)
    profile = context["student_profile"]
    stats = context["advisor_statistics"]
    plans, reports = add_year_evidence(db, student_id, context, calendar, target, now)
    if draft_advisor_id:
        from app.ai_block_time import add_block_history
        add_block_history(stats["preparation"], plans, draft_advisor_id, target)
    data = stats["year"]
    data["exam_results"] = year_exams(db, student_id, data["start"], min(target, today))
    ranked = weekly_curriculum(calendar, year, target)
    if curriculum is not None:
        curriculum.update(ranked)
    context["academic_calendar"] = calendar
    checkpoints, schedule = milestones(ranked, context["available_books"], year, target)
    path = dict(as_of=jalali(today), target=jalali(target), start=data["start"],
                grade=profile.get("grade"), major=profile.get("major"), goal=profile.get("goal"),
                checkpoints=checkpoints, priorities=weekly_priorities(schedule, stats, profile.get("goal"), target))
    previous = db.get(StudentStudyPath, (student_id, year))
    if previous:
        old = json.loads(previous.data_json)
        path["previous"] = dict(as_of=old["as_of"], goal=old["goal"], totals=old["year"]["totals"])
    context["study_path"] = path
    if not save or target != today:
        return plans, reports
    snapshot = {k:v for k,v in path.items() if k != "previous"}
    snapshot.update(year=data, schedule=schedule, exams=stats["school_exams"], days=stats["preparation"])
    # Avoid a growing history of daily copies or replacing today's path with a hypothetical draft.
    insert = sqlite_insert if db.get_bind().dialect.name == "sqlite" else pg_insert
    values = dict(as_of=today, data_json=json.dumps(snapshot, ensure_ascii=False))
    db.execute(insert(StudentStudyPath).values(student_id=student_id, year=year, **values)
               .on_conflict_do_update(index_elements=["student_id", "year"], set_=values,
                                      where=StudentStudyPath.as_of <= today))
    if previous:
        db.expire(previous)
    return snapshot


def student_guidance(db, student_id, profile, books, calendar, now):
    """Reuse current year calculations, without advisor evaluations, internal notes or AI reviews."""
    local = now.astimezone(IRAN)
    today = local.date()
    exams = upcoming_exams(db, student_id, today)
    days = preparation(profile, exams, today)
    stats = dict(school_exams=exams, preparation=days)
    scratch = dict(student_profile=profile, available_books=books, advisor_statistics=stats)
    plans, reports = build_path(db, student_id, scratch, calendar, today, now)
    # Plans are ordered newest first. Even a deliberately empty day supersedes older assignments.
    for offset, day in enumerate(days):
        day["published"] = None
        for plan in plans:
            key = report_day_key(plan, today + timedelta(days=offset))
            if not key:
                continue
            activities = []
            for a in sorted((a for a in plan.activities if a.day == key), key=lambda a:a.start_time):
                report = reports.get((plan.id, "activity:"+a.id), legacy_report(a))
                item = dict(subject=a.subject, title=a.title, minutes=a.planned_minutes,
                            questions=a.book_question_count, report=report)
                if plan.plan_mode == "timed":
                    item.update(start=a.start_time, end=a.end_time)
                activities.append(item)
            day["published"] = dict(mode=plan.plan_mode, mission=plan.weekly_mission[:500],
                                    activities=activities, daily_report=reports.get((plan.id,"day:"+key), {}))
            break
    return dict(tehran_time=local.strftime("%H:%M"), week=days, exams=exams,
                year=stats["year"], priorities=scratch["study_path"]["priorities"])


def refresh(db, student_id, now):
    from app.ai_service import calendar_for, parse
    today = now.astimezone(IRAN).date()
    profile = db.scalar(select(StudentProfile).where(StudentProfile.user_id == student_id))
    details = dict(grade=profile.grade, major=profile.major, goal=profile.goal,
                   school_schedule=parse(profile.school_schedule_json, {}),
                   extra_classes=parse(profile.extra_classes_json, {})) if profile else {}
    exams = upcoming_exams(db, student_id, today)
    stats = dict(school_exams=exams, preparation=preparation(details, exams, today))
    context = dict(student_profile=details, available_books=inventory(db, student_id), advisor_statistics=stats)
    return build_path(db, student_id, context, calendar_for(db, student_id, profile, True), today, now, save=True)


def daily_tick(stop=None):
    now = utcnow()
    today = now.astimezone(IRAN).date()
    with SessionLocal() as db:
        completed = select(StudentStudyPath.student_id).where(
            StudentStudyPath.year == academic_year(today), StudentStudyPath.as_of >= today)
        ids = db.scalars(select(User.id).where(User.role=="student", User.status=="active",
                         User.id.not_in(completed)).order_by(User.id).limit(50)).all()
    for student_id in ids:
        if stop and stop.is_set():
            return
        try:
            with SessionLocal() as db:
                refresh(db, student_id, now)
                db.commit()
        except Exception:
            logging.getLogger(__name__).warning("Daily study path deferred")

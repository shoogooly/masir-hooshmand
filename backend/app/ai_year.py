"""Student-scoped academic year evidence for advisor analysis and planning."""
import json
from collections import defaultdict
from datetime import datetime, time
from statistics import median

import jdatetime
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.advisor_statistics import collect, jalali
from app.ai_preparation import normalize
from app.models import WeeklyPlan, StudyReport
from app.study_reporting import IRAN, schedule_date


def evidence(rows):
    completed = [r for r in rows if r["status"] == "done"]
    answered = [r for r in completed if r["questions"]]
    scored = [r for r in answered if r["correct"] is not None]
    total = sum(r["questions"] for r in scored)
    accuracy = round(100 * sum(r["correct"] for r in scored) / total, 1) if total else None
    dates = {r["date"] for r in completed}
    # Repetition alone does not demonstrate mastery.
    level = "unknown"
    if total >= 10 and len({r["date"] for r in scored}) >= 2:
        level = "strong" if accuracy >= 80 else "needs_practice" if accuracy < 60 else "developing"
    return dict(assigned=len(rows), done=len(completed), study_days=len(dates),
                skipped=sum(r["status"] == "not_done" for r in rows),
                last_done=jalali(max(dates)) if dates else None,
                minutes=sum(r["minutes"] or 0 for r in completed),
                practice_sessions=len(answered), questions=sum(r["questions"] for r in answered),
                scored=total, correct_pct=accuracy, signal=level)


def measure_year(rows, books, calendar, checklist, exams, target):
    subjects, labels, daily = defaultdict(list), defaultdict(list), defaultdict(list)
    unlinked = defaultdict(list)
    nodes = (calendar or {}).get("nodes", [])
    lookup = defaultdict(list)
    for node in nodes:
        lookup[normalize(node["subject"]), normalize(node["title"])].append(node["id"])
    equivalents = {}
    for book in books:
        for topic in book["topics"]:
            matches = lookup[normalize(book["subject"] or ""), normalize(topic["title"])]
            if topic.get("calendar_topic_id"):
                equivalents["book:"+topic["id"]] = topic["calendar_topic_id"]
            elif len(matches) == 1 and (not book.get("grade") or book["grade"] == calendar["grade"]):
                equivalents["book:"+topic["id"]] = matches[0]
    for row in rows:
        subject = normalize(row["subject"])
        subjects[subject].append(row)
        daily[row["date"]].append(row)
        keys = set(row["labels"])
        for key in list(keys):
            if key in equivalents:
                keys.add("calendar:"+equivalents[key])
            elif key.startswith("text:"):
                matches = lookup[subject, normalize(key[5:])]
                if len(matches) == 1:
                    keys.add("calendar:"+matches[0])
                else:
                    unlinked[subject, key[5:]].append(row)
                keys.remove(key)
        for key in keys:
            # One interval report has one total. Do not credit it in full to multiple topics.
            shared = sum(k.split(":")[0] == key.split(":")[0] for k in keys) > 1
            labels[key].append(dict(row, questions=None, correct=None, minutes=None) if shared else row)

    for node in nodes:
        if entries := labels.get("calendar:"+node["id"]):
            node["year"] = evidence(entries)
    for book in books:
        for topic in book["topics"]:
            if entries := labels.get("book:"+topic["id"]):
                topic["year"] = evidence(entries)
    totals = {s:evidence(entries) for s,entries in subjects.items()}
    for subject, entries in subjects.items():
        # Use a recent typical session, not a single unusually fast or slow report.
        recent = sorted(entries, key=lambda r: r["date"], reverse=True)
        timed = [r for r in recent if r["status"]=="done" and r["minutes"] and r["questions"]][:12]
        durations = [r["minutes"] for r in recent if r["status"]=="done" and r["minutes"]][:12]
        totals[subject].update(
            typical_session_minutes=round(median(durations)) if durations else None,
            questions_per_hour=round(median(60*r["questions"]/r["minutes"] for r in timed), 2) if timed else None,
            pace_samples=len(timed))
    # Only use days with time evidence and no unreported intervals.
    samples = {}
    for day, entries in daily.items():
        if day < target and all(r["status"] == "not_done" or (r["status"] == "done" and r["minutes"] is not None) for r in entries):
            samples[day] = sum(r["minutes"] or 0 for r in entries)
    recent = sorted(samples, reverse=True)
    for day in checklist:
        weekday = schedule_date(day["date"]).weekday()
        matches = [d for d in recent if d.weekday() == weekday][:8]
        window = matches if len(matches) >= 2 else recent[:28]
        day["capacity"] = dict(minutes=round(median(samples[d] for d in window)) if window else None,
                               samples=len(window), basis="weekday" if len(matches)>=2 else "recent_days")
    for exam in exams:
        name = normalize(exam["subject"].removeprefix("امتحان "))
        name = max((s for s in subjects if f" {s} " in f" {name} "), key=len, default=name)
        stats = totals.get(name, {})
        signal = stats.get("signal", "unknown")
        exam["subject_signal"] = signal
        exam["suggested_sessions"] = []
        rate = (stats.get("questions_per_hour") or 0) / 60
        for day in checklist:
            if day["date"] not in exam["preparation_dates"]:
                continue
            minutes = {"strong":25, "needs_practice":60, "developing":45}.get(signal, 30)
            capacity = day["capacity"]["minutes"]
            if capacity is not None:
                minutes = min(minutes, capacity // max(1, len(day["required"])))
            questions = max(1, round(minutes * rate / 2)) if rate and minutes else None
            exam["suggested_sessions"].append(dict(date=day["date"], minutes=minutes, questions=questions))
            for task in day["required"]:
                if task.get("exam") == exam["exam_date"] and name in normalize(task["subject"]):
                    task.update(suggested_minutes=minutes, suggested_questions=questions)
    return dict(subjects=totals, days_with_complete_reports=len(samples),
                days_until_end_of_khordad=max(0, (school_end(target)-target).days),
                unlinked_topics=[dict(subject=s, topic=t[:100], **evidence(v)) for (s,t),v in unlinked.items()][:25])


def school_end(target):
    day = jdatetime.date.fromgregorian(date=target)
    return jdatetime.date(day.year + (day.month >= 7), 3, 31).togregorian()


def add_year_evidence(db, student_id, context, calendar, target, now):
    day = jdatetime.date.fromgregorian(date=target)
    start = jdatetime.date(day.year - (day.month < 7), 7, 1).togregorian()
    plans = db.scalars(select(WeeklyPlan).where(
        WeeklyPlan.student_id == student_id, WeeklyPlan.status == "published",
        (WeeklyPlan.ends_at.is_(None)) | (WeeklyPlan.ends_at >= datetime.combine(start, time.min, IRAN))
    ).options(selectinload(WeeklyPlan.activities)).order_by(
        WeeklyPlan.published_at.desc(), WeeklyPlan.created_at.desc())).all()
    reports = {(r.plan_id, r.scope): json.loads(r.data_json) for r in db.scalars(
        select(StudyReport).where(StudyReport.plan_id.in_([p.id for p in plans])))}
    books = context["available_books"]
    rows, _ = collect(plans, reports, context["student_profile"].get("grade"), books, calendar, now.astimezone(IRAN))
    rows = [r for r in rows if r["date"] and start <= r["date"] <= target]
    stats = context["advisor_statistics"]
    stats["year"] = measure_year(rows, books, calendar, stats["preparation"], stats["school_exams"], target)
    stats["year"]["start"] = jalali(start)
    monthly = defaultdict(list)
    for row in rows:
        monthly[jalali(row["date"])[:7]].append(row)
    stats["year"]["months"] = {m: evidence(monthly[m]) for m in sorted(monthly)}
    stats["year"]["totals"] = evidence(rows)
    return plans, reports

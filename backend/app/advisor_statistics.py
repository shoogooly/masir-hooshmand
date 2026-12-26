"""Deterministic evidence for advisor tools. Never added to student chat."""
import json
import re
from collections import defaultdict
from datetime import datetime, time, timedelta, timezone
from statistics import correlation, StatisticsError

import jdatetime
from sqlalchemy import select

from app.ai_models import AIAnalysis
from app.book_service import activity_allocations
from app.competition_models import CompetitionInterval, CompetitionMember
from app.models import Insight, SchoolExam
from app.study_reporting import IRAN, aware, legacy_report, schedule_date

DAY = timedelta(days=1)
REVIEW_GAPS = (1, 3, 7, 14, 30)
GRADES = ("هفتم", "هشتم", "نهم", "دهم", "یازدهم", "دوازدهم")
GRADE = re.compile(r"\b(" + "|".join(GRADES) + r")\b|پایه\s*(1[012]|[789])\b")

GUIDANCE = """
Distinguish interest from proficiency and compliance. Compare the student's own recent statements in
human_chat (from_student, recipient.role=advisor) and ai_chat.student with reported minutes, typical
session length, done/skipped counts, coverage and accuracy. Use direct subject-specific statements
as tentative dated preferences only. Never attribute comments by the advisor or assistant to the student.
More time can mean difficulty, not enthusiasm. Missing or conflicting evidence means unknown.
Adapt session length, breaks and sequencing, not the removal of difficult or disliked courses.
Use suggested_questions as a weekly estimate including exam practice, based on the student's median
pace and half the available study time reserved for practice. With sparse evidence start with a short
diagnostic set, not a confident estimate. Distinguish written questions from tests.
Use study_path, its monthly checkpoints and next priorities as the backbone of every daily plan.
Use study_path.priorities suggested_minutes as flexible weekly totals, never add exam sessions on top
of that budget. Interpret the full goal in context even if it does not explicitly mention a course.
Adapt to dated exams, remaining time and updated evidence while respecting the student goal.
Use year.subjects and each calendar/book topic's year data to compare academic-year assignments,
study days, question practice, skips, accuracy and remaining time against goals. Book and calendar
records may describe the same work; never add them together. Subject signal is a practice proxy,
not an exam score. Repeated reading alone cannot demonstrate mastery. Cross-check recent test
results, topic coverage and advisor evaluation. Unknown evidence calls for diagnostic practice.
Use each preparation day capacity (median reported minutes), upcoming school_exams suggested_sessions,
and time remaining before each deadline to adapt workload, review and practice to the student.
Use advisor_statistics computed by Mahyaad for this student. Use the supplied numbers rather than
estimating from the truncated raw history. Reference subject/grade completion, weekly changes,
questions/hour and accuracy, repeated explicit skips, timed slot evidence, sleep/focus associations,
and competition vs reported time. Missing reports or a missing timer are unknown, never failure or
dishonesty. Scheduled hours are proxies, not observed study start times. Correlation is not causation.
Use preparation.required for tomorrow’s school lessons on each date, including Friday for Saturday.
Use exam preparation dates BEFORE exams and due spaced reviews in the target week, adapted to
reported capacity. Avoid overload and flag overdue or infeasible work. Compare prior AI analyses,
approved recommendations and advisor missions with the before/after evidence. Never assume a
suggestion was implemented or caused a change. State gaps when samples are insufficient.
completion_pct uses only explicit done/skipped statuses; coverage_pct measures reporting.
execution_pct averages capped time and question ratios against assigned work. A low reported
ratio with missing times or incomplete coverage is not evidence that the work was not done.
Timer days start at 03:00 Tehran; reports are attributed to their scheduled date.
For follow-up, compare equal windows of up to seven full days on either side, excluding the event day.
"""


def jalali(day):
    return jdatetime.date.fromgregorian(date=day).strftime("%Y/%m/%d")


def percent(value, goal):
    return round(100 * value / goal, 1) if goal else None


def group(items, key):
    groups = defaultdict(list)
    for item in items:
        groups[key(item)].append(item)
    return groups


def metrics(rows):
    # Completion of assigned work and how much was actually reported are separate.
    done = sum(r["status"] == "done" for r in rows)
    skipped = sum(r["status"] == "not_done" for r in rows)
    planned = sum(r["planned"] for r in rows)
    assigned = sum(r["assigned"] for r in rows)
    assigned_answers = sum(r["questions"] or 0 for r in rows if r["assigned"])
    actual = sum(r["minutes"] or 0 for r in rows)
    questions = sum(r["questions"] or 0 for r in rows)
    timed = [r for r in rows if r["minutes"] and r["questions"] and r["test"]]
    scored = [r for r in rows if r["correct"] is not None and r["questions"]]
    # Same capped time/question weighting as the advisor's planner table.
    ratios = [min(1, value/goal) for value,goal in ((actual,planned),(assigned_answers,assigned)) if goal]
    execution = round(100*sum(ratios)/len(ratios),1) if ratios and done+skipped else None
    return dict(execution_pct=execution, intervals=len(rows), done=done, skipped=skipped, unknown=len(rows)-done-skipped,
                completion_pct=percent(done, done+skipped), coverage_pct=percent(done+skipped, len(rows)),
                planned_minutes=planned, reported_minutes=actual, minutes_pct=percent(actual, planned),
                assigned_questions=assigned, reported_questions=questions, questions_pct=percent(assigned_answers, assigned),
                minutes_samples=sum(r["minutes"] is not None for r in rows),
                test_intervals=len(timed),
                tests_per_hour=round(60*sum(r["questions"] for r in timed)/sum(r["minutes"] for r in timed), 2) if timed else None,
                correct_pct=percent(sum(r["correct"] for r in scored), sum(r["questions"] for r in scored)))


def subject_trends(rows):
    result = []
    for (subject, grade), entries in group(rows, lambda r: (r["subject"], r["grade"])).items():
        weeks = group([r for r in entries if r["date"]], lambda r: r["date"] - DAY*((r["date"].weekday()+2)%7))
        trend = []
        for start in sorted(weeks)[-8:]:
            m = metrics(weeks[start])
            trend.append({"week_start": jalali(start), **{k:m[k] for k in (
                "execution_pct", "completion_pct", "coverage_pct", "minutes_pct", "questions_pct", "tests_per_hour", "correct_pct")}})
        if len(trend) >= 2:
            a, b = trend[-2:]
            delta = {k:round(b[k]-a[k], 2) for k in b if k != "week_start" and a[k] is not None and b[k] is not None}
        else:
            delta = {}
        result.append(dict(subject=subject, grade=grade, **metrics(entries), weeks=trend, last_change=delta))
    return sorted(result, key=lambda x: -x["intervals"])[:40]


def collect(plans, reports, profile_grade, books, calendar, now):
    topics = {t["id"]:(b,t) for b in books for t in b["topics"]}
    nodes = {n["id"]:n for n in (calendar or {}).get("nodes", [])}
    rows, daily, seen = [], {}, set()
    for plan in sorted(plans, key=lambda p: aware(p.published_at or p.created_at), reverse=True):
        dates = {d.get("key") or d.get("label"):schedule_date(d.get("date"))
                 for d in json.loads(plan.schedule_days_json or "[]")}
        # Newer publications replace the same calendar day. Never count future work as missed.
        for key, day in dates.items():
            if day and day not in seen and day <= now.date():
                daily[day] = reports.get((plan.id, "day:"+key), {})
        for a in plan.activities:
            day = dates.get(a.day)
            report = reports.get((plan.id, "activity:"+a.id), legacy_report(a))
            status = report.get("status")
            if day in seen or (day and day > now.date()):
                continue
            if day == now.date() and not status and (plan.plan_mode == "volume" or a.end_time > now.strftime("%H:%M")):
                continue
            if a.title.strip().startswith(("مدرسه", "حضور در مدرسه", "کلاس تقویتی", "استراحت")):
                continue
            links = json.loads(a.calendar_topic_ids_json or "[]")
            parts = activity_allocations(a)
            book, _ = topics.get(a.book_topic_id, ({}, {}))
            match = GRADE.search(a.subject+" "+a.title.split("\n")[0])
            grade = book.get("grade")
            if grade not in GRADES:
                grade = (match[1] or GRADES[int(match[2])-7]) if match else (
                    (calendar or {}).get("grade") if links else None) or profile_grade
            subject = GRADE.sub("", a.subject).strip()
            if subject in ("", "عمومی", "برنامه"):
                subject = book.get("subject") or next((nodes[k]["subject"] for k in links if k in nodes), "عمومی")
            labels = {}
            for part in parts:
                source, topic = topics.get(part["topic_id"], ({}, {}))
                if topic:
                    labels["book:"+topic["id"]] = " · ".join(filter(None, (
                        source["title"], topic.get("chapter"), topic["title"], topic.get("subtitle"))))
            for link in links:
                if link in nodes:
                    labels["calendar:"+link] = nodes[link]["title"]
            if not labels:
                lines = a.title.strip().splitlines()
                text = (lines[1] if len(lines)>1 else lines[0] if lines else "").strip()
                if text and text != subject:
                    labels["text:"+text] = text
            rows.append(dict(date=day, subject=subject, grade=grade, labels=labels, status=status,
                             hour=int(a.start_time[:2]) if plan.plan_mode == "timed" else None,
                             planned=a.planned_minutes, assigned=a.book_question_count,
                             minutes=report.get("actual_minutes"), questions=report.get("question_count"),
                             correct=report.get("correct"),
                             test=all(topics.get(p["topic_id"], ({},{}))[1].get("question_type") != "written" for p in parts)))
        seen.update(d for d in dates.values() if d)
    return rows, daily


def topic_history(rows, target):
    history = defaultdict(list)
    for r in rows:
        for key, label in r["labels"].items():
            history[r["subject"], r["grade"], key, label].append(r)
    misses, reviews = [], []
    for (subject, grade, key, label), entries in history.items():
        item = dict(subject=subject, grade=grade, topic=label, source=key.split(":")[0])
        if item["source"] != "text":
            item["topic_id"] = key.split(":",1)[1]
        skipped = sum(r["status"]=="not_done" for r in entries)
        dates = sorted({r["date"] for r in entries if r["date"] and r["status"]=="done"})
        if skipped >= 2:
            misses.append(dict(**item, skipped=skipped, attempts=len(entries), last_done=jalali(dates[-1]) if dates else None))
        if dates:
            gap = REVIEW_GAPS[min(len(dates)-1, len(REVIEW_GAPS)-1)]
            due = dates[-1] + DAY*gap
            if due < target+7*DAY:
                reviews.append(dict(**item, last_done=jalali(dates[-1]), gap_days=gap, due=jalali(due),
                                    days_from_start=(due-target).days))
    return dict(repeated_skips=sorted(misses, key=lambda x:-x["skipped"])[:20],
                review_gaps_days=REVIEW_GAPS, due_reviews=sorted(reviews, key=lambda x:x["days_from_start"])[:30])


def time_patterns(rows, daily):
    slots = []
    for hour, samples in group([r for r in rows if r["hour"] is not None], lambda r:r["hour"]).items():
        m = metrics(samples)
        slots.append(dict(start_hour=hour, reports=m["done"]+m["skipped"], completion_pct=m["completion_pct"],
                          minutes_pct=m["minutes_pct"], coverage_pct=m["coverage_pct"]))
    candidates = [s for s in slots if s["reports"]>=3]
    best = max(candidates, key=lambda s:(s["completion_pct"], s["minutes_pct"], s["reports"]), default=None)
    days = {day:metrics(entries) for day,entries in group(rows, lambda r:r["date"]).items() if day}
    associations = {}
    for x, y in (("sleep_hours","focus"), ("sleep_hours","completion_pct"), ("focus","completion_pct"),
                 ("sleep_hours","reported_minutes"), ("focus","reported_minutes")):
        pairs = []
        for day, report in daily.items():
            stats = days.get(day, {})
            if y=="reported_minutes" and not stats.get("minutes_samples"):
                continue
            values = report.get(x), report.get(y, stats.get(y))
            if None not in values:
                pairs.append(values)
        try:
            coef = round(correlation(*zip(*pairs)), 3) if len(pairs)>=5 else None
        except StatisticsError:
            coef = None
        associations[x+"_vs_"+y] = dict(days=len(pairs), pearson=coef)
    return dict(best_scheduled_hour=best, scheduled_hours=slots, daily_associations=associations)


def competition(db, student_id, rows, now):
    # Compare complete competition days only, splitting sessions at Tehran 03:00.
    end = now.replace(hour=3, minute=0, second=0, microsecond=0)
    if now < end:
        end -= DAY
    start = end - 28*DAY
    member = db.get(CompetitionMember, student_id)
    if not member:
        return {"registered":False}
    sessions = list(db.execute(select(CompetitionInterval.started_at, CompetitionInterval.ended_at).where(
        CompetitionInterval.user_id==student_id, CompetitionInterval.started_at<end.astimezone(timezone.utc),
        CompetitionInterval.ended_at>start.astimezone(timezone.utc))))
    if member.running_since:
        sessions.append((member.running_since, now))
    seconds = defaultdict(float)
    for left, right in sessions:
        cursor = max(aware(left).astimezone(IRAN), start)
        stop = min(aware(right).astimezone(IRAN), end)
        while cursor < stop:
            day = (cursor-timedelta(hours=3)).date()
            edge = min(stop, datetime.combine(day+DAY, time(3), IRAN))
            seconds[day] += (edge-cursor).total_seconds()
            cursor = edge
    reported = defaultdict(int)
    for r in rows:
        day = r["date"]
        if day and r["minutes"] is not None and start.date() <= day < end.date():
            reported[day] += r["minutes"]
    days = []
    for day in sorted(seconds.keys() | reported.keys()):
        timer = round(seconds[day]/60, 1) if day in seconds else None
        delta = round(timer-reported[day], 1) if timer is not None and day in reported else None
        days.append(dict(day=jalali(day), timer_minutes=timer, report_minutes=reported.get(day), difference=delta))
    paired = [d for d in days if d["difference"] is not None]
    return dict(registered=True, days=days, paired_days=len(paired),
                paired_timer_minus_report_minutes=round(sum(d["difference"] for d in paired),1) if paired else None)


def follow_up(db, student_id, advisor_id, plans, rows, today):
    def compare(stamp):
        day = aware(stamp).astimezone(IRAN).date()
        n = max(0, min(7, (today-day).days-1))
        def window(start):
            sample = [r for r in rows if r["date"] and start <= r["date"] < start+n*DAY]
            m = metrics(sample)
            return {k:m[k] for k in ("intervals","coverage_pct","completion_pct","execution_pct","minutes_pct","questions_pct")}
        before, after = window(day-n*DAY), window(day+DAY)
        changes = {k:round(after[k]-before[k],1) for k in ("completion_pct","execution_pct","minutes_pct","questions_pct")
                   if before[k] is not None and after[k] is not None and before["coverage_pct"] and after["coverage_pct"]}
        return dict(date=jalali(day), days_each_side=n, before=before, after=after, change_points=changes)

    analyses = db.scalars(select(AIAnalysis).where(
        AIAnalysis.student_id==student_id, AIAnalysis.advisor_id==advisor_id,
        AIAnalysis.status=="completed", AIAnalysis.completed_at.is_not(None)
    ).order_by(AIAnalysis.completed_at.desc()).limit(4))
    prior = []
    for analysis in analyses:
        result = json.loads(analysis.result_json)
        prior.append(dict(**compare(analysis.completed_at), summary=result.get("summary","")[:600],
                          risk=result.get("risk"), actions=[s[:220] for s in result.get("advisor_actions",[])[:5]],
                          targets=[{k:d.get(k) for k in ("day","minutes","focus")} for d in result.get("next_week_plan",[])]))
    approved = db.scalars(select(Insight).where(
        Insight.student_id==student_id, Insight.reviewer_id==advisor_id, Insight.status=="approved"
    ).order_by(Insight.updated_at.desc()).limit(5))
    recommendations = [dict(**compare(i.updated_at), advice=i.recommendation[:500]) for i in approved]
    missions = [dict(**compare(p.published_at), mission=p.weekly_mission[:350]) for p in plans
                if p.advisor_id==advisor_id and p.published_at and p.weekly_mission][:4]
    return dict(previous_analyses=prior, approved_advice=recommendations, published_missions=missions)


def statistics_for_advisor(db, student_id, advisor_id, plans, reports, grade, books, calendar, now, target=None):
    now = aware(now).astimezone(IRAN)
    today = now.date()
    target = target or today
    rows, daily = collect(plans, reports, grade, books, calendar, now)
    upcoming = upcoming_exams(db, student_id, target)
    return dict(target_start=jalali(target), school_exams=upcoming, source_plans=len(plans),
                undated_intervals=sum(r["date"] is None for r in rows),
                subjects=subject_trends(rows), **time_patterns(rows,daily), **topic_history(rows,target),
                competition=competition(db,student_id,rows,now),
                follow_up=follow_up(db,student_id,advisor_id,plans,rows,today))


def upcoming_exams(db, student_id, target):
    exams = db.scalars(select(SchoolExam).where(
        SchoolExam.student_id==student_id, SchoolExam.exam_date>=jalali(target)
    ).order_by(SchoolExam.exam_date))
    upcoming = []
    for exam in exams:
        day = schedule_date(exam.exam_date)
        if not day:
            continue
        prep = [jalali(day-gap*DAY) for gap in (7,3,1) if target <= day-gap*DAY < target+7*DAY]
        upcoming.append(dict(subject=exam.subject, exam_date=exam.exam_date, days_from_start=(day-target).days,
                             preparation_dates=prep))
    return upcoming

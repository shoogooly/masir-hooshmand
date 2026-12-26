import json
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

from app import ai_service as ai
from app.advisor_statistics import (IRAN, collect, competition, follow_up, jalali, metrics, subject_trends,
                                    time_patterns, topic_history)
from app.ai_models import AIAnalysis
from app.ai_preparation import preparation, reconcile
from app.api.ai_planner import DraftActivity, DraftRequest, DraftResult, validate_draft
from app.competition_models import CompetitionInterval, CompetitionMember
from app.db.session import SessionLocal
from app.models import Insight, SchoolExam, StudentProfile
from app.study_reporting import schedule_date
from test_ai import RESULT, env

NOW = datetime(2026, 12, 24, 18, tzinfo=IRAN)
TODAY = NOW.date()
DAY = timedelta(days=1)


def history():
    dates, reports, activities = [], {}, []
    for i in range(10):
        key = str(i)
        day = TODAY - (10-i)*DAY
        dates.append(dict(key=key, label="روز", date=jalali(day)))
        activities.append(SimpleNamespace(id=key, day=key, title="فیزیک دهم\nشتاب", subject="فیزیک",
            planned_minutes=60, book_topic_id="", book_allocations_json="[]", book_question_count=20,
            calendar_topic_ids_json="[]", start_time="09:00", end_time="10:00", status="pending",
            actual_minutes=0, test_count=0, note=""))
        if i<5:
            reports["p","activity:"+key] = dict(status="done", actual_minutes=(i+1)*10, question_count=10, correct=8)
            reports["p","day:"+key] = dict(focus=i+1, sleep_hours=i+4)
        elif i<7:
            reports["p","activity:"+key] = dict(status="not_done")
    plan = SimpleNamespace(id="p", published_at=NOW-11*DAY, plan_mode="timed", activities=activities,
                           schedule_days_json=json.dumps(dates))
    return plan, reports


def test_dated_metrics_do_not_infer_failures_or_double_count():
    plan, reports = history()
    rows, daily = collect([plan,plan], reports, "دوازدهم", [], None, NOW)
    assert len(rows)==10
    stats = metrics(rows)
    assert stats["execution_pct"]==25
    assert stats["unknown"]==3 and stats["skipped"]==2
    assert stats["completion_pct"]==71.4 and stats["coverage_pct"]==70
    assert stats["minutes_pct"]==25 and stats["questions_pct"]==25
    assert stats["tests_per_hour"]==20 and stats["correct_pct"]==80
    patterns=time_patterns(rows,daily)
    assert patterns["best_scheduled_hour"]["start_hour"]==9
    assert patterns["daily_associations"]["focus_vs_reported_minutes"]["pearson"]==1
    assert patterns["daily_associations"]["sleep_hours_vs_completion_pct"]["pearson"] is None
    assert time_patterns(rows[:2],daily)["best_scheduled_hour"] is None
    topics=topic_history(rows,TODAY)
    assert topics["repeated_skips"][0]["skipped"]==2
    reviews=topic_history(rows[:2],TODAY)["due_reviews"]
    assert reviews[0]["gap_days"]==3 and reviews[0]["due"]==jalali(TODAY-6*DAY)
    trends=subject_trends(rows+[dict(rows[0],grade="یازدهم")])
    assert [r["grade"] for r in trends]==["دهم","یازدهم"]
    assert len(trends[0]["weeks"])==2 and trends[0]["last_change"]["completion_pct"]<0
    plan.plan_mode="volume"
    volume,_=collect([plan], reports, "دوازدهم", [], None, NOW)
    assert time_patterns(volume,daily)["scheduled_hours"]==[]


def test_timer_boundaries_and_advisor_history_are_scoped(env):
    *_,sid,aid=env
    plan,reports=history()
    rows,_=collect([plan],reports,"دهم",[],None,NOW)
    with SessionLocal() as db:
        edge=(NOW-DAY).replace(hour=3).astimezone(timezone.utc)
        db.add(CompetitionMember(user_id=sid,username="timer123",running_since=edge+timedelta(hours=23)))
        db.add(CompetitionInterval(user_id=sid,started_at=edge-timedelta(minutes=20),ended_at=edge+timedelta(minutes=40)))
        stamp=NOW-6*DAY
        db.add(Insight(student_id=sid,reviewer_id=aid,kind="progress",title="توصیه",evidence="",
                       recommendation="تمرین",status="approved",updated_at=stamp))
        db.add(AIAnalysis(student_id=sid,advisor_id=aid,week="2026-12-18",status="completed",
                          result_json=json.dumps({"summary":"قبلی"}),completed_at=stamp))
        db.flush()
        timer=competition(db,sid,rows,NOW)
        assert [d["timer_minutes"] for d in timer["days"] if d["timer_minutes"]]==[20,100]
        assert timer["paired_days"]==0 and timer["paired_timer_minus_report_minutes"] is None
        rows[-1]["minutes"]=25
        assert competition(db,sid,rows,NOW)["paired_timer_minus_report_minutes"]==75
        result=follow_up(db,sid,aid,[],rows,TODAY)
        assert result["previous_analyses"][0]["summary"]=="قبلی"
        advice=next(r for r in result["approved_advice"] if r["advice"]=="تمرین")
        assert advice["change_points"]["completion_pct"]==-100
        assert not follow_up(db,sid,"other",[],rows,TODAY)["approved_advice"]
        assert not follow_up(db,sid,"other",[],rows,TODAY)["previous_analyses"]
        db.rollback()


def test_school_and_exam_obligations_in_generated_draft(env, monkeypatch):
    _,advisor,_,_,headers,_,sid,aid=env
    start=schedule_date("1405/06/21")
    profile={"شنبه":["ریاضی"],"یکشنبه":["زیست","زیست","شیمی"]}
    with SessionLocal() as db:
        from sqlalchemy import select
        p=db.scalar(select(StudentProfile).where(StudentProfile.user_id==sid))
        old=p.school_schedule_json
        p.school_schedule_json=json.dumps(profile)
        exam=SchoolExam(student_id=sid,exam_date=jalali(start+3*DAY),subject="دینی")
        db.add(exam)
        db.commit()
        try:
            assert "advisor_statistics" not in ai.student_context(db,sid)[0]
            assert "advisor_statistics" not in ai.student_context(db,sid,advisor_id="other")[0]
            assert "advisor_statistics" in ai.student_context(db,sid,advisor_id=aid)[0]
            def provider(config,prompt,data,schema,max_tokens):
                stats=data["student_context"]["advisor_statistics"]
                assert stats["target_start"]=="1405/06/21"
                assert stats["school_exams"][0]["preparation_dates"]==["1405/06/21","1405/06/23"]
                return DraftResult(title="برنامه",weekly_mission="",rationale="مرور",cautions=[],
                    activities=[dict(day="شنبه",title="شیمی",start_time="16:00",end_time="17:00")])
            monkeypatch.setattr(ai,"complete",provider)
            response=advisor.post(f"/api/v1/ai/students/{sid}/plan-draft",headers=headers,json={
                "start_date":"1405/06/21","day_start_time":"08:00","day_end_time":"22:00"})
            assert response.status_code==200,response.text
            acts=response.json()["data"]["activities"]
            saturday=[a for a in acts if a["day"]=="شنبه"]
            assert len(saturday)==3 and all(a["start_time"]>="14:00" for a in saturday)
            assert [a["day"] for a in acts if "دینی" in a["title"]]==["شنبه","دوشنبه"]
            assert any(a["day"]=="جمعه" and "ریاضی" in a["title"] for a in acts)
        finally:
            p.school_schedule_json=old
            db.delete(exam)
            db.commit()


def test_no_space_and_first_day_exams_are_reported():
    request=DraftRequest(start_date="1405/06/21",day_start_time="08:00",day_end_time="08:30")
    exams=[{"subject":"عربی","days_from_start":0,"preparation_dates":[]}]
    checklist=preparation({"school_schedule":{"یکشنبه":["فیزیک"]}},exams,schedule_date(request.start_date))
    result=DraftResult(title="برنامه",weekly_mission="",rationale="مرور",cautions=[],
                       activities=[dict(day="شنبه",title="زیست",start_time="08:00",end_time="08:30")])
    reconcile(result,request,checklist,exams,DraftActivity)
    validate_draft(result,request)
    assert len(result.activities)==1
    assert "عربی" in result.cautions[0] and "فیزیک" in result.cautions[0]


def test_reschedule_conflicting_study_and_combine_exam_with_school():
    request=DraftRequest(start_date="1405/06/21",day_start_time="08:00",day_end_time="22:00",
                         instructions="از ۱۸ تا ۱۹ استراحت")
    profile={"school_schedule":{"شنبه":["ریاضی"],"یکشنبه":["دینی","فیزیک"]},
             "extra_classes":{"شنبه:details":json.dumps({"start":"08:00","end":"14:00",
                             "classes":[{"start":"15:00","end":"17:00","title":"زبان"}]})}}
    exams=[{"subject":"امتحان دینی","exam_date":"1405/06/22","days_from_start":1,
            "preparation_dates":["1405/06/21"]}]
    checklist=preparation(profile,exams,schedule_date(request.start_date))
    result=DraftResult(title="برنامه",weekly_mission="",rationale="مرور",cautions=[],
                       activities=[dict(day="شنبه",title="فیزیک",start_time="10:00",end_time="11:00")])
    reconcile(result,request,checklist,exams,DraftActivity)
    validate_draft(result,request)
    rows=[a for a in result.activities if a.day=="شنبه"]
    assert len(rows)==2
    assert any("امتحان" in a.title and "فردا" in a.title for a in rows)
    for row in rows:
        assert row.start_time>="14:00"
        assert row.end_time<="15:00" or row.start_time>="17:00"
        assert row.end_time<="18:00" or row.start_time>="19:00"


def test_model_input_for_review_and_policy_for_mixed_requests(monkeypatch):
    context={"advisor_statistics":{"school_exams":[]}}
    calls=[]
    def provider(config,prompt,data,schema,max_tokens):
        calls.append((prompt,data))
        if schema is ai.AnalysisResult:
            return ai.AnalysisResult.model_validate(RESULT)
        if schema is ai.Topic:
            return ai.Topic(relevant=True)
        return ai.Reply(answer="یک مثال درسی")
    monkeypatch.setattr(ai,"complete",provider)
    ai.analyze(None,context)
    assert calls[0][1] == context and "advisor_statistics" in calls[0][0]
    ai.chat_reply(None, {}, "ریاضی را توضیح بده و یک فیلم معرفی کن")
    assert len(calls)==3 and "Answer only the educational portion" in calls[-1][0]
    assert ai.OFF_TOPIC in calls[-1][0]


def test_academic_year_counts_beyond_recent_plans_and_excludes_prior_year(env):
    from app.models import WeeklyPlan, Activity, StudyReport
    from app.ai_year import add_year_evidence

    *_, sid, aid = env
    with SessionLocal() as db:
        for i in range(11):
            date = TODAY-i*DAY if i<10 else TODAY-365*DAY
            plan = WeeklyPlan(student_id=sid, advisor_id=aid, status="published", published_at=NOW,
                              schedule_days_json=json.dumps([dict(key="day", date=jalali(date))]),
                              title="مطالعه", week_label="هفته")
            activity = Activity(day="day", subject="درس نمونه", title="درس نمونه", calendar_topic_ids_json='["annual"]')
            plan.activities.append(activity)
            db.add(plan)
            db.flush()
            db.add(StudyReport(plan_id=plan.id, scope="activity:"+activity.id,
                               data_json=json.dumps(dict(status="done", question_count=12, correct=11, actual_minutes=40))))
        db.flush()
        node = dict(id="annual", subject="درس نمونه", title="نمونه")
        context = dict(available_books=[], student_profile={}, advisor_statistics=dict(preparation=[], school_exams=[]))
        add_year_evidence(db, sid, context, dict(nodes=[node]), TODAY, NOW)
        assert node["year"]["assigned"] == 10
        assert node["year"]["questions"] == 120
        assert node["year"]["minutes"] == 400
        assert node["year"]["signal"] == "strong"
        db.rollback()

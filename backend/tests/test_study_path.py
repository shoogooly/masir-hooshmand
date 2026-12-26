from datetime import timedelta

from sqlalchemy import select
from app import ai_service, study_path
from app.ai_models import StudentStudyPath
from app.db.session import SessionLocal
from app.models import StudentProfile, utcnow
from app.study_reporting import IRAN
from test_ai import env


def test_daily_path_is_local_and_reuses_one_snapshot(env, monkeypatch):
    student, advisor, _, sh, ah, _, sid, aid = env
    now = utcnow()
    today = now.astimezone(IRAN).date()
    key = (sid, study_path.academic_year(today))
    url = f"/api/v1/ai/students/{sid}/study-path"
    assert student.get(url, headers=sh).status_code == 403
    monkeypatch.setattr(ai_service, "complete", lambda *args: (_ for _ in ()).throw(AssertionError()))
    first = advisor.get(url, headers=ah)
    assert first.status_code == 200, first.text
    data = first.json()["data"]
    assert data["as_of"] == study_path.jalali(today) and len(data["days"])==7
    with SessionLocal() as db:
        profile = db.scalar(select(StudentProfile).where(StudentProfile.user_id==sid))
        old = profile.goal
        try:
            profile.goal = "آمادگی امتحان نهایی"
            db.get(StudentStudyPath,key).as_of = today-timedelta(days=1)
            db.commit()
            study_path.daily_tick()
            db.expire_all()
            row = db.get(StudentStudyPath,key)
            assert row.as_of == today and profile.goal in row.data_json
            context, _ = ai_service.student_context(db, sid, advisor_id=aid)
            assert context["study_path"]["goal"] == profile.goal
            assert context["study_path"]["checkpoints"] == study_path.json.loads(row.data_json)["checkpoints"]
            assert "study_path" not in ai_service.student_context(db, sid)[0]
            before = row.data_json
            ai_service.student_context(db, sid, advisor_id=aid, target_date=today+timedelta(days=7), save_path=True)
            assert db.get(StudentStudyPath,key).data_json == before
        finally:
            profile.goal = old
            db.commit()


def test_monthly_checkpoints_count_missed_and_future_topics():
    target = study_path.schedule_date("1405/10/10")
    ranked = {"شیمی":[dict(title="اتم", target_date="1405/09/20", hard_deadline=True, progress="assigned"),
                       dict(title="پیوند", target_date="1406/02/10", hard_deadline=False, progress="new")]}
    checkpoints, schedule = study_path.milestones(ranked, [], 1405, target)
    assert checkpoints["1405/09"]["شیمی"]["overdue"] == 1
    assert checkpoints["1406/02"]["شیمی"]["overdue"] == 0
    assert schedule["1406/02"]["شیمی"][0]["topic"] == "پیوند"


def test_priorities_respond_to_exam_and_capacity():
    stats = dict(preparation=[dict(required=[],capacity=dict(minutes=90)) for _ in range(7)],
                 year=dict(subjects={},exam_results=dict(subjects={})),school_exams=[])
    target = study_path.schedule_date("1405/10/10")
    schedule = {"1405/10":{name:[dict(topic="درس اول", reported=False, due=None, signal="unknown")]
                            for name in ("شیمی","فیزیک")}}
    first = study_path.weekly_priorities(schedule, stats, "تقویت فیزیک", target)
    assert first[0]["subject"] == "فیزیک"
    stats["school_exams"] = [dict(subject="شیمی", days_from_start=2, exam_date="1405/10/12")]
    second = study_path.weekly_priorities(schedule, stats, "تقویت فیزیک", target)
    assert second[0]["subject"] == "شیمی"
    assert sum(r["suggested_minutes"] for r in second) <= 630


def test_weekly_questions_use_each_subjects_own_speed():
    stats = dict(preparation=[dict(required=[],capacity=dict(minutes=60)) for _ in range(7)],
                 year=dict(subjects={"شیمی":dict(pace_samples=4,questions_per_hour=20),
                                    "فیزیک":dict(pace_samples=1,questions_per_hour=90)},
                           exam_results=dict(subjects={})),school_exams=[])
    target = study_path.schedule_date("1405/10/10")
    schedule = {"1405/10":{name:[dict(topic="درس اول", reported=False, due=None, signal="unknown")]
                            for name in ("شیمی","فیزیک")}}
    rows = study_path.weekly_priorities(schedule, stats, "", target)
    totals = {r["subject"]:r["suggested_questions"] for r in rows}
    assert totals == {"شیمی":35, "فیزیک":None}

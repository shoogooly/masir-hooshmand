import json
from datetime import timedelta
from uuid import uuid4

from app import ai_service as ai
from app.ai_models import AdvisorEvaluation
from app.advisor_statistics import jalali
from app.db.session import SessionLocal
from app.models import Activity, Message, SchoolExam, StudyReport, WeeklyPlan, utcnow
from test_ai import env, send

real_reply = ai.chat_reply


def test_chat_uses_live_student_evidence_without_advisor_notes(env, monkeypatch):
    student, _, _, headers, _, _, sid, aid = env
    now = utcnow()
    today = now.astimezone(ai.IRAN).date()
    private = uuid4().hex
    with SessionLocal() as db:
        db.merge(AdvisorEvaluation(student_id=sid, advisor_id=aid, assessment=private))
        db.add(Message(sender_id=aid, recipient_id=sid, body=private, internal_note=True))
        db.add(Message(sender_id=sid, recipient_id=aid, body="فیزیک تمرین بیشتری می‌خواهم"))
        db.add(SchoolExam(student_id=sid, exam_date=jalali(today+timedelta(days=1)), subject="فیزیک"))
        for i in range(2):
            plan = WeeklyPlan(student_id=sid, advisor_id=aid, title="مطالعه", status="published",
                              plan_mode="volume" if i else "timed", week_label="هفته",
                              published_at=now-timedelta(seconds=1-i),
                              schedule_days_json=json.dumps([dict(key="d",date=jalali(today))]))
            task = Activity(day="d", subject="فیزیک", title="حرکت" if i else "برنامه قبلی")
            plan.activities.append(task)
            db.add(plan)
            db.flush()
        key = (plan.id, "activity:"+task.id)
        db.commit()

    captured = []
    def provider(config, prompt, data, schema, max_tokens):
        if schema == ai.Topic:
            return ai.Topic(relevant=True)
        assert schema == ai.Reply
        captured.append(data["student_context"])
        return ai.Reply(answer="پاسخ آزمایشی")

    monkeypatch.setattr(ai, "chat_reply", real_reply)
    monkeypatch.setattr(ai, "complete", provider)
    assert send(student, headers, "برای امتحان فردا چی بخونم؟").status_code == 200
    ctx = captured[0]
    assert private not in json.dumps(ctx)
    assert "advisor_evaluation" not in ctx and "advisor_statistics" not in ctx
    assert any("فیزیک" in m["text"] for m in ctx["human_chat"])
    assert any(e["subject"] == "فیزیک" for e in ctx["guidance"]["exams"])
    first = ctx["guidance"]["week"][0]
    assert first["date"] == jalali(today) and "capacity" in first
    assert first["published"]["mode"] == "volume"
    activities = first["published"]["activities"]
    assert len(activities) == 1 and activities[0]["title"] == "حرکت"
    assert "start" not in activities[0] and activities[0]["report"] == {}

    with SessionLocal() as db:
        db.add(StudyReport(plan_id=key[0], scope=key[1], data_json=json.dumps(
            dict(status="done", actual_minutes=85, question_count=18, correct=15))))
        db.commit()
    assert send(student, headers, "گزارشم رو ثبت کردم، حالا چی؟").status_code == 200
    second = captured[1]["guidance"]
    assert second["week"][0]["published"]["activities"][0]["report"]["actual_minutes"] == 85
    assert second["year"]["subjects"]["فیزیک"]["questions"] >= 18
    assert captured[1]["ai_chat"][-1]["student"] == "برای امتحان فردا چی بخونم؟"

import jdatetime

from app.ai_curriculum import rank_topics, apply_sources, fill_missing_subjects
from app.ai_preparation import preparation
from app.api.ai_planner import DraftActivity, DraftRequest, DraftResult


def test_pacing_deadlines_history_and_large_calendar():
    target = jdatetime.date(1405, 7, 1).togregorian()
    nodes = [dict(id=str(i), subject="ریاضی", title=f"درس {i}") for i in range(120)]
    nodes += [dict(id="chapter", subject="فیزیک", title="حرکت", month=1, day=10),
              dict(id="leaf", parent_id="chapter", subject="فیزیک", title="شتاب"),
              dict(id="urgent", subject="ریاضی", title="حد", month=7, day=7)]
    rows = rank_topics(dict(nodes=nodes, items=[]), 1405, target, {"0"}, {"1"})
    assert rows["فیزیک"][0]["target_date"] == "1406/01/10"
    assert rows["فیزیک"][0]["hard_deadline"]
    assert rows["ریاضی"][0]["id"] == "urgent"
    by_id = {r["id"]:r for r in rows["ریاضی"]}
    assert by_id["1"]["progress"] == "reported"
    assert by_id["0"]["progress"] == "assigned"
    assert by_id["60"]["target_date"] == "1405/10/30"
    assert by_id["61"]["target_date"] > "1405/10/30"
    assert not by_id["61"]["in_scope"]


def test_add_missing_subject_without_book_and_keep_rest_days():
    target = jdatetime.date(1405, 7, 1).togregorian()
    checklist = preparation({}, [], target)
    payload = DraftRequest(start_date="1405/07/01", day_start_time="08:00", day_end_time="20:00")
    day = checklist[0]["day"]
    draft = DraftResult(title="برنامه", rationale="مطالعه", weekly_mission="", cautions=[],
        activities=[dict(title="تمرین ریاضی", day=day, start_time="10:00", end_time="11:00")])
    ranked = rank_topics(dict(nodes=[dict(id="x", subject="شیمی", title="اتم")], items=[]),
                         1405, target, set(), set())
    fill_missing_subjects(draft, payload, checklist, ranked, {"x"}, DraftActivity)
    assert len(draft.activities) == 2
    new = draft.activities[1]
    assert new.day == day and new.calendar_topic_ids == ["x"]
    assert new.title == "مطالعه شیمی\nاتم"
    assert not new.book_topic_id and new.start_time > "11:00"


def test_calendar_code_maps_to_owned_topic_and_removes_unknown_book():
    ranked = {"شیمی":[dict(id="x", title="اتم", subject="شیمی", draft_ref="C1")]}
    books = [dict(subject="شیمی", title="قلم چی", topics=[
        dict(id="b", title="اتم", question_type="test")])]
    a = DraftActivity(title="شیمی از کتاب ناشناس", day="شنبه", start_time="10:00", end_time="11:00",
                      calendar_topic_ids=["C1"], book_topic_id="wrong", book_question_count=12)
    b = a.model_copy()
    apply_sources([a], books, ranked, {"x"}, {})
    assert a.book_topic_id == "b" and a.calendar_topic_ids == ["x"]
    assert "قلم چی" in a.title and "اتم" in a.title
    apply_sources([b], [], ranked, {"x"}, {})
    assert b.title == "شیمی\nحل 12 سؤال\nاتم"
    assert b.calendar_topic_ids == ["x"] and not b.book_topic_id

def test_year_evidence_capacity_and_exam_budget():
    from datetime import timedelta
    from app.ai_year import measure_year, evidence
    from app.advisor_statistics import jalali
    target = jdatetime.date(1405, 9, 1).togregorian()
    exam = dict(subject="امتحان شیمی", exam_date=jalali(target+timedelta(days=1)),
                preparation_dates=[jalali(target)])
    checklist = preparation({}, [exam], target)
    rows = [dict(date=target-timedelta(days=7*i), subject="شیمی", labels={"book:b":"اتم"},
                 status="done", questions=20, correct=8, minutes=m)
            for i,m in enumerate([60, 120, 60], 1)]
    rows.append(dict(rows[0], date=target-timedelta(days=1), status=None, questions=None,
                     correct=None, minutes=None))
    books = [dict(subject="شیمی", topics=[dict(id="b", title="اتم")])]
    calendar = dict(nodes=[dict(id="c", subject="شیمی", title="اتم")])
    result = measure_year(rows, books, calendar, checklist, [exam], target)
    stats = result["subjects"]["شیمی"]
    assert stats["assigned"]==4 and stats["study_days"]==3 and stats["practice_sessions"]==3
    assert stats["questions"]==60 and stats["correct_pct"]==40
    assert stats["pace_samples"] == 3 and stats["questions_per_hour"] == 20
    assert stats["typical_session_minutes"] == 60
    assert books[0]["topics"][0]["year"] == calendar["nodes"][0]["year"] == evidence(rows)
    assert checklist[0]["capacity"] == dict(minutes=60, samples=3, basis="weekday")
    assert exam["subject_signal"] == "needs_practice"
    assert exam["suggested_sessions"] == [dict(date=jalali(target), minutes=60, questions=10)]
    assert evidence([dict(r, correct=None) for r in rows])["signal"]=="unknown"
    assert evidence([dict(r, correct=19) for r in rows])["signal"]=="strong"


def test_recovery_respects_capacity_and_school():
    target = jdatetime.date(1405, 7, 1).togregorian()
    payload = DraftRequest(start_date="1405/07/01", day_start_time="08:00", day_end_time="20:00")
    day = payload.days()[0]["label"]
    checklist = preparation({"school_schedule":{day:["شیمی"]}}, [], target)
    checklist[0]["capacity"] = {"minutes":60}
    draft = DraftResult(title="برنامه", rationale="مطالعه", weekly_mission="", cautions=[],
        activities=[dict(title="تمرین ریاضی", day=day, start_time="16:00", end_time="17:00")])
    ranked = rank_topics(dict(nodes=[dict(id="x", subject="شیمی", title="اتم")], items=[]),
                         1405, target, set(), set())
    fill_missing_subjects(draft, payload, checklist, ranked, {"x"}, DraftActivity)
    assert len(draft.activities) == 1
    checklist[0]["capacity"] = {"minutes":90}
    fill_missing_subjects(draft, payload, checklist, ranked, {"x"}, DraftActivity)
    assert len(draft.activities) == 1  # 30 spare minutes should not create a short catch-up slot.
    checklist[0]["capacity"] = {"minutes":135}
    fill_missing_subjects(draft, payload, checklist, ranked, {"x"}, DraftActivity)
    assert len(draft.activities) == 2
    assert all(a.start_time >= "14:00" for a in draft.activities)


def test_advisor_focus_is_week_specific_and_respects_school():
    from app.ai_week_guide import weekly_guide, ensure_week_focus
    payload = DraftRequest(start_date="1405/07/01", day_start_time="08:00", day_end_time="20:00",
                           instructions="یکشنبه‌ها فیزیک رو بیشتر بذار و شیمی را برای آخر هفته بذار")
    days = preparation({"school_schedule":{"یکشنبه":["ریاضی"]}}, [], jdatetime.date(1405,7,1).togregorian())
    ctx = dict(advisor_statistics=dict(year=dict(subjects={}), preparation=days), available_books=[])
    rules = weekly_guide(payload.instructions, ctx)
    assert rules == [dict(subject="فیزیک", preferred_days=["یکشنبه"], increase=True),
                     dict(subject="شیمی", preferred_days=["پنجشنبه","جمعه"], increase=False)]
    assert weekly_guide("",ctx) == [] and weekly_guide("یکشنبه فیزیک نذار",ctx) == []
    draft = DraftResult(title="برنامه", rationale="مطالعه", weekly_mission="", cautions=[],
        activities=[dict(title="تمرین ریاضی", day="شنبه", start_time="16:00", end_time="17:00")])
    ensure_week_focus(draft,payload,days,rules,DraftActivity)
    assert any(a.day=="یکشنبه" and a.start_time>="14:00" and "فیزیک" in a.title for a in draft.activities)
    assert any(a.day in ("پنجشنبه","جمعه") and "شیمی" in a.title for a in draft.activities)
    assert len(draft.activities) == 3

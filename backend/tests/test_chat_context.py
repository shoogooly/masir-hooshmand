from app import ai_service as ai
from app.ai_chat_context import classification_data, select_context


def example():
    return dict(
        student_profile=dict(grade="دهم", major="ریاضی", goal="مهندسی", weaknesses='["شیمی","فیزیک"]'),
        available_books=[
            dict(subject="فیزیک", title="آبی", topics=[dict(title=str(i)) for i in range(10)]
                 + [dict(title="شتاب")]),
            dict(subject="شیمی", title="سبز", topics=[])],
        ai_chat=[dict(student="برای فیزیک چی بخونم؟", assistant="حرکت", date="1405/08/01")],
        human_chat=[dict(text="شیمی بخوان",date="1405/08/01")],
        guidance=dict(year=dict(subjects={"فیزیک":dict(correct_pct=65),"شیمی":dict(correct_pct=50)}),
                      exams=[dict(subject="فیزیک",exam_date="1405/08/03")],
                      week=[dict(day=i,required=[dict(subject="شیمی")]) for i in range(7)]))


def test_concept_only_sends_level_and_profile(monkeypatch):
    calls = []
    def complete(config, prompt, data, schema, limit):
        calls.append(data)
        if schema == ai.Topic:
            return ai.Topic(relevant=True,kind="concept",subjects=["فیزیک"])
        return ai.Reply(answer="پاسخ")
    monkeypatch.setattr(ai,"complete",complete)
    ai.chat_reply(None,example(),"شتاب چیست؟")
    route, reply = calls
    assert list(route) == ["latest_message"]
    ctx = reply["student_context"]
    assert ctx["level"] == {"فیزیک":{"correct_pct":65}}
    assert ctx["student_profile"] == dict(grade="دهم",major="ریاضی")
    assert not any(ctx.get(key) for key in ("human_chat","ai_chat","guidance","available_books"))


def test_subject_selection_prioritizes_named_topic():
    ctx = select_context(example(),ai.Topic(relevant=True,kind="subject"),"تمرین شتاب فیزیک")
    assert ctx["available_books"][0]["topics"][0]["title"] == "شتاب"
    assert ctx["student_profile"]["weaknesses"] == ["فیزیک"]
    assert "شیمی" not in str(ctx)


def test_followup_and_exam_resolve_subject():
    ctx = example()
    for kind, message in [("subject","حالا از کجا شروع کنم؟"),("exam","برای امتحان فردا چی بخونم؟")]:
        result = select_context(ctx,ai.Topic(relevant=True,kind=kind),message)
        assert [b["subject"] for b in result["available_books"]] == ["فیزیک"]
    assert classification_data(ctx,"مثال بزن")["previous_conversation"][0]["assistant"] == "حرکت"


def test_planning_and_fatigue_payloads():
    for kind, days in [("plan",7),("wellbeing",2)]:
        result = select_context(example(),ai.Topic(relevant=True,kind=kind),"کمک میخوام")
        assert len(result["guidance"]["week"]) == days
        if kind == "wellbeing":
            assert "available_books" not in result
        ai.provider_messages(ai.BASE_PROMPT,"",{"student_context":result},ai.Reply)

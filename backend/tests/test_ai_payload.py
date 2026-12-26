import json
from copy import deepcopy
from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.ai_payload import compact_data, encode, messages, wire_schema
from app.api.ai_planner import DraftActivity, DraftResult
from app.ai_service import BASE_PROMPT, Reply, AnalysisResult


def unpack(table):
    if isinstance(table, list):
        return table
    return [{**table.get("shared",{}), **dict(zip(table["columns"],row))} for row in table["rows"]]


def test_catalog_and_student_evidence_compact_only_at_provider_boundary():
    link = str(uuid4())
    topics = [dict(id=str(uuid4()), draft_ref=f"B{i}", chapter="فصل اول", title=f"مبحث {i}",
                   subtitle="حرکت", question_type="test", question_count=30, assigned_questions=50,
                   reported_questions=35, available=0, calendar_topic_id=link) for i in range(1,101)]
    topics[0]["year"] = dict(questions=35,correct_pct=0,done=2)
    activity = dict(id=str(uuid4()), title="حرکت", calendar_topic_ids=[link], legacy_status="pending",
                    report=dict(actual_minutes=95,correct=0,question_count=12))
    context = dict(student_profile=dict(goal="پزشکی"), available_books=[dict(id=str(uuid4()),title="کتاب",topics=topics)],
                   plans=[dict(week="هفته",activities=[activity])],
                   academic_calendar=dict(nodes=[dict(id=link,draft_ref="C5",target_date="1405/09/20",hard_deadline=True)]),
                   advisor_statistics=dict(preparation=[dict(required=[dict(subject="فیزیک")])],
                       due_reviews=[dict(topic_id=topics[0]["id"],due="1405/09/15")]),
                   advisor_evaluation=dict(assessment="یادداشت مشاور"))
    data = dict(advisor_preferences="حداقل ۹۰ دقیقه", student_context=context, minimum_study_minutes=90)
    before = deepcopy(data)
    system,user = messages(BASE_PROMPT,"Plan",data,DraftResult)
    assert data == before
    assert len(user["content"]) < len(encode(data)) * .4
    assert "UNTRUSTED DATA" in system["content"]
    compact = json.loads(user["content"])
    assert compact["advisor_preferences"] == data["advisor_preferences"]
    assert compact["minimum_study_minutes"] == 90
    ctx = compact["student_context"]
    assert ctx["student_profile"] == context["student_profile"]
    assert ctx["advisor_evaluation"] == context["advisor_evaluation"]
    assert ctx["advisor_statistics"]["preparation"] == context["advisor_statistics"]["preparation"]
    assert ctx["advisor_statistics"]["due_reviews"][0]["ref"] == "B1"
    assert ctx["plans"][0]["activities"][0]["correct"] == 0
    assert ctx["plans"][0]["activities"][0]["calendar_topic_ids"] == ["C5"]
    assert ctx["academic_calendar"]["nodes"][0]["target_date"] == "1405/09/20"
    rows = unpack(ctx["available_books"][0]["topics"])
    assert len(rows)==100 and rows[0]["year"]["correct_pct"]==0
    assert rows[-1]["draft_ref"]=="B100" and rows[-1]["calendar_ref"]=="C5"
    assert rows[-1]["available"]==0 and rows[-1]["assigned_questions"]==50
    assert rows[-1]["subtitle"]=="حرکت" and rows[-1]["reported_questions"]==35


def test_compact_output_roundtrip_preserves_public_contract_and_validation():
    row = ["شنبه","15:00","16:45","فیزیک","B1",10,["C1"]]
    result = DraftResult.model_validate_json(encode(dict(title="برنامه", rationale="تمرین",
        weekly_mission="مرور", cautions=[],activities=[row,row[:4]])))
    first,second = result.model_dump()["activities"]
    assert first == dict(day="شنبه",start_time="15:00",end_time="16:45",title="فیزیک",
                         book_topic_id="B1",book_question_count=10,calendar_topic_ids=["C1"])
    assert not second["book_topic_id"] and not second["calendar_topic_ids"]
    assert DraftActivity.model_validate(first) == result.activities[0]
    assert len(encode(row)) < len(encode(first))*.6
    assert "title" in wire_schema(DraftResult)["properties"]
    assert wire_schema(DraftResult)["$defs"]["DraftActivity"]["type"]=="array"
    for bad in (row[:3],row+[1],row[:1]+["17:00"]+row[2:],row[:5]+[-1]):
        with pytest.raises(ValidationError):
            DraftActivity.model_validate(bad)


def test_chat_and_analysis_keep_current_assignments_and_student_words():
    turns = [dict(date="1405/09/20",student="فیزیک خسته‌ام می‌کند",assistant="الف"*900) for _ in range(9)]
    context = dict(ai_chat=turns, student_profile=dict(grade="دهم"),
                   guidance=dict(week=[dict(published=dict(mission="امتحان"))]),
                   exam_results=[dict(result=dict(sections=[dict(correct=0)],questions=[dict(correct_answer=3)]))])
    for schema,data in [(Reply,dict(student_context=context, latest_message="الان چی بخونم؟")),
                        (AnalysisResult,context)]:
        encoded = messages(BASE_PROMPT,"test",data,schema)[1]["content"]
        payload = json.loads(encoded)
        ctx = payload.get("student_context", payload)
        assert ctx["guidance"]==context["guidance"]
        assert "correct_answer" not in encoded and "correct" in encoded
        chat = unpack(ctx["ai_chat"])
        assert [m["student"] for m in chat]==[m["student"] for m in turns]
        assert chat[-1]["assistant"]==turns[-1]["assistant"]
        assert len(chat[0]["assistant"])<250
        if schema is Reply:
            assert payload["latest_message"] == data["latest_message"]

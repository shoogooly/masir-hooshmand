import pytest
from fastapi import HTTPException

from app.ai_preparation import minimum_minutes, as_minutes, reconcile
from app.ai_block_time import enforce_durations
from app.api.ai_planner import DraftActivity, DraftRequest, DraftResult, validate_draft


@pytest.mark.parametrize("text,expected", [
    ("حداقل طول بازه ها 1 ساعت و نیم باشن",90),
    ("حداقل طول بازه‌ها یک ساعت و نیم باشه",90),
    ("هر پارت کمتر از ۱٫۵ ساعت نباشه",90),
    ("بازه‌ها حداقل ۹۰ دقیقه",90),
    ("حداقل طول بازه ۱ ساعت و ۳۰ دقیقه",90),
    ("حداقل طول بازه دو ساعت",120),
    ("حداقل طول بازه ۰۱:۳۰",90),
    ("حداقل ۵ ساعت در روز",None),
    ("بازه استراحت حداقل ۱۵ دقیقه",None),
])
def test_parse_duration(text, expected):
    assert minimum_minutes(text) == expected


def request(text="", end="22:00"):
    return DraftRequest(start_date="1405/10/08", day_start_time="08:00", day_end_time=end,
                        instructions=text)


def draft():
    return DraftResult(title="برنامه", rationale="مطالعه", weekly_mission="", cautions=[],
        activities=[
            dict(day="شنبه", title="مدرسه",start_time="08:00",end_time="14:00"),
            dict(day="شنبه", title="فیزیک",start_time="15:00",end_time="16:30"),
            dict(day="شنبه", title="شیمی",start_time="16:40",end_time="17:00"),
            dict(day="شنبه", title="عربی",start_time="17:10",end_time="17:30")])


def test_expand_and_reposition_short_model_blocks_around_rest():
    payload=request("حداقل طول بازه ها 1 ساعت و نیم باشن\nاز ۱۸ تا ۱۹ استراحت")
    result=draft()
    days=[dict(day="شنبه",busy=[("08:00","14:00")])]
    enforce_durations(result,payload,days)
    validate_draft(result,payload)
    assert result.activities[0].end_time=="14:00"
    for a in result.activities[1:]:
        assert as_minutes(a.end_time)-as_minutes(a.start_time)>=90
        assert a.start_time>="14:00"
        assert a.end_time<="18:00" or a.start_time>="19:00"


def test_default_prefers_over_ninety_and_limits_for_capacity():
    for cap,expected in [(None,105),(225,75)]:
        result=draft()
        result.activities[1].end_time="16:00"
        days=[dict(day="شنبه",busy=[],capacity=dict(minutes=cap))]
        enforce_durations(result,request(),days)
        validate_draft(result,request())
        assert all(as_minutes(a.end_time)-as_minutes(a.start_time)==expected for a in result.activities[1:])


def test_added_school_preparation_also_obeys_minimum():
    payload=request("حداقل طول بازه ۹۰ دقیقه")
    result=draft()
    days=[dict(day="شنبه",date="1405/10/12",busy=[],required=[
        dict(subject="ریاضی",exam="1405/10/13",suggested_minutes=25,suggested_questions=8)])]
    reconcile(result,payload,days,[],DraftActivity)
    enforce_durations(result,payload,days)
    validate_draft(result,payload)
    math=next(a for a in result.activities if "ریاضی" in a.title)
    assert as_minutes(math.end_time)-as_minutes(math.start_time)>=90
    assert "8 سؤال" in math.title


def test_impossible_minimum_never_returns_short_blocks():
    with pytest.raises(HTTPException) as exc:
        enforce_durations(draft(),request("حداقل هر بازه ۹۰ دقیقه","18:00"),[dict(day="شنبه",busy=[])])
    assert exc.value.status_code==422 and "شنبه" in exc.value.detail


def test_previous_publications_shape_weekdays_without_repeating_dates():
    import json
    from datetime import date
    from app.ai_block_time import add_block_history
    from app.models import WeeklyPlan, Activity

    def plan(day, lengths, advisor="a", status="published"):
        return WeeklyPlan(advisor_id=advisor, status=status,
            schedule_days_json=json.dumps([dict(key="d", date=day)]),
            activities=[Activity(day="d", title="مدرسه", planned_minutes=360)] +
                       [Activity(day="d", title="ریاضی", planned_minutes=n) for n in lengths])

    plans = [plan("2026/01/31",[200]), plan("2026/01/24",[180],status="draft"),
             plan("2026/01/24",[150],advisor="b"), plan("2026/01/24",[60,90,90]),
             plan("2026/01/24",[200]), plan("2026/01/18",[]), plan("2026/01/17",[120]),
             plan("2026/01/10",[90,90]), plan("2026/01/03",[210])]
    days = [dict(day=d,busy=[]) for d in ("شنبه","یکشنبه","دوشنبه")]
    add_block_history(days,plans,"a",date(2026,1,31))
    assert days[0]["recent_blocks"] == dict(samples=3,mean_count=2,mean_minutes=90,shortest=60,typical=90)
    assert days[1]["recent_blocks"] == dict(samples=1,mean_count=0,mean_minutes=None)
    assert "recent_blocks" not in days[2]
    for instructions, expected in [("",90),("حداقل طول بازه دو ساعت",120)]:
        result = draft()
        enforce_durations(result,request(instructions),days)
        assert all(as_minutes(a.end_time)-as_minutes(a.start_time)==expected for a in result.activities[1:])


@pytest.mark.parametrize("capacity,expected", [
    (315, [75,120,120]), (225, [75,75,75]), (None, [120,120,120]),
])
def test_hour_long_model_output_respects_prior_long_sessions(capacity, expected):
    from datetime import date
    from app.ai_block_time import add_block_history
    from app.models import WeeklyPlan, Activity

    plans = [WeeklyPlan(advisor_id="a", status="published", activities=[
        Activity(day="شنبه", title="مطالعه", planned_minutes=n) for n in (75,120,120)
    ]) for _ in range(4)]
    days = [dict(day="شنبه",busy=[("08:00","14:00")],capacity=dict(minutes=capacity))]
    add_block_history(days, plans, "a", date(2026,1,31))
    history = days[0]["recent_blocks"]
    assert history["typical"] == 120 and history["shortest"] == 75
    result = draft()
    for i, a in enumerate(result.activities[1:]):
        a.start_time, a.end_time = f"{15+i}:00", f"{16+i}:00"
    enforce_durations(result,request(),days)
    validate_draft(result,request())
    assert [as_minutes(a.end_time)-as_minutes(a.start_time) for a in result.activities[1:]] == expected
    assert result.activities[0].end_time == "14:00"


def test_history_reflows_around_school_and_respects_minimum_in_tight_day():
    days = [dict(day="شنبه",busy=[("08:00","14:00")],
                 recent_blocks=dict(shortest=120,typical=120,mean_minutes=120))]
    result = draft()
    payload = request("حداقل طول بازه ۹۰ دقیقه", end="18:30")
    enforce_durations(result,payload,days)
    validate_draft(result,payload)
    assert all(as_minutes(a.end_time)-as_minutes(a.start_time)==90 for a in result.activities[1:])


def test_outlier_durations_do_not_distort_count_minimum_or_typical_length():
    from datetime import date
    from app.ai_block_time import add_block_history
    from app.models import WeeklyPlan, Activity

    def plan(day, lengths):
        return WeeklyPlan(advisor_id="a", status="published", activities=[
            Activity(day=day, title="مطالعه", planned_minutes=m) for m in lengths])

    plans = [plan("شنبه", [10, 75, 120, 120, 480]), plan("شنبه", [120, 120, 75]),
             plan("یکشنبه", [10, 120]), plan("دوشنبه", [480])]
    days = [dict(day=d) for d in ("شنبه", "یکشنبه", "دوشنبه")]
    add_block_history(days, plans, "a", date(2026,1,31))
    assert days[0]["recent_blocks"] == dict(samples=2, mean_count=3, mean_minutes=105,
                                           shortest=75, typical=120)
    assert days[1]["recent_blocks"] == dict(samples=1, mean_count=1, mean_minutes=120,
                                           shortest=120, typical=120)
    assert "recent_blocks" not in days[2]
    assert len(plans[0].activities) == 5

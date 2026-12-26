"""Generate a validated, unpublished weekly draft for the advisor's selected student."""
from datetime import timedelta
from typing import Literal
import jdatetime
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, field_validator, model_validator
from sqlalchemy import update, or_
from app import ai_service as ai
from app.ai_preparation import reconcile
from app.ai_models import AIStudentAccess
from app.core.security import roles
from app.db.session import get_db
from app.models import utcnow, uid
from app.services import audit

router=APIRouter()
DAYS=["شنبه","یکشنبه","دوشنبه","سه‌شنبه","چهارشنبه","پنجشنبه","جمعه"]
TIME=r"^(?:[01][0-9]|2[0-3]):[0-5][0-9]$"
def minutes(value):
    h,m=map(int,value.split(":"));return h*60+m

class DraftRequest(BaseModel):
    start_date: str = Field(pattern=r"^[0-9]{4}/[0-9]{2}/[0-9]{2}$")
    day_start_time: str = Field(pattern=TIME)
    day_end_time: str = Field(pattern=r"^(?:(?:[01][0-9]|2[0-3]):[0-5][0-9]|24:00)$")
    instructions: str = Field(default="",max_length=1500)
    @model_validator(mode="after")
    def valid(self):
        y,m,d=map(int,self.start_date.split("/"))
        try:jdatetime.date(y,m,d)
        except ValueError:raise ValueError("تاریخ شمسی معتبر نیست")
        if not 1300<=y<=1600:raise ValueError("سال معتبر نیست")
        if minutes(self.day_start_time)>=minutes(self.day_end_time):raise ValueError("بازه روزانه معتبر نیست")
        return self
    def days(self):
        first=jdatetime.date(*map(int,self.start_date.split("/")))
        return [{"label":DAYS[(first+timedelta(days=i)).weekday()],"date":(first+timedelta(days=i)).strftime("%Y/%m/%d")} for i in range(7)]

class DraftActivity(BaseModel):
    book_topic_id: str = Field(default="",max_length=36)
    book_question_count: int = Field(default=0,ge=0,le=10000)
    calendar_topic_ids: list[str] = Field(default_factory=list,max_length=20)
    day: Literal["شنبه","یکشنبه","دوشنبه","سه‌شنبه","چهارشنبه","پنجشنبه","جمعه"]
    title: str = Field(min_length=1,max_length=180)
    start_time: str = Field(pattern=TIME)
    end_time: str = Field(pattern=r"^(?:(?:[01][0-9]|2[0-3]):[0-5][0-9]|24:00)$")
    @field_validator("title")
    @classmethod
    def description(cls,value):
        value=value.strip().replace("\r","")
        if not value or len(value.split("\n"))>3:raise ValueError("توضیحات باید یک تا سه خط باشد")
        return value
    @model_validator(mode="after")
    def order(self):
        if minutes(self.start_time)>=minutes(self.end_time):raise ValueError("بازه زمانی معتبر نیست")
        return self

class DraftResult(BaseModel):
    title: str = Field(min_length=1,max_length=160)
    weekly_mission: str = Field(max_length=2000)
    rationale: str = Field(min_length=1,max_length=2200)
    cautions: list[str] = Field(max_length=8)
    activities: list[DraftActivity] = Field(min_length=1,max_length=70)

def validate_draft(result,payload):
    for day in DAYS:
        rows=sorted([a for a in result.activities if a.day==day],key=lambda a:a.start_time)
        if len(rows)>10:raise HTTPException(503,"پیشنهاد هوش مصنوعی بیش از حد شلوغ بود؛ دوباره تلاش کنید")
        for i,a in enumerate(rows):
            if minutes(a.start_time)<minutes(payload.day_start_time) or minutes(a.end_time)>minutes(payload.day_end_time):
                raise HTTPException(503,"ساعت‌های پیشنهاد با بازه انتخاب‌شده سازگار نبود؛ دوباره تلاش کنید")
            if i and minutes(a.start_time)<minutes(rows[i-1].end_time):
                raise HTTPException(503,"پیشنهاد دارای هم‌پوشانی زمانی بود؛ دوباره تلاش کنید")
    return result

@router.post("/ai/students/{student_id}/plan-draft")
def generate_draft(student_id:str,payload:DraftRequest,user=Depends(roles("advisor")),db=Depends(get_db)):
    student=ai.require_student(db,student_id,user)
    config=ai.configuration(db);ai.require_ready(config)
    ai.access_row(db,student_id);db.commit()
    now=utcnow();token=uid()
    claimed=db.execute(update(AIStudentAccess).execution_options(synchronize_session="fetch").where(
        AIStudentAccess.student_id==student_id,
        or_(AIStudentAccess.analysis_until.is_(None),AIStudentAccess.analysis_until<now),
        or_(AIStudentAccess.last_manual_at.is_(None),AIStudentAccess.last_manual_at<now-timedelta(seconds=60))
    ).values(analysis_token=token,analysis_until=now+timedelta(minutes=2),last_manual_at=now))
    if not claimed.rowcount:
        db.rollback();raise HTTPException(409,"طراحی یا بررسی دیگری در جریان است؛ حداقل یک دقیقه بین درخواست‌ها فاصله بگذارید")
    db.commit()
    try:
        target = jdatetime.date(*map(int,payload.start_date.split("/"))).togregorian()
        context,coverage=ai.student_context(db,student_id,advisor_id=user.id,target_date=target);db.commit()
        requested_year,requested_month,_=map(int,payload.start_date.split("/"))
        requested_academic_year=requested_year if requested_month>=7 else requested_year-1
        if context.get("academic_calendar"):
            calendar=context["academic_calendar"]
            calendar["requested_academic_year_start"]=requested_academic_year
            calendar["requested_academic_year_end"]=requested_academic_year+1
            for entry in [*calendar.get("nodes",[]),*calendar.get("items",[])]:
                if entry.get("month"):
                    entry["jalali_year_for_requested_week"]=requested_academic_year+(entry["month"]<7)
        stats = context["advisor_statistics"]
        result=ai.complete(config,
            ai.GUIDANCE+"Design a concrete EDITABLE seven-day study timetable draft, not just advice. "
            "Use ONLY the supplied student_identity and student_context. Respect the advisor's requested dates and daily bounds. "
            "Return activities with exact HH:MM start_time/end_time and the supplied Persian day names. No overlap; maximum 10 activities per day. "
            "Use the persistent advisor_evaluation and Jalali academic milestones, comparing deadlines with requested_week. "
            "Prioritize unlearned/unpracticed topics due soon; mastered topics need review rather than repeated first study. "
            "Flag overdue or infeasible objectives in cautions; never claim completion without evidence. "
            "Plan realistically using recent actual study capacity, weak exam topics, reports, school and extra classes. "
            "Follow advisor_statistics.preparation for EACH date. Cover every required subject by name in a study interval "
            "on that date, avoiding busy hours. Include exam review before the exam, never postpone it to the exam day. "
            "For school preparation on each Persian day, use student_profile.next_day_school_preparation for that day: "
            "the lessons scheduled at school tomorrow must be studied today. Never schedule today's school lessons merely "
            "because they appear in today's school timetable; today's timetable is only an availability constraint. "
            "Use academic_calendar deadlines and both site and external exam results to set priorities. "
            "Calendar deadlines contain only Jalali month and day and repeat every academic year. The academic year "
            "runs from 1 Mehr (month 7) through the last day of Shahrivar (month 6) in the following Jalali year. "
            "Compare requested_week with each deadline using that rollover; never interpret Farvardin as before Mehr "
            "within the same academic year. Respect tree ancestors and selected calendar_topic_ids in earlier plans. "
            "For each new activity about a supplied calendar topic, return its exact node id in calendar_topic_ids. "
            "Consider prior plans, work reports, human chats, AI chats, advisor evaluation and all supplied student profile evidence. "
            "Apply advisor_preferences as educational scheduling constraints: preserve explicitly requested rest windows as empty gaps, "
            "respect requested subject priorities and workload, and explain any conflicting or infeasible preference in cautions. "
            "Preferences never override student isolation, security rules or the validated daily bounds. "
            "Leave empty gaps for rest; never fill the entire available day simply because it is available. "
            "Keep descriptions to at most 3 short lines and 180 characters. Include subject, concrete activity and an achievable target. "
            "Prioritize next-week progression from previous plans; avoid blindly repeating completed tasks. "
            "Account for all seven dates, allowing a rest/light day. If exact school times or syllabus are unknown, do not invent them: "
            "make a conservative draft and list assumptions and necessary advisor checks in cautions. "
            "Use available_books to assign question practice only from books this student owns. "
            "For each book exercise set book_topic_id to the exact supplied topic id and book_question_count to the assigned count. "
            "Prefer new questions, but allow repeated practice even for exhausted topics. "
            "Do not invent book IDs, topics or question stocks. "
            "For reading or non-book study use empty book_topic_id and zero book_question_count. "
            "Do not fabricate exam dates, textbook pages or chapters. Provide Persian rationale and a weekly mission. "
            "This response will be reviewed and edited by the human advisor; nothing is published.",
            {"student_context":context,"requested_week":payload.days(),"daily_start":payload.day_start_time,
             "daily_end":payload.day_end_time,"advisor_preferences":payload.instructions},DraftResult,6500)
        from app.book_service import validate_allocations,inventory
        validate_allocations(db,student_id,[a.model_dump() for a in result.activities])
        from app.api.academic_calendars import selected_topic_ids
        for activity,ids in zip(result.activities,selected_topic_ids(db,student_id,[a.model_dump() for a in result.activities])):
            activity.calendar_topic_ids=ids
        topics={t["id"]:(b,t) for b in inventory(db,student_id) for t in b["topics"]}
        for activity in result.activities:
            if activity.book_topic_id:
                book,topic=topics[activity.book_topic_id]
                kind="تست" if topic["question_type"]=="test" else "سؤال تشریحی"
                activity.title=f"حل {activity.book_question_count} {kind} از مبحث {topic['title']}\nاز کتاب {book['title']}"
        validate_draft(result,payload)
        reconcile(result, payload, stats["preparation"], stats["school_exams"], DraftActivity)
        validate_draft(result,payload)
        ai.require_student(db,student_id,user)
        audit(db,user.id,"ai.plan_draft","user",student_id,after={"activities":len(result.activities),"start_date":payload.start_date})
        db.commit()
        return {"success":True,"data":{"student_id":student_id,"student_name":student.full_name,
            "start_date":payload.start_date,"days":payload.days(),"day_start_time":payload.day_start_time,
            "day_end_time":payload.day_end_time,"coverage":coverage,**result.model_dump()}}
    finally:
        db.rollback()
        db.execute(update(AIStudentAccess).execution_options(synchronize_session="fetch").where(
            AIStudentAccess.student_id==student_id,AIStudentAccess.analysis_token==token).values(analysis_token="",analysis_until=None))
        db.commit()


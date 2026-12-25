import json
from collections import defaultdict
from fastapi import HTTPException
from sqlalchemy import or_, select, update
from app.book_models import Book, BookTopic, StudentBook
from app.models import Activity, WeeklyPlan, StudyReport, utcnow
from app.study_reporting import report_bounds

def allocations(item):
    return item.get("book_allocations") or ([{"topic_id":item["book_topic_id"], "count":item.get("book_question_count",0)}]
                                             if item.get("book_topic_id") else [])


def activity_allocations(activity):
    return allocations({"book_allocations":json.loads(activity.book_allocations_json or "[]"),
                        "book_topic_id":activity.book_topic_id,"book_question_count":activity.book_question_count})


def catalog(db,student_id=None,exclude_plan_id=None):
    visibility=(Book.created_for_student_id.is_(None) if student_id is None else
                or_(Book.created_for_student_id.is_(None),Book.created_for_student_id==student_id))
    books=db.scalars(select(Book).where(visibility).order_by(Book.title,Book.publication_year.desc())).all()
    topics=db.scalars(select(BookTopic).order_by(BookTopic.title)).all()
    owned={row.book_id:row.owned for row in db.scalars(select(StudentBook).where(StudentBook.student_id==student_id)).all()} if student_id else {}
    done=defaultdict(int);reserved=defaultdict(int);assigned_count=defaultdict(int)
    assigned_questions=defaultdict(int);reported_questions=defaultdict(int)
    if student_id:
        pairs=db.execute(select(Activity,WeeklyPlan).join(WeeklyPlan,Activity.plan_id==WeeklyPlan.id).where(
            WeeklyPlan.student_id==student_id,WeeklyPlan.status=="published",WeeklyPlan.id != exclude_plan_id if exclude_plan_id else WeeklyPlan.id.is_not(None),Activity.book_topic_id!="")).all()
        plan_ids={p.id for a,p in pairs}
        reports={(r.plan_id,r.scope):json.loads(r.data_json) for r in db.scalars(select(StudyReport).where(StudyReport.plan_id.in_(plan_ids))).all()} if plan_ids else {}
        for a,p in pairs:
            report=reports.get((p.id,"activity:"+a.id))
            completed=report.get("status")=="done" if report is not None else a.status=="completed"
            actual=report.get("question_count") if report is not None else a.test_count or None
            try:ends=report_bounds(p)[1]
            except (ValueError,TypeError):ends=None
            pending=(report or {}).get("status")!="not_done" and a.status!="skipped" and ends and utcnow()<ends
            # Reports have a single total. Apportion by cumulative share so rounding never changes it.
            cumulative=credited=0
            for part in activity_allocations(a):
                topic,count=part["topic_id"],part["count"]
                assigned_count[topic]+=1
                assigned_questions[topic]+=count
                if completed:
                    cumulative+=count
                    subtotal=round((actual or 0)*cumulative/max(1,a.book_question_count))
                    reported_questions[topic]+=subtotal-credited
                    done[topic]+=subtotal-credited if actual is not None else count
                    credited=subtotal
                elif pending:
                    reserved[topic]+=count
    result=[]
    for book in books:
        rows=[]
        for t in topics:
            if t.book_id!=book.id:continue
            remaining=max(0,t.question_count-done[t.id])
            rows.append({"id":t.id,"title":t.title,"chapter":t.chapter,"question_type":t.question_type,"question_count":t.question_count,
                "calendar_topic_id":t.calendar_topic_id,
                "completed":done[t.id],"remaining":remaining,"reserved":reserved[t.id],
                "assigned_count":assigned_count[t.id],
                "assigned_questions":assigned_questions[t.id],"reported_questions":reported_questions[t.id],
                "available":max(0,remaining-reserved[t.id])})
        result.append({"id":book.id,"title":book.title,"subject":book.subject,"grade":book.grade,"publication_year":book.publication_year,"active":book.active,
            "created_for_student_id":book.created_for_student_id,
            "owned":owned.get(book.id,False),"topics":rows})
    return result

def inventory(db,student_id,exclude_plan_id=None):
    return [b for b in catalog(db,student_id,exclude_plan_id) if b["owned"] and b["active"]]

def validate_allocations(db,student_id,activities,lock=False,exclude_plan_id=None):
    if lock:
        # Serialize publication against another publication or ownership change.
        db.execute(update(StudentBook).where(StudentBook.student_id==student_id).values(updated_at=utcnow()))
    books=inventory(db,student_id,exclude_plan_id)
    available={t["id"]:t for b in books for t in b["topics"]}
    owners={t["id"]:b.get("id") for b in books for t in b["topics"]}
    requested=defaultdict(int)
    for index,item in enumerate(activities):
        parts=item.get("book_allocations",[])
        if not isinstance(parts,list) or len(parts)>20:
            raise HTTPException(422,"برای هر بازه حداکثر ۲۰ مبحث کتاب انتخاب کنید")
        if parts:
            ids=set()
            total=0
            for part in parts:
                if (not isinstance(part,dict) or set(part)!={"topic_id","count"}
                        or not isinstance(part["topic_id"],str) or not 1<=len(part["topic_id"])<=36
                        or part["topic_id"] in ids or type(part["count"]) is not int or not 1<=part["count"]<=10000):
                    raise HTTPException(422,{"message":"مبحث یا تعداد سؤال معتبر نیست","details":[{"loc":["activities",index]}]})
                ids.add(part["topic_id"])
                total+=part["count"]
            if (total>10000 or total!=item.get("book_question_count") or parts[0]["topic_id"]!=item.get("book_topic_id")
                    or len({owners[t] for t in ids if t in owners})>1):
                raise HTTPException(422,{"message":"مباحث باید از یک کتاب و با مجموع معتبر باشند","details":[{"loc":["activities",index]}]})
        topic=item.get("book_topic_id") or ""
        if not isinstance(topic,str) or len(topic)>36:
            raise HTTPException(422,"شناسه مبحث معتبر نیست")
        count=item.get("book_question_count",0)
        if not isinstance(count,int) or isinstance(count,bool) or count<0 or count>10000:
            raise HTTPException(422,"تعداد سؤال‌های بازه معتبر نیست")
        if not topic:
            if count:raise HTTPException(422,"برای تعداد سؤال باید مبحث کتاب را انتخاب کنید")
            continue
        if count<1:raise HTTPException(422,"تعداد سؤال‌های بازه را وارد کنید")
        for part in allocations(item):
            requested[part["topic_id"]]+=part["count"]
    # Publication may reload activities in a different order. Identify the whole
    # allocation by topic, including ranges on other days.
    errors = []
    for topic, count in requested.items():
        if topic not in available:
            message = "مبحث انتخاب‌شده در کتاب‌های فعلی این دانش‌آموز نیست"
        elif count > available[topic]["available"]:
            message = f'تعداد سؤال‌های برنامه از موجودی قابل برنامه‌ریزی مبحث «{available[topic]["title"]}» بیشتر است'
        else:
            continue
        errors.append({"loc": ["book_topic_id", topic], "msg": message})
    if errors:
        raise HTTPException(422, {"message": errors[0]["msg"], "details": errors})

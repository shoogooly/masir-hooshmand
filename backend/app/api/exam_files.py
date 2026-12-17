import base64
import binascii
import json
from datetime import timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field, HttpUrl, model_validator
from typing import Annotated
from sqlalchemy import select, update
from sqlalchemy.orm import Session, aliased

from app.staff_access import expert_advisor_ids, require_access
from app.core.security import current_user, roles
from app.db.session import get_db
from app.models import AdvisorAssignment, AssignedExam, AssignedExamSheet, Notification, User, utcnow
from app.services import audit
from app.exam_scoring import grade_sheet

router = APIRouter()
MAX_PDF_BYTES = 15 * 1024 * 1024


class PdfFile(BaseModel):
    filename: str = Field(min_length=1, max_length=255)
    content_type: str = "application/pdf"
    content_base64: str = Field(min_length=8)


Choice = Annotated[int, Field(strict=True, ge=1, le=4)]


class AnswerSection(BaseModel):
    title: str = Field(min_length=1, max_length=120)
    correct_answers: list[Choice] = Field(min_length=1, max_length=1000)

    @model_validator(mode="after")
    def valid_title(self):
        self.title = self.title.strip()
        if not self.title:
            raise ValueError("عنوان درس را وارد کنید")
        return self


class OnlineSheetCreate(BaseModel):
    sections: list[AnswerSection] = Field(min_length=1, max_length=50)
    negative_marking: bool = False

    @model_validator(mode="after")
    def valid_sections(self):
        if len({section.title for section in self.sections}) != len(self.sections):
            raise ValueError("عنوان درس‌ها نباید تکراری باشد")
        if sum(len(section.correct_answers) for section in self.sections) > 1000:
            raise ValueError("حداکثر ۱۰۰۰ سؤال در هر آزمون مجاز است")
        return self


class OnlineAnswers(BaseModel):
    answers: list[Choice | None] = Field(max_length=1000)
    version: int = Field(ge=0)


class AssignedExamCreate(BaseModel):
    title: str = Field(min_length=2, max_length=180)
    duration_minutes: int | None = Field(default=None, ge=1, le=1440)
    instructions: str = Field(default="", max_length=5000)
    question_file: PdfFile
    online_sheet: OnlineSheetCreate | None = None


class AnswerUpload(BaseModel):
    notes: str = Field(default="", max_length=5000)
    answer_file: PdfFile


class AnalysisUpdate(BaseModel):
    analysis_text: str = Field(default="", max_length=10000)
    resource_links: list[HttpUrl] = Field(default_factory=list, max_length=20)
    lesson_file: PdfFile | None = None


def ok(data=None):
    return {"success": True, "data": data, "meta": {}}


def validate_pdf(file: PdfFile):
    if file.content_type != "application/pdf" or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(422, "فقط فایل PDF قابل بارگذاری است")
    try:
        raw = base64.b64decode(file.content_base64, validate=True)
    except (binascii.Error, ValueError):
        raise HTTPException(422, "محتوای فایل معتبر نیست")
    if len(raw) > MAX_PDF_BYTES:
        raise HTTPException(413, "حجم فایل PDF نباید بیشتر از ۱۵ مگابایت باشد")
    if not raw.startswith(b"%PDF"):
        raise HTTPException(422, "فایل بارگذاری‌شده PDF معتبر نیست")


def assigned_student(db: Session, advisor_id: str, student_id: str):
    return db.scalar(select(AdvisorAssignment).where(
        AdvisorAssignment.advisor_id == advisor_id,
        AdvisorAssignment.student_id == student_id,
        AdvisorAssignment.active.is_(True),
        AdvisorAssignment.approval_status == "approved",
    ))


def exam_dict(db: Session, item: AssignedExam):
    elapsed_minutes = None
    if item.question_downloaded_at and item.answer_uploaded_at:
        downloaded_at = item.question_downloaded_at if item.question_downloaded_at.tzinfo else item.question_downloaded_at.replace(tzinfo=timezone.utc)
        uploaded_at = item.answer_uploaded_at if item.answer_uploaded_at.tzinfo else item.answer_uploaded_at.replace(tzinfo=timezone.utc)
        elapsed_minutes = max(0, round((uploaded_at - downloaded_at).total_seconds() / 60))
    advisor = db.get(User, item.advisor_id)
    student = db.get(User, item.student_id)
    return {
        "id": item.id, "title": item.title, "duration_minutes": item.duration_minutes,
        "instructions": item.instructions, "status": item.status,
        "advisor": {"id": advisor.id, "full_name": advisor.full_name} if advisor else None,
        "student": {"id": student.id, "full_name": student.full_name} if student else None,
        "question_filename": item.question_filename,
        "question_downloaded_at": item.question_downloaded_at,
        "answer_filename": item.answer_filename, "student_notes": item.student_notes,
        "answer_uploaded_at": item.answer_uploaded_at,
        "elapsed_minutes": elapsed_minutes,
        "analysis_text": item.analysis_text,
        "resource_links": json.loads(item.resources_json or "[]"),
        "lesson_filename": item.lesson_filename, "analyzed_at": item.analyzed_at,
        "created_at": item.created_at,
        "has_online_sheet": db.get(AssignedExamSheet, item.id) is not None,
    }


def access_exam(db: Session, exam_id: str, user: User):
    item = db.get(AssignedExam, exam_id)
    if not item:
        raise HTTPException(404, "آزمون یافت نشد")
    allowed = (user.role == "student" and item.student_id == user.id) or (user.role == "advisor" and item.advisor_id == user.id) or user.role == "super_admin"
    if user.role == "secretary":
        require_access(db, user, "exams")
        allowed = item.advisor_id in expert_advisor_ids(db, user.id)
    if not allowed:
        raise HTTPException(403, "به این آزمون دسترسی ندارید")
    return item


@router.get("/assigned-exams")
def list_assigned_exams(student_id: str | None = Query(default=None), user: User = Depends(current_user), db: Session = Depends(get_db)):
    stmt = select(AssignedExam).order_by(AssignedExam.created_at.desc())
    if user.role == "student":
        stmt = stmt.where(AssignedExam.student_id == user.id)
    elif user.role == "advisor":
        stmt = stmt.where(AssignedExam.advisor_id == user.id)
        if student_id:
            if not assigned_student(db, user.id, student_id):
                raise HTTPException(403, "این دانش‌آموز به شما تخصیص ندارد")
            stmt = stmt.where(AssignedExam.student_id == student_id)
    elif user.role == "secretary":
        require_access(db, user, "exams")
        # Fetch only summary columns, never the PDFs or the full answer sheets.
        advisor, student = aliased(User), aliased(User)
        summary = (select(AssignedExam.id, AssignedExam.title, AssignedExam.created_at,
                          AssignedExam.answer_uploaded_at, AssignedExam.answer_filename,
                          AssignedExam.student_notes, AssignedExam.analysis_text,
                          AssignedExamSheet.exam_id.is_not(None).label("has_online_sheet"),
                          advisor.full_name.label("advisor_name"), student.full_name.label("student_name"))
                   .select_from(AssignedExam)
                   .join(advisor, advisor.id == AssignedExam.advisor_id)
                   .join(student, student.id == AssignedExam.student_id)
                   .outerjoin(AssignedExamSheet, AssignedExamSheet.exam_id == AssignedExam.id)
                   .where(AssignedExam.advisor_id.in_(expert_advisor_ids(db, user.id)))
                   .order_by(AssignedExam.created_at.desc()))
        if student_id:
            summary = summary.where(AssignedExam.student_id == student_id)
        rows = [dict(row) for row in db.execute(summary).mappings()]
        for row in rows:
            row["advisor"] = {"full_name": row.pop("advisor_name")}
            row["student"] = {"full_name": row.pop("student_name")}
        return ok(rows)
    elif user.role != "super_admin":
        raise HTTPException(403, "دسترسی به آزمون‌ها مجاز نیست")
    return ok([exam_dict(db, item) for item in db.scalars(stmt).all()])


@router.post("/advisors/students/{student_id}/assigned-exams")
def create_assigned_exam(student_id: str, payload: AssignedExamCreate, user: User = Depends(roles("advisor")), db: Session = Depends(get_db)):
    if not assigned_student(db, user.id, student_id):
        raise HTTPException(403, "این دانش‌آموز به شما تخصیص ندارد")
    validate_pdf(payload.question_file)
    item = persist_assigned_exam(db, user, student_id, payload)
    db.commit()
    return ok(exam_dict(db, item))


def persist_assigned_exam(db, user, student_id, payload, batch_id=None):
    item = AssignedExam(batch_id=batch_id, advisor_id=user.id, student_id=student_id, title=payload.title,
        duration_minutes=payload.duration_minutes or 0, instructions=payload.instructions,
        question_filename=payload.question_file.filename, question_content_type=payload.question_file.content_type,
        question_base64=payload.question_file.content_base64)
    db.add(item)
    db.flush()
    if payload.online_sheet:
        db.add(AssignedExamSheet(exam_id=item.id,
            sections_json=json.dumps([section.model_dump() for section in payload.online_sheet.sections], ensure_ascii=False),
            negative_marking=payload.online_sheet.negative_marking,
            answers_json=json.dumps([None] * sum(len(section.correct_answers) for section in payload.online_sheet.sections))))
    db.add(Notification(user_id=student_id, actor_id=user.id, kind="exam_assigned", title="آزمون جدید برای شما ثبت شد", body=payload.title, link="/app/student/exams", related_id=item.id))
    audit(db, user.id, "assigned_exam.created", "assigned_exam", item.id, after={"student_id": student_id, "duration_minutes": item.duration_minutes})
    return item



@router.get("/assigned-exams/{exam_id}/question-file")
def download_question(exam_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    item = access_exam(db, exam_id, user)
    if user.role == "student" and item.question_downloaded_at is None:
        db.execute(update(AssignedExam).where(AssignedExam.id == item.id, AssignedExam.question_downloaded_at.is_(None))
            .values(question_downloaded_at=utcnow(), status="downloaded"))
        audit(db, user.id, "assigned_exam.question_downloaded", "assigned_exam", item.id)
        db.commit()
        db.refresh(item)
    return ok({"filename": item.question_filename, "content_type": item.question_content_type, "content_base64": item.question_base64, "downloaded_at": item.question_downloaded_at})


@router.post("/assigned-exams/{exam_id}/answer")
def upload_answer(exam_id: str, payload: AnswerUpload, user: User = Depends(roles("student")), db: Session = Depends(get_db)):
    item = access_exam(db, exam_id, user)
    if db.get(AssignedExamSheet, item.id):
        raise HTTPException(409, "این آزمون پاسخنامه آنلاین دارد؛ از دکمه اتمام آزمون استفاده کنید")
    validate_pdf(payload.answer_file)
    item.answer_filename = payload.answer_file.filename
    item.answer_content_type = payload.answer_file.content_type
    item.answer_base64 = payload.answer_file.content_base64
    item.student_notes = payload.notes
    item.answer_uploaded_at = utcnow()
    item.status = "answered"
    db.add(Notification(user_id=item.advisor_id, actor_id=user.id, kind="exam_answered", title="پاسخنامه دانش‌آموز بارگذاری شد", body=item.title, link=f"/app/advisor/students/{item.student_id}/exams", related_id=item.id))
    audit(db, user.id, "assigned_exam.answer_uploaded", "assigned_exam", item.id)
    db.commit()
    return ok(exam_dict(db, item))


@router.get("/assigned-exams/{exam_id}/answer-file")
def download_answer(exam_id: str, user: User = Depends(roles("advisor", "super_admin", "secretary")), db: Session = Depends(get_db)):
    item = access_exam(db, exam_id, user)
    if not item.answer_base64:
        raise HTTPException(404, "پاسخنامه‌ای بارگذاری نشده است")
    return ok({"filename": item.answer_filename, "content_type": item.answer_content_type, "content_base64": item.answer_base64})


@router.patch("/assigned-exams/{exam_id}/analysis")
def update_analysis(exam_id: str, payload: AnalysisUpdate, user: User = Depends(roles("advisor")), db: Session = Depends(get_db)):
    item = access_exam(db, exam_id, user)
    sheet = db.get(AssignedExamSheet, item.id)
    if sheet and not sheet.submitted_at:
        raise HTTPException(409, "ابتدا دانش‌آموز باید آزمون را تمام کند")
    if payload.lesson_file:
        validate_pdf(payload.lesson_file)
        item.lesson_filename = payload.lesson_file.filename
        item.lesson_content_type = payload.lesson_file.content_type
        item.lesson_base64 = payload.lesson_file.content_base64
    item.analysis_text = payload.analysis_text
    item.resources_json = json.dumps([str(link) for link in payload.resource_links], ensure_ascii=False)
    item.analyzed_at = utcnow()
    item.status = "analyzed"
    db.add(Notification(user_id=item.student_id, actor_id=user.id, kind="exam_analysis", title="تحلیل آزمون شما آماده شد", body=item.title, link="/app/student/exams", related_id=item.id))
    audit(db, user.id, "assigned_exam.analyzed", "assigned_exam", item.id)
    db.commit()
    return ok(exam_dict(db, item))


@router.get("/assigned-exams/{exam_id}/lesson-file")
def download_lesson(exam_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    item = access_exam(db, exam_id, user)
    if not item.lesson_base64:
        raise HTTPException(404, "فایل درسنامه‌ای بارگذاری نشده است")
    return ok({"filename": item.lesson_filename, "content_type": item.lesson_content_type, "content_base64": item.lesson_base64})


def sheet_data(item, sheet, user):
    sections = json.loads(sheet.sections_json)
    offset = 1
    public_sections = []
    for section in sections:
        public_sections.append({"title": section["title"], "question_count": len(section["correct_answers"]), "start_number": offset})
        offset += len(section["correct_answers"])
    data = {"exam_id": item.id, "sections": public_sections, "negative_marking": sheet.negative_marking,
        "answers": json.loads(sheet.answers_json), "version": sheet.version,
        "started_at": item.question_downloaded_at, "submitted_at": sheet.submitted_at,
        "server_time": utcnow(), "result": json.loads(sheet.result_json) if sheet.submitted_at and sheet.result_json else None}
    if user.role in {"advisor", "super_admin"}:
        data["answer_key"] = [answer for section in sections for answer in section["correct_answers"]]
    return data


@router.get("/assigned-exams/{exam_id}/online-sheet")
def get_online_sheet(exam_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    item = access_exam(db, exam_id, user)
    sheet = db.get(AssignedExamSheet, item.id)
    if not sheet:
        raise HTTPException(404, "این آزمون پاسخنامه آنلاین ندارد")
    if user.role == "secretary":
        if not sheet.submitted_at:
            raise HTTPException(403, "هنوز نتیجه آزمون ثبت نشده است")
        return ok({"result": json.loads(sheet.result_json) if sheet.result_json else None})
    return ok(sheet_data(item, sheet, user))


def write_online_answers(exam_id, payload, user, db, finish):
    item = access_exam(db, exam_id, user)
    sheet = db.get(AssignedExamSheet, item.id)
    if not sheet:
        raise HTTPException(404, "پاسخنامه آنلاین یافت نشد")
    if sheet.submitted_at:
        if finish:
            return ok(sheet_data(item, sheet, user))
        raise HTTPException(409, "آزمون تمام شده و پاسخ‌ها قابل تغییر نیستند")
    if not item.question_downloaded_at:
        raise HTTPException(409, "ابتدا فایل سؤال را دانلود و آزمون را شروع کنید")
    sections = json.loads(sheet.sections_json)
    if len(payload.answers) != sum(len(section["correct_answers"]) for section in sections):
        raise HTTPException(422, "تعداد پاسخ‌ها با تعداد سؤال‌های آزمون مطابقت ندارد")
    values = {"answers_json": json.dumps(payload.answers), "version": payload.version + 1}
    now = utcnow()
    if finish:
        result = grade_sheet(sections, payload.answers, sheet.negative_marking)
        started = item.question_downloaded_at
        if not started.tzinfo:
            started = started.replace(tzinfo=timezone.utc)
        seconds = max(0, int((now - started).total_seconds()))
        result.update(elapsed_seconds=seconds, elapsed_minutes=round(seconds / 60, 2),
            suggested_duration_minutes=item.duration_minutes,
            overtime_seconds=max(0, seconds - item.duration_minutes * 60) if item.duration_minutes else 0,
            average_seconds_per_question=round(seconds / len(payload.answers), 1))
        values.update(submitted_at=now, result_json=json.dumps(result, ensure_ascii=False))
    changed = db.execute(update(AssignedExamSheet).where(AssignedExamSheet.exam_id == item.id,
        AssignedExamSheet.submitted_at.is_(None), AssignedExamSheet.version == payload.version).values(**values))
    if changed.rowcount != 1:
        db.rollback()
        raise HTTPException(409, "پاسخنامه در صفحه دیگری تغییر کرده است؛ آخرین نسخه را دریافت کنید")
    if finish:
        item.answer_uploaded_at = now
        item.status = "answered"
        db.add(Notification(user_id=item.advisor_id, actor_id=user.id, kind="exam_answered",
            title="پاسخنامه آنلاین دانش‌آموز ثبت شد", body=item.title,
            link=f"/app/advisor/students/{item.student_id}/exams", related_id=item.id))
        audit(db, user.id, "assigned_exam.online_submitted", "assigned_exam", item.id)
    db.commit()
    db.refresh(sheet)
    return ok(sheet_data(item, sheet, user))


@router.put("/assigned-exams/{exam_id}/online-sheet")
def save_online_answers(exam_id: str, payload: OnlineAnswers, user: User = Depends(roles("student")), db: Session = Depends(get_db)):
    return write_online_answers(exam_id, payload, user, db, False)


@router.post("/assigned-exams/{exam_id}/online-sheet/finish")
def finish_online_exam(exam_id: str, payload: OnlineAnswers, user: User = Depends(roles("student")), db: Session = Depends(get_db)):
    return write_online_answers(exam_id, payload, user, db, True)


class GroupExamCreate(AssignedExamCreate):
    student_ids: list[str] = Field(min_length=1, max_length=500)
    batch_id: str = Field(pattern=r"^[0-9a-fA-F-]{36}$")


@router.get("/advisors/group-exam-students")
def group_exam_students(user: User = Depends(roles("advisor")), db: Session = Depends(get_db)):
    rows = db.scalars(select(User).join(AdvisorAssignment, AdvisorAssignment.student_id == User.id).where(
        AdvisorAssignment.advisor_id == user.id, AdvisorAssignment.active.is_(True),
        AdvisorAssignment.approval_status == "approved", User.status != "deleted").order_by(User.full_name)).unique().all()
    return ok([{"id": s.id, "full_name": s.full_name, "phone": s.phone} for s in rows])


@router.post("/advisors/group-exams")
def create_group_exam(payload: GroupExamCreate, user: User = Depends(roles("advisor")), db: Session = Depends(get_db)):
    student_ids = list(dict.fromkeys(payload.student_ids))
    assignments = db.scalars(select(AdvisorAssignment).where(AdvisorAssignment.advisor_id == user.id,
        AdvisorAssignment.student_id.in_(student_ids), AdvisorAssignment.active.is_(True),
        AdvisorAssignment.approval_status == "approved")).all()
    if {a.student_id for a in assignments} != set(student_ids):
        raise HTTPException(403, "یک یا چند دانش‌آموز به شما تخصیص ندارند؛ آزمونی ارسال نشد")
    validate_pdf(payload.question_file)
    db.scalar(select(User).where(User.id == user.id).with_for_update())
    existing = db.scalars(select(AssignedExam).where(AssignedExam.batch_id == payload.batch_id)).all()
    if existing:
        if any(x.advisor_id != user.id for x in existing) or {x.student_id for x in existing} != set(student_ids):
            raise HTTPException(409, "شناسه ارسال گروهی قبلاً استفاده شده است")
        return ok({"count": len(existing), "ids": [x.id for x in existing]})
    items = [persist_assigned_exam(db, user, sid, payload, payload.batch_id) for sid in student_ids]
    db.commit()
    return ok({"count": len(items), "ids": [x.id for x in items]})

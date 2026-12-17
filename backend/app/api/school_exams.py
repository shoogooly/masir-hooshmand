import jdatetime
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.exam_files import assigned_student
from app.core.security import roles
from app.db.session import get_db
from app.models import SchoolExam, User

router = APIRouter(prefix="/students/{student_id}/school-exams")


class ExamInput(BaseModel):
    exam_date: str = Field(pattern=r"^[0-9]{4}/[0-9]{2}/[0-9]{2}$")
    subject: str = Field(max_length=100)

    @field_validator("exam_date")
    @classmethod
    def valid_date(cls, value):
        try:
            jdatetime.date(*map(int, value.split("/")))
        except ValueError:
            raise ValueError("تاریخ امتحان معتبر نیست")
        return value

    @field_validator("subject")
    @classmethod
    def valid_subject(cls, value):
        if not value.strip():
            raise ValueError("نام درس را وارد کنید")
        return value.strip()


def check_access(student_id: str, user: User = Depends(roles("student", "advisor")), db: Session = Depends(get_db)):
    if user.role == "student" and user.id == student_id:
        return student_id
    if user.role == "advisor" and assigned_student(db, user.id, student_id):
        return student_id
    raise HTTPException(403, "به برنامه امتحانات این دانش‌آموز دسترسی ندارید")


def exam_data(row):
    return {"id": row.id, "subject": row.subject, "exam_date": row.exam_date}


@router.get("")
def list_exams(owner: str = Depends(check_access), db: Session = Depends(get_db)):
    rows = db.scalars(select(SchoolExam).where(SchoolExam.student_id == owner)
                      .order_by(SchoolExam.exam_date, SchoolExam.subject))
    return {"success": True, "data": [exam_data(row) for row in rows]}


@router.post("")
def add_exam(payload: ExamInput, owner: str = Depends(check_access), db: Session = Depends(get_db)):
    row = SchoolExam(student_id=owner, **payload.model_dump())
    db.add(row)
    db.commit()
    return {"success": True, "data": exam_data(row)}


@router.delete("/{exam_id}")
def delete_exam(exam_id: str, owner: str = Depends(check_access), db: Session = Depends(get_db)):
    row = db.scalar(select(SchoolExam).where(SchoolExam.id == exam_id, SchoolExam.student_id == owner))
    if not row:
        raise HTTPException(404, "امتحان پیدا نشد")
    db.delete(row)
    db.commit()
    return {"success": True, "data": {"id": exam_id}}

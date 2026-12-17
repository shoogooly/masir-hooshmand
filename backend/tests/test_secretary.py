import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.api import router as routes
from app.api import exam_files
from app.db.session import Base
from app.models import AdvisorAssignment, AssignedExam, AssignedExamSheet, User, WeeklyPlan, utcnow


def test_secretary_scope_and_downloads():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        admin, secretary, advisor, other, student = [
            User(phone=str(i), role=role, full_name=role)
            for i, role in enumerate(["super_admin", "secretary", "advisor", "advisor", "student"])
        ]
        db.add_all([admin, secretary, advisor, other, student])
        db.flush()
        db.add(AdvisorAssignment(student_id=student.id, advisor_id=advisor.id))
        published, draft, hidden = [
            WeeklyPlan(title="plan", week_label="week", student_id=student.id, advisor_id=owner.id, status=status)
            for owner, status in [(advisor, "published"), (advisor, "draft"), (other, "published")]
        ]
        exam, foreign = [
            AssignedExam(student_id=student.id, advisor_id=owner.id, title="exam", duration_minutes=10,
                         question_filename="exam.pdf", question_base64="pdf")
            for owner in [advisor, other]
        ]
        db.add_all([published, draft, hidden, exam, foreign])
        db.flush()
        sheet = AssignedExamSheet(exam_id=exam.id, sections_json="[]")
        db.add(sheet)
        db.commit()

        def assign(ids):
            routes.admin_update_expert_advisors(secretary.id, routes.ExpertAdvisorUpdate(advisor_ids=ids), admin, db)

        assert not routes.list_plans(secretary, db)["data"]
        assign([advisor.id])
        assert routes.management_advisors(secretary, db)["data"] == [{"id": advisor.id, "full_name": "advisor"}]
        assert routes.management_students(secretary, db)["data"] == [
            {"id": student.id, "full_name": "student", "advisor_id": advisor.id}]
        assert [p["id"] for p in routes.list_plans(secretary, db)["data"]] == [published.id]
        assert routes.get_plan(published.id, secretary, db)["data"]["status"] == "published"
        assert [e["id"] for e in exam_files.list_assigned_exams(None, secretary, db)["data"]] == [exam.id]
        assert exam_files.download_question(exam.id, secretary, db)["data"]["content_base64"] == "pdf"
        assert exam.question_downloaded_at is None
        for handler, key in [(routes.get_plan, draft.id), (routes.get_plan, hidden.id),
                             (exam_files.download_question, foreign.id), (exam_files.get_online_sheet, exam.id)]:
            with pytest.raises(HTTPException) as error:
                handler(key, secretary, db)
            assert error.value.status_code == 403
        sheet.submitted_at = utcnow()
        sheet.result_json = '{"correct": 5}'
        db.commit()
        assert exam_files.get_online_sheet(exam.id, secretary, db)["data"] == {"result": {"correct": 5}}
        assign([])
        assert not routes.management_students(secretary, db)["data"]
        with pytest.raises(HTTPException) as error:
            exam_files.get_online_sheet(exam.id, secretary, db)
        assert error.value.status_code == 403

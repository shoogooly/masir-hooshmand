import json

import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from app.api.router import admin_update_student_profile
from app.db.session import Base
from app.models import AuditLog, StudentProfile, User


def test_admin_student_billing_changes_only_when_requested():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        admin = User(role="super_admin", phone="09120000003")
        student = User(phone="09120000001", profile=StudentProfile())
        db.add_all([admin, student])
        db.commit()

        def update(**payload):
            return admin_update_student_profile(student.id, payload, admin, db)["data"]

        assert update(school="مدرسه")["renewal_billing_mode"] == "full"
        assert student.renewal_billing_mode is None
        assert update(renewal_billing_mode="site_only")["renewal_billing_mode"] == "site_only"
        db.refresh(student)
        assert student.renewal_billing_mode == "site_only"
        logs = db.scalars(select(AuditLog)).all()
        assert any(json.loads(log.before_json)["renewal_billing_mode"] == "full"
                   and json.loads(log.after_json)["renewal_billing_mode"] == "site_only" for log in logs)
        with pytest.raises(HTTPException) as exc:
            update(renewal_billing_mode="other")
        assert exc.value.status_code == 422
        assert update(grade="دهم")["renewal_billing_mode"] == "site_only"
        assert update(renewal_billing_mode="full")["renewal_billing_mode"] == "full"

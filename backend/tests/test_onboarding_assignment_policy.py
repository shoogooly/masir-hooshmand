from fastapi import Depends
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.main import app
from app.models import User, StudentProfile, SubscriptionPlan
from app.db.session import get_db
from app.core.security import current_account


def test_regular_student_cannot_choose_advisor():
    with TestClient(app) as client:
        def account(db: Session = Depends(get_db)):
            user = db.scalar(select(User).where(User.phone == "09120000001"))
            user.status = "pending_assignment"
            user.onboarding_step = "selection"
            user.terms_accepted_version = 1
            user.referred_by_advisor_id = None
            db.commit()
            return user
        app.dependency_overrides[current_account] = account
        try:
            options = client.get("/api/v1/onboarding/student/options").json()["data"]
            assert options["advisors"] == []
            client.cookies.set("csrf_cookie", "test-policy")
            response = client.post("/api/v1/onboarding/student/selection",
                headers={"X-CSRF-Token":"test-policy"}, json={
                    "plan_id": options["plans"][0]["id"],
                    "advisor_selection_mode":"self", "advisor_id":"arbitrary-advisor"})
            assert response.status_code == 200, response.text
            from app.db.session import SessionLocal
            with SessionLocal() as db:
                user = db.scalar(select(User).where(User.phone == "09120000001"))
                profile = db.scalar(select(StudentProfile).where(StudentProfile.user_id == user.id))
                assert profile.advisor_selection_mode == "admin"
                assert profile.preferred_advisor_id is None
                assert user.onboarding_step == "advisor_assignment"
        finally:
            app.dependency_overrides.pop(current_account, None)

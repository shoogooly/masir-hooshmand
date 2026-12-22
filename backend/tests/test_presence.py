from datetime import timedelta

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.api import router
from app.db.session import Base
from app.models import User, utcnow


def test_presence_is_unique_expires_and_count_is_private(monkeypatch):
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    now = utcnow()
    monkeypatch.setattr(router, "utcnow", lambda: now)
    with Session(engine) as db:
        admin = User(phone="1", role="super_admin")
        advisor = User(phone="2", role="advisor")
        student = User(phone="3", role="student")
        db.add_all([admin, advisor, student])
        db.commit()

        def pulse(user):
            return router.web_presence(user, db)["data"]

        assert pulse(student) == {}
        assert pulse(student) == {}
        assert pulse(advisor) == {}
        assert pulse(admin) == {"online_users": 3}
        now += timedelta(seconds=60)
        pulse(student)
        now += timedelta(seconds=30)
        assert pulse(admin) == {"online_users": 2}
        student.status = "suspended"
        db.commit()
        assert pulse(admin) == {"online_users": 1}

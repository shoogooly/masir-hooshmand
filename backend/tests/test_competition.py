from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from zoneinfo import ZoneInfo
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import select
from app.api import competition as api
from app.competition_models import CompetitionMember, CompetitionInterval
from app.core.security import current_user
from app.db.session import Base, engine, SessionLocal
from app.models import User

def test_period_boundaries():
    zone = ZoneInfo("Asia/Tehran")
    before = datetime(2026, 12, 4, 2, 59, tzinfo=zone)  # Friday
    after = before + timedelta(minutes=1)
    assert api.period_start(before, "daily").astimezone(zone).day == 3
    assert api.period_start(after, "daily").astimezone(zone).day == 4
    assert api.period_start(before, "weekly").astimezone(zone).day == 27
    assert api.period_start(after, "weekly").astimezone(zone).day == 4
    assert api.period_start(after, "all") is None

def test_timer_identity_privacy_and_cross_boundary_totals(monkeypatch):
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        db.add_all([User(id="competitor-a", phone="09991000001", role="student", full_name="PRIVATE_NAME_A"),
                    User(id="competitor-b", phone="09991000002", role="student", full_name="PRIVATE_NAME_B")])
        db.commit()
    actor = SimpleNamespace(id="competitor-a", role="student")
    app = FastAPI()
    app.include_router(api.router)
    app.dependency_overrides[current_user] = lambda: actor
    clock = [datetime(2026,12,4,2,50,tzinfo=ZoneInfo("Asia/Tehran")).astimezone(timezone.utc)]
    monkeypatch.setattr(api, "utcnow", lambda: clock[0])
    path="/students/competition"
    with TestClient(app) as c:
        assert c.post(path+"/start").status_code == 409
        assert c.put(path+"/username",json={"username":"study_one"}).status_code == 200
        assert c.put(path+"/username",json={"username":"a b"}).status_code == 422
        assert c.post(path+"/start").json()["data"]["running"]
        clock[0] += timedelta(minutes=5)
        c.post(path+"/start")  # repeated start preserves the original start
        actor.id="competitor-b"
        assert c.put(path+"/username",json={"username":"STUDY_ONE"}).status_code == 409
        assert c.put(path+"/username",json={"username":"second"}).status_code == 200
        actor.id="competitor-a"
        clock[0] += timedelta(minutes=15)
        assert c.get(path).json()["data"]["session_seconds"] == 600
        for period, seconds in [("daily",600),("weekly",600),("all",1200)]:
            response=c.get(path+"/leaderboard?period="+period)
            rows=response.json()["data"]["rows"]
            assert rows[0] == {"username":"study_one","seconds":seconds,"is_me":True}
            assert "PRIVATE_NAME" not in response.text and "competitor-a" not in response.text
        c.post(path+"/pause")
        c.post(path+"/pause")  # no duplicate interval
        with SessionLocal() as db:
            assert len(db.scalars(select(CompetitionInterval)).all()) == 1
        clock[0] += timedelta(minutes=10)
        assert c.get(path).json()["data"]["session_seconds"] == 600
        c.post(path+"/start")
        clock[0] += timedelta(minutes=2)
        assert c.get(path).json()["data"]["session_seconds"] == 720
        c.post(path+"/pause")
        assert c.get(path+"/leaderboard?period=all").json()["data"]["rows"][0]["seconds"] == 1320
        actor.role="advisor"
        assert c.get(path).status_code == 403

def test_migration_creates_and_removes_competition_tables():
    import importlib.util
    from pathlib import Path
    from sqlalchemy import create_engine, inspect
    from alembic.migration import MigrationContext
    from alembic.operations import Operations
    path = Path(__file__).parents[1] / "alembic/versions/20261207_0044_competition.py"
    spec = importlib.util.spec_from_file_location("competition_migration", path)
    migration = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migration)
    local_engine = create_engine("sqlite:///:memory:")
    with local_engine.begin() as connection:
        connection.exec_driver_sql("CREATE TABLE users (id VARCHAR(36) PRIMARY KEY)")
        migration.op = Operations(MigrationContext.configure(connection))
        migration.upgrade()
        assert "competition_members" in inspect(connection).get_table_names()
        assert "competition_intervals" in inspect(connection).get_table_names()
        migration.downgrade()
        assert inspect(connection).get_table_names() == ["users"]

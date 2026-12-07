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

def test_monthly_reset_and_history_clips_running_sessions(monkeypatch):
    import jdatetime
    zone = ZoneInfo("Asia/Tehran")
    first = jdatetime.date(1405, 9, 1).togregorian()
    boundary = datetime(first.year, first.month, first.day, 3, tzinfo=zone).astimezone(timezone.utc)
    assert api.period_start(boundary, "monthly") == boundary
    assert api.period_start(boundary - timedelta(seconds=1), "monthly") == api.previous_boundary(boundary, "monthly")
    assert api.previous_boundary(api.month_boundary(1404, 1), "monthly") == api.month_boundary(1403, 12).astimezone(timezone.utc)
    now = boundary + timedelta(hours=2)
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        db.add(User(id="archive-student", phone="09991000003", role="student", full_name="PRIVATE_ARCHIVE"))
        db.flush()
        db.add(CompetitionMember(user_id="archive-student", username="archive_user", running_since=boundary-timedelta(hours=2)))
        db.commit()
    actor = SimpleNamespace(id="archive-student", role="student")
    app = FastAPI()
    app.include_router(api.router)
    app.dependency_overrides[current_user] = lambda: actor
    monkeypatch.setattr(api, "utcnow", lambda: now)
    with TestClient(app) as c:
        monthly=c.get("/students/competition/leaderboard?period=monthly")
        assert monthly.status_code == 200
        own=next(row for row in monthly.json()["data"]["rows"] if row["is_me"])
        assert own["seconds"] == 7200
        for period in ("weekly","monthly"):
            response=c.get("/students/competition/history?period="+period)
            assert response.status_code == 200, response.text
            assert "PRIVATE_ARCHIVE" not in response.text
            data=response.json()["data"]
            assert len(data["periods"]) == 5
            assert len(data["records"]) <= 5
            assert all(len(entry["rows"])<=5 for entry in data["periods"])
        history=c.get("/students/competition/history?period=monthly").json()["data"]
        own=next(row for row in history["periods"][0]["rows"] if row["is_me"])
        assert own["seconds"] == 7200  # Last month receives only its part of the active interval.
        assert datetime.fromisoformat(history["periods"][0]["end"].replace("Z","+00:00")) == boundary
        # Pausing after the boundary must preserve the already completed month.
        before=history["periods"]
        c.post("/students/competition/pause")
        after=c.get("/students/competition/history?period=monthly").json()["data"]["periods"]
        assert before == after

def test_history_ranks_five_winners_and_best_completed_periods(monkeypatch):
    now = datetime(2026,12,12,12,tzinfo=timezone.utc)
    current = api.period_start(now, "weekly")
    snapshot=[]
    for week in range(1,7):
        start=current-timedelta(days=week*7)+timedelta(hours=1)
        for rank in range(7):
            seconds=(7-rank)*3600+week
            snapshot.append((str(rank), "name_"+str(rank), None, start, start+timedelta(seconds=seconds)))
    monkeypatch.setattr(api, "utcnow", lambda: now)
    monkeypatch.setattr(api, "competition_snapshot", lambda db,boundary:snapshot)
    data=api.history("weekly",SimpleNamespace(id="0"),None)["data"]
    assert len(data["periods"]) == 5
    assert all([row["username"] for row in period["rows"]]==["name_"+str(i) for i in range(5)] for period in data["periods"])
    assert [row["seconds"] for row in data["records"]] == [7*3600+week for week in range(6,1,-1)]
    assert len({row["label"] for row in data["records"]}) == 5

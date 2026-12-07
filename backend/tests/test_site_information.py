from types import SimpleNamespace
from fastapi import FastAPI
from fastapi.testclient import TestClient
from app.api.site_information import router
from app.core.security import current_user
from app.db.session import Base, engine


def test_site_information_permissions_and_publication():
    Base.metadata.create_all(engine)
    application = FastAPI()
    application.include_router(router)
    actor = SimpleNamespace(role="student", id=None)
    application.dependency_overrides[current_user] = lambda: actor
    data = {"about": "مهیاد\nمعرفی", "footer": "تماس با ما", "address": "تهران", "phone": "۰۲۱", "email": ""}
    with TestClient(application) as client:
        assert client.put("/admin/site-information", json=data).status_code == 403
        actor.role = "super_admin"
        assert client.put("/admin/site-information", json=data).status_code == 200
        application.dependency_overrides.clear()
        assert client.get("/public/site-information").json()["data"] == data

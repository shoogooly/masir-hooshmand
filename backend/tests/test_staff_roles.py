import json

from fastapi.testclient import TestClient
from sqlalchemy import select

from app.db.session import SessionLocal
from app.main import app
from app.models import AdvisorProfile, AuditLog, utcnow


def admin_login(client: TestClient, phone: str = "09399506609") -> str:
    response = client.post("/api/v1/auth/staff-login", json={
        "phone": phone, "code": "123456",
    })
    assert response.status_code == 200, response.text
    assert response.json()["data"]["user"]["role"] == "super_admin"
    return response.json()["data"]["csrf_token"]


def test_admin_can_edit_reviewed_advisor_and_audit_changes():
    with TestClient(app) as client:
        csrf = admin_login(client)
        advisors = client.get("/api/v1/admin/advisors").json()["data"]
        advisor = next(a for a in advisors if a["phone"] == "09120000002")
        url = "/api/v1/admin/advisors/" + advisor["id"]
        with SessionLocal() as db:
            profile = db.scalar(select(AdvisorProfile).where(AdvisorProfile.user_id == advisor["id"]))
            profile.reviewed_at = profile.pending_changes_requested_at = utcnow()
            original = profile.support_capacity
            profile_id = profile.id
            db.commit()

        changes = {"support_capacity": str(original + 3), "bio": "معرفی جدید مشاور"}
        response = client.patch(url + "/profile", json=changes, headers={"X-CSRF-Token": csrf})
        assert response.status_code == 200, response.text
        saved = client.get(url).json()["data"]["profile"]
        assert saved["support_capacity"] == original + 3
        assert saved["remaining_capacity"] == max(0, original + 3 - saved["assigned_students"])
        assert saved["bio"] == changes["bio"]
        with SessionLocal() as db:
            log = db.scalar(select(AuditLog).where(AuditLog.resource_id == profile_id,
                                                   AuditLog.action == "admin.advisor_profile_updated"))
            before, after = json.loads(log.before_json), json.loads(log.after_json)
            assert before["support_capacity"] == original
            assert after["support_capacity"] == original + 3
            assert before["reviewed_at"] == after["reviewed_at"] == saved["reviewed_at"]
            assert after["pending_changes_requested_at"] == saved["pending_changes_requested_at"]


def create_staff(client: TestClient, csrf: str, phone: str, role: str):
    response = client.post("/api/v1/admin/staff", headers={"X-CSRF-Token": csrf}, json={
        "phone": phone, "full_name": f"کاربر آزمایشی {role}", "role": role,
    })
    assert response.status_code == 200, response.text
    return response.json()["data"]


def test_primary_manager_and_added_managers_use_otp_only():
    with TestClient(app) as admin:
        csrf = admin_login(admin)
        created = create_staff(admin, csrf, "09127770009", "super_admin")
        assert created["role"] == "super_admin"

    with TestClient(app) as added_manager:
        denied = added_manager.post("/api/v1/auth/login", json={
            "phone": "09127770009", "password": "Any-password-123",
        })
        assert denied.status_code == 403
        assert admin_login(added_manager, "09127770009")


def test_expert_is_limited_to_assigned_advisors_and_configured_permissions():
    with TestClient(app) as admin:
        csrf = admin_login(admin)
        expert = create_staff(admin, csrf, "09127770002", "expert")
        advisors = admin.get("/api/v1/admin/advisors").json()["data"]
        advisor_id = next(item["id"] for item in advisors if item["phone"] == "09120000002")
        assigned = admin.put(
            f"/api/v1/admin/experts/{expert['id']}/advisors",
            headers={"X-CSRF-Token": csrf},
            json={"advisor_ids": [advisor_id]},
        )
        assert assigned.status_code == 200, assigned.text

    with TestClient(app) as expert_client:
        login = expert_client.post("/api/v1/auth/staff-login", json={
            "phone": "09127770002", "code": "123456",
        })
        assert login.status_code == 200
        assert expert_client.post("/api/v1/auth/login", json={
            "phone": "09127770002", "password": "Any-password-123",
        }).status_code == 403
        visible = expert_client.get("/api/v1/management/advisors")
        assert visible.status_code == 200
        assert [item["id"] for item in visible.json()["data"]] == [advisor_id]
        denied_review = expert_client.patch(
            f"/api/v1/admin/advisors/{advisor_id}/review",
            headers={"X-CSRF-Token": login.json()["data"]["csrf_token"]},
            json={"status": "approved"},
        )
        assert denied_review.status_code == 403
        assert expert_client.patch(
            f"/api/v1/management/advisors/{advisor_id}/review",
            headers={"X-CSRF-Token": login.json()["data"]["csrf_token"]},
            json={"status": "approved"},
        ).status_code == 404
        assert expert_client.get("/api/v1/management/students").status_code == 200
        assert expert_client.get("/api/v1/management/conversations").status_code == 200

    with TestClient(app) as admin:
        csrf = admin_login(admin)
        access = admin.get("/api/v1/admin/staff-access").json()["data"]
        matrix = access["matrix"]
        matrix["expert"]["chats"] = "none"
        changed = admin.put("/api/v1/admin/staff-access", headers={"X-CSRF-Token": csrf}, json={"matrix": matrix})
        assert changed.status_code == 200

    with TestClient(app) as expert_client:
        assert expert_client.post("/api/v1/auth/staff-login", json={
            "phone": "09127770002", "code": "123456",
        }).status_code == 200
        assert expert_client.get("/api/v1/management/conversations").status_code == 403

"""Focused API checks for the self-service student assistant."""

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.api.v1.endpoints import accounts as account_endpoints
from app.api.v1.endpoints.accounts import _web_content_changes
from app.core.config import settings
from app.services import account_service
from rag_project.web_bundle import serialize_pages


@pytest.fixture
def client(tmp_path, monkeypatch):
    # Keep test accounts out of the developer's real local database.
    monkeypatch.setattr(account_service, "DB_PATH", tmp_path / "test-users.db")
    account_service.initialize()
    return TestClient(app)


def _register(client: TestClient, email: str) -> dict[str, str]:
    response = client.post(
        "/api/auth/register",
        json={"email": email, "password": "Capstone-2026!Pass"},
    )
    assert response.status_code == 201, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def test_health_and_openapi_expose_self_service_routes(client):
    assert client.get("/health").json()["status"] == "healthy"
    paths = client.get("/openapi.json").json()["paths"]
    assert "/api/auth/register" in paths
    assert "/api/my/web-sources" in paths
    assert not any("admin" in path.lower() for path in paths)


def test_private_profile_tasks_and_sessions_are_scoped_to_account(client):
    user_a = _register(client, "student-a@example.edu")
    user_b = _register(client, "student-b@example.edu")

    profile = client.put(
        "/api/profile",
        headers=user_a,
        json={"faculty": "Khoa A", "major": "Ngành A", "cohort": "2025"},
    )
    assert profile.status_code == 200
    assert client.get("/api/auth/me", headers=user_b).json()["faculty"] == ""

    created = client.post(
        "/api/tasks", headers=user_a,
        json={"title": "Ôn đồ án", "due_date": "2026-12-01"},
    )
    assert created.status_code == 201
    task_id = created.json()["id"]
    assert len(client.get("/api/tasks", headers=user_a).json()["tasks"]) == 1
    assert client.get("/api/tasks", headers=user_b).json()["tasks"] == []
    assert client.patch(
        f"/api/tasks/{task_id}", headers=user_b, json={"done": True}
    ).status_code == 404
    assert client.delete(f"/api/tasks/{task_id}", headers=user_b).status_code == 404


def test_private_endpoints_require_login_and_logout_revokes_session(client):
    assert client.get("/api/tasks").status_code == 401
    assert client.get("/api/my/documents").status_code == 401
    headers = _register(client, "student@example.edu")

    logout = client.post("/api/auth/logout", headers=headers)
    assert logout.status_code == 204
    assert client.get("/api/auth/me", headers=headers).status_code == 401


def test_registration_validates_email_password_and_duplicate(client):
    assert client.post(
        "/api/auth/register", json={"email": "bad", "password": "123"}
    ).status_code == 422
    _register(client, "student@example.edu")
    duplicate = client.post(
        "/api/auth/register",
        json={"email": "STUDENT@example.edu", "password": "Capstone-2026!Pass"},
    )
    assert duplicate.status_code == 409


def test_crawl_change_summary_counts_new_updated_and_removed_pages():
    old = serialize_pages([
        {"url": "https://school.example/a", "title": "A", "text": "old text"},
        {"url": "https://school.example/b", "title": "B", "text": "same text"},
    ]).encode()
    current = serialize_pages([
        {"url": "https://school.example/a", "title": "A", "text": "changed text"},
        {"url": "https://school.example/c", "title": "C", "text": "new text"},
    ])
    assert _web_content_changes(old, current) == {"added": 1, "updated": 1, "removed": 1}


def test_first_crawl_marks_each_page_as_new():
    current = serialize_pages([
        {"url": "https://school.example/a", "title": "A", "text": "page one"},
        {"url": "https://school.example/b", "title": "B", "text": "page two"},
    ])
    assert _web_content_changes(None, current) == {"added": 2, "updated": 0, "removed": 0}


def test_refreshing_web_source_reports_real_page_changes(client, tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "RAG_RAW_DIR", str(tmp_path / "raw"))
    monkeypatch.setattr(account_endpoints, "validate_public_https_url", lambda url: url)
    pages = [
        {"url": "https://school.example/a", "title": "A", "text": "old text"},
        {"url": "https://school.example/b", "title": "B", "text": "same text"},
    ]

    async def fake_fetch(_url):
        return list(pages)

    monkeypatch.setattr(account_endpoints, "fetch_web_source", fake_fetch)
    from rag_project import pipeline
    monkeypatch.setattr(pipeline, "main", lambda: 0)
    headers = _register(client, "crawler@example.edu")
    payload = {"url": "https://school.example/announcements"}

    first = client.post("/api/my/web-sources", headers=headers, json=payload)
    assert first.status_code == 201, first.text
    assert first.json()["change_summary"] == {"added": 2, "updated": 0, "removed": 0}

    pages[:] = [
        {"url": "https://school.example/a", "title": "A", "text": "changed text"},
        {"url": "https://school.example/c", "title": "C", "text": "new text"},
    ]
    second = client.post("/api/my/web-sources", headers=headers, json=payload)
    assert second.status_code == 201, second.text
    assert second.json()["change_summary"] == {"added": 1, "updated": 1, "removed": 1}
    listed = client.get("/api/my/web-sources", headers=headers).json()["sources"]
    assert listed[0]["change_summary"] == {"added": 1, "updated": 1, "removed": 1}

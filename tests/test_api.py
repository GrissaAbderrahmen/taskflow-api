import pytest
from fastapi.testclient import TestClient

from app.main import app, store

client = TestClient(app)


@pytest.fixture(autouse=True)
def empty_store():
    store.tasks.clear()


def create(title: str = "Write Dockerfile", **extra) -> dict:
    response = client.post("/tasks", json={"title": title, **extra})
    assert response.status_code == 201
    return response.json()


def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_create_and_get_task():
    task = create()
    assert task["title"] == "Write Dockerfile"
    assert task["done"] is False
    assert client.get(f"/tasks/{task['id']}").json() == task


def test_list_and_filter_tasks():
    create("a")
    create("b", done=True)
    assert len(client.get("/tasks").json()) == 2
    done = client.get("/tasks", params={"done": True}).json()
    assert [t["title"] for t in done] == ["b"]


def test_partial_update_keeps_other_fields():
    task = create("a", description="keep me")
    response = client.patch(f"/tasks/{task['id']}", json={"done": True})
    assert response.status_code == 200
    body = response.json()
    assert body["done"] is True
    assert body["title"] == "a"
    assert body["description"] == "keep me"


@pytest.mark.parametrize("field", ["title", "description", "done"])
def test_update_rejects_explicit_nulls(field):
    task = create("a")
    response = client.patch(f"/tasks/{task['id']}", json={field: None})
    assert response.status_code == 422
    assert client.get(f"/tasks/{task['id']}").json() == task


def test_store_is_capped(monkeypatch):
    monkeypatch.setattr("app.main.MAX_TASKS", 2)
    create("a")
    create("b")
    response = client.post("/tasks", json={"title": "c"})
    assert response.status_code == 507
    assert len(client.get("/tasks").json()) == 2


def test_delete_task():
    task = create()
    assert client.delete(f"/tasks/{task['id']}").status_code == 204
    assert client.get(f"/tasks/{task['id']}").status_code == 404


@pytest.mark.parametrize("method", ["GET", "PATCH", "DELETE"])
def test_missing_task_returns_404(method):
    response = client.request(method, "/tasks/999", json={})
    assert response.status_code == 404


@pytest.mark.parametrize("payload", [{}, {"title": ""}, {"title": "x" * 201}, {"title": 5}])
def test_invalid_payload_returns_422(payload):
    assert client.post("/tasks", json=payload).status_code == 422

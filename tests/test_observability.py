import re

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_metrics_use_route_templates_not_raw_paths():
    client.get("/tasks/12345")
    client.get("/no/such/page")
    body = client.get("/metrics").text
    assert 'http_requests_total{method="GET",route="/tasks/{task_id}",status="404"}' in body
    assert 'route="unmatched"' in body
    assert "/tasks/12345" not in body
    assert "http_request_duration_seconds_bucket" in body


def test_metrics_expose_stored_task_count():
    client.post("/tasks", json={"title": "count me"})
    assert re.search(r"^taskflow_tasks \d+\.0$", client.get("/metrics").text, re.MULTILINE)

import json
import logging
import re

from fastapi.testclient import TestClient

from app.main import app
from app.observability import JsonFormatter

client = TestClient(app)


@app.get("/boom", include_in_schema=False)
def boom():
    raise RuntimeError("kaboom")


def request_logs(caplog) -> list[dict]:
    records = [r for r in caplog.records if r.name == "taskflow"]
    return [r.fields for r in records if r.getMessage() == "request"]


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


def test_every_request_is_logged_with_its_fields(caplog):
    caplog.set_level(logging.INFO, logger="taskflow")
    client.post("/tasks", json={"title": "log me"})
    fields = request_logs(caplog)[-1]
    assert fields["method"] == "POST"
    assert fields["route"] == "/tasks"
    assert fields["status"] == 201
    assert fields["duration_ms"] >= 0


def test_unhandled_errors_return_500_and_are_logged(caplog):
    response = client.get("/boom")
    assert response.status_code == 500
    assert response.json() == {"detail": "Internal Server Error"}
    errors = [r for r in caplog.records if r.levelno == logging.ERROR and r.exc_info]
    assert "kaboom" in str(errors[0].exc_info[1])


def test_json_formatter_outputs_one_json_object():
    record = logging.LogRecord("taskflow", logging.INFO, __file__, 1, "hello", None, None)
    record.fields = {"status": 200}
    entry = json.loads(JsonFormatter().format(record))
    assert entry["message"] == "hello"
    assert entry["level"] == "INFO"
    assert entry["status"] == 200

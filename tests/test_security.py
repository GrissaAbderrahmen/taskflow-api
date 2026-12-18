import pytest
from fastapi.testclient import TestClient

from app.main import SECURITY_HEADERS, app

client = TestClient(app)
STRICT_CSP = "default-src 'none'; frame-ancestors 'none'"


@pytest.mark.parametrize("path", ["/health", "/tasks", "/tasks/999", "/openapi.json", "/metrics"])
def test_security_headers_on_every_response(path):
    response = client.get(path)
    for name, value in SECURITY_HEADERS.items():
        assert response.headers[name] == value
    assert response.headers["Content-Security-Policy"] == STRICT_CSP


def test_swagger_ui_still_loads_its_scripts():
    response = client.get("/docs")
    assert response.status_code == 200
    assert "Content-Security-Policy" not in response.headers
    assert response.headers["X-Content-Type-Options"] == "nosniff"

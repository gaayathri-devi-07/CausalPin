"""Production API access is limited to the internal frontend proxy."""

from importlib import import_module

from fastapi.testclient import TestClient


def test_production_api_requires_internal_token(monkeypatch):
    module = import_module("backend.api.app")
    token = "test-backend-token-at-least-32-characters-long"
    monkeypatch.setattr(module, "_is_production", True)
    monkeypatch.setattr(module, "_backend_token", token)
    client = TestClient(module.app)

    assert client.get("/health").status_code == 200
    assert client.get("/api/v1/scenarios").status_code == 401
    assert client.get("/api/v1/scenarios", headers={"x-causalpin-token": "wrong"}).status_code == 401
    assert client.get("/api/v1/scenarios", headers={"x-causalpin-token": token}).status_code == 200

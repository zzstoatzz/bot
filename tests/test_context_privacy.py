import pytest
from starlette.testclient import TestClient

from bot import main


@pytest.mark.parametrize(
    "path",
    [
        "users/a.test",
        "memory/people",
        "memory/graph",
        "diagnostic/context",
        "discovery",
        "context/budget",
        "context/budget/refresh",
        "cache",
    ],
)
def test_private_routes_reject_before_render(monkeypatch, path):
    monkeypatch.setattr(main.settings, "control_token", "test")
    client = TestClient(main.app)
    for auth in [
        [],
        [("authorization", "Bearer wrong")],
        [("authorization", "Bearer test"), ("authorization", "Bearer other")],
    ]:
        response = client.request(
            "POST" if path.endswith("refresh") else "GET", "/api/" + path, headers=auth
        )
        assert response.status_code == 401
        assert response.json() == {"error": "unauthorized"}
        assert "no-store" in response.headers["cache-control"]


def test_operator_diagnostics_fail_closed_and_are_never_cached(monkeypatch):
    client = TestClient(main.app, headers={"authorization": "Bearer test"})
    monkeypatch.setattr(main.settings, "control_token", None)
    assert client.get("/api/context/budget").status_code == 503
    monkeypatch.setattr(main.settings, "control_token", "test")
    monkeypatch.setattr(main, "_context_budget", {"private": "sentinel"})
    response = client.get("/api/context/budget")
    assert response.json() == {"private": "sentinel"}
    assert "no-store" in response.headers["cache-control"]
    assert response.headers["vary"] == "Authorization"

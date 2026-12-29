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


def test_scoped_access_cannot_render_prompts_or_control_bot(monkeypatch):
    monkeypatch.setattr(main.settings, "control_token", "admin")
    monkeypatch.setattr(main, "_dashboard", {})
    client = TestClient(main.app)
    assert client.post("/api/control/dashboard").status_code == 401
    result = client.post(
        "/api/control/dashboard", headers={"authorization": "Bearer admin"}
    )
    assert "no-store" in result.headers["cache-control"]
    auth = "Bearer " + result.json()["ticket"]
    client.headers.update({"authorization": auth})
    assert client.get("/api/context/status").status_code == 200
    for path in ["diagnostic/context", "users/test", "memory/people", "discovery"]:
        assert client.get("/api/" + path).status_code == 401
    assert client.post("/api/control/dashboard").status_code == 401
    assert client.post("/api/control/pause").status_code == 401
    main._dashboard[auth] = 0
    assert client.get("/api/context/status").status_code == 401
    main._dashboard[auth] = float("inf")
    assert client.post("/api/context/lock").status_code == 200
    assert client.get("/api/context/status").status_code == 401


async def test_map_rejects_unreviewed_sources_and_never_exposes_values(monkeypatch):
    from unittest.mock import AsyncMock

    from bot.core import context_pipeline as cp

    stamp = "2026-12-13T01:00:00+00:00"
    monkeypatch.setattr(cp, "catalog", {})
    monkeypatch.setattr(main.settings, "control_token", "admin")
    monkeypatch.setattr(cp, "registered", ["identity", "notebook"])
    monkeypatch.setattr(cp, "receipts", {"notebook": {"state": "secret"}})
    monkeypatch.setattr(
        cp,
        "read_asset",
        AsyncMock(
            return_value={
                "checked_at": stamp,
                "schema": 1,
                "assets": {
                    key: {"changed_at": stamp, "version": "secret"} for key in cp.ASSETS
                },
                "bindings": {
                    "identity": "account",
                    "notebook": "secret",
                    "secret": "account",
                },
                "draft": "secret",
            }
        ),
    )
    await cp.refresh_catalog()
    client = TestClient(main.app)
    assert client.get("/api/context/map").json() == {
        "checked_at": stamp,
        "sources": {"identity": "account"},
    }
    assert client.get("/api/context/status").status_code == 401
    last = cp.receipts["context_catalog"]["read_at"]
    monkeypatch.setattr(cp, "read_asset", AsyncMock(return_value={"schema": 2}))
    await cp.refresh_catalog()
    assert cp.receipts["context_catalog"]["read_at"] == last
    assert cp.receipts["context_catalog"]["state"] == "failed"
    monkeypatch.setattr(cp, "read_asset", AsyncMock(side_effect=RuntimeError("secret")))
    await cp.refresh_catalog()
    assert cp.receipts["context_catalog"]["state"] == "failed"
    assert cp.public_map()["checked_at"] == stamp
    assert "secret" not in client.get("/api/context/map").text


async def test_preview_does_not_count_as_real_usage(monkeypatch):
    from unittest.mock import MagicMock

    from bot.core import context_pipeline as cp

    monkeypatch.setattr(cp, "receipts", {})

    def inject_notebook():
        return "private-sentinel"

    render = cp.memoize_per_run(inject_notebook)
    token = cp.preview.set(True)
    try:
        assert await render(MagicMock(deps=MagicMock(run_cache={})))
    finally:
        cp.preview.reset(token)
    assert not cp.receipts
    await render(MagicMock(deps=MagicMock(run_cache={})))
    assert cp.status()["activity"]["block/notebook"]["read_at"]
    assert "private-sentinel" not in str(cp.status())


async def test_page_names_only_in_private_report(tmp_path, monkeypatch):
    from bot.core import context_pipeline as cp
    from bot.memory import notebook

    monkeypatch.setattr(main.settings, "memory_notebook_path", str(tmp_path / "pages"))
    link = "at://did:plc:example/app.bsky.feed.post/abc123"
    monkeypatch.setattr(cp, "references", {"discovery_pool": {link}})
    await notebook.write_page("private/reference", link, 0)
    assert cp.private_report()["cited_pages"] == {
        "discovery_pool": ["private/reference"]
    }
    assert "private/reference" not in str(cp.status())
    assert link not in str(cp.public_map())
    await notebook.write_page("private/reference", "revised", 1)
    assert cp.private_report()["cited_pages"] == {"discovery_pool": []}


async def test_only_discovery_is_readable_as_context():
    from bot.core import context_pipeline as cp

    assert cp.ASSETS == ("discovery_pool",)
    with pytest.raises(ValueError, match="Unknown asset"):
        await cp.read_asset("fastmcp_triage")

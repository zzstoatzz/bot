"""The relay is the only boundary allowed to send alert metadata off-host."""

import json
import sqlite3
from uuid import uuid4

import httpx
import pytest

from deploy.platform import relay


def database(path):
    db = sqlite3.connect(path)
    db.row_factory = sqlite3.Row
    relay.init(db)
    return db


def test_projection_and_retry_after_lost_receipt(tmp_path):
    path = tmp_path / "queue"
    db = database(path)
    uid = str(uuid4())
    event = {
        "eventId": uid,
        "timestamp": "2026-12-13T18:00:00Z",
        "name": "alert.fired",
        "data": {
            "event": "fleet-health.unhealthy",
            "key": "fleet-unhealthy/private",
            "summary": "sensitive",
        },
    }
    item = relay.project(event)
    assert item == {"id": uid, "at_ms": 1797184800000, "category": "fleet_unhealthy"}
    with db:
        relay.enqueue(db, item)
    sent = []

    def server(request):
        data = json.loads(request.content)
        sent.append(data["params"]["arguments"])
        assert "private" not in request.content.decode()
        if len(sent) == 1:
            raise httpx.ReadTimeout("lost receipt")
        return httpx.Response(
            200, json={"id": "relay", "result": {"content": [{"text": uid}]}}
        )

    with httpx.Client(transport=httpx.MockTransport(server)) as client:
        with pytest.raises(ValueError):
            relay.publish(
                client,
                "https://example.test/mcp",
                "test",
                item | {"summary": "sensitive"},
            )
        with pytest.raises(httpx.ReadTimeout):
            relay.flush(db, client, "https://example.test/mcp", "test")
        db.close()
        db = database(path)
        with db:
            relay.enqueue(db, item)
        relay.flush(db, client, "https://example.test/mcp", "test")
        assert sent == [item, item]
        assert not db.execute("SELECT 1 FROM queue").fetchall()


def test_stuck_ci_is_forwarded_without_its_details():
    uid = str(uuid4())
    data = {
        "event": "spindle.ci.stuck",
        "key": "spindle-ci-stuck/spindle.run.private-deploy.yml",
        "summary": "sensitive",
    }
    event = {
        "eventId": uid,
        "timestamp": "2026-12-25T07:24:00Z",
        "name": "alert.fired",
        "data": data,
    }
    item = relay.project(event)
    assert item is not None
    assert item["id"] == uid and item["category"] == "service_health"
    assert set(item) == {"id", "at_ms", "category"}
    recovered = event | {"data": data | {"event": "spindle.ci.recovered"}}
    assert relay.project(recovered) is None


def test_monitor_episodes_rearm_after_clear(tmp_path):
    db = database(tmp_path / "queue")
    rule = {
        "id": str(uuid4()),
        "name": "low memory on private service",
        "last_run": "2026-12-13T18:00:00Z",
        "has_matches": True,
    }
    relay.snapshot(db, [rule])
    later = rule | {"last_run": "2026-12-13T19:00:00Z"}
    relay.snapshot(db, [later])
    assert db.execute("SELECT count(*) FROM queue").fetchone()[0] == 1
    relay.snapshot(db, [later | {"has_matches": False}])
    relay.snapshot(db, [later])
    rows = db.execute("SELECT id,category FROM queue").fetchall()
    assert len({r["id"] for r in rows}) == 2
    assert {r["category"] for r in rows} == {"resource_pressure"}


def test_incomplete_page_keeps_checkpoint(tmp_path, monkeypatch):
    db = database(tmp_path / "queue")
    monkeypatch.setattr(relay, "rpc", lambda *_: {"truncated": True})
    with pytest.raises(ValueError, match="Source gap"):
        relay.collect(db, None, "local")
    assert not db.execute("SELECT 1 FROM state").fetchall()

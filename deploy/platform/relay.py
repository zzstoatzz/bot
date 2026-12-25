"""Outbound personal alert adapter. No listener, tool execution, or raw payload forwarding."""

import hashlib
import os
import sqlite3
import time
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID

import httpx

VERSION = "2026-07-28"
EVENT = "alert.fired"
CATEGORIES = {
    "resource_pressure",
    "service_health",
    "monitor_error",
    "flow_failure",
    "fleet_unhealthy",
    "delivery_check",
}
PROJECTS = {"apps", "infra", "plyr-fm"}


def rpc(client, url, method, name, params, token=None, host=None):
    headers = {
        "accept": "application/json, text/event-stream",
        "mcp-method": method,
        "mcp-name": name,
        "mcp-protocol-version": VERSION,
    }
    if host:
        headers["host"] = host
    if token:
        headers["authorization"] = "Bearer " + token
    meta = {
        "io.modelcontextprotocol/clientInfo": {"name": "alerts-cell", "version": "1.0"},
        "io.modelcontextprotocol/protocolVersion": VERSION,
        "io.modelcontextprotocol/clientCapabilities": {
            "extensions": {"io.modelcontextprotocol/events": {}}
        },
    }
    response = client.post(
        url,
        headers=headers,
        json={
            "jsonrpc": "2.0",
            "id": "relay",
            "method": method,
            "params": {"name": name, "_meta": meta, **params},
        },
    )
    result = response.raise_for_status().json()
    if (
        result.get("id") != "relay"
        or "result" not in result
        or result["result"].get("isError")
    ):
        raise ValueError("MCP request failed")
    return result["result"]


def envelope(uid, timestamp, category):
    at = datetime.fromisoformat(timestamp)
    if at.tzinfo is None or str(UUID(uid)) != uid or category not in CATEGORIES:
        raise ValueError("Invalid alert")
    return {"id": uid, "at_ms": int(at.timestamp() * 1000), "category": category}


def publish(client, url, token, event):
    if (
        set(event) != {"id", "category", "at_ms"}
        or event["category"] not in CATEGORIES
        or str(UUID(event["id"])) != event["id"]
        or type(event["at_ms"]) is not int
    ):
        raise ValueError("Invalid envelope")
    result = rpc(client, url, "tools/call", "record_alert", {"arguments": event}, token)
    if result["content"][0]["text"] != event["id"]:
        raise ValueError("Mismatched receipt")


def project(event):
    if event["name"] != EVENT:
        raise ValueError("Unexpected event")
    data = event["data"]
    for kind, prefix, category in (
        ("prefect.flow-run.Failed", "flow-run-failure/", "flow_failure"),
        ("fleet-health.unhealthy", "fleet-unhealthy/", "fleet_unhealthy"),
        ("spindle.ci.stuck", "spindle-ci-stuck/", "service_health"),
    ):
        if data["event"] == kind and data["key"].startswith(prefix):
            return envelope(event["eventId"], event["timestamp"], category)
    return None


def rule_event(rule):
    key = rule["id"]
    stamp = rule["last_run"]
    digest = bytearray(hashlib.sha256((key + ":" + stamp).encode()).digest()[:16])
    digest[6] = (digest[6] & 15) | 128
    digest[8] = (digest[8] & 63) | 128
    name = rule["name"]
    category = {
        "flow run failed": "flow_failure",
        "fleet health findings": "fleet_unhealthy",
    }.get(name, "service_health")
    if "memory" in name or "disk space" in name:
        category = "resource_pressure"
    if rule.get("has_errors"):
        category = "monitor_error"
    return envelope(str(UUID(bytes=bytes(digest))), stamp, category)


def rules(client, token):
    def read(path):
        return (
            client.get(
                "https://api-us.pydantic.dev/api/v1/" + path,
                headers={"Authorization": "Bearer " + token},
            )
            .raise_for_status()
            .json()
        )

    projects = [
        p["id"]
        for p in read("projects/")
        if p["organization_name"] == "waow" and p["project_name"] in PROJECTS
    ]
    if len(projects) != len(PROJECTS):
        raise ValueError("Missing project")
    result = [
        r
        for p in projects
        for r in read("projects/" + p + "/alerts/")
        if r["active"] and not r["snoozed_until"] and r.get("last_run")
    ]
    if not result:
        raise ValueError("Empty inventory")
    return result


def init(db):
    db.executescript("""
    CREATE TABLE IF NOT EXISTS state(name TEXT PRIMARY KEY,value TEXT);
    CREATE TABLE IF NOT EXISTS queue(id TEXT PRIMARY KEY,at_ms INTEGER,category TEXT);
    CREATE TABLE IF NOT EXISTS seen(id TEXT PRIMARY KEY,at INTEGER);
    """)


def enqueue(db, event):
    if db.execute("SELECT 1 FROM seen WHERE id=?", (event["id"],)).fetchone():
        return
    db.execute("INSERT INTO queue VALUES(:id,:at_ms,:category)", event)
    db.execute("INSERT INTO seen VALUES(?,?)", (event["id"], int(time.time())))


def snapshot(db, inventory):
    with db:
        for rule in inventory:
            key = "open:" + rule["id"]
            if not (rule.get("has_matches") or rule.get("has_errors")):
                db.execute("DELETE FROM state WHERE name=?", (key,))
            elif db.execute(
                "INSERT OR IGNORE INTO state VALUES(?, '1')", (key,)
            ).rowcount:
                enqueue(db, rule_event(rule))


def collect(db, client, source):
    now = time.time()
    prior = db.execute("SELECT value FROM state WHERE name='since'").fetchone()
    since = float(prior[0]) if prior else now - 300
    cursor = datetime.fromtimestamp(since, UTC).isoformat()
    page = rpc(
        client, source, "events/poll", EVENT, {"cursor": cursor, "max_events": 64}
    )
    if (
        page.get("truncated")
        or page.get("hasMore")
        or len(page["events"]) >= 64
        or not page.get("cursor")
    ):
        raise ValueError("Source gap")
    with db:
        for event in page["events"]:
            if item := project(event):
                enqueue(db, item)
        db.execute(
            "INSERT OR REPLACE INTO state VALUES('since',?)", (max(since, now - 300),)
        )
        db.execute(
            "DELETE FROM seen WHERE at<? AND id NOT IN (SELECT id FROM queue)",
            (int(now) - 86400,),
        )


def flush(db, client, url, token):
    for row in db.execute(
        "SELECT id,at_ms,category FROM queue ORDER BY rowid LIMIT 32"
    ).fetchall():
        publish(client, url, token, dict(row))
        with db:
            db.execute("DELETE FROM queue WHERE id=?", (row["id"],))


def main():
    env = os.environ
    url = env["PLATFORM_MCP_URL"]
    if not url.startswith("https://"):
        raise ValueError("HTTPS required")
    source = "http://" + env["ALERTS_BIND_ADDRESS"] + ":" + env["ALERTS_PORT"] + "/mcp"
    db = sqlite3.connect(Path("relay.db"))
    db.row_factory = sqlite3.Row
    init(db)
    with httpx.Client(timeout=15, trust_env=False) as client:
        jobs = {
            "source": (30, lambda: collect(db, client, source)),
            "inventory": (300, lambda: snapshot(db, rules(client, env["ALERTS_READ"]))),
            "outbox": (
                30,
                lambda: flush(db, client, url, env["PLATFORM_WRITER_TOKEN"]),
            ),
        }
        due = dict.fromkeys(jobs, 0.0)
        delays = dict.fromkeys(jobs, 0)
        while True:
            for name, (interval, job) in jobs.items():
                if time.monotonic() < due[name]:
                    continue
                try:
                    job()
                except (
                    httpx.HTTPError,
                    ValueError,
                    KeyError,
                    TypeError,
                    IndexError,
                    sqlite3.Error,
                ) as exc:
                    delays[name] = min(interval * 12, 2 * max(delays[name], interval))
                    print(name, "failed", type(exc).__name__, flush=True)
                else:
                    delays[name] = interval
                    with db:
                        db.execute(
                            "INSERT OR REPLACE INTO state VALUES(?,?)",
                            (name, time.time()),
                        )
                due[name] = time.monotonic() + delays[name]
            time.sleep(max(0, min(due.values()) - time.monotonic()))


if __name__ == "__main__":
    main()

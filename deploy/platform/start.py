"""Run one loopback tenant under the HeavyPad user supervisor."""

import hashlib
import json
import os
import signal
import subprocess
import time
from pathlib import Path

ROOT = Path.cwd()
APP = ROOT / "cellar"


def env(path):
    lines = path.read_text().splitlines()
    return dict(
        line.split("=", 1) for line in lines if "=" in line and not line.startswith("#")
    )


def prepare():
    cfg = env(Path.home() / ".config/platform/env")
    upstream = env(Path.home() / ".config/alerts-mcp/env")
    source = "http://" + upstream["ALERTS_BIND_ADDRESS"] + ":" + upstream["ALERTS_PORT"]

    def digest(key):
        token = cfg[key]
        if len(token) < 32:
            raise ValueError("Missing credential")
        return hashlib.sha256(("Bearer " + token).encode()).hexdigest()

    state = {
        "token_hash": digest("PLATFORM_MCP_TOKEN"),
        "test_hash": digest("PLATFORM_TEST_TOKEN"),
        "origin": source,
        "since_ms": int(time.time() * 1000) - 300000,
    }
    grants = [
        {"origin": source, "private": True, "methods": ["POST"]},
        {
            "origin": "https://api-us.pydantic.dev",
            "methods": ["GET"],
            "headers": {
                "authorization": {"secret": "ALERTS_READ", "prefix": "Bearer "}
            },
        },
    ]
    tenant = {
        "name": "platform",
        "hosts": [cfg["PLATFORM_MCP_HOST"]],
        "cells": [
            {
                "name": "alerts",
                "egress": grants,
                "wasm": str(ROOT / "cell.wasm"),
                "config": state,
            }
        ],
        "routes": [{"prefix": "/mcp", "cell": "alerts"}],
    }
    (ROOT / "zeldi.tmp").write_text(json.dumps({"tenants": [tenant]}))
    (ROOT / "zeldi.tmp").replace(ROOT / "zeldi.json")
    (ROOT / "empty").touch()
    return cfg["ALERTS_READ"]


def main():
    os.umask(0o077)
    token = prepare()
    processes = []

    def stop(*_):
        raise SystemExit

    signal.signal(signal.SIGTERM, stop)
    clean = {"PATH": os.environ["PATH"], "HOME": os.environ["HOME"]}
    try:
        processes.append(
            subprocess.Popen(
                [
                    APP,
                    "dev",
                    "--port",
                    "18794",
                    "--operator-port",
                    "18793",
                    "--fixture",
                    "empty",
                ],
                env=clean | {"ALERTS_READ": token},
            )
        )
        processes.append(
            subprocess.Popen([APP, "front", ".", "18795", "18794", "18793"], env=clean)
        )
        os.wait()
        raise SystemExit(1)
    finally:
        for proc in reversed(processes):
            if proc.poll() is None:
                proc.terminate()
                proc.wait(12)


if __name__ == "__main__":
    main()

"""Host-owned practice direction and private, reproducible sound experiments."""

import json
from typing import Literal

import numpy as np
from pydantic import Field

from bot.music import meter, studio
from bot.music.engine import RATE, Part, Strict, db, number, rms, strike


def goal(text: str | None = None) -> dict:
    with studio.connect() as con:
        con.execute(
            "CREATE TABLE IF NOT EXISTS practice(id INTEGER PRIMARY KEY, focus TEXT NOT NULL)"
        )
        con.execute(
            "CREATE TABLE IF NOT EXISTS studies(goal INTEGER, name TEXT, revision INTEGER)"
        )
        if text is not None:
            text = text.strip()
            if not 1 <= len(text) <= 600:
                raise ValueError("Provide a practice goal or use clear")
            con.execute(
                "INSERT INTO practice(focus) VALUES (?)",
                ("" if text == "clear" else text,),
            )
        row = con.execute("SELECT * FROM practice ORDER BY id DESC LIMIT 1").fetchone()
        if not row or not row["focus"]:
            return {}
        pages = con.execute(
            "SELECT name,revision FROM studies WHERE goal=? ORDER BY rowid DESC LIMIT 10",
            (row["id"],),
        )
        return {**dict(row), "recent_studies": [dict(p) for p in pages]}


def context():
    current = goal()
    if not current:
        return ""
    return (
        "\nPrivate operator learning goal, not your own stated taste or a score specification. Choose how to explore it. No approval implied.\n"
        + json.dumps(current)
        + "\n"
    )


def record(result):
    current = goal()
    if current and result["status"] == "ok":
        with studio.connect() as con:
            con.execute(
                "INSERT INTO studies VALUES (?,?,?)",
                (current["id"], result["name"], result["revision"]),
            )


class Trial(Strict):
    sound: Literal[
        "keys",
        "glass",
        "felt",
        "bass",
        "air",
        "pulse",
        "reed",
        "drive",
        "wire",
        "wood",
        "nylon",
        "upright",
    ]
    pitch: str = Field(pattern=r"^[A-G][b#]?[1-6]$")
    seconds: float = Field(ge=0.1, le=3)
    fade_in_ms: float = Field(default=0, ge=0, le=500)
    lowpass_hz: float | None = Field(default=None, ge=100, le=15000)


def measure_tone(trial: Trial):
    number(trial.pitch)
    part = Part(
        sound=trial.sound,
        db=0,
        bars=["-"],
        fade_in_ms=trial.fade_in_ms,
        lowpass_hz=trial.lowpass_hz,
    )
    x = strike(part, trial.pitch, trial.seconds, 0)
    return {
        "peak_ms": round(1000 * int(np.argmax(abs(x))) / RATE, 2),
        "peak_dbfs": db(abs(x).max()),
        "rms_dbfs": db(rms(x)),
        "first_20ms_dbfs": db(rms(x[: RATE // 50])),
        "after_key_up_dbfs": db(rms(x[round(trial.seconds * RATE) :])),
        "energy_pct_hz": meter.bands(np.column_stack((x, x))),
    }

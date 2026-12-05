"""Stable research questions and explicit references from Phi's own records."""

import json
import re
import sqlite3
from contextlib import closing, contextmanager
from pathlib import Path

from bot.config import settings

QUESTION_LINK = re.compile(
    r"(?<![\w/])https://phi\.zzstoatzz\.io/\?question=(cand-[0-9a-f]{12})(?![\w-])"
)
CARD = "network.cosmik.card"
BLOG = "app.greengale.document"


@contextmanager
def _database():
    path = Path(settings.ops_log_path).with_name("research.sqlite3")
    path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(path, timeout=10)) as db, db:
        db.executescript("""
            CREATE TABLE IF NOT EXISTS question (
                id TEXT PRIMARY KEY, generated TEXT NOT NULL, atlas TEXT NOT NULL, body TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS publication (
                uri TEXT PRIMARY KEY, rev TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS citation (
                question TEXT NOT NULL, uri TEXT NOT NULL, label TEXT NOT NULL,
                PRIMARY KEY (question, uri)
            );
        """)
        yield db


def _citations(db, question_id):
    return [
        {"at_uri": uri, "label": label}
        for uri, label in db.execute(
            "SELECT uri, label FROM citation WHERE question=? ORDER BY uri DESC",
            (question_id,),
        )
    ]


def current_questions(docket: dict) -> dict:
    with _database() as db:
        candidates = []
        for candidate in docket["candidates"]:
            key = candidate["id"]
            db.execute(
                """INSERT INTO question VALUES (?, ?, ?, ?)
                   ON CONFLICT(id) DO UPDATE SET generated=excluded.generated,
                     atlas=excluded.atlas, body=excluded.body
                   WHERE excluded.generated > question.generated""",
                (
                    key,
                    docket["generated_at"],
                    docket["atlas_record_cid"],
                    json.dumps(candidate),
                ),
            )
            candidates.append({**candidate, "citations": _citations(db, key)})
    return {**docket, "candidates": candidates}


def archived_question(key: str) -> dict | None:
    with _database() as db:
        row = db.execute(
            "SELECT generated, atlas, body FROM question WHERE id=?", (key,)
        ).fetchone()
        if row is None:
            return None
        return {
            "generated_at": row[0],
            "atlas_record_cid": row[1],
            "candidate": {**json.loads(row[2]), "citations": _citations(db, key)},
        }


def index_publication(
    did: str, nsid: str, rkey: str, rev: str, record: dict | None
) -> None:
    if nsid not in (CARD, BLOG) or not rev:
        return
    value = record or {}
    content = value.get("content")
    if nsid == BLOG:
        text = content if isinstance(content, str) else ""
        title = value.get("title")
        label = title if isinstance(title, str) and title else "Blog entry"
    else:
        content = content if isinstance(content, dict) else {}
        note = content.get("text")
        text = note if isinstance(note, str) else ""
        label = text.splitlines()[0][:120] if text else "Semble card"
    keys = set(QUESTION_LINK.findall(text))
    uri = f"at://{did}/{nsid}/{rkey}"
    with _database() as db:
        updated = db.execute(
            """INSERT INTO publication VALUES (?, ?) ON CONFLICT(uri)
               DO UPDATE SET rev=excluded.rev WHERE excluded.rev > publication.rev""",
            (uri, rev),
        )
        if updated.rowcount:
            db.execute("DELETE FROM citation WHERE uri=?", (uri,))
            db.executemany(
                "INSERT INTO citation VALUES (?, ?, ?)", [(k, uri, label) for k in keys]
            )

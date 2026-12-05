from unittest.mock import AsyncMock

import pytest
from fastapi.testclient import TestClient

from bot import main
from bot.core import research

KEY = "cand-012345abcdef"
URL = f"https://phi.zzstoatzz.io/?question={KEY}"
DID = "did:plc:phi"


@pytest.fixture(autouse=True)
def local_archive(monkeypatch, tmp_path):
    monkeypatch.setattr(research.settings, "ops_log_path", str(tmp_path / "ops.jsonl"))


def edition(day="05", candidates=None):
    return {
        "generated_at": f"2026-12-{day}",
        "atlas_record_cid": "atlas-" + day,
        "candidates": [{"id": KEY, "title": day}] if candidates is None else candidates,
    }


def test_question_survives_rollover_and_older_reads():
    assert research.archived_question(KEY) is None
    research.current_questions(edition())
    research.current_questions(edition("04"))
    research.current_questions(edition("06", []))
    saved = research.archived_question(KEY)
    assert saved and saved["atlas_record_cid"] == "atlas-05"
    assert saved["candidate"] == {"id": KEY, "title": "05", "citations": []}


@pytest.mark.parametrize(
    ("nsid", "body"),
    [(research.CARD, {"content": {"text": URL}}), (research.BLOG, {"content": URL})],
)
def test_explicit_question_citations_survive_replay_and_respect_edits(nsid, body):
    def write(rev, record):
        research.index_publication(DID, nsid, "one", rev, record)

    write("001", body)
    write("001", body)
    citations = research.current_questions(edition())["candidates"][0]["citations"]
    assert [c["at_uri"] for c in citations] == [f"at://{DID}/{nsid}/one"]
    write("003", None)
    write("002", body)
    assert research.current_questions(edition())["candidates"][0]["citations"] == []
    write("004", body)
    write("005", {"content": {"text": "An unrelated source"}})
    assert research.current_questions(edition())["candidates"][0]["citations"] == []


def test_imported_metadata_is_not_a_citation_by_phi():
    research.index_publication(
        DID,
        research.CARD,
        "url",
        "001",
        {"content": {"metadata": {"description": URL}}},
    )
    assert research.current_questions(edition())["candidates"][0]["citations"] == []


def test_research_routes_share_the_question(monkeypatch):
    monkeypatch.setattr(main, "get_docket", AsyncMock(return_value=edition()))
    client = TestClient(main.app)
    current = client.get("/api/research").json()["candidates"][0]
    assert client.get(f"/api/research/{KEY}").json()["candidate"] == current
    assert client.get("/api/research/missing").status_code == 404


def test_legacy_docket_preserves_question_links():
    client = TestClient(main.app)
    redirect = client.get(f"/docket/?question={KEY}", follow_redirects=False)
    assert redirect.status_code == 308
    assert redirect.headers["location"] == f"/?question={KEY}"

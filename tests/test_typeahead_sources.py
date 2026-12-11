import json
from datetime import UTC, datetime, timedelta

import pytest

from bot.config import settings
from bot.core.typeahead_sources import decode_sources, keep_findings, observe


def page(rows, count):
    return f'<span id="source-count">1 of {count} apps</span><script>const allTraffic = {json.dumps(rows)};</script>'


def test_first_seen_survives_retries_and_missing_rows(monkeypatch, tmp_path):
    monkeypatch.setattr(settings, "memory_notebook_path", str(tmp_path / "phi.db"))
    day = datetime(2026, 12, 11, tzinfo=UTC)
    rows = decode_sources(page([{"domain": "old.example", "hits": 5}], 1))
    assert observe(rows, day)["first_observed_today"] == []
    tomorrow = day + timedelta(days=1)
    for _ in range(2):
        assert observe({"tiny.example": 1}, tomorrow)["first_observed_today"] == [
            "tiny.example"
        ]
    later = observe(rows, tomorrow + timedelta(days=1), include_rows=True)
    assert later["first_observed_today"] == []
    assert later["first_observed_since_baseline"] == {"tiny.example": "2026-12-12"}
    assert later["hits_by_label"] == rows
    assert later["awaiting_review"] == ["tiny.example"]
    keep_findings(
        {"tiny.example": "Unconfirmed", "invented.example": "invented"},
        ["tiny.example"],
    )
    checked = observe(rows, tomorrow, include_rows=True)
    assert checked["awaiting_review"] == []
    assert set(checked["private_findings"]) == {"tiny.example"}


@pytest.mark.parametrize(
    "html",
    [
        "<html></html>",
        page([], 0),
        page([{"domain": "a", "hits": 1}], 2),
        page([{"domain": "a", "hits": 1}] * 2, 2),
    ],
)
def test_incomplete_capture_cannot_seed_baseline(html):
    with pytest.raises(ValueError):
        decode_sources(html)

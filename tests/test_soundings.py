import json
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from pydantic import ValidationError

from bot.music import release, session, studio
from bot.music.engine import Score, render, wav
from bot.ui.music import article


@pytest.fixture
def score(tmp_path, monkeypatch):
    monkeypatch.setattr(studio, "ROOT", tmp_path)
    return Score.model_validate(
        {
            "title": "A </script>",
            "intent": "Listen to bar one",
            "bpm": 110,
            "patterns": {"a": [(0, "C2 Db2", 1, 0.7)]},
            "parts": {"bass": {"sound": "upright", "db": -10, "bars": ["a", "-"]}},
        }
    )


def test_studio(score):
    tool = session.instrument(studio.sketch)
    assert "score" in tool.function_schema.json_schema["properties"]
    a = studio.sketch(score, "first")["take"]
    assert studio.inspect_spacing(a)["flagged_pairs"]
    b = studio.revise(a, "widen", studio.Edit(patterns={"a": [(0, "C2 G4", 1, 0.7)]}))[
        "take"
    ]
    assert studio.read(a) == score
    assert studio.inspect_take(b)["parent"] == a
    assert not studio.inspect_spacing(b)["flagged_pairs"]
    assert wav(render(score), 0.5).startswith(b"RIFF")
    page = studio.ROOT / studio.compare(a, b)["local_file"]
    assert "A </script>" not in page.read_text()
    notes = studio.ROOT / "comments.json"
    notes.write_text(json.dumps([{"take": b, "seconds": 0.4, "feedback": "keep"}]))
    studio.import_comments(notes)
    assert studio.inspect_take(b)["listener_comments"][0]["feedback"] == "keep"


def test_limits(score):
    with session.exclusive(), pytest.raises(BlockingIOError), session.exclusive():
        pytest.fail()
    with pytest.raises(ValidationError):
        studio.Edit.model_validate({"unknown": "bad"})
    with pytest.raises(ValueError):
        studio.sketch(score, "")
    with pytest.raises(ValueError):
        studio.revise(studio.sketch(score, "test")["take"], "empty", studio.Edit())


@pytest.fixture
def chosen(score):
    a = studio.sketch(score, "first")["take"]
    b = studio.revise(a, "widen", studio.Edit(patterns={"a": [(0, "C2 G4", 1, 0.7)]}))[
        "take"
    ]
    with studio.connect() as db:
        db.execute("CREATE TABLE selections(take TEXT PRIMARY KEY, selection TEXT)")
        db.execute(
            "INSERT INTO selections VALUES (?,?)",
            (
                b,
                session.Selection(
                    take=b, alternative=a, reasoning="space", description="open"
                ).model_dump_json(),
            ),
        )
    studio.feedback(b, "approve", "test fixture")
    return b


async def test_track_receipt_and_judge(chosen, monkeypatch):
    monkeypatch.setattr(release, "ready", AsyncMock())
    send = Mock(return_value="cid")
    monkeypatch.setattr(release, "publish_public_wav", send)
    monkeypatch.setattr(
        release, "projection", Mock(return_value={"playback": "available"})
    )
    verdict = AsyncMock(return_value={"verdict": "block"})
    monkeypatch.setattr(release, "check_action", verdict)
    with pytest.raises(RuntimeError, match="Withheld"):
        await release.publish(chosen, "release")
    send.assert_not_called()
    reservation, audio, _ = release.reserve(chosen)
    assert reservation.did == session.DID
    assert audio.startswith(b"RIFF")
    verdict.return_value = {"verdict": "allow"}
    await release.publish(chosen, "release")
    await release.publish(chosen, "release")
    send.assert_called_once_with(release.bot_client.client, reservation, audio)


async def test_uncertain_release_only_confirms(chosen, monkeypatch):
    monkeypatch.setattr(release, "ready", AsyncMock())
    monkeypatch.setattr(release, "authorize", AsyncMock())
    send = Mock(side_effect=TimeoutError)
    monkeypatch.setattr(release, "publish_public_wav", send)
    monkeypatch.setattr(release, "confirm", Mock(return_value="cid"))
    monkeypatch.setattr(
        release, "projection", Mock(return_value={"playback": "available"})
    )
    with pytest.raises(TimeoutError):
        await release.publish(chosen, "release")
    await release.publish(chosen, "release")
    send.assert_called_once()


def test_only_public_matching_entries_embed():
    key = "3abcdefgh2345"
    url = f"https://next.plyr.fm/track/trk_{session.DID.split(':')[-1]}.{key}"
    record = {
        "visibility": "public",
        "$type": release.BLOG,
        "publishedAt": "2026-12-13",
        "title": "<script>",
        "content": f"Intro\n\n[Play on plyr.fm]({url}) · [Read with the player](https://phi.zzstoatzz.io/music/{key})\n\nBody",
    }
    html = bytes(article(key, record).body).decode()
    assert "<script>" not in html and "/embed/track/" in html
    assert article(key, {**record, "visibility": "author"}).status_code == 404
    assert article(key, {**record, "content": "draft"}).status_code == 404
    assert article("../", record).status_code == 404


def test_only_one_real_player():
    draft = release.Article(
        title="One", introduction="A tune.", paragraphs=["[Player: One]", "The turn."]
    )
    assert release.prose(draft) == ["The turn."]
    with pytest.raises(ValueError):
        release.prose(draft.model_copy(update={"paragraphs": ["[embed]"]}))


async def test_listener_feedback_is_private_and_take_specific(chosen, monkeypatch):
    parent = studio.inspect_take(chosen)["parent"]
    assert not studio.approved(parent)
    studio.feedback(chosen, "hold", "The beat disappears")
    assert "The beat disappears" in studio.listener_context()
    assert not studio.approved(chosen)
    monkeypatch.setattr(release, "ready", AsyncMock())
    send = Mock()
    monkeypatch.setattr(release, "publish_public_wav", send)
    with pytest.raises(ValueError, match="listener approval"):
        await release.publish(chosen, "Publish now")
    send.assert_not_called()
    assert "The beat disappears" not in release.reserve(chosen)[0].description
    studio.feedback(chosen, "approve", "fixture")
    child = studio.revise(chosen, "tempo", studio.Edit(bpm=99))["take"]
    assert not studio.approved(child)


async def test_may_shelve_both(score, monkeypatch):
    monkeypatch.setattr(session, "ready", AsyncMock())
    monkeypatch.setattr(session, "identity", AsyncMock(return_value=""))
    monkeypatch.setattr(session, "PhiAgent", Mock())
    run = AsyncMock(
        return_value=SimpleNamespace(output=session.Shelve(reason="No pulse"))
    )
    monkeypatch.setattr(session, "Agent", Mock(return_value=SimpleNamespace(run=run)))
    take = studio.sketch(score, "listen")["take"]
    studio.feedback(take, "hold", "Find the pulse")
    await session.compose("new sketch")
    assert "Find the pulse" in run.call_args.args[0]
    with studio.connect() as db:
        assert not db.execute(
            "SELECT 1 FROM sqlite_master WHERE name='selections'"
        ).fetchone()

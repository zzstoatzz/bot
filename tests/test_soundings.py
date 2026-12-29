import hashlib
import json
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import numpy as np
import pytest
from pydantic import ValidationError
from pydantic_ai.messages import ModelResponse, ToolCallPart
from pydantic_ai.models.function import FunctionModel

from bot.config import settings
from bot.music import meter, practice, release, replacement, session, studio, study
from bot.music.engine import RATE, Score, render, wav
from bot.ui.music import article


@pytest.fixture
def score(tmp_path, monkeypatch):
    monkeypatch.setattr(studio, "ROOT", tmp_path)
    monkeypatch.setattr(
        study.notebook.settings, "memory_notebook_path", str(tmp_path / "notebook.db")
    )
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
    assert "The beat disappears" not in studio.listener_context()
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


async def test_music_pages_are_sourced_scoped_and_revisioned(score):
    await study.notebook.write_page("infra/secret", "unrelated", 0)
    entry = study.Entry(
        topic="tides",
        interest="wonder",
        observation="old",
        source_ids=["motion"],
        question="why?",
    )
    with pytest.raises(ValueError):
        await study.keep(entry, {}, {})
    sources = {"motion": study.BOOK + "motion.md"}
    assert (await study.keep(entry, sources, {}))["revision"] == 1
    entry.observation = "revised"
    assert (await study.keep(entry, sources, {}))["status"] == "conflict"
    assert (await study.keep(entry, sources, {"music/tides": 1}))["revision"] == 2
    assert "unrelated" not in await study.shelf()
    assert "old" not in await study.shelf()
    assert "revised" in await study.shelf()
    assert "motion.md" in (await study.read_music("music/tides"))["page"]["content"]
    assert "page" not in await study.read_music("infra/secret")


async def test_private_idea_to_single_take(score, monkeypatch):
    monkeypatch.setattr(session, "ready", AsyncMock())
    monkeypatch.setattr(session, "identity", AsyncMock(return_value=""))
    monkeypatch.setattr(session, "PhiAgent", Mock())
    with pytest.raises(ValueError, match="No idea"):
        await session.compose()
    old = studio.sketch(score, "previous commission")["take"]
    studio.feedback(old, "hold", "private reaction")

    async def run(prompt, **kwargs):
        if "Source (" not in prompt:
            assert "private reaction" not in prompt
            return SimpleNamespace(output=study.Idea(purpose="my idea"))
        assert "music/idea@1" in prompt and "my idea" in prompt
        take = studio.sketch(score, "new")["take"]
        return SimpleNamespace(
            output=session.Selection(take=take, reasoning="mine", description="draft")
        )

    monkeypatch.setattr(session, "Agent", Mock(return_value=SimpleNamespace(run=run)))
    await session.imagine()
    await session.compose()
    with studio.connect() as db:
        data = json.loads(db.execute("SELECT selection FROM selections").fetchone()[0])
    assert data["source"] == "music/idea@1"
    assert data["alternative"] is None
    assert "my idea" not in release.reserve(data["take"])[0].description
    with pytest.raises(ValueError, match="new take"):
        await session.compose()


def test_meter_detects_cancellation_clipping_and_silence():
    sine = np.sin(2 * np.pi * 1000 * np.arange(RATE) / RATE)
    x = np.column_stack((sine, -sine))
    report = meter.inspect_wav(wav(x, 0.1))
    assert report["mono_change_db"] < -100
    assert report["correlation"] == -1
    assert report["energy_pct_hz"]["500-2000"] > 99
    assert report["integrated_lufs"] == pytest.approx(-20, abs=0.15)
    assert report["true_peak_dbtp"] == pytest.approx(-20, abs=0.15)
    assert report["review"] == ["Check cancellation in mono"]
    assert meter.inspect_wav(wav(x, 0))["integrated_lufs"] is None
    assert meter.inspect_wav(wav(x, 0.99999))["rail_samples"] > 0
    with pytest.raises(ValueError):
        meter.analyze(x * np.nan)


def test_meter_matches_reserved_master(chosen):
    _, audio, _ = release.reserve(chosen)
    report = studio.audit(chosen)
    assert report["master"] == meter.inspect_wav(audio)
    assert "master" not in studio.audit(chosen, solo="bass", seconds=0.2)
    with pytest.raises(ValueError):
        studio.audit(chosen, start=500)


async def test_overload_blocks_publication(chosen, monkeypatch):
    monkeypatch.setattr(release, "ready", AsyncMock())
    send = Mock()
    monkeypatch.setattr(release, "publish_public_wav", send)
    monkeypatch.setattr(meter, "inspect_wav", lambda _: {"rail_samples": 1})
    with pytest.raises(ValueError, match="Unsafe master"):
        await release.publish(chosen, "publish")
    send.assert_not_called()


def test_tone_controls_are_per_part_and_revision_safe(score):
    parent = studio.sketch(score, "original")["take"]
    part = score.parts["bass"]
    original = render(score)
    part.fade_in_ms = 100
    assert np.max(abs(render(score)[:320])) < np.max(abs(original[:320])) * 0.11
    part.lowpass_hz = 100
    child = studio.revise(parent, "tone", studio.Edit(parts={"bass": part}))["take"]
    assert meter.rms(render(studio.read(child))) < meter.rms(original)
    assert np.array_equal(render(studio.read(parent)), original)


async def test_practice_history_is_attributed_and_scoped(score):
    assert not practice.context()
    focus = practice.goal("private goal")
    practice.record({"status": "conflict"})
    assert not practice.goal()["recent_studies"]
    assert "private goal" in practice.context()
    practice.record({"status": "ok", "name": "music/test", "revision": 2})
    assert practice.goal()["recent_studies"] == [{"name": "music/test", "revision": 2}]
    assert practice.goal("other")["id"] != focus["id"]
    assert not practice.goal()["recent_studies"]
    assert not practice.goal("clear")
    assert not practice.context()
    assert "private goal" not in await study.shelf()


def test_lab_measures_attack_and_filter():
    trial = practice.Trial(sound="reed", pitch="A4", seconds=0.5)
    base = practice.measure_tone(trial)
    trial.fade_in_ms = 80
    assert (
        practice.measure_tone(trial)["first_20ms_dbfs"] < base["first_20ms_dbfs"] - 10
    )
    trial.lowpass_hz = 100
    assert practice.measure_tone(trial)["rms_dbfs"] < base["rms_dbfs"] - 10


@pytest.fixture
def revision(chosen):
    old, _, _ = release.reserve(chosen)
    child = studio.revise(chosen, "pulse", studio.Edit(bpm=99))["take"]
    with studio.connect() as db:
        db.execute("UPDATE releases SET cid='original'")
        db.execute(
            "INSERT INTO selections VALUES (?,?)",
            (
                child,
                session.Selection(
                    take=child, reasoning="pulse", description="new"
                ).model_dump_json(),
            ),
        )
    return replacement.Revision(
        previous=chosen,
        take=child,
        sha256=hashlib.sha256(meter.master(render(studio.read(child)))).hexdigest(),
        article_cid="essay",
        article=release.Article(
            title=old.title, introduction="Updated", paragraphs=["A turn."]
        ),
        request="approve this revision",
    )


async def test_revision_protects_prior_versions(revision, monkeypatch):
    monkeypatch.setattr(replacement, "ready", AsyncMock())
    with pytest.raises(ValueError, match="revise-release"):
        release.reserve(revision.take)
    with pytest.raises(ValueError, match="approval"):
        await replacement.revise(revision)
    studio.feedback(revision.take, "approve", "yes")
    with pytest.raises(ValueError, match="mismatch"):
        replacement.prepare(revision.model_copy(update={"sha256": "0" * 64}))
    monkeypatch.setattr(
        replacement, "snapshot", lambda _: ("head", {"cid": "changed"}, {})
    )
    with pytest.raises(ValueError, match="changed since review"):
        await replacement.revise(revision)


async def test_revision_atomic_write_and_lost_reply(revision, monkeypatch):
    studio.feedback(revision.take, "approve", "yes")
    old, _, new, audio = replacement.prepare(revision)
    k = old.rkey
    link = f"[Play on plyr.fm](https://next.plyr.fm/track/trk_{old.did.split(':')[-1]}.{k}) · [Read with the player](https://phi.zzstoatzz.io/music/{k})"
    before = {
        "$type": release.BLOG,
        "title": old.title,
        "visibility": "public",
        "tags": ["soundings"],
        "content": link,
        "extension": True,
    }
    current = {"cid": "original", "value": old.record()}
    essay = {"cid": "essay", "value": before}
    client = Mock()
    client.invoke_procedure.return_value.content = {"blob": new.record()["audioBlob"]}
    monkeypatch.setattr(replacement, "bot_client", SimpleNamespace(client=client))
    monkeypatch.setattr(replacement, "ready", AsyncMock())
    monkeypatch.setattr(
        replacement, "snapshot", lambda _: ("head", current.copy(), essay.copy())
    )
    monkeypatch.setattr(replacement, "projection", Mock(return_value={}))
    judge = AsyncMock()
    monkeypatch.setattr(replacement, "authorize", judge)

    def apply(payload):
        assert payload.swap_commit == "head"
        track, blog = payload.writes
        assert track.rkey == blog.rkey == old.rkey
        assert track.value == new.record() and blog.value["extension"]
        current.update(cid="revised", value=track.value)
        essay.update(cid="edited", value=blog.value)
        raise TimeoutError

    client.com.atproto.repo.apply_writes.side_effect = apply
    with pytest.raises(TimeoutError):
        await replacement.revise(revision)
    await replacement.revise(revision)
    assert judge.await_count == 2
    client.com.atproto.repo.apply_writes.assert_called_once()
    assert release.reserve(revision.take) == (new, audio, "revised")
    assert release.reserve(revision.previous)[2] == "original"


async def test_music_research_only_has_public_readers(score, monkeypatch):
    await study.notebook.write_page("music/private", "listener secret", 0)
    practice.goal("operator secret")

    def reply(messages, info):
        assert "secret" not in str(messages)
        assert {t.name for t in info.function_tools} == {"web_search", "read_web_page"}
        output = next(t for t in info.output_tools if t.name.endswith("Pass"))
        return ModelResponse(
            parts=[ToolCallPart(output.name, {"reason": "No sources"})]
        )

    monkeypatch.setattr(settings, "agent_model", FunctionModel(reply))
    monkeypatch.setattr(settings, "turbopuffer_api_key", None)
    output, sources, _ = await study.explore(session.PhiAgent(), "persona", "subject")
    assert isinstance(output, study.Pass) and not sources


def test_comments_leave_approval_unchanged(chosen):
    parent = studio.inspect_take(chosen)["parent"]
    studio.feedback(parent, "note", "More space")
    assert not studio.approved(parent)
    studio.feedback(chosen, "note", "I want to settle into the pulse")
    assert studio.approved(chosen)
    assert studio.inspect_take(chosen)["listener_comments"] == [
        {"seconds": None, "feedback": "I want to settle into the pulse"}
    ]
    assert "settle into the pulse" in studio.listener_context()
    assert "settle into the pulse" not in release.reserve(chosen)[0].description

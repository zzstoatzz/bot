import json

import pytest
from pydantic import ValidationError

from bot.music import session, studio
from bot.music.engine import Score, render, wav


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

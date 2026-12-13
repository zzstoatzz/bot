"""Score landmarks to audition, not a consonance score."""

from dataclasses import dataclass

from bot.music.engine import Score, number


@dataclass
class Tone:
    part: str
    note: str
    n: int
    start: float
    end: float


def tones(s: Score):
    beat = 60 / s.bpm
    for name, part in s.parts.items():
        if part.sound in ("board", "kit"):
            continue
        for i, k in enumerate(part.bars):
            for j, (t, chord, d, v) in enumerate(s.patterns.get(k, [])):
                shift, gate, _ = part.timing(k, j, t)
                for h, note in enumerate(chord.split()):
                    start = max(
                        0, (i * s.beats + t) * beat + (shift + h * part.strum_ms) / 1000
                    )
                    yield Tone(
                        name,
                        note,
                        number(note) + part.transpose,
                        start,
                        start + d * gate * beat,
                    )


def review(score: Score, first=1, end=49):
    events = sorted(tones(score), key=lambda x: x.start)
    live = []
    hits = []
    for event in events:
        live = [e for e in live if e.end > event.start]
        for e in live:
            shared = min(event.end, e.end) - event.start
            if shared < 0.075:
                continue
            lo, hi = sorted((e, event), key=lambda n: n.n)
            gap = hi.n - lo.n
            if gap == 0:
                continue
            issue = ""
            if lo.n < number("C3") and gap < 12:
                issue = "bass spacing"
            elif hi.n < number("C4") and gap < 5:
                issue = "low middle"
            elif gap % 12 in (1, 11, 6):
                issue = "resolve or keep deliberately"
            if (
                issue
                and first
                <= 1 + int(event.start * score.bpm / 60 / score.beats + 1e-6)
                < end
            ):
                hits.append(
                    {
                        "at": round(event.start, 3),
                        "bar": 1
                        + int(event.start * score.bpm / 60 / score.beats + 1e-6),
                        "voices": [f"{n.part} {n.note}" for n in [lo, hi]],
                        "semitones": gap,
                        "overlap_ms": round(shared * 1000),
                        "listen_for": issue,
                    }
                )
        live.append(event)
    return hits

"""Describe the score edits that are actually in a pair."""

from bot.music.engine import Score


def brief(a: Score, b: Score, solo=""):
    if (a.beats, a.bpm) != (b.beats, b.bpm):
        raise ValueError("Both takes must use the same grid")
    names = [solo] if solo else sorted(a.parts.keys() | b.parts.keys())
    changes = ["Room level"] if a.room != b.room else []
    pockets = []
    timing = []
    for name in names:
        if name not in a.parts or name not in b.parts:
            changes.append(f"{name} only plays in {'A' if name in a.parts else 'B'}")
            continue
        pa, pb = a.parts[name], b.parts[name]
        for field in ("sound", "transpose", "db", "pan", "echo", "strum_ms"):
            x, y = getattr(pa, field), getattr(pb, field)
            if x != y:
                changes.append(f"{name} · {field.replace('_', ' ')} · A {x} / B {y}")
        if pa.pocket_ms != pb.pocket_ms:
            pockets.append(name)
        if pa.phrasing != pb.phrasing:
            changes.append(f"{name} · phrasing")
        count = 0
        for n, (ka, kb) in enumerate(zip(pa.bars, pb.bars)):
            rows_a = a.patterns.get(ka, [])
            rows_b = b.patterns.get(kb, [])
            if rows_a == rows_b:
                continue
            if len(rows_a) == len(rows_b) and all(
                x[1:] == y[1:] for x, y in zip(rows_a, rows_b)
            ):
                timing.append((name, n, [r[0] for r in rows_a], [r[0] for r in rows_b]))
            else:
                count += 1
        if count:
            changes.append(
                f"{name} · different notes, lengths, levels or rhythms in {count} bar(s)"
            )
    if pockets:
        changes.append("Timing shifts on " + ", ".join(pockets))
    if timing:
        name, n, x, y = timing[0]
        if not changes and all(
            (k, i, u, v) == (name, j + n, x, y) for j, (k, i, u, v) in enumerate(timing)
        ):

            def count_beats(seq):
                return "   ".join(
                    str(int(v) + 1) + "&" if v % 1 == 0.5 else f"{v + 1:g}" for v in seq
                )

            return {
                "summary": f"Only the {name} timing changes in bars {n + 1}–{n + len(timing)}. Same pitches, lengths, velocities and backing.",
                "labels": [count_beats(x), count_beats(y)],
                "start": n,
            }
        changes.append("Timing changes in " + ", ".join(sorted({t[0] for t in timing})))
    if not changes:
        raise ValueError("No musical change in this selection")
    return {"summary": " • ".join(changes), "labels": [], "start": 0}

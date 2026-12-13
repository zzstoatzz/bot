"""Spell pitches, survey a mode and compare ordered upper voices over an independent bass."""

from itertools import pairwise, product

from bot.music.engine import PITCHES, number, pitch_class

MODES = {
    "ionian": [0, 2, 4, 5, 7, 9, 11],
    "dorian": [0, 2, 3, 5, 7, 9, 10],
    "phrygian": [0, 1, 3, 5, 7, 8, 10],
    "lydian": [0, 2, 4, 6, 7, 9, 11],
    "mixolydian": [0, 2, 4, 5, 7, 9, 10],
    "aeolian": [0, 2, 3, 5, 7, 8, 10],
    "locrian": [0, 1, 3, 5, 6, 8, 10],
}


def spell(n):
    return PITCHES[n % 12] + str(n // 12)


def suggest(tonic, mode, previous, target, top=""):
    if mode.lower() not in MODES:
        raise ValueError("Choose a church mode")
    root = pitch_class(tonic)
    scale = [PITCHES[(root + d) % 12] for d in MODES[mode.lower()]]
    old = [number(n) for n in previous.split()]
    pcs = [pitch_class(n) for n in target.split()]
    if not 2 <= len(old) <= 5 or len(old) != len(pcs) or old != sorted(set(old)):
        raise ValueError(
            "Provide 2–5 ascending voices and the same number of target pitch classes"
        )
    if not all(12 <= n <= 83 for n in old):
        raise ValueError("Previous voicing outside range")
    highest = number(top) if top else None
    # Bound the search to a one-octave leap per voice.
    options = [
        [k for k in range(max(12, n - 12), min(84, n + 13)) if k % 12 in pcs]
        for n in old
    ]
    choices = []
    for row in product(*options):
        if highest is not None and row[-1] != highest:
            continue
        if any(x >= y for x, y in pairwise(row)):
            continue
        if sorted(n % 12 for n in row) != sorted(pcs):
            continue
        motion = [y - x for x, y in zip(old, row)]
        choices.append((sum(map(abs, motion)), max(map(abs, motion)), row, motion))
    return {
        "scale": scale,
        "outside_mode": [PITCHES[p] for p in pcs if PITCHES[p] not in scale],
        "voicings": [
            {"notes": " ".join(map(spell, row)), "semitones": motion}
            for _, _, row, motion in sorted(choices)[:3]
        ],
    }

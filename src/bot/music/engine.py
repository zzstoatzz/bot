from __future__ import annotations

import io
import math
import wave
from typing import Literal, Self

import numpy as np
from pydantic import BaseModel, ConfigDict, Field, model_validator

RATE = 32000
TAU = 2 * np.pi
PITCHES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]


def pitch_class(name):
    if not name or name[0] not in "ABCDEFG" or name[1:] not in ("", "#", "b"):
        raise ValueError("Use a pitch class like C, F# or Bb")
    return (PITCHES.index(name[0]) + {"": 0, "#": 1, "b": -1}[name[1:]]) % 12


def number(note: str) -> int:
    if len(note) not in (2, 3) or note[-1] not in "123456":
        raise ValueError("Use C1 through B6")
    midi = pitch_class(note[:-1]) + 12 * int(note[-1])
    if note[:-1] == "B#":
        midi += 12
    if note[:-1] == "Cb":
        midi -= 12
    if not 12 <= midi <= 83:
        raise ValueError("Outside pitch range")
    return midi


def hz(note: str) -> float:
    return 440 * 2 ** ((number(note) - 57) / 12)


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class Shape(Strict):
    ms: float = Field(default=0, ge=-60, le=60)
    gate: float = Field(default=1, ge=0.2, le=1.6)
    accent: float = Field(default=1, ge=0.1, le=1.6)


class Part(Strict):
    fade_in_ms: float = Field(default=0, ge=0, le=500)
    lowpass_hz: float | None = Field(default=None, ge=100, le=15000)
    pocket_ms: tuple[float, float, float, float] = (0, 0, 0, 0)
    phrasing: dict[str, list[Shape]] = Field(default_factory=dict)

    sound: Literal[
        "keys",
        "glass",
        "felt",
        "bass",
        "air",
        "kit",
        "pulse",
        "reed",
        "drive",
        "wire",
        "board",
        "wood",
        "nylon",
        "upright",
    ]
    db: float = Field(ge=-54, le=0)
    pan: float = Field(default=0, ge=-1, le=1)
    transpose: int = Field(default=0, ge=-12, le=12)
    echo: float = Field(default=1, ge=0, le=1)
    strum_ms: float = Field(default=11, ge=0, le=40)
    bars: list[str] = Field(min_length=1, max_length=48)

    def timing(self, key, j, offset):
        shape = self.phrasing[key][j] if key in self.phrasing else Shape()
        slot = round(4 * offset)
        shift = shape.ms + (
            self.pocket_ms[slot % 4] if abs(slot - 4 * offset) < 1e-6 else 0
        )
        return shift, shape.gate, shape.accent


class Score(Strict):
    room: float = Field(default=0, ge=0, le=1)
    title: str = Field(min_length=1, max_length=100)
    intent: str = Field(min_length=1, max_length=500)
    bpm: float = Field(ge=50, le=180)
    beats: int = Field(default=4, ge=2, le=7)
    patterns: dict[str, list[tuple[float, str, float, float]]] = Field(max_length=160)
    parts: dict[str, Part] = Field(min_length=1, max_length=10)

    @property
    def duration(self):
        return (
            self.beats * len(next(iter(self.parts.values())).bars) * 60 / self.bpm + 2
        )

    @model_validator(mode="after")
    def check(self) -> Self:
        if self.duration > 96 or len({len(p.bars) for p in self.parts.values()}) != 1:
            raise ValueError("Use equal bar counts and at most 94 seconds plus a tail")
        if "-" in self.patterns or len(self.model_dump_json()) > 64000:
            raise ValueError("Reserve - for rests and limit score to 64 kB")
        work = 0
        for part in self.parts.values():
            if max(map(abs, part.pocket_ms)) > 50:
                raise ValueError("Pocket shifts must be within 50 ms")
            for key, shapes in part.phrasing.items():
                if (
                    key not in part.bars
                    or key not in self.patterns
                    or len(shapes) != len(self.patterns[key])
                ):
                    raise ValueError("Provide one shape per event of a used pattern")
            for key in part.bars:
                if key == "-":
                    continue
                if key not in self.patterns:
                    raise ValueError(f"Undefined pattern {key}")
                for beat, chord, length, velocity in self.patterns[key]:
                    if not (
                        0 <= beat < self.beats
                        and 0 < length <= self.beats
                        and 0 < velocity <= 1
                    ):
                        raise ValueError(
                            f"Invalid onset, duration or velocity in {key}"
                        )
                    if not 1 <= len(chord.split()) <= 6:
                        raise ValueError("One to six pitches per event")
                    for note in chord.split():
                        if part.sound in ("kit", "board"):
                            if note not in ("kick", "rim", "hat", "brush"):
                                raise ValueError("Unknown drum")
                        else:
                            hz(note)
                        work += (
                            length
                            * 60
                            / self.bpm
                            * (1.6 if key in part.phrasing else 1)
                            + 1
                        )
        if not 0 < work <= 2400:
            raise ValueError("Empty score or excessive polyphony")
        return self


def voice(sound, note, seconds, transpose, seed):
    if sound in ("pulse", "reed", "drive", "wire", "board", "wood", "nylon", "upright"):
        return instrument(sound, note, seconds, transpose, seed)
    release = {
        "keys": 0.52,
        "glass": 0.76,
        "felt": 0.4,
        "air": 0.88,
        "bass": 0.095,
        "kit": 0.1,
    }[sound]
    t = np.arange(round((seconds + release) * RATE)) / RATE
    tail = np.cos(np.clip((t - seconds) / release, 0, 1) * np.pi / 2) ** 2
    if sound == "kit":
        noise = np.random.default_rng(seed).standard_normal(len(t))
        if note == "kick":
            x = np.sin(TAU * (49 * t + 2.4 * (1 - np.exp(-39 * t)))) * np.exp(-12 * t)
        elif note == "rim":
            x = (
                0.45 * np.sin(TAU * 410 * t)
                + 0.2 * np.sin(TAU * 675 * t)
                + noise * 0.19
            ) * np.exp(-44 * t)
        else:
            x = (
                np.diff(noise, prepend=0)
                * np.exp(-t * (39 if note == "hat" else 13))
                * 0.115
            )
            x = np.convolve(x, [0.16, 0.34, 0.34, 0.16], mode="same")
        return x * tail * (1 - np.exp(-t * 1300))
    f = hz(note) * 2 ** (transpose / 12)
    p = TAU * f * t
    if sound == "bass":
        x = (np.sin(p) + 0.26 * np.sin(2 * p) + 0.07 * np.sin(3 * p)) * np.exp(
            -0.85 * t
        )
    elif sound == "keys":
        x = np.sin(p + 0.84 * np.exp(-7 * t) * np.sin(2.002 * p)) * np.exp(-1.26 * t)
        x += 0.15 * np.sin(1.003 * p) * np.exp(-2 * t)
    elif sound == "air":
        x = (np.sin(p) + np.sin(p * 0.998) + np.sin(p * 1.002)) / 3
        x *= 0.87 + 0.13 * np.sin(4 * t + seed)
    elif sound == "glass":
        x = (
            np.sin(p)
            + 0.29 * np.sin(2.006 * p) * np.exp(-5 * t)
            + 0.12 * np.sin(3.97 * p) * np.exp(-11 * t)
        ) * np.exp(-2.85 * t)
    else:
        x = (
            np.sin(p + 0.11 * np.sin(31 * t)) + 0.28 * np.sin(2 * p) * np.exp(-4 * t)
        ) * np.exp(-1.85 * t)
    attack = {"air": 0.21, "glass": 0.006, "keys": 0.01, "bass": 0.014, "felt": 0.026}[
        sound
    ]
    return x * tail * (1 - np.exp(-t / attack))


def strike(part: Part, note: str, seconds: float, seed: int):
    x = voice(part.sound, note, seconds, part.transpose, seed)
    if part.fade_in_ms:
        n = min(len(x), round(RATE * part.fade_in_ms / 1000))
        x[:n] *= np.linspace(0, 1, n)
    if part.lowpass_hz:
        decay = TAU * part.lowpass_hz / RATE
        kernel = np.exp(-decay * np.arange(math.ceil(10 / decay)))
        x = np.convolve(x, kernel / kernel.sum())[: len(x)]
    return x


def render(score: Score, solo: str | None = None):
    audio = np.zeros((round(score.duration * RATE), 2))
    send = np.zeros_like(audio)
    beat = 60 / score.bpm
    parts = score.parts if solo is None else {solo: score.parts[solo]}
    for part in parts.values():
        for bar, key in enumerate(part.bars):
            for j, (offset, chord, length, v) in enumerate(score.patterns.get(key, ())):
                shift, gate, accent = part.timing(key, j, offset)
                for i, note in enumerate(chord.split()):
                    start = round(
                        RATE
                        * (
                            (bar * score.beats + offset) * beat
                            + (shift + i * part.strum_ms) / 1000
                        )
                    )
                    start = max(0, start)
                    seed = bar * 4096 + j
                    x = strike(
                        part,
                        note,
                        length * beat * gate,
                        seed,
                    )[: len(audio) - start]
                    angle = (1 + part.pan) * np.pi / 4
                    stereo = (
                        x[:, None]
                        * (v * accent * 10 ** (part.db / 20))
                        * np.array([math.cos(angle), math.sin(angle)])
                    )
                    audio[start : start + len(x)] += stereo
                    send[start : start + len(x)] += stereo * part.echo
    for delay, gain in [
        (0.027, 0.075),
        (0.049, 0.055),
        (0.75 * beat, 0.14),
        (1.5 * beat, 0.065),
        (2.25 * beat, 0.032),
    ]:
        n = round(delay * RATE)
        audio[n:] += gain * send[:-n, ::-1]
    if score.room:
        size = 1 << (len(send) + RATE - 1).bit_length()
        source = np.fft.rfft(send.mean(axis=1), size)
        t = np.arange(RATE) / RATE
        for side in range(2):
            noise = np.random.default_rng(700 + side).normal(size=RATE)
            impulse = noise * (t > 0.019) * np.exp(-8 * t)
            impulse = np.convolve(impulse, np.hanning(8) / 3.5, "same")
            impulse -= np.convolve(impulse, np.ones(105) / 105, "same")
            impulse /= np.linalg.norm(impulse)
            audio[:, side] += (
                score.room
                * np.fft.irfft(source * np.fft.rfft(impulse, size), size)[: len(audio)]
            )
    audio[-RATE:] *= np.linspace(1, 0, RATE)[:, None] ** 2
    return audio


def db(value):
    return round(float(20 * np.log10(max(value, 1e-6))), 2)


def rms(x):
    return np.sqrt(np.mean(x * x))


def measure(x):
    mono = x.mean(axis=1)
    frames = mono[: len(mono) // 4096 * 4096].reshape(-1, 4096)
    spectrum = (abs(np.fft.rfft(frames * np.hanning(4096))) ** 2).sum(axis=0)
    freqs = np.fft.rfftfreq(4096, 1 / RATE)
    return {
        "peak_dbfs": db(abs(x).max()),
        "rms_dbfs": db(rms(x)),
        "above_4khz_pct": round(
            float(100 * spectrum[freqs >= 4000].sum() / max(spectrum.sum(), 1e-15)), 4
        ),
        "second_dbfs": [db(rms(x[i : i + RATE])) for i in range(0, len(x), RATE)],
    }


def wav(x, gain):
    y = x * gain
    if abs(y).max() > 0.99999:
        raise ValueError("Overload")
    buf = io.BytesIO()
    with wave.open(buf, "wb") as out:
        out.setparams((2, 2, RATE, 0, "NONE", ""))
        out.writeframes(np.rint(y * 32767).astype("<i2").tobytes())
    return buf.getvalue()


def level_pair(a, b):
    if a.shape != b.shape or min(rms(a), rms(b)) < 1e-6:
        raise ValueError("Need two audible, equal-length renders")
    target = min(0.092, *(0.78 * rms(x) / abs(x).max() for x in (a, b)))
    return [x * (target / rms(x)) for x in (a, b)]


def dominant_frequency(x, start, end):
    y = x[round(start * RATE) : round(end * RATE)].mean(axis=1)
    if len(y) < RATE // 10 or len(y) > RATE:
        raise ValueError("Measure between 0.1 and 1 second")
    if rms(y) < 1e-6:
        return None
    spectrum = abs(np.fft.rfft(y * np.hanning(len(y)), n=RATE))
    return int(spectrum.argmax())


def instrument(sound, note, seconds, transpose, seed):
    release = {
        "pulse": 0.028,
        "reed": 0.085,
        "drive": 0.022,
        "wire": 0.62,
        "board": 0.08,
        "wood": 0.073,
        "nylon": 0.14,
        "upright": 0.067,
    }[sound]
    t = np.arange(round((seconds + release) * RATE)) / RATE
    gate = np.cos(0.5 * np.pi * np.clip((t - seconds) / release, 0, 1)) ** 2
    if sound == "board":
        noise = np.random.default_rng(937 + seed).normal(size=len(t))
        top = noise - np.convolve(noise, [0.2] * 5, "same")
        if note == "kick":
            x = (
                np.sin(TAU * (51 * t + 2.65 * (1 - np.exp(-46 * t)))) * np.exp(-14 * t)
                + 0.25 * noise * np.exp(-250 * t)
                + 0.25 * np.sin(TAU * 113 * t) * np.exp(-32 * t)
            )
        elif note == "rim":
            shell = np.sin(TAU * (183 * t + 0.52 * (1 - np.exp(-74 * t))))
            x = (
                shell * 0.74 * np.exp(-29 * t)
                + 0.35 * np.convolve(noise, [0.25, 0.5, 0.25], "same") * np.exp(-18 * t)
                + 0.125 * top * np.exp(-26 * t)
            )
        else:
            x = (
                top * 0.23 + 0.07 * np.sin(TAU * 6140 * t) * np.sin(TAU * 2357 * t)
            ) * np.exp((-60 if note == "hat" else -16) * t)
        return gate * x * (1 - np.exp(-2200 * t))
    f = hz(note) * 2 ** (transpose / 12)
    phase = TAU * f * t
    if sound in ("nylon", "upright"):
        bass = sound == "upright"
        phase += 0.09 * (1 - np.exp(-37 * t))
        x = np.zeros_like(t)
        for h in range(1, min(12, int(13000 / f)) + 1):
            a = np.sin(h * (1.25 if bass else 0.82)) / h ** (1.6 if bass else 1.38)
            loss = (1.95 if bass else 1.85) + 0.61 * h + 0.04 * h * h
            x += a * np.sin(phase * h * (1 + 0.000028 * h * h)) * np.exp(-t * loss)
        if bass:
            x += 0.23 * np.sin(phase * 2) * np.exp(-5 * t)
        tap = np.random.default_rng(seed + 33).normal(size=len(t))
        x += 0.12 * np.convolve(tap, np.hanning(18) / 5, "same") * np.exp(-t * 112)
        attack = 0.004 if bass else 0.002
    elif sound == "wood":
        air = np.random.default_rng(seed).normal(size=len(t))
        breath = np.convolve(air, np.hanning(19) / 4, "same")
        vibrato = np.clip((t - 0.16) / 0.21, 0, 1)
        phase = (
            phase
            + 0.29 * (np.exp(-t * 43) - 1)
            + vibrato * 0.46 * np.sin(TAU * 5.15 * t)
        )
        core = np.sin(phase) + 0.31 * np.sin(3 * phase) + 0.087 * np.sin(5 * phase)
        edge = 0.145 * np.sin(2 * phase) + 0.095 * np.sin(4 * phase)
        x = (
            (core + edge * np.exp(-2 * t) + breath * (0.022 + 0.14 * np.exp(-t * 28)))
            * (0.86 + 0.14 * np.exp(-4 * t))
            * (1 + 0.045 * vibrato * np.sin(32 * t))
        )
        attack = 0.011
    elif sound == "wire":
        x = np.zeros_like(t)
        for k in range(1, min(14, int(14500 / f)) + 1):
            x += (
                np.sin(k * phase * (1 + 0.00014 * k * k))
                * np.sin(1.04 * k)
                * np.exp(-t * (1.42 + 0.69 * k))
                / (k**0.85)
            )
        tap = np.random.default_rng(seed).normal(size=len(t))
        x += 0.13 * np.convolve(tap, [0.25] * 4, "same") * np.exp(-95 * t)
        attack = 0.0015
    elif sound == "drive":
        x = np.tanh(
            1.3 * np.sin(phase + 1.35 * np.exp(-19 * t) * np.sin(phase * 2))
            + 0.34 * np.sin(2 * phase)
            + 0.18 * np.sin(3 * phase)
        )
        x *= 0.66 + 0.34 * np.exp(-12 * t)
        attack = 0.003
    elif sound == "reed":
        x = (
            np.sin(phase + 0.9 * np.sin(phase * 2 + 0.07 * np.sin(29 * t)))
            + 0.32 * np.sin(phase * 1.006)
        ) * (0.55 + 0.38 * np.exp(-8 * t))
        attack = 0.014
    else:
        phase += 0.12 * np.sin(35 * t) * np.clip((t - 0.09) * 8, 0, 1)
        x = np.zeros_like(t)
        for k in range(1, min(10, int(12000 / f)) + 1):
            x += np.sin(phase * k) * np.sin(k * 1.11) * np.exp(-t * k * 1.75) / k**1.35
        attack = 0.003
    return gate * x * (1 - np.exp(-t / attack))

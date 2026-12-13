"""Measure stereo samples and the actual PCM that goes to plyr.fm."""

import io
import math
import wave

import numpy as np
import pyebur128 as ebu

from bot.music.engine import RATE, db, rms, wav


def master(x):
    level = rms(x)
    if level < 1e-6:
        raise ValueError("Silent render")
    return wav(x, min(0.092 / level, 0.85 / abs(x).max()))


def bands(x):
    size = 4096
    freq = np.fft.rfftfreq(size, 1 / RATE)
    edges = (0, 60, 200, 500, 2000, 5000, RATE // 2)
    energy = np.zeros_like(freq)
    window = np.hanning(size)[None, :, None]
    for start in range(0, len(x), 32 * size):
        chunk = x[start : start + 32 * size]
        chunk = np.pad(chunk, ((0, -len(chunk) % size), (0, 0)))
        spec = np.fft.rfft(chunk.reshape(-1, size, 2) * window, axis=1)
        energy += (abs(spec) ** 2).sum(axis=(0, 2))
    fractions = np.histogram(freq, bins=edges, weights=energy)[0] / max(
        energy.sum(), 1e-20
    )
    return {
        f"{a}-{b}": round(float(v) * 100, 3)
        for a, b, v in zip(edges[:-1], edges[1:], fractions, strict=True)
    }


def analyze(x):
    if x.ndim != 2 or x.shape[1] != 2 or not len(x) or not np.isfinite(x).all():
        raise ValueError("Expected finite stereo audio")
    mode = ebu.MeasurementMode
    state = ebu.R128State(2, RATE, mode.MODE_I | mode.MODE_TRUE_PEAK | mode.MODE_LRA)
    state.add_frames(np.ascontiguousarray(x, dtype=np.float64).ravel(), len(x))
    loud = ebu.get_loudness_global(state)
    peak = abs(x).max()
    level = rms(x)
    mono = rms(x.mean(axis=1))
    left, right = rms(x[:, 0]), rms(x[:, 1])
    return {
        "integrated_lufs": round(loud, 2) if math.isfinite(loud) else None,
        "loudness_range_lu": round(ebu.get_loudness_range(state), 2)
        if len(x) >= 3 * RATE
        else None,
        "true_peak_dbtp": db(max(ebu.get_true_peak(state, i) for i in (0, 1))),
        "sample_peak_dbfs": db(peak),
        "peak_at_s": round(int(np.argmax(abs(x))) // 2 / RATE, 4),
        "crest_db": db(peak / level) if level else None,
        "lr_rms_dbfs": [db(left), db(right)],
        "mono_change_db": db(mono / level) if level else None,
        "correlation": round(float(np.mean(x[:, 0] * x[:, 1]) / (left * right)), 3)
        if left * right
        else None,
        "energy_pct_hz": bands(x),
    }


def inspect_wav(audio: bytes):
    with wave.open(io.BytesIO(audio), "rb") as src:
        if (src.getframerate(), src.getnchannels(), src.getsampwidth()) != (RATE, 2, 2):
            raise ValueError("Unexpected master format")
        pcm = np.frombuffer(src.readframes(src.getnframes()), dtype="<i2").reshape(
            -1, 2
        )
    report = analyze(pcm / 32768.0)
    report["rail_samples"] = int(((pcm == -32768) | (pcm == 32767)).sum())
    warnings = []
    if report["integrated_lufs"] is None:
        warnings.append("Below loudness gate")
    if report["rail_samples"] or report["true_peak_dbtp"] >= 0:
        warnings.append("Check overload")
    if (report["mono_change_db"] or 0) < -4:
        warnings.append("Check cancellation in mono")
    if abs(report["lr_rms_dbfs"][0] - report["lr_rms_dbfs"][1]) > 6:
        warnings.append("Check channel balance")
    report["review"] = warnings
    return report

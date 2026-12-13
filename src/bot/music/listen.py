import base64
import json
from pathlib import Path

import numpy as np

from bot.music.engine import RATE, wav


def player(path, score, pair, keys, comparison, solo=""):
    peaks = [
        [float(np.max(abs(bucket))) for bucket in np.array_split(x, 480)] for x in pair
    ]
    data = {
        "title": score.title,
        "question": score.intent,
        "comparison": comparison,
        "ids": keys,
        "solo": solo,
        "bpm": score.bpm,
        "duration": len(pair[0]) / RATE,
        "beats": score.beats,
        "peaks": peaks,
        "tracks": [base64.b64encode(wav(x, 1)).decode() for x in pair],
    }
    template = Path(__file__).with_name("listen.html").read_text()
    path.write_text(
        template.replace("/*DATA*/", json.dumps(data).replace("<", r"\u003c"))
    )

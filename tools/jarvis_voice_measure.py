"""Measures the audition clips (tools/jarvis_voices.py) so a voice is never judged by its name alone:

- pitch_hz: the median fundamental frequency of the voiced frames (lower is deeper; adult male speech is usually 85 to
  155 Hz, adult female 165 to 255 Hz);
- range_st: the spread of that pitch, the 10th to the 90th percentile, in semitones (more is livelier intonation; under
  about 3 sounds flat);
- words_per_s: words of the text over the clip's length without leading and trailing silence (calm conversation is
  about 2.3 to 2.7).

A plain autocorrelation pitch tracker, enough to compare voices with each other. Needs numpy (not an app dependency):

    python3 -m venv /tmp/av && /tmp/av/bin/pip install numpy
    /tmp/av/bin/python tools/jarvis_voice_measure.py
"""
import json
import re
import wave
from pathlib import Path

import numpy as np

OUT = Path(__file__).resolve().parents[1] / ".authoring-scratch" / "jarvis-audition"
RATE = 24_000


def pitch_track(x: np.ndarray) -> np.ndarray:
    frame, hop = int(0.04 * RATE), int(0.01 * RATE)
    lo, hi = int(RATE / 320), int(RATE / 60)  # 60 to 320 Hz
    loud = np.sqrt(np.mean(x ** 2)) * 0.5
    f0 = []
    for start in range(0, len(x) - frame, hop):
        w = x[start:start + frame] * np.hanning(frame)
        if np.sqrt(np.mean(w ** 2)) < loud * 0.5:
            continue
        ac = np.correlate(w, w, "full")[frame - 1:]
        if ac[0] <= 0:
            continue
        ac = ac / ac[0]
        seg = ac[lo:hi]
        best = float(seg.max())
        if best < 0.45:  # not clearly periodic: unvoiced or noise
            continue
        # The first strong peak is the period; later ones are its multiples (an octave too low if taken).
        peaks = [i for i in range(1, len(seg) - 1) if seg[i] >= seg[i - 1] and seg[i] >= seg[i + 1] and seg[i] >= 0.85 * best]
        lag = lo + (peaks[0] if peaks else int(np.argmax(seg)))
        f0.append(RATE / lag)
    return np.array(f0)


def measure(path: Path, text: str) -> dict:
    with wave.open(str(path)) as w:
        x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float64) / 32768
    if len(x) < RATE // 4:
        return {}
    env = np.abs(x)
    on = np.where(env > env.max() * 0.05)[0]
    spoken = (on[-1] - on[0]) / RATE if len(on) else len(x) / RATE
    f0 = pitch_track(x)
    if len(f0) < 10:
        return {}
    p10, p50, p90 = np.percentile(f0, [10, 50, 90])
    n_words = len(re.findall(r"[A-Za-z']+", text))
    return {"pitch_hz": round(float(p50)), "range_st": round(float(12 * np.log2(p90 / p10)), 1),
            "words_per_s": round(float(n_words / spoken), 2) if spoken else None}


def main() -> None:
    clips = json.loads((OUT / "clips.json").read_text())
    metrics = {c["file"]: measure(OUT / c["file"], c["text"]) for c in clips if (OUT / c["file"]).exists()}
    (OUT / "metrics.json").write_text(json.dumps(metrics, indent=1))
    by_voice: dict[str, list[dict]] = {}
    for c in clips:
        m = metrics.get(c["file"])
        if m:
            by_voice.setdefault(f"{c['round']:8} {c['voice']:8} {c['variant']:15}", []).append(m)
    for k, ms in sorted(by_voice.items()):
        avg = {f: sum(m[f] for m in ms if m.get(f)) / max(1, sum(1 for m in ms if m.get(f))) for f in ("pitch_hz", "range_st", "words_per_s")}
        print(f"{k} pitch {avg['pitch_hz']:5.0f} Hz  range {avg['range_st']:4.1f} st  pace {avg['words_per_s']:.2f} w/s")


if __name__ == "__main__":
    main()

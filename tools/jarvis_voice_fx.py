"""Jarvis voice processing audition (specs/jarvis-realtime.md, section 2): the OpenAI voice's own audio, processed
the way a film mixes a voice, to hear whether processing brings a built-in voice closer to the target. No API cost:
it reuses the clips of tools/jarvis_voices.py. Every chain here can be rebuilt in the browser with Web Audio (filters,
compressor, convolver), except the pitch shift, which needs an AudioWorklet.

    python3 tools/jarvis_voice_fx.py [voice ...]     (default: ash echo cedar verse alloy)

Output: .authoring-scratch/jarvis-audition/fx/ and fx.html (served with the audition page).
"""
import html
import json
import subprocess
import sys
from pathlib import Path

AUD = Path(__file__).resolve().parents[1] / ".authoring-scratch" / "jarvis-audition"
FX = AUD / "fx"
SCRIPTS = ["J", "A", "B", "C", "E", "F"]  # J: the owner's systems-check line, first

# Building blocks (ffmpeg filter syntax).
DOWN2_KEEP = "rubberband=pitch=0.8909:formant=preserved"  # 2 semitones lower, same vocal tract (still him, lower)
DOWN15_BIG = "rubberband=pitch=0.917:formant=shifted"  # 1.5 semitones lower with the formants: a larger chest and head
STUDIO = ("highpass=f=70,lowshelf=f=160:g=3,equalizer=f=350:t=q:w=1.2:g=-2.5,equalizer=f=3500:t=q:w=1.0:g=2.5,"
          "highshelf=f=10000:g=1.5,acompressor=threshold=-20dB:ratio=3:attack=8:release=120:makeup=2")
ROOM = "aecho=0.85:0.6:23|41|67:0.16|0.10|0.06"  # a few short early reflections: a large, quiet room, no echo tail
SHEEN = "chorus=0.7:0.9:18|27:0.22|0.18:0.25|0.32:1.2|1.6"  # a faint doubling: the "processed intelligence" tint
SHEEN_STRONG = "chorus=0.6:0.9:12|19|31:0.35|0.28|0.2:0.3|0.4|0.25:1.5|2|1.2"  # a clear doubling
EDGE = "aphaser=in_gain=0.9:out_gain=0.9:delay=1.5:decay=0.25:speed=0.25,equalizer=f=2400:t=q:w=2:g=2"  # a faint metallic edge
SYSTEM = "highpass=f=120,lowpass=f=9000,aecho=0.8:0.55:35|60|95:0.22|0.14|0.08"  # heard through room speakers
LEVEL = "loudnorm=I=-18:TP=-2:LRA=9"

CHAINS = {
    "raw": ("The voice as OpenAI made it", None),
    "studio": ("Mixed like a film voice: warmth, presence, gentle compression", STUDIO),
    "deeper": ("Two semitones lower, voice character kept, plus the studio mix", f"{DOWN2_KEEP},{STUDIO}"),
    "bigger": ("1.5 semitones lower with a larger chest and head, plus the studio mix", f"{DOWN15_BIG},{STUDIO}"),
    "cinematic": ("Bigger, mixed, in a large quiet room", f"{DOWN15_BIG},{STUDIO},{ROOM}"),
    "ai": ("Cinematic plus a faint processed doubling (the film-AI tint)", f"{DOWN15_BIG},{STUDIO},{ROOM},{SHEEN}"),
    "ai-strong": ("A clearly synthetic assistant: deeper, doubled, a slight metallic edge",
                  f"rubberband=pitch=0.891:formant=shifted,{STUDIO},{ROOM},{SHEEN_STRONG},{EDGE}"),
    "ai-system": ("Like a building's AI on speakers: the strong version, band-limited, wider room",
                  f"rubberband=pitch=0.891:formant=shifted,{STUDIO},{SHEEN_STRONG},{EDGE},{SYSTEM}"),
}


def render(src: Path, dst: Path, chain: str | None) -> None:
    filt = f"{chain},{LEVEL}" if chain else LEVEL
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(src), "-af", filt, "-ar", "24000", "-ac", "1", str(dst)], check=True)


def main() -> None:
    voices = sys.argv[1:] or ["ash", "echo", "cedar", "verse", "alloy"]
    FX.mkdir(parents=True, exist_ok=True)
    clips = json.loads((AUD / "clips.json").read_text())
    text = {c["script"]: (c["title"], c["text"]) for c in clips}
    rows = []
    for v in voices:
        for sid in SCRIPTS:
            src = AUD / f"voices-{v}-cinematic-{sid}.wav"
            if not src.exists():
                continue
            for name, (_, chain) in CHAINS.items():
                render(src, FX / f"{v}-{sid}-{name}.wav", chain)
            rows.append((v, sid))
        print(f"{v}: done")
    (AUD / "fx.html").write_text(page(voices, text, rows))
    print(f"{len(rows) * len(CHAINS)} clips; page {AUD / 'fx.html'}")


BROWSER = {  # rendered by the app's own chain (frontend/src/components/jarvisVoice.ts) in Chrome, when present
    "browser-cinematic": "What Jarvis plays in the browser: cinematic",
    "browser-ai-system": "What Jarvis plays in the browser: AI system",
}


def page(voices: list[str], text: dict, rows: list) -> str:
    cols = list(CHAINS) + [n for n in BROWSER if any((FX / f"{v}-J-{n}.wav").exists() for v in voices)]
    desc = {**{n: d for n, (d, _) in CHAINS.items()}, **BROWSER}
    head = "".join(f"<th>{html.escape(n)}<br><small>{html.escape(desc[n])}</small></th>" for n in cols)
    body = []
    for v in voices:
        for sid in SCRIPTS:
            if (v, sid) not in rows:
                continue
            cells = "".join(f'<td><audio controls preload="none" src="fx/{v}-{sid}-{n}.wav"></audio></td>'
                            if (FX / f"{v}-{sid}-{n}.wav").exists() else "<td></td>" for n in cols)
            body.append(f'<tr data-s="{sid}"><th>{v}<br><small>{sid}. {html.escape(text[sid][0])}</small></th>{cells}</tr>')
    opts = "".join(f'<option value="{s}"{" selected" if s == "J" else ""}>{s}. {html.escape(text[s][0])}</option>'
                   for s in SCRIPTS if s in text)
    return f"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Jarvis voice processing</title>
<style>:root{{--bg:#101114;--panel:#1a1c21;--line:#2a2d34;--text:#e9e9ec;--dim:#9a9ca5}}
body{{margin:0;background:var(--bg);color:var(--text);font:15px/1.5 system-ui,sans-serif}}main{{padding:24px 16px;max-width:1500px;margin:0 auto}}
table{{border-collapse:collapse;width:100%}}th,td{{border:1px solid var(--line);padding:6px;vertical-align:top;text-align:left}}
th small{{color:var(--dim);font-weight:400}}audio{{width:100%;min-width:150px;height:32px}}select{{background:var(--panel);color:var(--text);border:1px solid var(--line);border-radius:8px;padding:6px}}
.wrap{{overflow-x:auto}}p{{color:var(--dim)}}</style>
<main><h1>Jarvis voice: processing</h1>
<p>The same OpenAI clips, mixed the way a film mixes a voice. Left to right, each step adds one thing. Headphones
help. Which voice and which column comes closest?</p>
<p>Line <select id="s"><option value="">all lines</option>{opts}</select></p>
<div class="wrap"><table><tr><th>voice, line</th>{head}</tr>{"".join(body)}</table></div></main>
<script>const pick=v=>document.querySelectorAll("tr[data-s]").forEach(r=>r.hidden=!!v&&r.dataset.s!==v);
const sel=document.getElementById("s");sel.onchange=e=>pick(e.target.value);pick(sel.value);
document.addEventListener("play",e=>document.querySelectorAll("audio").forEach(a=>{{if(a!==e.target)a.pause()}}),true);</script></html>"""


if __name__ == "__main__":
    main()

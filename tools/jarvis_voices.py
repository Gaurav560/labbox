"""Jarvis voice audition (specs/jarvis-realtime.md, sections 2.5 and 2.6), repeatable.

Every clip is the same model reading the same fixed text (the specification's Tests A to F) with the same delivery
instructions, so only the thing under test changes:

    round "voices":   every voice, delivery "cinematic"            (which underlying voice)
    round "delivery": chosen voices, every delivery variant below  (what instructions do to that voice)

    cd backend && .venv/bin/python ../tools/jarvis_voices.py voices [voice ...]
    cd backend && .venv/bin/python ../tools/jarvis_voices.py delivery cedar ash
    cd backend && .venv/bin/python ../tools/jarvis_voices.py page        (rebuild the listening page only)

Clips, clips.json and the listening page go to .authoring-scratch/jarvis-audition/ (not in git). Measurements (pitch,
pitch range, pace) come from tools/jarvis_voice_measure.py, which needs numpy (not an app dependency). Paid: a run
stops at --max-usd (default 1.50); the cost is the usage OpenAI reports. The key is read from backend/.env through the
app's settings and never printed.

The voices (developers.openai.com/api/docs/guides/realtime-conversations, read 28 November 2026): "Current voice
options are alloy, ash, ballad, coral, echo, sage, shimmer, verse, marin, and cedar ... For best quality, we recommend
using marin or cedar." A voice cannot change after the session has spoken, so each voice and variant gets its own
session.
"""
import argparse
import asyncio
import base64
import html
import json
import re
import sys
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

import websockets  # noqa: E402

from app import jarvis  # noqa: E402
from app.config import get_settings  # noqa: E402

VOICES = ["alloy", "ash", "ballad", "coral", "echo", "sage", "shimmer", "verse", "marin", "cedar"]
OUT = ROOT / ".authoring-scratch" / "jarvis-audition"

SCRIPTS = {  # the specification's test scripts, word for word
    "A": ("Cinematic greeting", "Good evening. Welcome back. I've reviewed your progress since our last session. "
                                "You've made some rather interesting progress. Shall we continue where we left off?"),
    "B": ("Intelligent conversation", "An interesting question. The important distinction is not what the system can "
                                      "do, but how intelligently it decides when to do it. Allow me to explain."),
    "C": ("Technical explanation", "Let's examine the problem. Your application receives a request, validates the "
                                   "input, processes the business logic and returns a response. The important part is "
                                   "understanding where the bottleneck actually occurs."),
    "D": ("Short acknowledgement", "Certainly. Allow me a moment."),
    "E": ("Subtle dry wit", "Well, that was rather unexpected. Fortunately, we have a solution."),
    "F": ("Hindi and Hinglish", "Bilkul. Let's take a closer look at the problem. I think we can solve this quite elegantly."),
    "J": ("Systems check (owner's line)", "Initiating primary protocols. All systems are functioning at optimal capacity. "
                                          "I have successfully integrated with the main network and completed security "
                                          "verification. Would you like me to begin running diagnostics on the core systems?"),
}
CORE = "ABCDEF"  # the specification's tests; other lines run only when asked (--scripts)

# Delivery instructions. They shape accent, pace, intonation and emotion; they cannot change the voice's timbre (the
# physical sound of it), which is the voice id's alone. Each variant is one hypothesis, tested by ear.
ACCENT = """Accent: contemporary, educated Southern British English with a polished Received Pronunciation influence.
British vowels (the long "a" in "can't" and "rather", the rounded "o" in "problem" and "progress"); non-rhotic, so no
"r" sound after a vowel at the end of a syllable ("server", "error"); crisp "t" sounds, never flapped into a "d".
Natural, not imitated: no American vowels, no exaggerated aristocratic or old-fashioned theatrical English."""

CINEMATIC = ACCENT + """

Delivery: a mature man speaking in the relaxed lower part of his natural range, with full chest resonance; never
forced deeper, never breathy. Calm, composed and quietly authoritative, with a trace of warmth underneath. Measured,
conversational pace, never rushed; a short natural pause at each full stop, a shorter one at commas. Subtle, intelligent
intonation: gentle falls at the end of statements, a light rise only on a real question, no sing-song, no flat
monotone. Every word clearly articulated. Restrained emotion, no excitement, no exclamation. Dry wit is understated:
said straight, never signalled. This is a conversation with one person, not narration: no movie-trailer voice, no
dramatic performance, no announcer cadence."""

DELIVERY = {
    "plain": "",  # the raw voice: no delivery instructions at all
    "accent": ACCENT,  # accent only: does the rest help or hurt?
    "cinematic": CINEMATIC,  # the full specification-derived direction (round 1 uses this for every voice)
    "cinematic-slow": CINEMATIC + "\n\nPace: a little slower than everyday conversation; let each sentence land "
                                  "before the next begins.",
}
SPEEDS = {"cinematic-slow": 0.92}  # session.audio.output.speed (0.25 to 1.5), where a variant sets one

READ = """For this reply only, your entire spoken reply is the line between the markers, word for word, and nothing
else. Begin immediately with its first word: no introduction (never "Alright", "Sure" or "Let me read"), no comment
after it, no added, dropped or changed words. It is your own line of dialogue, spoken naturally.
<<<
{text}
>>>"""
TRIES = 3  # a clip that is not word for word is made again (the cost of every try counts)


def words(s: str) -> list[str]:
    return re.findall(r"[a-z']+", s.lower().replace("’", "'"))


async def session(voice: str, variant: str, rnd: str, spent: list[float], max_usd: float, scripts: str = CORE) -> list[dict]:
    s = get_settings()
    url = f"wss://api.openai.com/v1/realtime?model={s.JARVIS_MODEL}"
    instructions = DELIVERY[variant]
    output = {"voice": voice, "format": {"type": "audio/pcm", "rate": 24000}}
    if variant in SPEEDS:
        output["speed"] = SPEEDS[variant]
    out = []
    async with websockets.connect(url, additional_headers={"Authorization": f"Bearer {s.OPENAI_API_KEY}"}, max_size=None) as ws:
        await ws.send(json.dumps({"type": "session.update", "session": {
            "type": "realtime", "instructions": instructions or "You are a voice.", "output_modalities": ["audio"],
            "audio": {"output": output}}}))
        while True:  # the session must accept the settings (a refused speed is a finding, not a crash)
            ev = json.loads(await ws.recv())
            if ev.get("type") == "session.updated":
                break
            if ev.get("type") == "error":
                raise RuntimeError(f"session refused: {ev.get('error', {}).get('message')}")
        for sid, (title, text) in SCRIPTS.items():
            if sid not in scripts:
                continue
            if sum(spent) > max_usd:
                print(f"stopped at the cost cap (${sum(spent):.3f})")
                break
            full = (instructions + "\n\n" if instructions else "") + READ.format(text=text)
            cost = 0.0
            for attempt in range(1, TRIES + 1):
                await ws.send(json.dumps({"type": "response.create", "response": {"conversation": "none", "instructions": full}}))
                pcm, said = bytearray(), ""
                while True:
                    ev = json.loads(await ws.recv())
                    t = ev.get("type")
                    if t == "response.output_audio.delta":
                        pcm += base64.b64decode(ev["delta"])
                    elif t == "response.output_audio_transcript.delta":
                        said += ev.get("delta", "")
                    elif t == "error":
                        raise RuntimeError(f"{voice} {variant} {sid}: {ev.get('error', {}).get('message')}")
                    elif t == "response.done":
                        c = jarvis.cost(jarvis.usage_from_event(ev["response"].get("usage") or {}))
                        spent.append(c)
                        cost += c
                        break
                if words(said) == words(text):
                    break
            name = f"{rnd}-{voice}-{variant}-{sid}.wav"
            with wave.open(str(OUT / name), "wb") as w:
                w.setnchannels(1)
                w.setsampwidth(2)
                w.setframerate(24000)
                w.writeframes(bytes(pcm))
            out.append({"round": rnd, "voice": voice, "variant": variant, "speed": output.get("speed", 1.0),
                        "model": s.JARVIS_MODEL, "script": sid, "title": title, "text": text, "said": said.strip(),
                        "verbatim": words(said) == words(text), "tries": attempt, "seconds": round(len(pcm) / 48000, 2),
                        "cost_usd": round(cost, 5), "file": name})
    return out


def load() -> list[dict]:
    p = OUT / "clips.json"
    return json.loads(p.read_text()) if p.exists() else []


def page(clips: list[dict]) -> str:
    metrics = json.loads((OUT / "metrics.json").read_text()) if (OUT / "metrics.json").exists() else {}
    for c in clips:
        c["m"] = metrics.get(c["file"])
    data = json.dumps({"clips": clips, "scripts": {k: v[0] for k, v in SCRIPTS.items()},
                       "delivery": DELIVERY, "speeds": SPEEDS}, ensure_ascii=False)
    total = sum(c["cost_usd"] for c in clips)
    return PAGE.replace("__DATA__", data.replace("</", "<\\/")).replace("__TOTAL__", f"{total:.2f}").replace("__N__", str(len(clips)))


PAGE = """<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Jarvis voice audition</title>
<style>
:root{--bg:#101114;--panel:#1a1c21;--line:#2a2d34;--text:#e9e9ec;--dim:#9a9ca5;--accent:#e0a45a;--good:#6cc08b}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--text);font:15px/1.5 system-ui,sans-serif}
main{max-width:1240px;margin:0 auto;padding:24px 16px 80px}h1{margin:0 0 4px;font-size:24px}
.dim{color:var(--dim)}.bar{display:flex;flex-wrap:wrap;gap:10px;align-items:center;margin:16px 0}
button,select{background:var(--panel);color:var(--text);border:1px solid var(--line);border-radius:8px;padding:7px 12px;font:inherit;cursor:pointer}
button.on{border-color:var(--accent);color:var(--accent)}
.voice{background:var(--panel);border:1px solid var(--line);border-radius:12px;padding:14px;margin:14px 0}
.voice.pick{border-color:var(--good)}.head{display:flex;flex-wrap:wrap;gap:12px;align-items:baseline}
.head h2{margin:0;font-size:19px}.clips{display:grid;grid-template-columns:repeat(auto-fill,minmax(250px,1fr));gap:10px;margin-top:10px}
.clip{border:1px solid var(--line);border-radius:8px;padding:8px}.clip b{font-size:13px}audio{width:100%;height:34px;margin:4px 0}
.said{font-size:12px;color:var(--dim)}.warn{color:var(--accent);font-size:12px}.m{font-size:12px;color:var(--dim)}
table{border-collapse:collapse;margin-top:10px;font-size:13px}td{padding:2px 8px 2px 0}
td input{width:56px;accent-color:var(--accent)}.total{font-weight:600}
details{margin-top:8px}pre{white-space:pre-wrap;font-size:12px;color:var(--dim)}
textarea{width:100%;height:120px;background:var(--panel);color:var(--text);border:1px solid var(--line);border-radius:8px}
</style>
<main>
<h1>Jarvis voice audition</h1>
<p class="dim">__N__ clips, $__TOTAL__ in all. Every clip in a round reads the same words with the same instructions,
so only the voice (round 1) or the instructions (round 2) change. Score each voice from 1 to 5 on the ten criteria;
blind mode hides the names until you reveal them. Scores stay in this browser; "Copy my results" gives a text to send.</p>
<p class="dim"><b>Measured:</b> pitch is the median of the voice's fundamental frequency (lower is deeper; a typical
adult male speaks at 85 to 155 Hz); range is how much it moves (in semitones: more is livelier intonation); pace is
words a second (about 2.3 to 2.7 is calm conversation).</p>
<div class="bar">
 <label>Round <select id="round"></select></label>
 <label>Instructions <select id="variant"></select></label>
 <label>Line <select id="line"></select></label>
 <button id="blind">Blind mode</button>
 <button id="copy">Copy my results</button>
</div>
<div id="list"></div>
<details><summary>The instructions used</summary><pre id="instr"></pre></details>
<textarea id="out" hidden></textarea>
</main>
<script>
const D = __DATA__;
const CRITERIA = ["Maturity","Natural depth","Resonance","British pronunciation","Masculine character","Smoothness","Clarity","Naturalness","Cinematic presence","Long conversations"];
const KEY = "jarvis-audition-scores";
let scores = {}; try { scores = JSON.parse(localStorage.getItem(KEY) || "{}"); } catch (e) {}
let blind = true;
const save = () => { try { localStorage.setItem(KEY, JSON.stringify(scores)); } catch (e) {} };
const rounds = [...new Set(D.clips.map(c => c.round))];
const roundSel = document.getElementById("round"), varSel = document.getElementById("variant"), lineSel = document.getElementById("line");
const lines = [...new Set(D.clips.map(c => c.script))].sort();
lineSel.innerHTML = `<option value="all">all lines</option>` + lines.map(l => `<option value="${l}" ${l === "J" ? "selected" : ""}>${l}. ${D.scripts[l]}</option>`).join("");
lineSel.onchange = () => render();
roundSel.innerHTML = rounds.map(r => `<option>${r}</option>`).join("");
function variants() { return [...new Set(D.clips.filter(c => c.round === roundSel.value).map(c => c.variant))]; }
function fillVariants() { varSel.innerHTML = ["all", ...variants()].map(v => `<option>${v}</option>`).join(""); }
const order = {}; // a stable shuffled number per voice for blind mode
[...new Set(D.clips.map(c => c.voice))].sort(() => Math.random() - .5).forEach((v, i) => order[v] = i + 1);
const esc = s => String(s).replace(/[&<>"]/g, ch => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[ch]));
function avg(list, f) { const xs = list.map(c => c.m && c.m[f]).filter(x => x != null); return xs.length ? xs.reduce((a, b) => a + b, 0) / xs.length : null; }
function render() {
  const r = roundSel.value, vsel = varSel.value;
  const groups = {};
  const line = lineSel.value;
  D.clips.filter(c => c.round === r && (vsel === "all" || c.variant === vsel) && (line === "all" || c.script === line)).forEach(c => {
    const k = c.voice + "|" + c.variant; (groups[k] = groups[k] || []).push(c); });
  const keys = Object.keys(groups).sort((a, b) => blind ? order[a.split("|")[0]] - order[b.split("|")[0]] : a.localeCompare(b));
  document.getElementById("list").innerHTML = keys.map(k => {
    const [voice, variant] = k.split("|"), cs = groups[k], sk = r + "|" + k, sc = scores[sk] || {};
    const name = blind ? `Voice ${order[voice]}` : voice;
    const total = CRITERIA.reduce((a, c) => a + (+sc[c] || 0), 0);
    const p = avg(cs, "pitch_hz"), rg = avg(cs, "range_st"), wps = avg(cs, "words_per_s");
    return `<section class="voice ${sc.pick ? "pick" : ""}" data-k="${esc(sk)}">
      <div class="head"><h2>${esc(name)}</h2><span class="dim">${esc(variant)}${cs[0].speed !== 1 ? ", speed " + cs[0].speed : ""}</span>
      <span class="m">${p ? `pitch ${p.toFixed(0)} Hz, range ${rg.toFixed(1)} st, pace ${wps.toFixed(2)} w/s` : ""}</span>
      <span class="total">score ${total} / 50</span>
      <label><input type="checkbox" data-pick ${sc.pick ? "checked" : ""}> my pick</label></div>
      <div class="clips">${cs.sort((a, b) => a.script.localeCompare(b.script)).map(c => `<div class="clip">
        <b>${c.script}. ${esc(c.title)}</b> <span class="dim">${c.seconds} s</span>
        <audio controls preload="none" src="${esc(c.file)}"></audio>
        ${c.verbatim ? "" : `<div class="warn">Did not read it word for word: "${esc(c.said)}"</div>`}
        ${c.m ? `<div class="m">${c.m.pitch_hz} Hz, ${c.m.range_st} st, ${c.m.words_per_s} w/s</div>` : ""}</div>`).join("")}</div>
      <table>${CRITERIA.map(cr => `<tr><td>${cr}</td><td><input type="range" min="0" max="5" step="1" value="${+sc[cr] || 0}" data-c="${esc(cr)}"></td><td>${+sc[cr] || "-"}</td></tr>`).join("")}</table>
    </section>`; }).join("") || `<p class="dim">No clips in this round yet.</p>`;
  document.getElementById("instr").textContent = Object.entries(D.delivery).map(([k, v]) => `[${k}]${D.speeds[k] ? " speed " + D.speeds[k] : ""}\\n${v || "(none: the raw voice)"}`).join("\\n\\n");
}
document.getElementById("list").addEventListener("input", e => {
  const sec = e.target.closest(".voice"); if (!sec) return; const k = sec.dataset.k; scores[k] = scores[k] || {};
  if (e.target.dataset.c) scores[k][e.target.dataset.c] = +e.target.value;
  if (e.target.hasAttribute("data-pick")) scores[k].pick = e.target.checked;
  save(); render(); });
document.getElementById("blind").onclick = e => { blind = !blind; e.target.classList.toggle("on", blind); e.target.textContent = blind ? "Blind mode (reveal names)" : "Blind mode off"; render(); };
document.getElementById("copy").onclick = () => {
  const lines = Object.entries(scores).map(([k, s]) => { const t = CRITERIA.reduce((a, c) => a + (+s[c] || 0), 0);
    return `${k.replace(/\\|/g, " / ")}: ${t}/50${s.pick ? " (PICK)" : ""} ` + CRITERIA.map(c => `${c} ${s[c] || 0}`).join(", "); });
  const out = document.getElementById("out"); out.hidden = false; out.value = lines.join("\\n") || "No scores yet.";
  out.select(); try { navigator.clipboard.writeText(out.value); } catch (e) {} };
roundSel.onchange = () => { fillVariants(); render(); }; varSel.onchange = render;
document.getElementById("blind").classList.add("on"); document.getElementById("blind").textContent = "Blind mode (reveal names)";
fillVariants(); render();
</script></html>"""


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("round", choices=["voices", "delivery", "page"])
    ap.add_argument("voices", nargs="*")
    ap.add_argument("--max-usd", type=float, default=1.50)
    ap.add_argument("--variants", default="plain,accent,cinematic-slow")
    ap.add_argument("--scripts", default=CORE, help="which lines, e.g. ABCDEF or J")
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    clips = load()
    if a.round != "page":
        voices = a.voices or VOICES
        bad = [v for v in voices if v not in VOICES]
        if bad:
            raise SystemExit(f"not a documented voice: {bad}")
        jobs = [(v, "cinematic") for v in voices] if a.round == "voices" else \
            [(v, var) for v in voices for var in a.variants.split(",")]
        spent: list[float] = []
        sem = asyncio.Semaphore(4)

        async def one(v: str, var: str) -> list[dict]:
            async with sem:
                try:
                    return await session(v, var, a.round, spent, a.max_usd, a.scripts)
                except Exception as e:  # one failing voice must not lose the others
                    print(f"{v} {var}: failed: {e}")
                    return []

        new = [c for g in await asyncio.gather(*(one(v, var) for v, var in jobs)) for c in g]
        done = {c["file"] for c in new}
        clips = [c for c in clips if c["file"] not in done] + new
        (OUT / "clips.json").write_text(json.dumps(clips, indent=1, ensure_ascii=False))
        for c in new:
            flag = "" if c["verbatim"] else "  NOT VERBATIM: " + c["said"][:80]
            print(f"{c['voice']:8} {c['variant']:15} {c['script']} {c['seconds']:5} s ${c['cost_usd']:.4f}{flag}")
        print(f"{len(new)} clips, ${sum(spent):.3f} this run")
    (OUT / "index.html").write_text(page(clips))
    print(f"page: {OUT / 'index.html'}")


if __name__ == "__main__":
    asyncio.run(main())

// A real conversation with the live Jarvis (specs/jarvis.md: OpenAI understands, Fish Audio speaks). Chrome's fake
// microphone plays two spoken questions (the second one over his answer, a barge-in); the run records what the learner
// sees (the states, his captions, their own words) and what the server stored (turns, seconds, cost, interruptions).
// Dev only (backend :8000, Vite :5173 or :5174), never the live site. Costs a fraction of a cent (OpenAI text and
// speech recognition; Fish Audio's free model).
//
//   node scripts/jarvis-fish-check.mjs [base-url] [seconds]
import { chromium } from "playwright";
import { execFileSync } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";

const BASE = process.argv[2] || "http://localhost:5173";
const SECONDS = Number(process.argv[3] || 45);
if (/gauravships|telusko\.com|:8100|:8180/.test(BASE)) throw new Error("never against the live site");
const BACKEND = new URL("../../backend/", import.meta.url).pathname;
const dir = fs.mkdtempSync(path.join(os.tmpdir(), "jarvis-fish-"));
const q1 = path.join(dir, "q1.wav"), q2 = path.join(dir, "q2.wav"), mic = path.join(dir, "mic.wav");
// Q1 and Q2 change what the learner says (for example Q1="Open the FastAPI lab." Q2="Which lab am I in now?").
execFileSync("espeak-ng", ["-v", "en-gb", "-s", "150", "-w", q1, process.env.Q1 || "I am good, thanks. What is a for loop? Explain it in detail please."]);
execFileSync("espeak-ng", ["-v", "en-gb", "-s", "150", "-w", q2, process.env.Q2 || "Wait, stop. Just say yes or no."]);
// QUIET=1: the learner speaks at a normal laptop-microphone level (about -45 dBFS), not loudly.
const QUIET = process.env.QUIET === "1";
// NOISE=1: over his answer comes a creak-like noise and a quick "okay" (he must go on), then a real interruption.
const NOISE = process.env.NOISE === "1";
const creak = path.join(dir, "creak.wav"), okay = path.join(dir, "okay.wav");
if (NOISE) {
  execFileSync("ffmpeg", ["-y", "-loglevel", "error", "-f", "lavfi", "-t", "0.35", "-i", "anoisesrc=color=pink:amplitude=0.8:r=48000,bandpass=f=1400:w=1400", "-ac", "1", creak]);
  execFileSync("espeak-ng", ["-v", "en-gb", "-s", "170", "-w", okay, "Okay."]);
}
// Silence while he greets, question one, silence (his long answer starts), question two over it, silence.
if (NOISE) execFileSync("ffmpeg", ["-y", "-loglevel", "error",
  "-f", "lavfi", "-t", "12", "-i", "anullsrc=r=48000:cl=mono", "-i", q1,
  "-f", "lavfi", "-t", "6", "-i", "anullsrc=r=48000:cl=mono", "-i", creak,
  "-f", "lavfi", "-t", "4", "-i", "anullsrc=r=48000:cl=mono", "-i", okay,
  "-f", "lavfi", "-t", "4", "-i", "anullsrc=r=48000:cl=mono", "-i", q2,
  "-f", "lavfi", "-t", String(SECONDS), "-i", "anullsrc=r=48000:cl=mono",
  "-filter_complex", "[1:a]aresample=48000[a];[3:a]aresample=48000[c];[5:a]aresample=48000[o];[7:a]aresample=48000[b];[0:a][a][2:a][c][4:a][o][6:a][b][8:a]concat=n=9:v=0:a=1",
  "-ar", "48000", "-ac", "1", "-c:a", "pcm_s16le", mic]);
else execFileSync("ffmpeg", ["-y", "-loglevel", "error",
  "-f", "lavfi", "-t", "12", "-i", "anullsrc=r=48000:cl=mono", "-i", q1,
  "-f", "lavfi", "-t", "9", "-i", "anullsrc=r=48000:cl=mono", "-i", q2,
  "-f", "lavfi", "-t", String(SECONDS), "-i", "anullsrc=r=48000:cl=mono",
  "-filter_complex", `[1:a]aresample=48000${QUIET ? ",volume=-26dB" : ""}[a];[3:a]aresample=48000${QUIET ? ",volume=-26dB" : ""}[b];[0:a][a][2:a][b][4:a]concat=n=5:v=0:a=1`,
  "-ar", "48000", "-ac", "1", "-c:a", "pcm_s16le", mic]);
const py = (code) => execFileSync(path.join(BACKEND, ".venv/bin/python"), ["-c", code], { cwd: BACKEND }).toString().trim();

const browser = await chromium.launch({
  channel: "chrome",
  args: ["--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream", `--use-file-for-fake-audio-capture=${mic}`,
    "--autoplay-policy=no-user-gesture-required"],
});
const page = await browser.newPage({ baseURL: BASE });
const errors = [];
page.on("pageerror", (e) => errors.push(e.message));
const wsEvents = []; // what the server told the browser about sounds over his voice
page.on("websocket", (sock) => sock.on("framereceived", ({ payload }) => {
  if (typeof payload !== "string") return;
  try {
    const ev = JSON.parse(payload);
    if (["duck", "unduck", "barge_in", "heard", "heard_none", "transcript", "turn_start", "turn_end", "unclear"].includes(ev.type))
      wsEvents.push(`${((Date.now() - t0) / 1000).toFixed(1)} ${ev.type}${ev.text ? " " + JSON.stringify(ev.text) : ""}${ev.turn ? " #" + ev.turn : ""}`);
  } catch { /* not JSON */ }
}));
let t0 = Date.now();
const username = `jlcheck${Math.floor(Math.random() * 1e9)}`;
const { token, user } = await (await page.request.post("/api/auth/signup", { data: { username, password: "secret123" } })).json();
await page.request.post("/api/onboarding/skip", { headers: { Authorization: `Bearer ${token}` } });
py(`from sqlmodel import Session\nfrom app.db import engine\nfrom app.models import User\nfrom app import engagement\nwith Session(engine) as s:\n u=s.get(User, ${user.id}); u.plan='pro'; u.lab_limit=0; s.add(u)\n p=engagement.get_profile(s, ${user.id}); p.display_name='Meera Joshi'; s.add(p); s.commit()`);
await page.goto("/login");
await page.evaluate((t) => { localStorage.setItem("labbox.token", t); localStorage.setItem("labbox.mode", "action"); }, token);
t0 = Date.now();
// OPENER=1: no login greeting; the learner opens Jarvis from his orb, and he must speak first.
const OPENER = process.env.OPENER === "1";
if (OPENER) await page.request.put("/api/jarvis/live/preferences", { headers: { Authorization: `Bearer ${token}` }, data: { proactive: false } });
await page.goto("/labs");
await page.locator(".jl").waitFor({ timeout: 15000 });
if (OPENER) await page.locator(".jl-orb").click();
else await page.mouse.click(5, 5); // the learner's first click anywhere: sound and the microphone may start
const shot = process.env.SHOT;

const timeline = [];
let last = "";
const until = Date.now() + SECONDS * 1000;
while (Date.now() < until) {
  const s = await page.evaluate(() => {
    const jv = document.querySelector(".jl");
    const last = (sel) => [...(jv?.querySelectorAll(sel) || [])].pop()?.textContent || "";
    return { state: jv?.getAttribute("data-state") || "-", caption: last(".jl-jarvis").replace(/^Jarvis/, ""),
      you: last(".jl-you").replace(/^You/, ""), mic: jv?.querySelector(".jl-mic")?.textContent || "" };
  }).catch(() => null);
  if (s) {
    const key = `${s.state}|${s.you}|${s.mic}`;
    if (key !== last) { timeline.push({ t: ((Date.now() - t0) / 1000).toFixed(1), ...s }); last = key; }
    if (s.caption && timeline.length && timeline[timeline.length - 1].caption !== s.caption) timeline[timeline.length - 1].caption = s.caption;
  }
  await page.waitForTimeout(200);
  if (shot && Date.now() - t0 > 20000 && !fs.existsSync(shot)) await page.screenshot({ path: shot });
}
await page.getByRole("button", { name: "End" }).click().catch(() => {});
await page.waitForTimeout(6000); // memory extraction runs after the conversation
for (const e of timeline) console.log(`${e.t.padStart(5)} s  ${e.state.padEnd(12)} ${e.mic.padEnd(8)} ${e.you ? "| " + e.you.slice(0, 60) : ""}${e.caption && e.state !== "listening" ? "  >> " + e.caption.slice(0, 90) : ""}`);
console.log(py(`from sqlmodel import Session, select\nfrom app.db import engine\nfrom app.models import JarvisTurn, JarvisSession, JarvisMemory, JarvisInitiation\nwith Session(engine) as s:\n for t in s.exec(select(JarvisTurn).where(JarvisTurn.user_id == ${user.id}).order_by(JarvisTurn.id)).all():\n  print(f"turn {t.role:6} {t.audio_seconds:5.1f}s tts={t.tts_bytes:4} cost={t.cost_usd:.5f} interrupted={t.interrupted} {t.text[:80]!r}")\n js=s.exec(select(JarvisSession).where(JarvisSession.user_id == ${user.id})).all()\n print('sessions', [(j.kind, round(j.cost_usd,5), j.seconds, j.ended_at is not None) for j in js])\n print('greetings', len(s.exec(select(JarvisInitiation).where(JarvisInitiation.user_id == ${user.id})).all()))\n print('memory', [m.text for m in s.exec(select(JarvisMemory).where(JarvisMemory.user_id == ${user.id})).all()])`));
console.log("events:\n  " + wsEvents.join("\n  "));
console.log("page errors:", errors, "| test account id:", user.id);
await browser.close();

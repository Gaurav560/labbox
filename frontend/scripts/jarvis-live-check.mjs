// A real conversation with Jarvis (specs/jarvis-realtime.md, Phase D): Chrome's fake microphone plays a spoken
// question (espeak-ng), the page talks to OpenAI's realtime model, and the run records what the learner would see
// (the states, his captions, their own words) and what the server recorded (voice, usage source, cost, end reason).
// Paid: about a cent per 30 seconds. Dev only (backend :8000, Vite :5173 or :5174), never the live site.
//
//   node scripts/jarvis-live-check.mjs [base-url] [seconds]
import { chromium } from "playwright";
import { execFileSync } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";

const BASE = process.argv[2] || "http://localhost:5173";
const SECONDS = Number(process.argv[3] || 40);
if (/gauravships|telusko\.com|:8100|:8180/.test(BASE)) throw new Error("never against the live site");
const BACKEND = new URL("../../backend/", import.meta.url).pathname;
const dir = fs.mkdtempSync(path.join(os.tmpdir(), "jarvis-check-"));
const speech = path.join(dir, "q.wav"), mic = path.join(dir, "mic.wav");

// The question starts 4.5 s in, while he is still greeting (a real interruption), then silence for his answer.
execFileSync("espeak-ng", ["-v", "en-gb", "-s", "150", "-w", speech, "Sorry to interrupt. What is a for loop, in one sentence?"]);
const speech2 = path.join(dir, "q2.wav");
execFileSync("espeak-ng", ["-v", "en-gb", "-s", "150", "-w", speech2, "Wait, stop. Just say yes or no."]);
// ...and a second one about 7 s later, in the middle of his answer (a barge-in).
execFileSync("ffmpeg", ["-y", "-loglevel", "error", "-f", "lavfi", "-t", "4.5", "-i", "anullsrc=r=48000:cl=mono", "-i", speech,
  "-f", "lavfi", "-t", "7", "-i", "anullsrc=r=48000:cl=mono", "-i", speech2,
  "-f", "lavfi", "-t", String(SECONDS), "-i", "anullsrc=r=48000:cl=mono",
  "-filter_complex", "[1:a]aresample=48000[s];[3:a]aresample=48000[t];[0:a][s][2:a][t][4:a]concat=n=5:v=0:a=1",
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
// Keep the call's own events (errors, the memory note, transcription results) for the report.
await page.addInitScript(() => {
  window.__jv = [];
  const orig = RTCPeerConnection.prototype.createDataChannel;
  RTCPeerConnection.prototype.createDataChannel = function (...a) {
    const ch = orig.apply(this, a);
    ch.addEventListener("message", (m) => {
      try {
        const ev = JSON.parse(m.data);
        if (/error|transcription\.(completed|failed)|response\.done/.test(ev.type)) window.__jv.push(ev);
      } catch { /* not ours */ }
    });
    return ch;
  };
});
const username = `jvcheck${Math.floor(Math.random() * 1e9)}`;
const r = await page.request.post("/api/auth/signup", { data: { username, password: "secret123" } });
const { token, user } = await r.json();
await page.request.post("/api/onboarding/skip", { headers: { Authorization: `Bearer ${token}` } });
py(`from sqlmodel import Session\nfrom app.db import engine\nfrom app.models import User\nwith Session(engine) as s:\n u=s.get(User, ${user.id}); u.plan='pro'; s.add(u); s.commit()`);
await page.goto("/login");
await page.evaluate((t) => { localStorage.setItem("labbox.token", t); localStorage.setItem("labbox.mode", "action"); }, token);
await page.goto("/labs");

const timeline = [];
const t0 = Date.now();
let last = "";
const sample = async () => {
  const snap = await page.evaluate(() => {
    const jv = document.querySelector(".jv");
    const el = jv?.querySelector("audio");
    return {
      state: jv?.getAttribute("data-state") || "-",
      caption: jv?.querySelector(".jv-caption")?.textContent || "",
      you: jv?.querySelector(".jv-you")?.textContent || "",
      mic: jv?.querySelector(".jv-mic")?.textContent || "",
      muted: el ? el.muted : null,
    };
  }).catch(() => null);
  if (!snap) return;
  const key = `${snap.state}|${snap.you}|${snap.mic}`;
  if (key !== last) { timeline.push({ t: ((Date.now() - t0) / 1000).toFixed(1), ...snap }); last = key; }
};

// Start talking: the welcome's button, or the orb's panel; the first time, "What Jarvis can see".
const talk = page.locator(".jv-panel").getByRole("button", { name: /Talk to Jarvis|Start talking/ }).first();
if (!(await talk.waitFor({ state: "visible", timeout: 6000 }).then(() => true).catch(() => false))) await page.locator(".jv-orb").click();
await talk.click();
const gotIt = page.getByRole("button", { name: "Got it, start talking" });
if (await gotIt.waitFor({ state: "visible", timeout: 3000 }).then(() => true).catch(() => false)) await gotIt.click();
await page.waitForTimeout(1500);
console.log("panel after start:", (await page.locator(".jv-panel").textContent().catch(() => "")).slice(0, 300));
const until = Date.now() + SECONDS * 1000;
while (Date.now() < until) { await sample(); await page.waitForTimeout(250); }
const processed = await page.evaluate(() => document.querySelector(".jv audio")?.muted);
await page.getByRole("button", { name: "End" }).click().catch(() => {});
await page.waitForTimeout(9000); // his memory note, then the final heartbeat
const evs = await page.evaluate(() => window.__jv || []).catch(() => []);
for (const ev of evs) {
  if (ev.type === "error") console.log("call error:", JSON.stringify(ev.error).slice(0, 200));
  else if (ev.type.includes("transcription")) console.log("transcription event:", ev.type, JSON.stringify(ev.usage || null));
  else if (ev.response?.metadata?.topic === "memory") console.log("memory reply:", ev.response.status, JSON.stringify(ev.response.status_details || null).slice(0, 200), JSON.stringify(ev.response.output).slice(0, 300));
  else if (ev.response?.status === "cancelled") console.log("a reply was cut short (interrupted):", ev.response.id);
}
for (const e of timeline) console.log(`${e.t.padStart(5)} s  ${e.state.padEnd(13)} ${e.mic.padEnd(8)} ${e.you ? "| " + e.you.slice(0, 70) : ""}`);
const captions = [...new Set(timeline.map((e) => e.caption).filter(Boolean))];
console.log("his captions:", captions.slice(-4));
console.log("voice processed in the browser (audio element muted, chain playing):", processed);
console.log(py(`from sqlmodel import Session, select\nfrom app.db import engine\nfrom app.models import JarvisSession\nwith Session(engine) as s:\n for j in s.exec(select(JarvisSession).where(JarvisSession.user_id == ${user.id})).all():\n  print(dict(model=j.model, voice=j.voice, seconds=j.seconds, usage_source=j.usage_source, cost_usd=round(j.cost_usd, 4), replies=len([x for x in j.response_ids.split(',') if x and not x.startswith('t:')]), transcriptions=len([x for x in j.response_ids.split(',') if x.startswith('t:')]), end_reason=j.end_reason, summary=j.summary))`));
console.log("page errors:", errors);
console.log("test account id:", user.id);
await browser.close();

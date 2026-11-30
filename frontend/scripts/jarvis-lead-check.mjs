// Jarvis leads: a real conversation where the learner never starts it (owner, 29 November: "I want Jarvis to lead").
// A Pro test account opens a lab; after the first click he connects by himself; the run opens chapter 2 (he should
// introduce it unprompted), then does nothing (he should check in when they seem stuck). Chrome's fake microphone plays
// silence. Prints what he said and when. Dev only (backend :8000 started with short timings, e.g. JARVIS_STUCK_SECONDS=20
// JARVIS_MOMENT_GAP=5, and the test voice), never the live site. Costs a fraction of a cent.
//
//   node scripts/jarvis-lead-check.mjs [base-url] [seconds]
import { chromium } from "playwright";
import { execFileSync } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";

const BASE = process.argv[2] || "http://localhost:5173";
const SECONDS = Number(process.argv[3] || 80);
if (/gauravships|telusko\.com|:8100|:8180/.test(BASE)) throw new Error("never against the live site");
const BACKEND = new URL("../../backend/", import.meta.url).pathname;
const dir = fs.mkdtempSync(path.join(os.tmpdir(), "jarvis-lead-"));
const mic = path.join(dir, "silence.wav");
execFileSync("ffmpeg", ["-y", "-loglevel", "error", "-f", "lavfi", "-t", String(SECONDS + 30), "-i", "anullsrc=r=48000:cl=mono", "-c:a", "pcm_s16le", mic]);
const py = (code) => execFileSync(path.join(BACKEND, ".venv/bin/python"), ["-c", code], { cwd: BACKEND }).toString().trim();

const browser = await chromium.launch({ channel: "chrome", args: ["--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream",
  `--use-file-for-fake-audio-capture=${mic}`, "--autoplay-policy=no-user-gesture-required"] });
const page = await browser.newPage({ baseURL: BASE, viewport: { width: 1400, height: 860 } });
const errors = [];
page.on("pageerror", (e) => errors.push(e.message));
const t0 = Date.now();
const said = [];
page.on("websocket", (sock) => sock.on("framereceived", ({ payload }) => {
  if (typeof payload !== "string") return;
  try {
    const ev = JSON.parse(payload);
    const t = ((Date.now() - t0) / 1000).toFixed(1);
    if (ev.type === "turn_start") said.push(`${t} s  he starts (${ev.turn_id.startsWith("i-") ? "unprompted" : ev.turn_id.startsWith("g-") ? "greeting" : "reply"})`);
    if (ev.type === "reply_text") said.push(`${t} s    "${ev.text}"${ev.points ? "  [laser " + JSON.stringify(ev.points) + "]" : ""}`);
    if (ev.type === "ready") said.push(`${t} s  connected`);
  } catch { /* not JSON */ }
}));
const username = `jlead${Math.floor(Math.random() * 1e9)}`;
const { token, user } = await (await page.request.post("/api/auth/signup", { data: { username, password: "secret123" } })).json();
await page.request.post("/api/onboarding/skip", { headers: { Authorization: `Bearer ${token}` } });
py(`from sqlmodel import Session\nfrom app.db import engine\nfrom app.models import User\nfrom app import engagement\nwith Session(engine) as s:\n u=s.get(User, ${user.id}); u.plan='pro'; u.lab_limit=0; s.add(u)\n p=engagement.get_profile(s, ${user.id}); p.display_name='Meera Joshi'; s.add(p); s.commit()`);
const headers = { Authorization: `Bearer ${token}` };
const lab = await (await page.request.get("/api/labs/python-basics", { headers })).json();
await page.goto("/login");
await page.evaluate((t) => { localStorage.setItem("labbox.token", t); localStorage.setItem("labbox.mode", JSON.stringify("action")); localStorage.setItem("labbox.editor", JSON.stringify("classic")); }, token);
await page.goto("/labs/python-basics");
await page.locator(".tab.active").waitFor({ timeout: 60_000 });
await page.mouse.click(700, 400); // the first click: sound and the microphone may start
await page.waitForTimeout(20_000); // the login greeting
said.push(`${((Date.now() - t0) / 1000).toFixed(1)} s  (the run opens chapter 2, then does nothing)`);
await page.evaluate((c) => (window).labboxOpen({ lab: "python-basics", chapter: c, step: null }), lab.chapters[1].id);
await page.waitForTimeout(SECONDS * 1000);
for (const line of said) console.log(line);
console.log(py(`from sqlmodel import Session, select\nfrom app.db import engine\nfrom app.models import JarvisSession\nwith Session(engine) as s:\n js=s.exec(select(JarvisSession).where(JarvisSession.user_id == ${user.id})).all()\n print('cost $', round(sum(j.cost_usd for j in js),4))`));
console.log("page errors:", errors, "| test account id:", user.id);
await browser.close();

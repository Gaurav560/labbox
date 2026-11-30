// Jarvis stays there (owner, 29 November: "I want Jarvis to lead"): the page connects by itself, comes back by itself when
// the backend restarts, ends after the idle time, and a click brings him back. Dev only: start the backend with
// JARVIS_IDLE_END_MINUTES=0.5 (and the test voice); this script restarts it once, with the same environment.
//
//   node scripts/jarvis-resilience-check.mjs [base-url]
import { chromium } from "playwright";
import { execFileSync } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";

const BASE = process.argv[2] || "http://localhost:5173";
if (/gauravships|telusko\.com|:8100|:8180/.test(BASE)) throw new Error("never against the live site");
const ROOT = new URL("../../", import.meta.url).pathname;
const dir = fs.mkdtempSync(path.join(os.tmpdir(), "jarvis-stay-"));
const mic = path.join(dir, "silence.wav");
execFileSync("ffmpeg", ["-y", "-loglevel", "error", "-f", "lavfi", "-t", "400", "-i", "anullsrc=r=48000:cl=mono", "-c:a", "pcm_s16le", mic]);
const py = (code) => execFileSync(path.join(ROOT, "backend/.venv/bin/python"), ["-c", code], { cwd: path.join(ROOT, "backend") }).toString().trim();
const browser = await chromium.launch({ channel: "chrome", args: ["--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream",
  `--use-file-for-fake-audio-capture=${mic}`, "--autoplay-policy=no-user-gesture-required"] });
const page = await browser.newPage({ baseURL: BASE });
const t0 = Date.now();
const log = [];
const at = () => ((Date.now() - t0) / 1000).toFixed(1);
let connected = 0, ended = 0;
page.on("websocket", (sock) => {
  if (!sock.url().includes("/jarvis/live/ws")) return;
  sock.on("framereceived", ({ payload }) => {
    if (typeof payload !== "string") return;
    try {
      const ev = JSON.parse(payload);
      if (ev.type === "ready") { connected += 1; log.push(`${at()} s  connected (#${connected})`); }
      if (ev.type === "ended") { ended += 1; log.push(`${at()} s  ended (${ev.reason})`); }
    } catch { /* not JSON */ }
  });
  sock.on("close", () => log.push(`${at()} s  connection closed`));
});
const waitFor = async (cond, secs) => { for (let i = 0; i < secs * 4 && !cond(); i++) await page.waitForTimeout(250); return cond(); };
const { token, user } = await (await page.request.post("/api/auth/signup", { data: { username: `jstay${Math.floor(Math.random() * 1e9)}`, password: "secret123" } })).json();
await page.request.post("/api/onboarding/skip", { headers: { Authorization: `Bearer ${token}` } });
py(`from sqlmodel import Session\nfrom app.db import engine\nfrom app.models import User\nwith Session(engine) as s:\n u=s.get(User, ${user.id}); u.plan='pro'; s.add(u); s.commit()`);
await page.request.put("/api/jarvis/live/preferences", { headers: { Authorization: `Bearer ${token}` }, data: { proactive: false, chattiness: "normal" } });
await page.goto("/login");
await page.evaluate((t) => localStorage.setItem("labbox.token", t), token);
await page.goto("/labs");
const results = {};
results.connects_by_itself = await waitFor(() => connected >= 1, 20); // no orb clicked
await page.mouse.click(5, 5);
log.push(`${at()} s  (restarting the backend)`);
execFileSync(path.join(ROOT, "scripts/restart_backend.sh"), { env: process.env, stdio: "ignore" });
results.comes_back_after_restart = await waitFor(() => connected >= 2, 120);
log.push(`${at()} s  (doing nothing until the idle end)`);
results.ends_when_idle = await waitFor(() => ended >= 1, 120);
await page.waitForTimeout(1500);
await page.mouse.click(300, 300); // a click wakes him
results.a_click_brings_him_back = await waitFor(() => connected >= 3, 30);
for (const l of log) console.log(l);
console.log(JSON.stringify(results), "| test account id:", user.id);
await browser.close();

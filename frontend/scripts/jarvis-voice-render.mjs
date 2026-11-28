// Renders audition clips through Jarvis's browser voice chain (src/components/jarvisVoice.ts) in Chrome, offline, so
// the app's processing can be compared with the audition's ffmpeg mixes (tools/jarvis_voice_fx.py).
// Needs the Vite dev server on :5173.   node scripts/jarvis-voice-render.mjs [voice ...]
import { chromium } from "playwright";
import fs from "node:fs";

const AUD = new URL("../../.authoring-scratch/jarvis-audition/", import.meta.url).pathname;
const voices = process.argv.slice(2).length ? process.argv.slice(2) : ["verse", "echo", "ash"];

function readWav(p) {
  const data = fs.readFileSync(p).subarray(44);
  const f = new Float32Array(data.length / 2);
  for (let i = 0; i < f.length; i++) f[i] = data.readInt16LE(i * 2) / 32768;
  return f;
}
function writeWav(p, f, rate) {
  const b = Buffer.alloc(44 + f.length * 2);
  b.write("RIFF", 0); b.writeUInt32LE(36 + f.length * 2, 4); b.write("WAVEfmt ", 8); b.writeUInt32LE(16, 16);
  b.writeUInt16LE(1, 20); b.writeUInt16LE(1, 22); b.writeUInt32LE(rate, 24); b.writeUInt32LE(rate * 2, 28);
  b.writeUInt16LE(2, 32); b.writeUInt16LE(16, 34); b.write("data", 36); b.writeUInt32LE(f.length * 2, 40);
  for (let i = 0; i < f.length; i++) b.writeInt16LE(Math.max(-32768, Math.min(32767, Math.round(f[i] * 32767))), 44 + i * 2);
  fs.writeFileSync(p, b);
}

const browser = await chromium.launch({ channel: "chrome" });
const page = await browser.newPage();
const errors = [];
page.on("pageerror", (e) => errors.push(e.message));
await page.goto("http://localhost:5173/");
for (const voice of voices) {
  for (const fx of ["cinematic", "ai-system"]) {
    const src = readWav(`${AUD}voices-${voice}-cinematic-J.wav`);
    const out = await page.evaluate(async ({ s, fx }) => {
      const m = await import("/src/components/jarvisVoice.ts");
      return Array.from(await m.renderOffline(new Float32Array(s), 24000, fx));
    }, { s: Array.from(src), fx });
    writeWav(`${AUD}fx/${voice}-J-browser-${fx}.wav`, Float32Array.from(out), 24000);
    console.log(`${voice} ${fx}: ${(out.length / 24000).toFixed(1)} s`);
  }
}
await browser.close();
if (errors.length) { console.error(errors); process.exit(1); }

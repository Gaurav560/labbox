/*
 * Jarvis's laser (owner, 29 November: "when Jarvis talks, a laser should point out which topic or line he is
 * discussing ... a disappearing laser like Excalidraw's"). A glowing red stroke sweeps from where the last one ended
 * (or from Jarvis in the corner) to the target, underlines a line or a sentence, circles a button or a panel, and its
 * tail fades as it goes, gone about a second after it stops. Drawn on one canvas over the page that ignores the mouse.
 * With "reduce motion" on, a short steady highlight instead. The target comes from jarvisScreen.findTarget.
 */
import { findTarget, type PointTarget } from "./jarvisScreen";

const FADE = 750; // ms a point of the trail stays visible
const SPEED = 1.9; // px per ms on the way to the target
type P = { x: number; y: number; t: number };

let canvas: HTMLCanvasElement | null = null;
let trail: P[] = [];
let raf = 0;
let last: { x: number; y: number } | null = null;

function ensureCanvas(): HTMLCanvasElement {
  if (canvas && document.body.contains(canvas)) return canvas;
  canvas = document.createElement("canvas");
  canvas.className = "jarvis-laser";
  canvas.setAttribute("aria-hidden", "true");
  document.body.appendChild(canvas);
  return canvas;
}

function start(): { x: number; y: number } {
  if (last) return last;
  const orb = document.querySelector(".jl-orb")?.getBoundingClientRect();
  return orb ? { x: orb.left + orb.width / 2, y: orb.top + orb.height / 2 } : { x: window.innerWidth - 40, y: window.innerHeight - 40 };
}

/** The path: a gentle curve to the target, then an underline (lines, sentences) or a loop around it (parts of the page). */
function path(from: { x: number; y: number }, r: DOMRect, loop: boolean, now: number): P[] {
  const pts: P[] = [];
  const to = loop ? { x: r.left - 10, y: r.top + r.height / 2 } : { x: r.left - 4, y: r.bottom + 3 };
  const dist = Math.hypot(to.x - from.x, to.y - from.y);
  const travel = Math.min(650, Math.max(220, dist / SPEED));
  const bend = { x: (from.x + to.x) / 2 + (to.y - from.y) * 0.18, y: (from.y + to.y) / 2 - (to.x - from.x) * 0.18 };
  for (let i = 0; i <= 28; i++) {
    const s = i / 28, u = 1 - s;
    pts.push({ x: u * u * from.x + 2 * u * s * bend.x + s * s * to.x, y: u * u * from.y + 2 * u * s * bend.y + s * s * to.y, t: now + s * travel });
  }
  let t = now + travel;
  if (loop) { // once and a little more around it
    const cx = r.left + r.width / 2, cy = r.top + r.height / 2, rx = r.width / 2 + 12, ry = r.height / 2 + 9;
    for (let i = 0; i <= 48; i++) {
      const a = Math.PI + (i / 48) * Math.PI * 2.15;
      pts.push({ x: cx + Math.cos(a) * rx, y: cy + Math.sin(a) * ry, t: t + i * 11 });
    }
  } else { // an underline, with a slight hand-drawn wave
    const w = Math.max(30, r.width + 8);
    for (let i = 0; i <= 36; i++) {
      pts.push({ x: r.left - 4 + (i / 36) * w, y: r.bottom + 3 + Math.sin(i / 3) * 1.2, t: t + i * 14 });
    }
  }
  return pts;
}

function frame(): void {
  const c = ensureCanvas();
  const dpr = window.devicePixelRatio || 1;
  if (c.width !== Math.round(innerWidth * dpr) || c.height !== Math.round(innerHeight * dpr)) {
    c.width = Math.round(innerWidth * dpr);
    c.height = Math.round(innerHeight * dpr);
  }
  const g = c.getContext("2d")!;
  g.setTransform(dpr, 0, 0, dpr, 0, 0);
  g.clearRect(0, 0, innerWidth, innerHeight);
  const now = performance.now();
  const shown = trail.filter((p) => p.t <= now && now - p.t < FADE);
  g.lineCap = "round";
  g.lineJoin = "round";
  for (let i = 1; i < shown.length; i++) {
    const a = shown[i - 1], b = shown[i];
    if (b.t - a.t > 80) continue; // a gap between two strokes
    const life = 1 - (now - b.t) / FADE;
    g.strokeStyle = `rgba(255, 46, 46, ${0.9 * life})`;
    g.shadowColor = "rgba(255, 30, 30, 0.9)";
    g.shadowBlur = 10 * life;
    g.lineWidth = 1.5 + 3 * life;
    g.beginPath();
    g.moveTo(a.x, a.y);
    g.lineTo(b.x, b.y);
    g.stroke();
  }
  if (trail.some((p) => now - p.t < FADE)) raf = requestAnimationFrame(frame);
  else { trail = []; raf = 0; g.clearRect(0, 0, innerWidth, innerHeight); }
}

function steady(r: DOMRect): void { // reduced motion: a short, still highlight
  const box = document.createElement("div");
  box.className = "jarvis-laser-still";
  Object.assign(box.style, { left: `${r.left - 6}px`, top: `${r.top - 4}px`, width: `${r.width + 12}px`, height: `${r.height + 8}px` });
  document.body.appendChild(box);
  window.setTimeout(() => box.remove(), 1600);
}

export const OPEN_FILE_EVENT = "labbox:jarvis-open-file";

/** Points at the target if the page shows it; returns whether it did. A line of a file that is not open: the lab page
 * opens the file, and the laser tries again a moment later. */
export function pointAt(target: PointTarget, tries = 0): boolean {
  const shown = pointNow(target);
  if (!shown && target.kind === "line" && target.file && tries < 3) {
    if (tries === 0) window.dispatchEvent(new CustomEvent(OPEN_FILE_EVENT, { detail: target.file }));
    window.setTimeout(() => pointAt(target, tries + 1), 450);
  }
  return shown;
}

function pointNow(target: PointTarget): boolean {
  const found = findTarget(target);
  // only the part on screen: a long line or a tall panel must not send the laser off the page
  const r = found && (() => {
    const left = Math.max(4, found.left), top = Math.max(4, found.top);
    const right = Math.min(innerWidth - 4, found.right), bottom = Math.min(innerHeight - 4, found.bottom);
    return right - left > 4 && bottom - top > 4 ? new DOMRect(left, top, right - left, bottom - top) : null;
  })();
  const c = ensureCanvas();
  c.dataset.target = JSON.stringify(target); // for the browser tests
  c.dataset.found = r ? "yes" : "no";
  if (!r) return false;
  c.dataset.rect = `${Math.round(r.left)},${Math.round(r.top)},${Math.round(r.width)},${Math.round(r.height)}`;
  if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) { steady(r); return true; }
  const loop = target.kind === "ui" || (target.kind === "lesson" && r.height > 34); // a passage over lines: circled
  const pts = path(start(), r, loop, performance.now());
  const end = pts[pts.length - 1];
  last = { x: end.x, y: end.y };
  window.setTimeout(() => { last = null; }, 4000); // a new pointing later starts from Jarvis again
  trail = trail.concat(pts);
  if (!raf) raf = requestAnimationFrame(frame);
  return true;
}

// ------------------------------------------------------------------ the learner's own laser pen (owner, 29 November)

/** A point of the learner's own stroke (components/LaserPen.tsx): it fades like Jarvis's. A pause over 80 ms between
 * points starts a new stroke. */
export function penPoint(x: number, y: number): void {
  ensureCanvas();
  trail.push({ x, y, t: performance.now() });
  if (!raf) raf = requestAnimationFrame(frame);
}

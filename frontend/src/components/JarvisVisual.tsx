/*
 * Jarvis's visualiser (owner, 28 November: "change the ui to this", a glowing holographic sphere). An original drawing
 * on a canvas, no borrowed pictures: a sphere of glowing points and short circuit-like fragments that turns slowly in
 * 3D, with a tangle of bright filaments in its core, all lit additively so overlaps glow. It moves with whoever is
 * speaking (deep orange: his voice; lighter gold-orange: the learner's, so they can see he hears them) and spins faster while he thinks.
 * `mini` draws a lighter version for the round button (fewer parts, fewer frames).
 */
import { useEffect, useRef } from "react";
import type { LiveAudio } from "./liveAudio";

type RGB = [number, number, number];
const AMBER: [RGB, RGB] = [[255, 92, 24], [255, 186, 100]];  // deep orange, like a hologram
const GOLD: [RGB, RGB] = [[255, 150, 50], [255, 226, 160]];  // listening: lighter, still orange
const GREY: [RGB, RGB] = [[120, 130, 150], [205, 212, 224]];
const PALETTE: Record<string, [RGB, RGB]> = {
  speaking: AMBER, greeting: AMBER, processing: AMBER, connecting: AMBER, initialising: AMBER, idle: AMBER,
  listening: GOLD, interrupted: GOLD,
  muted: GREY, disconnected: GREY, error: GREY, permission: GREY, limit: GREY,
};

type V3 = [number, number, number];
type Shape = {
  dots: { p: V3; size: number; glow: number; phase: number }[];
  frags: { pts: V3[]; glow: number }[];
  spikes: { a: V3; b: V3; glow: number }[];
  core: { pts: V3[]; glow: number }[];
};

// A small seeded generator so the sphere looks the same on every load.
function rng(seed: number) {
  return () => {
    seed = (seed * 1664525 + 1013904223) % 4294967296;
    return seed / 4294967296;
  };
}

function build(mini: boolean): Shape {
  const r = rng(7);
  const unit = (): V3 => {
    const z = r() * 2 - 1, a = r() * Math.PI * 2, s = Math.sqrt(1 - z * z);
    return [s * Math.cos(a), z, s * Math.sin(a)];
  };
  const sph = (lat: number, lon: number, rad: number): V3 =>
    [rad * Math.cos(lat) * Math.cos(lon), rad * Math.sin(lat), rad * Math.cos(lat) * Math.sin(lon)];

  // The shell: points spread evenly (a Fibonacci sphere), a little uneven in depth so it reads as a cloud.
  const dots: Shape["dots"] = [];
  const nDots = mini ? 160 : 1100;
  for (let i = 0; i < nDots; i++) {
    const y = 1 - (2 * (i + 0.5)) / nDots, s = Math.sqrt(1 - y * y), a = i * 2.39996;
    const rad = 0.9 + r() * 0.16;
    dots.push({ p: [s * Math.cos(a) * rad, y * rad, s * Math.sin(a) * rad], size: 0.6 + r() * 1.1, glow: 0.35 + r() * 0.65, phase: r() * 6.28 });
  }
  // Circuit fragments: short runs along latitude or longitude lines on the shell, some with a small step in them.
  const frags: Shape["frags"] = [];
  for (let i = 0; i < (mini ? 30 : 260); i++) {
    const lat = (r() - 0.5) * Math.PI * 0.92, lon = r() * Math.PI * 2, rad = 0.94 + r() * 0.14;
    const len = 0.04 + r() * 0.2, alongLat = r() < 0.6, pts: V3[] = [];
    for (let k = 0; k <= 5; k++) {
      const f = (k / 5) * len;
      pts.push(alongLat ? sph(lat, lon + f, rad) : sph(lat + f, lon, rad));
    }
    if (r() < 0.4) {  // a right-angle step, like a trace on a circuit board
      const last = pts[pts.length - 1], step = 0.04 + r() * 0.06;
      const ll = Math.asin(last[1] / rad), lo = Math.atan2(last[2], last[0]);
      pts.push(alongLat ? sph(ll + step, lo, rad) : sph(ll, lo + step, rad));
    }
    frags.push({ pts, glow: 0.4 + r() * 0.6 });
  }
  // Spikes: short radial strokes sticking out of the shell.
  const spikes: Shape["spikes"] = [];
  for (let i = 0; i < (mini ? 14 : 110); i++) {
    const u = unit(), a = 0.97 + r() * 0.06, b = a + 0.025 + r() * 0.06;
    spikes.push({ a: [u[0] * a, u[1] * a, u[2] * a], b: [u[0] * b, u[1] * b, u[2] * b], glow: 0.3 + r() * 0.6 });
  }
  // The core: loops of different sizes around random axes, crossing near the centre.
  const core: Shape["core"] = [];
  for (let i = 0; i < (mini ? 10 : 80); i++) {
    const ax = unit(), ref: V3 = Math.abs(ax[1]) < 0.9 ? [0, 1, 0] : [1, 0, 0];
    const u = norm(cross(ax, ref)), v = cross(ax, u);
    const rad = 0.05 + r() * r() * 0.62, start = r() * Math.PI * 2, span = 0.8 + r() * 3.2, pts: V3[] = [];
    const off: V3 = [(r() - 0.5) * 0.12, (r() - 0.5) * 0.12, (r() - 0.5) * 0.12];
    for (let k = 0; k <= 18; k++) {
      const a = start + (k / 18) * span, c = Math.cos(a) * rad, s = Math.sin(a) * rad;
      pts.push([off[0] + u[0] * c + v[0] * s, off[1] + u[1] * c + v[1] * s, off[2] + u[2] * c + v[2] * s]);
    }
    core.push({ pts, glow: 0.35 + r() * 0.65 });
  }
  return { dots, frags, spikes, core };
}

function cross(a: V3, b: V3): V3 { return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]; }
function norm(a: V3): V3 { const l = Math.hypot(a[0], a[1], a[2]) || 1; return [a[0] / l, a[1] / l, a[2] / l]; }

export default function JarvisVisual({ audio, state, mini = false }: { audio: LiveAudio | null; state: string; mini?: boolean }) {
  const canvas = useRef<HTMLCanvasElement | null>(null);
  const stateRef = useRef(state);
  stateRef.current = state;

  useEffect(() => {
    const c = canvas.current;
    if (!c) return;
    const g = c.getContext("2d");
    if (!g) return;
    const shape = build(mini);
    const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    let level = 0, raf = 0, last = performance.now(), spin = 0, coreSpin = 0, glow = 0.7;
    const frameGap = mini ? 1000 / 24 : 0;

    const draw = (now: number) => {
      raf = requestAnimationFrame(draw);
      if (document.hidden || now - last < frameGap) return;
      const dt = Math.min(0.1, (now - last) / 1000);
      last = now;
      const dpr = window.devicePixelRatio || 1;
      const w = c.clientWidth, h = c.clientHeight;
      if (!w || !h) return;
      if (c.width !== Math.round(w * dpr) || c.height !== Math.round(h * dpr)) { c.width = Math.round(w * dpr); c.height = Math.round(h * dpr); }
      g.setTransform(dpr, 0, 0, dpr, 0, 0);
      g.globalCompositeOperation = "source-over";
      g.clearRect(0, 0, w, h);

      const st = stateRef.current;
      const [base, hot] = PALETTE[st] ?? GREY;
      // Who is speaking drives it: his voice (output) or theirs (the microphone, -70 dB silent to -25 dB loud).
      let target = 0;
      if (audio && (st === "speaking" || st === "greeting")) target = audio.outputLevel();
      else if (audio && (st === "listening" || st === "interrupted")) target = Math.max(0, Math.min(1, (audio.micDb + 70) / 45));
      level += (target - level) * (target > level ? 0.35 : 0.12);
      const busy = st === "processing" || st === "connecting" || st === "initialising";
      // Resting (idle) glows softly; grey (muted, disconnected) is dimmer still; the button is small, so it stays brighter.
      const rest = st === "idle" ? 0.7 : (PALETTE[st] ?? GREY) === GREY ? (mini ? 0.75 : 0.45) : 1;
      glow += (rest - glow) * 0.05;
      if (!reduce) {
        spin += dt * (busy ? 0.9 : 0.18 + level * 0.5);
        coreSpin -= dt * (busy ? 1.6 : 0.35 + level * 1.2);
      }
      const t = reduce ? 0 : now / 1000;

      const cx = w / 2, cy = h / 2, R = Math.min(w, h) * (mini ? 0.44 : 0.37) * (1 + level * 0.08);
      // Seen from slightly above; the sphere turns around its upright axis, the core around another.
      const pitch = 0.38, cp = Math.cos(pitch), sp = Math.sin(pitch);
      const proj = (p: V3, yaw: number, roll = 0): [number, number, number] => {
        let [x, y, z] = p;
        if (roll) { const cr = Math.cos(roll), sr = Math.sin(roll); [x, y] = [x * cr - y * sr, x * sr + y * cr]; }
        const cy_ = Math.cos(yaw), sy = Math.sin(yaw);
        [x, z] = [x * cy_ + z * sy, -x * sy + z * cy_];
        [y, z] = [y * cp - z * sp, y * sp + z * cp];
        const f = 1 + z * 0.1;  // a little perspective (more would push the near side out of the frame)
        return [cx + x * R * f, cy - y * R * f, z];
      };
      const depth = (z: number) => 0.25 + 0.75 * ((z + 1.1) / 2.2);  // the far side is dimmer
      const boost = mini ? 2 : 1.35;  // the button is 60 pixels wide: everything brighter so it still reads
      const rgba = (c: RGB, a: number) => `rgba(${c[0]},${c[1]},${c[2]},${Math.max(0, Math.min(1, a * boost)).toFixed(3)})`;

      // A soft halo and the hot centre.
      const halo = g.createRadialGradient(cx, cy, 0, cx, cy, R * 1.5);
      halo.addColorStop(0, rgba(hot, 0.3 * glow + level * 0.25));
      halo.addColorStop(0.18, rgba(base, 0.16 * glow + level * 0.12));
      halo.addColorStop(1, rgba(base, 0));
      g.fillStyle = halo;
      g.fillRect(0, 0, w, h);

      g.globalCompositeOperation = "lighter";
      g.lineCap = "round";

      // The core's filaments.
      g.lineWidth = mini ? 0.8 : 1;
      for (const f of shape.core) {
        g.beginPath();
        f.pts.forEach((p, i) => {
          const s = 1 + level * 0.35;
          const [x, y] = proj([p[0] * s, p[1] * s, p[2] * s], coreSpin, coreSpin * 0.6);
          if (i) g.lineTo(x, y); else g.moveTo(x, y);
        });
        g.strokeStyle = rgba(hot, (0.3 + level * 0.45) * f.glow * glow);
        g.stroke();
      }

      // Circuit fragments on the shell.
      g.lineWidth = mini ? 0.7 : 1.1;
      for (const f of shape.frags) {
        g.beginPath();
        let zs = 0;
        f.pts.forEach((p, i) => {
          const [x, y, z] = proj(p, spin);
          zs += z;
          if (i) g.lineTo(x, y); else g.moveTo(x, y);
        });
        g.strokeStyle = rgba(base, (0.28 + level * 0.5) * f.glow * depth(zs / f.pts.length) * glow);
        g.stroke();
      }
      // Spikes.
      g.lineWidth = 0.8;
      for (const s of shape.spikes) {
        const stretch = 1 + level * 0.18;
        const [ax, ay, az] = proj(s.a, spin);
        const [bx, by] = proj([s.b[0] * stretch, s.b[1] * stretch, s.b[2] * stretch], spin);
        g.beginPath(); g.moveTo(ax, ay); g.lineTo(bx, by);
        g.strokeStyle = rgba(base, (0.25 + level * 0.6) * s.glow * depth(az) * glow);
        g.stroke();
      }
      // The points of the shell; with a voice they ripple outwards.
      for (const d of shape.dots) {
        const ripple = 1 + level * 0.12 * Math.sin(d.phase + t * 9);
        const [x, y, z] = proj([d.p[0] * ripple, d.p[1] * ripple, d.p[2] * ripple], spin);
        const a = (mini ? 0.55 : 0.3) * d.glow * depth(z) * glow + level * 0.6 * d.glow * depth(z) * glow;
        const sz = d.size * (mini ? 0.7 : 1) * (1 + level * 0.5);
        if (!mini) { g.fillStyle = rgba(base, a * 0.25); g.fillRect(x - sz * 1.6, y - sz * 1.6, sz * 3.2, sz * 3.2); }
        g.fillStyle = rgba(d.glow > 0.8 ? hot : base, a);
        g.fillRect(x - sz / 2, y - sz / 2, sz, sz);
      }

      // Thin orbit arcs outside the sphere: turning while he thinks or connects, faint otherwise.
      if (!mini) {
        g.lineWidth = 1;
        for (let k = 0; k < 3; k++) {
          const rr = R * (1.22 + k * 0.12);
          const start = (busy ? t * (1.2 - k * 0.3) * (k % 2 ? -1 : 1) : spin * (k % 2 ? -0.5 : 0.5)) + k * 2.1;
          g.strokeStyle = rgba(base, (busy ? 0.6 - k * 0.15 : 0.16 - k * 0.04) * glow);
          g.beginPath();
          g.arc(cx, cy, rr, start, start + Math.PI * (0.3 + k * 0.18));
          g.stroke();
        }
      }
      g.globalCompositeOperation = "source-over";
    };
    raf = requestAnimationFrame(draw);
    return () => cancelAnimationFrame(raf);
  }, [audio, mini]);

  return <canvas ref={canvas} className={mini ? "jl-orb-visual" : "jl-visual"} aria-hidden="true" />;
}

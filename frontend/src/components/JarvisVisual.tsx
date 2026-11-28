/*
 * Jarvis's visualiser (owner, 28 November: "make a cool ui interface for Jarvis"). An original design, drawn on a
 * canvas: a calm core, a ring of points that moves with whoever is speaking (amber: his voice; teal: the learner's, so
 * they can see he hears them), and thin arcs that turn slowly while he thinks. Nothing tilted, nothing borrowed.
 */
import { useEffect, useRef } from "react";
import type { LiveAudio } from "./liveAudio";

const COLORS: Record<string, string> = {
  speaking: "#e0a45a", greeting: "#e0a45a", listening: "#4fd1c5", interrupted: "#4fd1c5", processing: "#e0a45a",
  connecting: "#8a93a6", muted: "#5f6675", idle: "#8a93a6", disconnected: "#5f6675", error: "#5f6675", permission: "#5f6675",
  limit: "#5f6675", initialising: "#8a93a6",
};

export default function JarvisVisual({ audio, state }: { audio: LiveAudio | null; state: string }) {
  const canvas = useRef<HTMLCanvasElement | null>(null);
  const stateRef = useRef(state);
  stateRef.current = state;

  useEffect(() => {
    const c = canvas.current;
    if (!c) return;
    const g = c.getContext("2d");
    if (!g) return;
    const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    let level = 0, raf = 0, t = 0;
    const draw = () => {
      const dpr = window.devicePixelRatio || 1;
      const w = c.clientWidth, h = c.clientHeight;
      if (c.width !== Math.round(w * dpr)) { c.width = Math.round(w * dpr); c.height = Math.round(h * dpr); }
      g.setTransform(dpr, 0, 0, dpr, 0, 0);
      g.clearRect(0, 0, w, h);
      const st = stateRef.current;
      const color = COLORS[st] ?? "#8a93a6";
      // Who is speaking drives the ring: his voice (output) or theirs (the microphone, -70 dB silent to -25 dB loud).
      let target = 0;
      if (audio && (st === "speaking" || st === "greeting")) target = audio.outputLevel();
      else if (audio && (st === "listening" || st === "interrupted")) target = Math.max(0, Math.min(1, (audio.micDb + 70) / 45));
      level += (target - level) * 0.25;
      t += reduce ? 0 : 1 / 60;
      const cx = w / 2, cy = h / 2, r = Math.min(w, h) * 0.2;

      // Soft glow and core.
      g.beginPath();
      g.arc(cx, cy, r * (1.9 + level * 0.5), 0, Math.PI * 2);
      g.fillStyle = color + "14";
      g.fill();
      g.beginPath();
      g.arc(cx, cy, r * (0.92 + level * 0.12 + (st === "idle" ? Math.sin(t * 1.6) * 0.03 : 0)), 0, Math.PI * 2);
      g.fillStyle = color + "2e";
      g.fill();
      g.lineWidth = 1.5;
      g.strokeStyle = color;
      g.stroke();

      // The ring of points: still when quiet, alive with the voice.
      const n = 72;
      g.fillStyle = color;
      for (let i = 0; i < n; i++) {
        const a = (i / n) * Math.PI * 2;
        const wobble = Math.sin(a * 5 + t * 3.1) * 0.5 + Math.sin(a * 3 - t * 2.3) * 0.5;
        const rr = r * 1.35 + level * r * 0.55 * (0.6 + 0.4 * wobble);
        g.globalAlpha = 0.35 + level * 0.65;
        g.beginPath();
        g.arc(cx + Math.cos(a) * rr, cy + Math.sin(a) * rr, 1.4 + level * 1.2, 0, Math.PI * 2);
        g.fill();
      }
      g.globalAlpha = 1;

      // Thin arcs: turning while he thinks or connects, resting otherwise.
      const busy = st === "processing" || st === "connecting";
      g.lineWidth = 1;
      for (let k = 0; k < 3; k++) {
        const rr = r * (1.85 + k * 0.22);
        const start = (busy ? t * (0.9 - k * 0.25) * (k % 2 ? -1 : 1) : 0) + k * 2.1;
        g.globalAlpha = busy ? 0.75 - k * 0.18 : 0.22 - k * 0.05;
        g.strokeStyle = color;
        g.beginPath();
        g.arc(cx, cy, rr, start, start + Math.PI * (0.35 + k * 0.15));
        g.stroke();
      }
      g.globalAlpha = 1;
      raf = requestAnimationFrame(draw);
    };
    raf = requestAnimationFrame(draw);
    return () => cancelAnimationFrame(raf);
  }, [audio]);

  return <canvas ref={canvas} className="jl-visual" aria-hidden="true" />;
}

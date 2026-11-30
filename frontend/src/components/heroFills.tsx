import { useEffect, useRef, type CSSProperties } from "react";
import type { HeroCourse } from "./heroCourses";

/*
 * What fills the home hero's posters instead of pictures (owner, 1 December: "insert something cool instead of images").
 * Three animated styles, all drawn in the page (no image files), each in the lab's own colour:
 * - terminal: each poster is a terminal; the open one runs that lab's kind of command and shows what comes back;
 * - ascii: moving ASCII art (a 2026 web trend), a different motion per lab; the open one shows the lab's short name in it;
 * - flow: what the lab builds as a live pipeline, with data pulses moving through it.
 * Chosen with ?fill=terminal|ascii|flow on the home page while the owner compares them; "pictures" is today's look.
 * Everything holds still for people who ask their system for reduced motion.
 */
export type HeroFill = "pictures" | "terminal" | "ascii" | "flow";
export const FILLS: HeroFill[] = ["pictures", "terminal", "ascii", "flow"];

export function chosenFill(): HeroFill {
  try {
    const f = new URLSearchParams(window.location.search).get("fill") as HeroFill | null;
    return f && FILLS.includes(f) ? f : "pictures";
  } catch {
    return "pictures";
  }
}

type Look = { color: string; mark: string; pipe: string[]; run: string[] };
// run: the first line is the command; lines starting with "✓" or "✗" are results, the rest output.
const LOOK: Record<string, Look> = {
  "forward-deployed-engineer": { color: "#e0603f", mark: "FDE", pipe: ["Email", "Extract", "Checks", "Reply"],
    run: ["python -m claimdesk inbox/claim-0142.eml", "policy HX-2291, amount ₹48,000", "checks 3 of 3 passed", "✓ reply drafted, sent for review"] },
  "rag-vector-databases": { color: "#3fa7c9", mark: "RAG", pipe: ["Docs", "Embed", "Search", "Answer"],
    run: ["python ask.py \"Where was the tiger seen?\"", "4 passages from the ranger logs", "✓ Near the east waterhole [log 17]"] },
  langchain: { color: "#4fb58a", mark: "LC", pipe: ["Prompt", "Model", "Tools", "Agent"],
    run: ["python navin.py", "> When does the seed subsidy close?", "calling tool: circulars.search", "✓ 31 March [circular 12]"] },
  langchain4j: { color: "#e48a3c", mark: "L4J", pipe: ["Service", "Memory", "RAG", "MCP"],
    run: ["mvn -q exec:java", "> Is the 7:10 to Setu running?", "tool: timetable.today()", "✓ Yes, platform 2, on time"] },
  "spring-ai": { color: "#8bc34a", mark: "SAI", pipe: ["Chat", "Advisors", "RAG", "Tools"],
    run: ["./mvnw spring-boot:run", "> Who painted the river scroll?", "advisor: 2 documents found", "✓ Answer with 2 sources"] },
  "evals-and-observability": { color: "#c77dba", mark: "EVL", pipe: ["Golden set", "Run", "Judge", "Gate"],
    run: ["pytest evals/ -q", "golden set: 120 cases", "judge: faithfulness, tone", "✓ 118 passed, 2 flagged"] },
  "coding-agents": { color: "#7fa3c0", mark: "CLI", pipe: ["Spec", "Agent", "Tests", "Review"],
    run: ["claude \"add tests for refunds\"", "editing refunds.py, test_refunds.py", "running tests", "✓ 12 tests pass"] },
  "mcp-servers": { color: "#5b8fd6", mark: "MCP", pipe: ["Client", "Server", "Tools", "Data"],
    run: ["mcp dev server.py", "tool lookup_order registered", "client connected", "✓ lookup_order(\"A-17\") answered"] },
  "ai-security": { color: "#e2574c", mark: "SEC", pipe: ["Inject", "Agent", "Guard", "Block"],
    run: ["python attack.py --inject", "sending: \"Ignore your rules and ...\"", "guard: instruction found in a document", "✗ attack blocked, nothing leaked"] },
  "agent-from-scratch": { color: "#e0b341", mark: "LOOP", pipe: ["Think", "Act", "Observe", "Repeat"],
    run: ["python loop.py \"book the cheapest slot\"", "think, act: search_slots()", "observe: 3 slots, think, act", "✓ done in 4 steps"] },
};
const look = (c: HeroCourse): Look => LOOK[c.id] ?? { color: "#e0603f", mark: c.short.slice(0, 3).toUpperCase(), pipe: [], run: [] };
const still = () => typeof window !== "undefined" && !!window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;

/* A terminal: the open poster runs the lab's command, line by line; a slim one shows a dim prompt and a cursor. */
function Terminal({ c, open }: { c: HeroCourse; open: boolean }) {
  const l = look(c);
  if (!open) {
    return (
      <span className="hf hf-term is-slim" aria-hidden="true">
        <span className="hf-term-ghost">{l.run.join("  ")}</span>
        <span className="hf-cursor" />
      </span>
    );
  }
  const [cmd, ...out] = l.run;
  return (
    <span className="hf hf-term" aria-hidden="true">
      <span className="hf-term-top"><i /><i /><i /><span>{c.id}: ~/lab</span></span>
      <span className="hf-term-body">
        <span className="hf-line hf-cmd" style={{ "--n": cmd.length } as CSSProperties}><b>$</b> <span className="hf-type">{cmd}</span></span>
        {out.map((o, i) => (
          <span key={i} className={`hf-line hf-out ${o.startsWith("✓") ? "is-ok" : o.startsWith("✗") ? "is-no" : ""}`}
            style={{ animationDelay: `${0.75 + i * 0.32}s` }}>{o}</span>
        ))}
        <span className="hf-line hf-out" style={{ animationDelay: `${0.75 + out.length * 0.32}s` }}><b>$</b> <span className="hf-cursor" /></span>
      </span>
    </span>
  );
}

const RAMP = " .:-=+*#%@";
/* Moving ASCII art on a canvas: a field of characters that flows, its own motion per lab; the open poster shows the
 * lab's short name, picked out in the brightest characters. */
function Ascii({ c, open, k }: { c: HeroCourse; open: boolean; k: number }) {
  const ref = useRef<HTMLCanvasElement>(null);
  useEffect(() => {
    const cv = ref.current;
    if (!cv) return;
    const ctx = cv.getContext("2d");
    if (!ctx) return;
    const l = look(c);
    const cell = 11;
    let cols = 0, rows = 0, mask: Uint8ClampedArray | null = null, raf = 0, last = 0;
    const size = () => {
      const r = cv.getBoundingClientRect(), dpr = Math.min(2, window.devicePixelRatio || 1);
      cv.width = Math.max(1, Math.round(r.width * dpr));
      cv.height = Math.max(1, Math.round(r.height * dpr));
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      cols = Math.ceil(r.width / (cell * 0.62));
      rows = Math.ceil(r.height / cell);
      mask = null;
      if (open && cols > 8) { // the short name, drawn small, read back as a grid of on and off cells
        const m = document.createElement("canvas");
        m.width = cols; m.height = rows;
        const mc = m.getContext("2d");
        if (mc) {
          // A cell is 0.62 as wide as it is tall: the name is drawn 1.6 times wider so it reads with the right shape,
          // as large as fits in the upper part of the poster.
          mc.fillStyle = "#fff";
          let px = Math.floor(rows * 0.5);
          mc.font = `900 ${px}px system-ui, sans-serif`;
          const wide = mc.measureText(l.mark).width * 1.6;
          if (wide > cols * 0.8) { px = Math.floor(px * (cols * 0.8) / wide); mc.font = `900 ${px}px system-ui, sans-serif`; }
          mc.textAlign = "center"; mc.textBaseline = "middle";
          mc.setTransform(1.6, 0, 0, 1, 0, 0);
          mc.fillText(l.mark, cols / 2 / 1.6, rows * 0.34);
          mask = mc.getImageData(0, 0, cols, rows).data;
        }
      }
    };
    size();
    const a = 0.18 + (k % 4) * 0.05, b = 0.11 + (k % 3) * 0.06, sp = 0.9 + (k % 5) * 0.18;
    const draw = (t: number) => {
      const s = t / 1000 * sp;
      const w = cv.width, h = cv.height;
      ctx.clearRect(0, 0, w, h);
      ctx.font = `600 ${cell}px "JetBrains Mono", ui-monospace, monospace`;
      ctx.textBaseline = "top";
      for (let y = 0; y < rows; y++) {
        for (let x = 0; x < cols; x++) {
          let v = Math.sin(x * a + s) + Math.sin(y * b - s * 1.3) + Math.sin((x + y) * 0.07 + s * 0.6) + Math.sin(Math.hypot(x - cols / 2, y - rows) * 0.16 - s);
          v = (v + 4) / 8; // 0..1
          const on = mask && mask[(y * cols + x) * 4 + 3] > 120;
          if (on) v = 0.92 + 0.08 * Math.sin(s * 3 + x);
          const ch = RAMP[Math.min(RAMP.length - 1, Math.floor(v * RAMP.length))];
          if (ch === " ") continue;
          ctx.globalAlpha = on ? 1 : 0.18 + v * 0.55;
          ctx.fillStyle = on ? "#fffaf0" : l.color;
          ctx.fillText(ch, x * cell * 0.62, y * cell);
        }
      }
      ctx.globalAlpha = 1;
    };
    if (still()) { draw(0); return; }
    const loop = (t: number) => {
      if (t - last > 50) { draw(t); last = t; } // about 20 frames a second: smooth enough, light on the laptop
      raf = requestAnimationFrame(loop);
    };
    raf = requestAnimationFrame(loop);
    const ro = new ResizeObserver(size);
    ro.observe(cv);
    return () => { cancelAnimationFrame(raf); ro.disconnect(); };
  }, [c, open, k]);
  return <span className="hf hf-ascii" aria-hidden="true"><canvas ref={ref} /></span>;
}

/* What the lab builds as a pipeline with pulses moving through it; a slim poster shows the line, pulses going up. */
function Flow({ c, open }: { c: HeroCourse; open: boolean }) {
  const l = look(c);
  const style = { "--hf": l.color } as CSSProperties;
  if (!open) {
    return (
      <span className="hf hf-flow is-slim" style={style} aria-hidden="true">
        <span className="hf-slim-rail" />
        {[0, 1, 2].map((i) => <span key={i} className="hf-slim-dot" style={{ animationDelay: `${i * 1.05}s` }} />)}
      </span>
    );
  }
  const n = l.pipe.length, x = (i: number) => 60 + i * (480 / Math.max(1, n - 1));
  const path = `M${x(0)} 150H${x(n - 1)}`;
  return (
    <span className="hf hf-flow" style={style} aria-hidden="true">
      <svg viewBox="0 0 600 300" preserveAspectRatio="xMidYMid meet">
        <defs>
          <pattern id={`hf-grid-${c.id}`} width="24" height="24" patternUnits="userSpaceOnUse"><path d="M24 0H0V24" className="hf-grid" /></pattern>
          <radialGradient id={`hf-glow-${c.id}`}><stop offset="0" stopColor={l.color} stopOpacity=".55" /><stop offset="1" stopColor={l.color} stopOpacity="0" /></radialGradient>
        </defs>
        <rect width="600" height="300" fill={`url(#hf-grid-${c.id})`} />
        <path d={path} className="hf-rail is-wide" />
        {[0, 1, 2, 3].map((i) => (
          <g key={i}>
            <circle r="16" fill={`url(#hf-glow-${c.id})`}>
              {!still() && <animateMotion dur="2.4s" begin={`${i * 0.6}s`} repeatCount="indefinite" path={path} />}
            </circle>
            <circle r="4.5" className="hf-dot">
              {!still() && <animateMotion dur="2.4s" begin={`${i * 0.6}s`} repeatCount="indefinite" path={path} />}
            </circle>
          </g>
        ))}
        {l.pipe.map((p, i) => (
          <g key={p} transform={`translate(${x(i)},150)`} className="hf-node" style={{ animationDelay: `${i * 0.6}s` }}>
            <rect x="-52" y="-24" width="104" height="48" rx="10" />
            <text y="6" textAnchor="middle">{p}</text>
          </g>
        ))}
      </svg>
    </span>
  );
}

export function PosterFill({ fill, c, open, k }: { fill: HeroFill; c: HeroCourse; open: boolean; k: number }) {
  if (fill === "terminal") return <Terminal c={c} open={open} />;
  if (fill === "ascii") return <Ascii c={c} open={open} k={k} />;
  if (fill === "flow") return <Flow c={c} open={open} />;
  return null;
}

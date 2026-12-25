import { useEffect, useState } from "react";

/*
 * Two AI features on the home page (owner, 1 December), on a dark band (owner: "make this look cool"):
 * - "AI code completion, line by line": an editor where the next line appears as glowing ghost text, taken with Tab,
 *   one line after another (what the Lite editor really does; VS Code in the labs has no completion of ours);
 * - the Token Factory's API key: open-source models on LabBox's own servers, one key per learner with a daily and a
 *   weekly limit, shown as a metal key card with two gauges. Not built yet (Upcoming.tsx, "open-models"), so it says
 *   Coming soon until there is a key to get.
 * Display only: nothing is sent anywhere, and the key shown is a placeholder.
 */
const CODE: { typed: string; ghost: string }[] = [
  { typed: "def total_claim(items):", ghost: "" },
  { typed: "    ", ghost: "total = 0" },
  { typed: "    ", ghost: "for item in items:" },
  { typed: "        ", ghost: "if item.covered:" },
  { typed: "            ", ghost: "total += item.amount" },
  { typed: "    ", ghost: "return total" },
];
const still = () => typeof window !== "undefined" && !!window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;

function Editor() {
  // step: line k shows its ghost at step 2k-1 and is accepted at step 2k
  const [step, setStep] = useState(() => (still() ? CODE.length * 2 : 0));
  useEffect(() => {
    if (still()) return;
    const end = CODE.length * 2 + 3;
    const t = window.setTimeout(() => setStep((s) => (s >= end ? 0 : s + 1)), step % 2 ? 1200 : 600);
    return () => window.clearTimeout(t);
  }, [step]);
  const rows = CODE.map((l, i) => {
    if (i === 0) return { ...l, st: "done" };
    return { ...l, st: step >= 2 * i ? "done" : step >= 2 * i - 1 ? "ghost" : "hidden" };
  }).filter((r) => r.st !== "hidden");
  const ghosting = rows.some((r) => r.st === "ghost");
  const finished = step >= CODE.length * 2;
  return (
    <div className="ai2-editor" role="img" aria-label="An editor: the next line appears as grey text and is taken with Tab">
      <div className="ai2-bar"><i /><i /><i /><span>claims.py</span></div>
      <pre className="ai2-code">
        {rows.map((r, i) => (
          <span key={i} className={`ai2-line ${r.st === "ghost" ? "is-ghosting" : ""}`}>
            <b>{i + 1}</b>{r.typed}{r.st === "done" ? r.ghost : <i className="ai2-ghost">{r.ghost}</i>}
            {r.st === "ghost" && <span className="ai2-tab"><kbd>Tab</kbd></span>}
          </span>
        ))}
        {!ghosting && !finished && <span className="ai2-line"><b>{rows.length + 1}</b>{"    "}<span className="ai2-caret" /></span>}
      </pre>
      <div className="ai2-status"><span className="ai2-dot" />AI completion<span className="ai2-sep">·</span><span className="ai2-st-more">never writes a task's answer</span></div>
    </div>
  );
}

function Gauge({ label, value, unit }: { label: string; value: number; unit: string }) {
  const r = 30, c = 2 * Math.PI * r;
  return (
    <div className="ai2-gauge">
      <svg viewBox="0 0 76 76" aria-hidden="true">
        <circle cx="38" cy="38" r={r} className="ai2-g-bg" />
        <circle cx="38" cy="38" r={r} className="ai2-g-fg" strokeDasharray={c} strokeDashoffset={c * (1 - value)} />
      </svg>
      <div><b>{label}</b><small>{unit}</small></div>
    </div>
  );
}

function KeyCard() {
  return (
    <div className="ai2-keywrap" role="img" aria-label="A LabBox Token Factory API key card with a daily and a weekly allowance: coming soon">
      <div className="ai2-card">
        <div className="ai2-card-top"><span className="ai2-mark">LabBox</span><span className="ai2-card-kind">Token Factory</span></div>
        <div className="ai2-chip" />
        <code className="ai2-key">lbx_live_ •••• •••• •••• 7f3a</code>
        <div className="ai2-card-foot"><span>Your API key</span><span>Coming soon</span></div>
      </div>
      <div className="ai2-gauges">
        <Gauge label="Daily" value={0.38} unit="resets daily" />
        <Gauge label="Weekly" value={0.22} unit="resets weekly" />
      </div>
    </div>
  );
}

export default function HomeAiTools() {
  return (
    <section id="ai-tools" className="uh-section ai2" aria-labelledby="aitools-title">
      <div className="ai2-inner">
        <header className="ai2-head">
          <p className="ai2-kicker">Built-in AI</p>
          <h2 id="aitools-title">AI in your editor. <em>Coming soon: an API key of your own.</em></h2>
        </header>
        <div className="ai2-grid">
          <article className="ai2-col">
            <Editor />
            <h3>AI code completion, line by line</h3>
            <p>In Lite, LabBox's own editor, the next line appears in grey as you type. Press Tab to take it, or keep typing your own.</p>
          </article>
          <article className="ai2-col">
            <KeyCard />
            <h3>Your own API key <span className="soon-chip">Coming soon</span></h3>
            <p>The idea: open-source models on our own servers, the Token Factory, and a key of your own for them. There is no key to get today. The AI labs need none: their machines reach real models already.</p>
          </article>
        </div>
      </div>
    </section>
  );
}

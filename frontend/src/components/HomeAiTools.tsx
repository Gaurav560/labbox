import { useEffect, useState } from "react";

/*
 * Two AI features on the home page (owner, 1 December):
 * - "AI code completion, line by line": an editor where grey ghost text suggests the next line, accepted with Tab, one
 *   line after another (the lab editor's real completion, OpenAI gpt-4o-mini through the LabBox gateway);
 * - "we will be giving API keys with a daily allowance": open-source models served from LabBox's own token factory,
 *   one key per learner with a daily and a weekly limit.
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

function CompletionDemo() {
  const still = typeof window !== "undefined" && window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
  // step: line k shows its ghost at step 2k-1 and is accepted at step 2k
  const [step, setStep] = useState(still ? CODE.length * 2 : 0);
  useEffect(() => {
    if (still) return;
    const end = CODE.length * 2 + 2;
    const t = window.setTimeout(() => setStep((s) => (s >= end ? 0 : s + 1)), step % 2 ? 1100 : 650);
    return () => window.clearTimeout(t);
  }, [step, still]);
  const rows = CODE.map((l, i) => {
    if (i === 0) return { ...l, state: "done" as const };
    const ghostAt = 2 * i - 1, acceptAt = 2 * i;
    return { ...l, state: step >= acceptAt ? "done" as const : step >= ghostAt ? "ghost" as const : "hidden" as const };
  }).filter((r) => r.state !== "hidden");
  const ghosting = rows.some((r) => r.state === "ghost");
  return (
    <div className="ht-editor" role="img" aria-label="An editor where AI suggests each next line as grey text, accepted with Tab">
      <div className="ht-tabs"><span className="is-on">claims.py</span><span>tests.py</span></div>
      <pre className="ht-code">
        {rows.map((r, i) => (
          <span key={i} className="ht-line">
            <b>{i + 1}</b>{r.typed}{r.state === "done" ? r.ghost : <i className="ht-ghost">{r.ghost}</i>}
            {r.state === "ghost" && <kbd>Tab</kbd>}
          </span>
        ))}
        {!ghosting && step < CODE.length * 2 && <span className="ht-line"><b>{rows.length + 1}</b><span className="ht-caret" /></span>}
      </pre>
    </div>
  );
}

function KeyCard() {
  return (
    <div className="ht-key" role="img" aria-label="Your LabBox API key, with a daily and a weekly allowance">
      <div className="ht-key-top"><b>Token Factory</b><span>your API key · open-source models</span></div>
      <code className="ht-key-value">lbx_live_••••••••••••••••7f3a</code>
      <div className="ht-meter"><span>Today</span><i><em style={{ width: "38%" }} /></i><small>daily limit</small></div>
      <div className="ht-meter"><span>This week</span><i><em style={{ width: "22%" }} /></i><small>weekly limit</small></div>
      <pre className="ht-curl">{`curl https://labs.telusko.com/v1/chat/completions \\
  -H "Authorization: Bearer $LABBOX_KEY" \\
  -d '{"model": "llama", "messages": [...]}'`}</pre>
    </div>
  );
}

export default function HomeAiTools() {
  return (
    <section id="ai-tools" className="uh-section uh-aitools" aria-labelledby="aitools-title">
      <header className="uh-head">
        <p className="u-kicker">Built-in AI</p>
        <h2 id="aitools-title">AI in your editor. <em>API keys we provide from our own Token Factory.</em></h2>
      </header>
      <div className="ht-grid">
        <article className="ht-card">
          <h3>AI code completion, line by line</h3>
          <p>As you type, the next line appears in grey. Press Tab to take it, or keep typing your own. It never writes a task's answer for you.</p>
          <CompletionDemo />
        </article>
        <article className="ht-card">
          <h3>Token Factory: your own API key, with a daily and weekly allowance</h3>
          <p>LabBox runs open-source models on its own servers, a token factory. Every learner gets a personal API key for them, with a daily and a weekly limit, to use in the labs and in your own projects.</p>
          <KeyCard />
        </article>
      </div>
    </section>
  );
}

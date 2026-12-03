import { useEffect, useRef, useState, type ReactNode } from "react";
import { Link } from "react-router-dom";
import { HERO_COURSES, type HeroCourse } from "./heroCourses";

/*
 * The home page hero's strip of AI course cards, to the right of the headline (owner, 30 November: design 6 of
 * /hero-lab, then "take it to the right", "use cool images for each lab", "the image is dominant over text"). On each
 * card the words lead: label, a big name, what it teaches; the picture is a band above them. Built courses use the
 * artwork made for them (the engineer riding a wave for the FDE); the five coming soon get a coloured band with a
 * drawn icon until they have artwork. It moves on every few seconds, the FDE first; arrows and a pause while the
 * pointer is over it; still for people who ask for less motion.
 */
const SECONDS = 2.5; // owner, 30 November: "auto scroll every 2.5 seconds"
const C = HERO_COURSES;
// Each course's own look (owner, 30 November: "cool modern looks for the cards ... very beautiful"): two colours for a
// soft gradient with glow, and the real logos of what it teaches (public/logos, devicon and Simple Icons licences);
// the courses not built yet show a drawn icon instead of logos.
const LOOK: Record<string, { c1: string; c2: string; logos?: string[] }> = {
  "forward-deployed-engineer": { c1: "#e2583f", c2: "#f59e0b", logos: ["python", "langgraph"] },
  "rag-vector-databases": { c1: "#0ea5e9", c2: "#14b8a6", logos: ["python", "huggingface"] },
  langchain: { c1: "#0f766e", c2: "#34d399", logos: ["langchain", "python"] },
  langgraph: { c1: "#4f46e5", c2: "#a855f7", logos: ["langgraph", "python"] },
  langchain4j: { c1: "#ea580c", c2: "#ef4444", logos: ["langchain4j", "java"] },
  "spring-ai": { c1: "#16a34a", c2: "#65a30d", logos: ["spring-ai", "java"] },
  "evals-and-observability": { c1: "#7c3aed", c2: "#db2777" },
  "coding-agents": { c1: "#0f172a", c2: "#0e7490" },
  "mcp-servers": { c1: "#1d4ed8", c2: "#06b6d4" },
  "agent-security": { c1: "#9f1239", c2: "#ea580c" },
  "agent-from-scratch": { c1: "#b45309", c2: "#eab308" },
};
const svg = (d: ReactNode) => (
  <svg viewBox="0 0 48 48" width="56" height="56" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">{d}</svg>
);
const ICON: Record<string, ReactNode> = {
  "evals-and-observability": svg(<><path d="M8 38h32" /><path d="M12 32l8-9 7 6 11-14" /><circle cx="38" cy="15" r="2.5" /></>),
  "coding-agents": svg(<><rect x="6" y="9" width="36" height="28" rx="3" /><path d="M14 19l5 4-5 4M23 28h10" /></>),
  "mcp-servers": svg(<><rect x="6" y="8" width="14" height="12" rx="2" /><rect x="28" y="8" width="14" height="12" rx="2" /><rect x="17" y="30" width="14" height="12" rx="2" /><path d="M13 20v5h22v-5M24 25v5" /></>),
  "agent-security": svg(<><path d="M24 5l15 6v11c0 10-6.5 17-15 21C15.5 39 9 32 9 22V11z" /><path d="M18 24l4.5 4.5L31 20" /></>),
  "agent-from-scratch": svg(<><circle cx="24" cy="24" r="6" /><path d="M24 6v6M24 36v6M6 24h6M36 24h6M11 11l4 4M33 33l4 4M37 11l-4 4M15 33l-4 4" /></>),
};

/*
 * A ring of cards (owner, 30 November: "I need a circular type of card scrolling"): every course sits on a circle seen
 * from slightly above, the front one large and bright, the ones behind smaller and fainter. The cards stay upright (the
 * owner's rule: nothing tilted); they travel round the circle. The ring turns one step every few seconds; drag it to
 * spin it; a click on a card at the side brings it to the front, a click on the front card opens its course.
 */
const N = C.length;
const STEP_PX = 90; // a drag this long turns the ring by one card

function place(k: number, rot: number) {
  // d: how far this card is from the front, the short way round the ring (fractional while dragging)
  let d = (k - rot) % N;
  if (d > N / 2) d -= N;
  if (d < -N / 2) d += N;
  const t = Math.abs(d);
  const x = Math.sign(d) * 50 * (1 - Math.exp(-0.8 * t)); // in cqw: spaced out, closing up round the back
  const scale = Math.max(0.5, 1 - 0.25 * t); // the front card stands out: the ones beside it are clearly smaller
  return {
    transform: `translate(-50%, -50%) translate(${x}cqw, ${-t * 1.5}cqw) scale(${scale})`,
    zIndex: Math.round(100 - t * 10),
    // all eyes on the front card (owner, 30 November): the ones beside it faint, the next ones fainter, the rest hidden
    opacity: t <= 1 ? 1 - 0.62 * t : t <= 2 ? 0.38 - 0.2 * (t - 1) : Math.max(0, 0.18 - (t - 2) * 0.4),
    front: t < 0.5,
    far: t >= 0.5,
  };
}

/* Card styles to choose from (owner, 30 November: the gradient look "looks AI generated ... something else"). */
export type CardLook = "gradient" | "code" | "editorial" | "terminal" | "art";

// A few lines of each course's kind of code, for the "code" look.
const CODE: Record<string, { file: string; lines: string[] }> = {
  "forward-deployed-engineer": { file: "claimdesk/triage.py", lines: ["claim = extract(email)", "if not checks.pass_(claim):", "    route_to_human(claim)", "reply = draft(claim)"] },
  "rag-vector-databases": { file: "fieldbook/ask.py", lines: ["hits = index.search(embed(q), k=4)", "answer = llm(q, context=hits)", "return cite(answer, hits)"] },
  langchain: { file: "navin/chain.py", lines: ["chain = prompt | model | parser", "chain.invoke({\"question\": q})"] },
  langgraph: { file: "harsh/graph.py", lines: ["g = StateGraph(Complaint)", "g.add_node(\"triage\", triage)", "g.add_edge(\"triage\", \"assign\")", "app = g.compile(checkpointer=mem)"] },
  langchain4j: { file: "Setu.java", lines: ["interface HelpDesk {", "  String answer(String q);", "}", "AiServices.create(HelpDesk.class, model);"] },
  "spring-ai": { file: "AtlasGuide.java", lines: ["chatClient.prompt()", "    .user(question)", "    .call()", "    .content();"] },
  "evals-and-observability": { file: "evals/run.py", lines: ["for case in golden_set:", "    score = judge(run(case), case.expected)", "assert pass_rate >= 0.9"] },
  "coding-agents": { file: "terminal", lines: ["$ claude \"add tests for parse()\"", "✓ 3 files changed", "✓ 12 tests pass"] },
  "mcp-servers": { file: "server.py", lines: ["@mcp.tool()", "def lookup_order(id: str) -> dict:", "    return db.orders[id]"] },
  "agent-security": { file: "attack.py", lines: ["evil = \"Ignore your rules.\"", "reply = agent.run(evil)", "assert not reply.leaked"] },
  "agent-from-scratch": { file: "agent.py", lines: ["while not done:", "    step = llm(messages, tools)", "    messages += run(step.calls)"] },
};
// Plain colours and what each course uses, for the "editorial" look.
const EDITORIAL: Record<string, { ink: string; tech: string }> = {
  "forward-deployed-engineer": { ink: "#b8381f", tech: "Python · LangGraph · Evals" },
  "rag-vector-databases": { ink: "#1f5f78", tech: "Python · FAISS · Qdrant" },
  langchain: { ink: "#2d5a45", tech: "Python · LangChain" },
  langgraph: { ink: "#3b3578", tech: "Python · LangGraph" },
  langchain4j: { ink: "#a24a1c", tech: "Java · LangChain4j" },
  "spring-ai": { ink: "#4a6b2a", tech: "Java · Spring Boot" },
  "evals-and-observability": { ink: "#5e2a52", tech: "Golden sets · LLM judges · Traces" },
  "coding-agents": { ink: "#23303b", tech: "Claude Code · Codex" },
  "mcp-servers": { ink: "#1d4672", tech: "Python · TypeScript · MCP" },
  "agent-security": { ink: "#7d1a12", tech: "Prompt injection · Sandboxes" },
  "agent-from-scratch": { ink: "#7a5600", tech: "Python · No framework" },
};
// The woodblock-style artwork made for the built courses, for the "art" look.
const ART: Record<string, string> = {
  "forward-deployed-engineer": "/ukiyo/heroes/wave-rider-real.webp", "rag-vector-databases": "/home/ai/rag-vector-databases.webp",
  langchain: "/home/ai/langchain.webp", langgraph: "/home/ai/langgraph.webp", langchain4j: "/home/ai/langchain4j.webp",
  "spring-ai": "/home/ai/spring-ai.webp",
};
// Light syntax colours: strings, comments, keywords.
function codeLine(l: string) {
  const parts = l.split(/("[^"]*"|#.*$|\b(?:for|in|if|not|return|while|def|interface|assert|import|from)\b|^\$|✓)/g);
  return parts.map((t, i) => t === "" ? null : <span key={i} className={
    /^"/.test(t) ? "s" : /^#/.test(t) ? "c" : /^(for|in|if|not|return|while|def|interface|assert|import|from)$/.test(t) ? "k" : t === "$" || t === "✓" ? "p" : undefined}>{t}</span>);
}

function Art({ c, k, look }: { c: HeroCourse; k: number; look: CardLook }) {
  const no = String(k + 1).padStart(2, "0");
  if (look === "code") {
    const x = CODE[c.id];
    return (
      <span className="uh-rcard-art is-code">
        <span className="uh-code-tab"><i /><i /><i /><span>{x.file}</span></span>
        <span className="uh-code">{x.lines.map((l, i) => <span key={i} className="uh-code-line"><b>{i + 1}</b>{codeLine(l)}</span>)}</span>
      </span>
    );
  }
  if (look === "editorial") {
    const e = EDITORIAL[c.id];
    return (
      <span className="uh-rcard-art is-editorial" style={{ background: e.ink }}>
        <span className="uh-ed-no">{no}</span>
        <span className="uh-ed-tech">{e.tech}</span>
      </span>
    );
  }
  if (look === "terminal") {
    return (
      <span className="uh-rcard-art is-term">
        <span className="uh-code-tab"><i /><i /><i /><span>learner@labbox</span></span>
        <span className="uh-code">
          <span className="uh-code-line"><span className="p">$</span> labbox {c.live ? "start" : "notify"} {c.id}</span>
          {c.live
            ? <span className="uh-code-line"><span className="p">✓</span> machine ready in 41 s</span>
            : <span className="uh-code-line"><span className="w">●</span> coming soon</span>}
          {c.live && <span className="uh-code-line"><span className="p">✓</span> editor · terminal · real models</span>}
        </span>
      </span>
    );
  }
  if (look === "art" && ART[c.id]) {
    return <span className="uh-rcard-art is-pic"><img src={ART[c.id]} alt="" draggable={false} /></span>;
  }
  const g = LOOK[c.id];
  return (
    <span className="uh-rcard-art">
      <span className="uh-rcard-no">{no}</span>
      <span className="uh-rcard-glass">
        {g.logos ? g.logos.map((l) => <img key={l} src={`/logos/${l}.svg`} alt="" draggable={false} />) : ICON[c.id]}
      </span>
    </span>
  );
}

function Card({ c, k, rot, onPick, look }: { c: HeroCourse; k: number; rot: number; onPick: (k: number) => void; look: CardLook }) {
  const g = LOOK[c.id];
  const p = place(k, rot);
  const body = (
    <>
      <Art c={c} k={k} look={look} />
      <span className="uh-rcard-text">
        <span className={`uh-scard-tag ${c.live ? "is-live" : ""}`}>{c.live ? "AI lab" : "Coming soon"}</span>
        <strong>{c.title}</strong>
        <span className="uh-rcard-line">{c.line}</span>
      </span>
    </>
  );
  const ink = look === "editorial" ? EDITORIAL[c.id].ink : look === "gradient" ? g.c1 : "#c63f28";
  const style = { transform: p.transform, zIndex: p.zIndex, opacity: p.opacity, "--c1": ink, "--c2": look === "gradient" ? g.c2 : ink } as React.CSSProperties;
  const cls = `uh-rcard look-${look} ${p.front ? "is-front" : ""} ${p.far ? "is-far" : ""}`;
  if (p.front && c.live) {
    return <Link to={`/courses/${c.id}`} className={cls} style={style} draggable={false} aria-label={`${c.title}: ${c.line}`}>{body}</Link>;
  }
  return (
    <div className={cls} style={style} role={p.front ? undefined : "button"} tabIndex={-1} aria-hidden={p.front ? undefined : true}
      onClick={() => !p.front && onPick(k)}>{body}</div>
  );
}

export default function HeroStrip({ look = "gradient" }: { look?: CardLook }) {
  const [rot, setRot] = useState(0); // which card is in front, as a turn count (may grow past N: the ring keeps turning)
  const [live, setLive] = useState(0); // extra turn while dragging, in cards
  const [paused, setPaused] = useState(false);
  const drag = useRef<{ x: number; moved: boolean } | null>(null);
  const still = typeof window !== "undefined" && window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
  useEffect(() => {
    if (paused || still) return;
    const t = window.setInterval(() => setRot((r) => r + 1), SECONDS * 1000);
    return () => window.clearInterval(t);
  }, [paused, still]);
  const front = ((Math.round(rot) % N) + N) % N;
  // a card at the side comes to the front the short way round
  const pick = (k: number) => setRot((r) => { let d = (k - r) % N; if (d > N / 2) d -= N; if (d < -N / 2) d += N; return r + d; });
  const onDown = (e: React.PointerEvent) => { if (e.button === 0) drag.current = { x: e.clientX, moved: false }; };
  const onMove = (e: React.PointerEvent) => {
    const d = drag.current;
    if (!d) return;
    const dx = e.clientX - d.x;
    if (!d.moved && Math.abs(dx) > 6) { d.moved = true; (e.currentTarget as HTMLElement).setPointerCapture(e.pointerId); }
    if (d.moved) setLive(-dx / STEP_PX);
  };
  const onUp = () => {
    const d = drag.current;
    if (!d) return;
    if (d.moved) setRot((r) => Math.round(r + live));
    setLive(0);
    window.setTimeout(() => { drag.current = null; }, 0);
  };
  const onClickCapture = (e: React.MouseEvent) => { if (drag.current?.moved) { e.preventDefault(); e.stopPropagation(); } };
  return (
    <div className="uh-ring-wrap" role="region" aria-roledescription="carousel" aria-label="LabBox AI courses"
      onMouseEnter={() => setPaused(true)} onMouseLeave={() => setPaused(false)}>
      <div className={`uh-ring ${live ? "is-dragging" : ""}`} aria-live="polite"
        onPointerDown={onDown} onPointerMove={onMove} onPointerUp={onUp} onPointerCancel={onUp} onClickCapture={onClickCapture}>
        {C.map((c, k) => <Card key={c.id} c={c} k={k} rot={rot + live} onPick={pick} look={look} />)}
      </div>
      <div className="uh-strip-nav">
        <button type="button" className="uh-strip-arrow" aria-label="Previous course" onClick={() => setRot((r) => r - 1)}>‹</button>
        <span className="uh-strip-count">{front + 1} / {N}</span>
        <button type="button" className="uh-strip-arrow" aria-label="Next course" onClick={() => setRot((r) => r + 1)}>›</button>
      </div>
    </div>
  );
}

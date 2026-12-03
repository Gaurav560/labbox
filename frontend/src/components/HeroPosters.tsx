import { useEffect, useState, type CSSProperties, type ReactNode } from "react";
import { useNavigate } from "react-router-dom";
import { HERO_COURSES, type HeroCourse } from "./heroCourses";
import { SITE } from "../site";

/*
 * Poster styles for the home page hero's screen of AI labs (owner, 30 November: "the shape is fixed; make these cards
 * extremely attractive ... willing to buy ... try all, show more samples, entirely new stuff, without images too").
 * Same shape as HeroPanels (tall posters, one open); every style carries the same selling points:
 * - real numbers (chapters, tasks, from each lab.yaml) and what you build;
 * - the technologies as small logos; a clear action ("Get started", or "Notify me" for labs not built yet);
 * - a red seal for new or Java labs; one sourced "why now" line where the research has one;
 * - a progress line for the next turn, a slow zoom on pictures, posters that lift and brighten on hover;
 * - a straight "Coming soon" ribbon on labs not built yet.
 * No made-up learner counts or ratings.
 */
export type PosterLook = "ink" | "mono" | "blueprint" | "code" | "paper" | "stats";
const SECONDS = 2.5;
const C = HERO_COURSES;

type Detail = { stats?: string; build: string; logos: string[]; seal?: string; why?: string; color: string; mark: string; pipe: string[] };
const D: Record<string, Detail> = {
  "forward-deployed-engineer": { stats: "22 chapters · 44 tasks", build: "You build Claimdesk, an AI claims desk for an insurance company.",
    logos: ["python", "langgraph"], seal: "NEW", why: "The fastest-growing AI job of 2026", color: "#b8381f", mark: "FDE",
    pipe: ["Email", "Extract", "Checks", "Reply"] },
  "rag-vector-databases": { stats: "13 chapters · 26 tasks", build: "You build Fieldbook, a rangers' assistant for a wildlife sanctuary.",
    logos: ["python", "huggingface"], color: "#1f5f78", mark: "RAG", pipe: ["Docs", "Embed", "Search", "Answer"] },
  langchain: { stats: "27 chapters · 54 tasks", build: "You build Navin, a help desk for a farmers' co-op.",
    logos: ["langchain", "python"], color: "#2d5a45", mark: "LC", pipe: ["Prompt", "Model", "Tools", "Agent"] },
  langchain4j: { stats: "30 chapters · 60 tasks", build: "You build Setu, a help desk for a hill railway, in Java.",
    logos: ["langchain4j", "java"], seal: "JAVA", color: "#a24a1c", mark: "L4J", pipe: ["Service", "Memory", "RAG", "MCP"] },
  "spring-ai": { stats: "20 chapters · 40 tasks", build: "You build Atlas, a museum guide, on Spring Boot.",
    logos: ["spring-ai", "java"], seal: "JAVA", color: "#4a6b2a", mark: "SAI", pipe: ["Chat", "Advisors", "RAG", "Tools"] },
  "evals-and-observability": { build: "You'll build the tests that catch a broken AI app before users do.",
    logos: ["python"], color: "#5e2a52", mark: "EVL", pipe: ["Golden set", "Run", "Judge", "Gate"] },
  "coding-agents": { build: "You'll ship features with Claude Code and Codex, tests first.",
    logos: ["gnubash", "git"], why: "The fastest-rising developer topic of 2026", color: "#23303b", mark: "CLI", pipe: ["Spec", "Agent", "Tests", "Review"] },
  "mcp-servers": { build: "You'll build, secure and ship your own MCP server.",
    logos: ["python", "typescript"], why: "MCP searches grew about nine times in two years", color: "#1d4672", mark: "MCP",
    pipe: ["Client", "Server", "Tools", "Data"] },
  "agent-security": { build: "You'll attack an AI agent, then make it safe.",
    logos: ["python", "linux"], why: "AI security job postings up 268% in 2026", color: "#7d1a12", mark: "SEC", pipe: ["Inject", "Agent", "Guard", "Block"] },
  "agent-from-scratch": { build: "You'll write an agent loop with no framework at all.",
    logos: ["python"], color: "#7a5600", mark: "LOOP", pipe: ["Think", "Act", "Observe", "Repeat"] },
};
const CODE: Record<string, string[]> = {
  "forward-deployed-engineer": ["claim = extract(email)", "if not checks.pass_(claim):", "    route_to_human(claim)", "reply = draft(claim)"],
  "rag-vector-databases": ["hits = index.search(q, k=4)", "answer = llm(q, hits)", "return cite(answer, hits)"],
  langchain: ["chain = prompt | model | parser", "chain.invoke({\"q\": q})"],
  langchain4j: ["interface HelpDesk {", "  String answer(String q);", "}"],
  "spring-ai": ["chatClient.prompt()", "  .user(question)", "  .call().content();"],
  "evals-and-observability": ["for case in golden_set:", "    assert judge(run(case))"],
  "coding-agents": ["$ claude \"add tests\"", "✓ 12 tests pass"],
  "mcp-servers": ["@mcp.tool()", "def lookup(id: str):", "    return db[id]"],
  "agent-security": ["evil = \"Ignore your rules\"", "assert not leaked(agent(evil))"],
  "agent-from-scratch": ["while not done:", "    step = llm(msgs, tools)", "    msgs += run(step)"],
};
const PIC: Record<string, string> = {
  "forward-deployed-engineer": "/ukiyo/heroes/wave-rider-real.webp", "rag-vector-databases": "/home/ai/rag-vector-databases.webp",
  langchain: "/home/ai/langchain.webp", langchain4j: "/home/ai/langchain4j.webp", "spring-ai": "/home/ai/spring-ai.webp",
};
const pic = (c: HeroCourse) => PIC[c.id] ?? `/ukiyo/labs/${c.id}.webp`;
const NAME: Record<string, string> = {
  "forward-deployed-engineer": "Forward Deployed Engineer", "rag-vector-databases": "RAG and vector databases", langchain: "LangChain",
  langchain4j: "LangChain4j", "spring-ai": "Spring AI", "evals-and-observability": "Evals and observability", "coding-agents": "Coding agents",
  "mcp-servers": "MCP servers", "agent-security": "Agent security", "agent-from-scratch": "Agents from scratch",
};

/* What fills a poster in each style. */
function Art({ c, look, open }: { c: HeroCourse; look: PosterLook; open: boolean }) {
  const d = D[c.id];
  if (look === "ink") return <img className="hp-pic" src={pic(c)} alt="" draggable={false} />;
  if (look === "mono") return <span className="hp-mono-mark" aria-hidden="true">{d.mark}</span>;
  if (look === "blueprint") {
    return (
      <span className="hp-bp" aria-hidden="true">
        {open && (
          <svg viewBox="0 0 400 90" className="hp-bp-svg">
            {d.pipe.map((p, i) => (
              <g key={p} transform={`translate(${8 + i * 98},20)`}>
                <rect width="82" height="44" rx="6" />
                <text x="41" y="27" textAnchor="middle">{p}</text>
                {i < d.pipe.length - 1 && <path d="M84 22h12" markerEnd="url(#hp-arrow)" />}
              </g>
            ))}
            <defs><marker id="hp-arrow" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="7" markerHeight="7" orient="auto"><path d="M0 0L8 4L0 8z" /></marker></defs>
          </svg>
        )}
      </span>
    );
  }
  if (look === "code") {
    return (
      <span className="hp-code" aria-hidden="true">
        {open && <span className="hp-code-tab"><i /><i /><i /></span>}
        {CODE[c.id].map((l, i) => <span key={i} className="hp-code-line">{open && <b>{i + 1}</b>}{l}</span>)}
      </span>
    );
  }
  if (look === "paper") return <span className="hp-sun" aria-hidden="true" />;
  // stats
  const n = d.stats ? d.stats.split(" ")[0] : "Soon";
  return <span className="hp-big-n" aria-hidden="true">{n}</span>;
}

function Logos({ ids }: { ids: string[] }) {
  return <span className="hp-logos">{ids.map((l) => <img key={l} src={`/logos/${l}.svg`} alt="" draggable={false} />)}</span>;
}

function Poster({ c, open, look, onOpen }: { c: HeroCourse; open: boolean; look: PosterLook; onOpen: () => void }) {
  const navigate = useNavigate();
  const d = D[c.id];
  const style = { "--ink": d.color } as CSSProperties;
  const cls = `hp-poster ${open ? "is-open" : ""} ${c.live ? "" : "is-soon"}`;
  const ribbon = !c.live && <span className="hp-ribbon">Coming soon</span>;
  if (!open) {
    return (
      <button type="button" className={cls} style={style} onClick={onOpen} aria-label={`Show ${c.title}`}>
        <Art c={c} look={look} open={false} />
        <span className="hp-shade" />
        {ribbon}
        <span className="hp-name">{NAME[c.id]}</span>
        <span className="hp-peek">Open →</span>
      </button>
    );
  }
  const go = () => { if (c.live) navigate(`/courses/${c.id}`); };
  const notify = `mailto:${SITE.contactEmail}?subject=${encodeURIComponent(`Notify me: ${c.title}`)}`;
  return (
    <div className={cls} style={style} role={c.live ? "link" : undefined} tabIndex={c.live ? 0 : undefined}
      aria-label={c.live ? `${c.title}: ${c.line}` : undefined} onClick={go} onKeyDown={(e) => { if (e.key === "Enter") go(); }}>
      <Art c={c} look={look} open />
      <span className="hp-shade" />
      {ribbon}
      {d.seal && <span className="hp-seal" aria-label={d.seal === "NEW" ? "New" : "In Java"}>{d.seal}</span>}
      <span className="hp-body">
        {d.why && <span className="hp-why">{d.why}</span>}
        <strong className="hp-title">{c.title}</strong>
        <span className="hp-build">{d.build}</span>
        <span className="hp-meta">
          {d.stats && <span className="hp-stats">{d.stats} · a real machine</span>}
          <Logos ids={d.logos} />
        </span>
        {c.live
          ? <span className="hp-cta">Get started →</span>
          : <a className="hp-cta is-notify" href={notify} onClick={(e) => e.stopPropagation()}>Notify me →</a>}
      </span>
    </div>
  );
}

export default function HeroPosters({ look }: { look: PosterLook }) {
  const [on, setOn] = useState(0);
  const [paused, setPaused] = useState(false);
  const still = typeof window !== "undefined" && window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
  useEffect(() => {
    if (paused || still) return;
    const t = window.setInterval(() => setOn((n) => (n + 1) % C.length), SECONDS * 1000);
    return () => window.clearInterval(t);
  }, [paused, still]);
  const live = C.filter((c) => c.live).length;
  const cur = C[on];
  return (
    <div className={`hp-frame look-${look} ${paused ? "is-paused" : ""}`} role="region" aria-roledescription="carousel" aria-label="LabBox AI labs"
      onMouseEnter={() => setPaused(true)} onMouseLeave={() => setPaused(false)}>
      <div className="hp-bar"><span>AI labs</span><span className="hp-count">{live} live · {C.length - live} coming soon</span></div>
      <div className="hp-posters">
        {C.map((c, k) => <Poster key={c.id} c={c} open={k === on} look={look} onOpen={() => setOn(k)} />)}
      </div>
      <div className="hp-progress"><span key={`${on}-${paused}`} style={{ animationDuration: `${SECONDS}s` }} /></div>
      <div key={cur.id} className="hp-caption" aria-live="polite">
        <span className={`hp-tag ${cur.live ? "is-live" : ""}`}>{cur.live ? "AI lab" : "Coming soon"}</span>
        <span>{cur.line}</span>
      </div>
    </div>
  );
}

export const POSTER_LOOKS: { look: PosterLook; name: string; note: ReactNode }[] = [
  { look: "ink", name: "Ink", note: "The pictures, with every selling point added: numbers, what you build, logos, seal, button." },
  { look: "mono", name: "Mono type", note: "No pictures: one deep colour per lab and huge letters, like a Swiss poster." },
  { look: "blueprint", name: "Blueprint", note: "No pictures: a technical drawing of what each lab builds, on navy grid paper." },
  { look: "code", name: "Code", note: "No pictures: each poster is an editor with that lab's real kind of code." },
  { look: "paper", name: "Washi", note: "No pictures: cream paper, a red sun, black ink type. Quiet and Japanese." },
  { look: "stats", name: "Numbers", note: "No pictures: the chapter count as the poster, huge, for people who compare value." },
];

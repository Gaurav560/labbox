import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { HERO_COURSES, type HeroCourse } from "./heroCourses";
import { isBoard, isThemed, PosterFill, type HeroFill } from "./heroFills";

/*
 * The home page hero's course panels (owner, 30 November, after a Netflix concept by Sandhill Studio: "this design ...
 * whenever someone clicks any card it opens like that, and when one clicks the big card it opens the course page ...
 * modern + Japanese design mix"). A dark screen of tall posters, one open and wide with the course's name, label and
 * what it teaches; a click on a closed poster opens it, a click on the open one goes to the course page. The open
 * poster moves on by itself every few seconds (paused while the pointer is over the screen; still for reduced motion).
 * Built courses show the woodblock-style artwork made for them; the five coming soon show their woodblock print.
 */
const SECONDS = 2.5;
const C = HERO_COURSES;
const ART: Record<string, string> = {
  "forward-deployed-engineer": "/ukiyo/heroes/wave-rider-real.webp",
  "rag-vector-databases": "/home/ai/rag-vector-databases.webp",
  langchain: "/home/ai/langchain.webp",
  langgraph: "/home/ai/langgraph.webp",
  langchain4j: "/home/ai/langchain4j.webp",
  "spring-ai": "/home/ai/spring-ai.webp",
};
const art = (c: HeroCourse) => ART[c.id] ?? `/ukiyo/labs/${c.id}.webp`;
// Names on the slim posters, written vertically (owner, 30 November: "only title vertically"; no numbers).
const POSTER: Record<string, string> = {
  "forward-deployed-engineer": "Forward Deployed Engineer", "rag-vector-databases": "RAG and vector databases", langchain: "LangChain",
  langchain4j: "LangChain4j", "spring-ai": "Spring AI", "evals-and-observability": "Evals and observability",
  "coding-agents": "Coding agents", "mcp-servers": "MCP servers", "ai-security": "AI security", "agent-from-scratch": "Agents from scratch",
};

function Panel({ c, k, open, onOpen, fill }: { c: HeroCourse; k: number; open: boolean; onOpen: () => void; fill: HeroFill }) {
  const inner = (
    <>
      {fill === "pictures"
        ? <img src={art(c)} alt="" draggable={false} loading={k < 3 ? "eager" : "lazy"} />
        : <PosterFill fill={fill} c={c} open={open} k={k} />}
      <span className="uh-poster-shade" />
      {open ? (
        <span className="uh-poster-body">
          <strong>{c.title}</strong>
          {c.live && <span className="uh-poster-go" aria-hidden="true">→</span>}
        </span>
      ) : (
        <span className="uh-poster-name">{POSTER[c.id] ?? c.short}</span>
      )}
    </>
  );
  const cls = `uh-poster ${open ? "is-open" : ""} ${c.live ? "" : "is-soon"} fill-${fill}`;
  if (open && c.live) return <Link to={`/courses/${c.id}`} className={cls} draggable={false} aria-label={`${c.title}: ${c.line}`}>{inner}</Link>;
  if (open) return <div className={cls} aria-label={`${c.title}, coming soon: ${c.line}`}>{inner}</div>;
  return <button type="button" className={cls} onClick={onOpen} aria-label={`Show ${c.title}`}>{inner}</button>;
}

export default function HeroPanels({ fill = "pictures" }: { fill?: HeroFill }) {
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
    <div className={`uh-screen-frame ${fill === "pictures" ? "" : `fill-${fill}`} ${isBoard(fill) ? "is-board" : ""} ${isThemed(fill) ? "is-themed" : ""}`} role="region" aria-roledescription="carousel" aria-label="LabBox AI labs"
      onMouseEnter={() => setPaused(true)} onMouseLeave={() => setPaused(false)} onFocus={() => setPaused(true)} onBlur={() => setPaused(false)}>
      <div className="uh-screen-bar">
        <span>AI labs</span>
        <span className="uh-screen-count">{live} live · {C.length - live} coming soon</span>
      </div>
      <div className="uh-posters">
        {C.map((c, k) => <Panel key={c.id} c={c} k={k} open={k === on} onOpen={() => setOn(k)} fill={fill} />)}
      </div>
      {/* The open course's label and what it teaches, below the posters (owner, 30 November) */}
      <div key={cur.id} className="uh-screen-caption" aria-live="polite">
        <span className={`uh-poster-tag ${cur.live ? "is-live" : ""}`}>{cur.live ? "AI lab" : "Coming soon"}</span>
        <span className="uh-screen-line">{cur.line}</span>
      </div>
    </div>
  );
}

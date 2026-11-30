import { useEffect, useState, type ReactNode } from "react";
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
const ART: Record<string, string> = {
  "forward-deployed-engineer": "/ukiyo/heroes/wave-rider-real.webp",
  "rag-vector-databases": "/home/ai/rag-vector-databases.webp",
  langchain: "/home/ai/langchain.webp",
  langgraph: "/home/ai/langgraph.webp",
  langchain4j: "/home/ai/langchain4j.webp",
  "spring-ai": "/home/ai/spring-ai.webp",
};
const svg = (d: ReactNode) => (
  <svg viewBox="0 0 48 48" width="56" height="56" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">{d}</svg>
);
const ICON: Record<string, ReactNode> = {
  "evals-and-observability": svg(<><path d="M8 38h32" /><path d="M12 32l8-9 7 6 11-14" /><circle cx="38" cy="15" r="2.5" /></>),
  "coding-agents": svg(<><rect x="6" y="9" width="36" height="28" rx="3" /><path d="M14 19l5 4-5 4M23 28h10" /></>),
  "mcp-servers": svg(<><rect x="6" y="8" width="14" height="12" rx="2" /><rect x="28" y="8" width="14" height="12" rx="2" /><rect x="17" y="30" width="14" height="12" rx="2" /><path d="M13 20v5h22v-5M24 25v5" /></>),
  "ai-security": svg(<><path d="M24 5l15 6v11c0 10-6.5 17-15 21C15.5 39 9 32 9 22V11z" /><path d="M18 24l4.5 4.5L31 20" /></>),
  "agent-from-scratch": svg(<><circle cx="24" cy="24" r="6" /><path d="M24 6v6M24 36v6M6 24h6M36 24h6M11 11l4 4M33 33l4 4M37 11l-4 4M15 33l-4 4" /></>),
};

function Card({ c, place }: { c: HeroCourse; place: "centre" | "near" }) {
  const art = ART[c.id];
  const body = (
    <>
      <span className={`uh-scard-art ${art ? "" : "is-icon"}`}>{art ? <img src={art} alt="" loading="lazy" /> : ICON[c.id]}</span>
      <span className="uh-scard-text">
        <span className={`uh-scard-tag ${c.live ? "is-live" : ""}`}>{c.live ? "AI lab" : "Coming soon"}</span>
        <strong>{c.title}</strong>
        {place === "centre" && <span className="uh-scard-line">{c.line}</span>}
        {place === "centre" && c.live && <span className="uh-scard-go">See the course →</span>}
      </span>
    </>
  );
  const cls = `uh-scard is-${place}`;
  return c.live
    ? <Link to={`/courses/${c.id}`} className={cls} tabIndex={place === "centre" ? 0 : -1}>{body}</Link>
    : <div className={cls}>{body}</div>;
}

export default function HeroStrip() {
  const [i, setI] = useState(0);
  const [paused, setPaused] = useState(false);
  const still = typeof window !== "undefined" && window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
  useEffect(() => {
    if (paused || still) return;
    const t = window.setInterval(() => setI((k) => (k + 1) % C.length), SECONDS * 1000);
    return () => window.clearInterval(t);
  }, [paused, still]);
  const at = (d: number) => C[(i + d + C.length) % C.length];
  return (
    <div className="uh-strip" role="region" aria-roledescription="carousel" aria-label="LabBox AI courses"
      onMouseEnter={() => setPaused(true)} onMouseLeave={() => setPaused(false)}>
      <div className="uh-strip-cards" aria-live="polite">
        {[-1, 0, 1].map((d) => <Card key={`${at(d).id}${d}`} c={at(d)} place={d === 0 ? "centre" : "near"} />)}
      </div>
      <div className="uh-strip-nav">
        <button type="button" className="uh-strip-arrow" aria-label="Previous course" onClick={() => setI((i - 1 + C.length) % C.length)}>‹</button>
        <span className="uh-strip-count">{i + 1} / {C.length}</span>
        <button type="button" className="uh-strip-arrow" aria-label="Next course" onClick={() => setI((i + 1) % C.length)}>›</button>
      </div>
    </div>
  );
}

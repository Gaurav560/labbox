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
      </span>
    </>
  );
  const cls = `uh-scard is-${place}`;
  return c.live
    ? <Link to={`/courses/${c.id}`} className={cls} tabIndex={place === "centre" ? 0 : -1} draggable={false}
        aria-label={`${c.title}: ${c.line}`}>{body}</Link>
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
  // Dragging (owner, 30 November: "move left and right all the cards via my mouse"): the cards follow the pointer, and
  // a drag past STEP pixels moves one course along; a click that was really a drag never opens the card.
  const STEP = 60;
  const drag = useRef<{ x: number; dx: number; moved: boolean } | null>(null);
  const [dx, setDx] = useState(0);
  const go = (d: number) => setI((k) => (k + d + C.length) % C.length);
  const onDown = (e: React.PointerEvent) => {
    if (e.button !== 0) return;
    drag.current = { x: e.clientX, dx: 0, moved: false };
  };
  const onMove = (e: React.PointerEvent) => {
    const d = drag.current;
    if (!d) return;
    d.dx = e.clientX - d.x;
    if (!d.moved && Math.abs(d.dx) > 6) {
      d.moved = true; // a real drag: keep the pointer even if it leaves the cards (a plain click keeps its target)
      (e.currentTarget as HTMLElement).setPointerCapture(e.pointerId);
    }
    if (!d.moved) return;
    setDx(d.dx);
  };
  const onUp = () => {
    const d = drag.current;
    if (!d) return;
    if (d.dx <= -STEP) go(1);
    else if (d.dx >= STEP) go(-1);
    setDx(0);
    window.setTimeout(() => { drag.current = null; }, 0);
  };
  const onClickCapture = (e: React.MouseEvent) => {
    if (drag.current?.moved) { e.preventDefault(); e.stopPropagation(); }
  };
  return (
    <div className="uh-strip" role="region" aria-roledescription="carousel" aria-label="LabBox AI courses"
      onMouseEnter={() => setPaused(true)} onMouseLeave={() => setPaused(false)}>
      <div className={`uh-strip-cards ${dx ? "is-dragging" : ""}`} aria-live="polite" style={{ transform: dx ? `translateX(${dx}px)` : undefined }}
        onPointerDown={onDown} onPointerMove={onMove} onPointerUp={onUp} onPointerCancel={onUp} onClickCapture={onClickCapture}>
        {[-1, 0, 1].map((d) => <Card key={`${at(d).id}${d}`} c={at(d)} place={d === 0 ? "centre" : "near"} />)}
      </div>
      <div className="uh-strip-nav">
        <button type="button" className="uh-strip-arrow" aria-label="Previous course" onClick={() => go(-1)}>‹</button>
        <span className="uh-strip-count">{i + 1} / {C.length}</span>
        <button type="button" className="uh-strip-arrow" aria-label="Next course" onClick={() => go(1)}>›</button>
      </div>
    </div>
  );
}

import { useEffect, useState, type CSSProperties } from "react";
import { Link } from "react-router-dom";
import { HERO_COURSES, type HeroCourse } from "./heroCourses";
import { isBoard, isThemed, labMeta, PosterFill, type HeroFill } from "./heroFills";

/* Topic first, picture kept (owner, 1 December: "these images take more focus than the topic itself", then, of a solid
 * panel and a tinted print: "both take the beauty of the image"): ?tone=cinema keeps the print in full colour and calms
 * only the corner behind the words (a frosted fade), where the topic sits large: kicker, name, promise, logo, button. */
// Five last variants (owner: "last time show me 5 variants"), the print always whole: cartouche (a vertical title label,
// as on the prints themselves), label (a museum wall label on the print), mat (the print framed in a cream mat, the
// words below it), band (the print above, a solid band of words below), glass (a small frosted card on the print).
type Tone = "" | "cinema" | "cartouche" | "label" | "mat" | "band" | "glass";
const TONES: Tone[] = ["cinema", "cartouche", "label", "mat", "band", "glass"];
const TONE: Tone = (() => {
  // The lean title slip is the default (owner, 1 December: "this one I like"); ?tone= still shows the others.
  try { const t = new URLSearchParams(window.location.search).get("tone") as Tone; return TONES.includes(t) ? t : "cartouche"; } catch { return "cartouche"; }
})();

/*
 * The home page hero's course panels (owner, 30 November, after a Netflix concept by Sandhill Studio: "this design ...
 * whenever someone clicks any card it opens like that, and when one clicks the big card it opens the course page ...
 * modern + Japanese design mix"). A dark screen of tall posters, one open and wide with the course's name, label and
 * what it teaches; a click on a closed poster opens it, a click on the open one goes to the course page. The open
 * poster moves on by itself every few seconds (paused while the pointer is over the screen; still for reduced motion).
 * Built courses show the woodblock-style artwork made for them; the five coming soon show their woodblock print.
 */
const SECONDS = 2.5;
const FIRST_EXTRA = 1.5; // Forward Deployed Engineer, the first poster, stays this much longer (owner, 1 December)
const C = HERO_COURSES;
// The posters' pictures (owner, 1 December: "find new pictures, very cool ones", then "go with set B"): public-domain
// prints by Hiroshige, Hokusai and Kuniyoshi from the Art Institute of Chicago; credits in public/ukiyo/hero-new/CREDITS.txt.
const art = (c: HeroCourse) => `/ukiyo/hero-new/${c.id}.webp`;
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
      {open && TONE === "cinema" && <span className="uh-frost" />}
      {open && TONE === "cartouche" ? (
        // The owner's pick (1 December): a lean vertical title slip at the top right, and a lean note with the logo and promise.
        <>
          <span className="uh-cart2"><b>{c.short}</b></span>
          <span className="uh-slip"><img src={`/logos/${labMeta(c).logo}.svg`} alt="" draggable={false} /><span>{c.line}</span></span>
        </>
      ) : open && TONE ? (
        <span className="uh-poster-body is-topic">
          <span className="uh-topic">
            <span className="uh-topic-kicker">{c.live ? "AI lab" : "Coming soon"}{labMeta(c).size && c.live ? ` · ${labMeta(c).size}` : ""}</span>
            <strong>{c.title}</strong>
            <span className="uh-topic-line">{c.line}</span>
            <span className="uh-topic-foot">
              <img className="uh-topic-logo" src={`/logos/${labMeta(c).logo}.svg`} alt="" draggable={false} />
              {c.live && <span className="uh-topic-cta">Start the lab →</span>}
            </span>
          </span>
        </span>
      ) : open ? (
        <span className="uh-poster-body">
          <strong>{c.title}</strong>
          {c.live && <span className="uh-poster-go" aria-hidden="true">→</span>}
        </span>
      ) : (
        <span className="uh-poster-name">{POSTER[c.id] ?? c.short}</span>
      )}
    </>
  );
  const tint = { "--deep": labMeta(c).deep } as CSSProperties;
  const cls = `uh-poster ${open ? "is-open" : ""} ${c.live ? "" : "is-soon"} fill-${fill} ${TONE ? `tone-${TONE}` : ""}`;
  if (open && c.live) return <Link to={`/courses/${c.id}`} className={cls} style={tint} draggable={false} aria-label={`${c.title}: ${c.line}`}>{inner}</Link>;
  if (open) return <div className={cls} style={tint} aria-label={`${c.title}, coming soon: ${c.line}`}>{inner}</div>;
  return <button type="button" className={cls} style={tint} onClick={onOpen} aria-label={`Show ${c.title}`}>{inner}</button>;
}

export default function HeroPanels({ fill = "pictures" }: { fill?: HeroFill }) {
  const [on, setOn] = useState(0);
  const [paused, setPaused] = useState(false);
  const still = typeof window !== "undefined" && window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
  useEffect(() => {
    if (paused || still) return;
    const wait = (SECONDS + (C[on].id === "forward-deployed-engineer" ? FIRST_EXTRA : 0)) * 1000;
    const t = window.setTimeout(() => setOn((n) => (n + 1) % C.length), wait);
    return () => window.clearTimeout(t);
  }, [on, paused, still]);
  const live = C.filter((c) => c.live).length;
  const cur = C[on];
  return (
    <div className={`uh-screen-frame ${TONE ? "has-topic" : ""} ${fill === "pictures" ? "" : `fill-${fill}`} ${isBoard(fill) ? "is-board" : ""} ${isThemed(fill) ? "is-themed" : ""}`} role="region" aria-roledescription="carousel" aria-label="LabBox AI labs"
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

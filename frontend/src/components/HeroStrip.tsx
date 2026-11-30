import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { HERO_COURSES, type HeroCourse } from "./heroCourses";

/*
 * The home page hero's film strip of AI courses (owner, 30 November, design 6 of /hero-lab: "this type of card will be
 * much cooler"): the centre card large (its print, label, name and what it teaches), its neighbours smaller. It moves on
 * every few seconds, the Forward Deployed Engineer first; arrows and a pause while the pointer is over it; still for
 * people who ask for less motion. Built courses link to their course page.
 */
const SECONDS = 3;
const C = HERO_COURSES;

function Card({ c, place }: { c: HeroCourse; place: "centre" | "near" | "far" }) {
  const body = (
    <>
      <img src={`/ukiyo/labs/${c.id}.webp`} alt="" loading="lazy" />
      <span className="uh-scard-text">
        <span className={`uh-scard-tag ${c.live ? "is-live" : ""}`}>{c.live ? "AI lab" : "Coming soon"}</span>
        <strong>{c.title}</strong>
        {place === "centre" && <span className="uh-scard-line">{c.line}</span>}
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
      <button type="button" className="uh-strip-arrow" aria-label="Previous course" onClick={() => setI((i - 1 + C.length) % C.length)}>‹</button>
      <div className="uh-strip-cards" aria-live="polite">
        {[-2, -1, 0, 1, 2].map((d) => (
          <Card key={`${at(d).id}${d}`} c={at(d)} place={d === 0 ? "centre" : Math.abs(d) === 1 ? "near" : "far"} />
        ))}
      </div>
      <button type="button" className="uh-strip-arrow" aria-label="Next course" onClick={() => setI((i + 1) % C.length)}>›</button>
    </div>
  );
}

import { useEffect, useRef, useState, type CSSProperties, type ReactNode } from "react";
import { Link } from "react-router-dom";
import { HERO_COURSES, type HeroCourse } from "../components/heroCourses";
import HeroStrip, { type CardLook } from "../components/HeroStrip";
import HeroPosters, { POSTER_LOOKS } from "../components/HeroPosters";
import "./hero-lab.css";

/*
 * Hero designs side by side (owner, 30 November: "how many designs can you show me at once ... I need something with
 * modern design also"). Development only (/hero-lab): eight working heroes, each showing the AI courses with the Forward
 * Deployed Engineer first, the built AI labs, then the five planned next. The owner picks one by its number; only that
 * one goes onto the home page.
 */
const C = HERO_COURSES;
const print = (c: HeroCourse) => `/ukiyo/labs/${c.id}.webp`;
const tag = (c: HeroCourse) => (c.live ? "AI lab" : "Coming soon");

function useCycle(n: number, ms: number): [number, (i: number) => void, (p: boolean) => void] {
  const [i, setI] = useState(0);
  const [paused, setPaused] = useState(false);
  useEffect(() => {
    if (paused) return;
    const t = window.setInterval(() => setI((k) => (k + 1) % n), ms);
    return () => window.clearInterval(t);
  }, [n, ms, paused]);
  return [i, setI, setPaused];
}

function Pitch({ dark = false }: { dark?: boolean }) {
  return (
    <div className={`hl-pitch ${dark ? "is-dark" : ""}`}>
      <p className="hl-eyebrow">LabBox by Telusko</p>
      <h1>The AI wave is here. <em>Learn to ride it.</em></h1>
      <p className="hl-lead">Build real AI apps in your browser. A lab machine with an editor, a terminal and real models is ready in about a minute.</p>
      <Link className="hl-cta" to="/login?signup=1">Get started →</Link>
    </div>
  );
}

function Tag({ c }: { c: HeroCourse }) {
  return <span className={`hl-tag ${c.live ? "is-live" : ""}`}>{tag(c)}</span>;
}

/* 1. The live hero today, as the baseline. */
function Original() {
  return (
    <div className="hl-original">
      <Pitch />
      <div className="hl-original-print"><img src="/ukiyo/heroes/hiroshige-coast.webp" alt="" /></div>
    </div>
  );
}

/* 2. A departure board: every course in a list, each lit in turn. */
function Board() {
  const [i, setI, pause] = useCycle(C.length, 2200);
  return (
    <div className="hl-split">
      <Pitch />
      <div className="hl-board" onMouseEnter={() => pause(true)} onMouseLeave={() => pause(false)}>
        <div className="hl-board-head"><span>AI courses</span><span>status</span></div>
        {C.map((c, k) => (
          <button key={c.id} type="button" className={`hl-board-row ${k === i ? "is-on" : ""}`} onClick={() => setI(k)}>
            <span className="hl-board-no">{String(k + 1).padStart(2, "0")}</span>
            <span className="hl-board-name">{c.title}</span>
            <Tag c={c} />
          </button>
        ))}
        <p className="hl-board-line">{C[i].line}</p>
      </div>
    </div>
  );
}

/* 3. The original hero with a band of course cards gliding under it. */
function Marquee() {
  const row = [...C, ...C];
  return (
    <div>
      <Original />
      <div className="hl-marquee" aria-label="AI courses">
        <div className="hl-marquee-track">
          {row.map((c, k) => (
            <div key={k} className="hl-mcard">
              <img src={print(c)} alt="" />
              <div><Tag c={c} /><strong>{c.title}</strong></div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

/* 4. A bento grid: the FDE large, the built labs medium, the coming ones small. */
function Bento() {
  const [fde, ...rest] = C;
  const live = rest.filter((c) => c.live);
  const soon = rest.filter((c) => !c.live);
  const Tile = ({ c, big = false }: { c: HeroCourse; big?: boolean }) => (
    <Link to={`/courses/${c.id}`} className={`hl-tile ${big ? "is-big" : ""}`} style={{ backgroundImage: `url(${print(c)})` }}>
      <span className="hl-tile-shade" />
      <span className="hl-tile-text"><Tag c={c} /><strong>{c.title}</strong>{big && <small>{c.line}</small>}</span>
    </Link>
  );
  return (
    <div className="hl-split">
      <Pitch />
      <div className="hl-bento">
        <Tile c={fde} big />
        {live.map((c) => <Tile key={c.id} c={c} />)}
        <div className="hl-bento-soon">
          <span className="hl-tag">Coming soon</span>
          {soon.map((c) => <span key={c.id} className="hl-soon-chip">{c.short}</span>)}
        </div>
      </div>
    </div>
  );
}

/* 5. A terminal that starts each course's lab machine, typed out. */
function Terminal() {
  const [i, setI] = useState(0);
  const [typed, setTyped] = useState("");
  const c = C[i];
  const cmd = c.live ? `labbox start ${c.id}` : `labbox notify ${c.id}`;
  useEffect(() => {
    setTyped("");
    let n = 0;
    const t = window.setInterval(() => {
      n += 1;
      setTyped(cmd.slice(0, n));
      if (n >= cmd.length) window.clearInterval(t);
    }, 38);
    const next = window.setTimeout(() => setI((k) => (k + 1) % C.length), 3400);
    return () => { window.clearInterval(t); window.clearTimeout(next); };
  }, [i, cmd]);
  const done = typed.length >= cmd.length;
  return (
    <div className="hl-split hl-term-wrap" style={{ backgroundImage: "url(/ukiyo/heroes/hiroshige-coast.webp)" }}>
      <Pitch />
      <div className="hl-term">
        <div className="hl-term-bar"><i /><i /><i /><span>learner@labbox</span></div>
        <pre>
          <span className="hl-term-prompt">$ </span>{typed}<span className="hl-caret" />{"\n"}
          {done && (c.live
            ? <><span className="ok">✓</span> machine ready in 41 s · editor, terminal, real models{"\n"}<span className="hl-term-title">{c.title}</span>{"\n"}<span className="dim">{c.line}</span></>
            : <><span className="soon">●</span> coming soon: we will tell you when it opens{"\n"}<span className="hl-term-title">{c.title}</span>{"\n"}<span className="dim">{c.line}</span></>)}
        </pre>
      </div>
    </div>
  );
}

/* 6. A film strip: the centre card large, its neighbours smaller. */
function Strip() {
  const [i, setI, pause] = useCycle(C.length, 3000);
  const at = (d: number) => C[(i + d + C.length) % C.length];
  return (
    <div className="hl-strip-wrap" onMouseEnter={() => pause(true)} onMouseLeave={() => pause(false)}>
      <Pitch />
      <div className="hl-strip">
        <button type="button" className="hl-strip-arrow" aria-label="Previous" onClick={() => setI((i - 1 + C.length) % C.length)}>‹</button>
        {[-2, -1, 0, 1, 2].map((d) => {
          const c = at(d);
          return (
            <div key={`${c.id}${d}`} className={`hl-scard ${d === 0 ? "is-centre" : Math.abs(d) === 1 ? "is-near" : "is-far"}`}>
              <img src={print(c)} alt="" />
              <div className="hl-scard-text"><Tag c={c} /><strong>{c.title}</strong>{d === 0 && <p>{c.line}</p>}</div>
            </div>
          );
        })}
        <button type="button" className="hl-strip-arrow" aria-label="Next" onClick={() => setI((i + 1) % C.length)}>›</button>
      </div>
    </div>
  );
}

/* 7. Modern: an aurora of soft colour behind big type and glass course cards, each glowing in turn. */
function Aurora() {
  const [i, setI, pause] = useCycle(C.length, 2400);
  return (
    <div className="hl-aurora">
      <div className="hl-blob a" /><div className="hl-blob b" /><div className="hl-blob c" />
      <div className="hl-aurora-inner">
        <span className="hl-pill">New · Forward Deployed Engineer</span>
        <h1>Learn AI by <span className="hl-grad">building it.</span></h1>
        <p className="hl-lead">Real machines in your browser. Real models. Every step checked.</p>
        <Link className="hl-cta is-glow" to="/login?signup=1">Get started →</Link>
        <div className="hl-glass-grid" onMouseEnter={() => pause(true)} onMouseLeave={() => pause(false)}>
          {C.map((c, k) => (
            <button key={c.id} type="button" className={`hl-glass ${k === i ? "is-on" : ""} ${c.live ? "" : "is-soon"}`} onClick={() => setI(k)}>
              <span className="hl-glass-tag">{tag(c)}</span>
              <strong>{c.title}</strong>
              {k === i && <small>{c.line}</small>}
            </button>
          ))}
        </div>
      </div>
    </div>
  );
}

/* 8. Modern: a dark grid with a spotlight on one big feature card; the course list beside it. */
function Spotlight() {
  const [i, setI, pause] = useCycle(C.length, 3000);
  const c = C[i];
  return (
    <div className="hl-spot">
      <div className="hl-spot-inner">
        <div className="hl-spot-left">
          <span className="hl-pill">LabBox by Telusko</span>
          <h1>Become the engineer <span className="hl-grad">AI companies hire.</span></h1>
          <p className="hl-lead">Hands-on AI labs on a real machine: agents, RAG, evals and the job of a Forward Deployed Engineer.</p>
          <Link className="hl-cta is-glow" to="/login?signup=1">Get started →</Link>
        </div>
        <div className="hl-spot-right" onMouseEnter={() => pause(true)} onMouseLeave={() => pause(false)}>
          <div key={c.id} className="hl-feature">
            <span className={`hl-glass-tag ${c.live ? "is-live" : ""}`}>{tag(c)}</span>
            <strong>{c.title}</strong>
            <p>{c.line}</p>
            {c.live && <Link to={`/courses/${c.id}`}>See the course →</Link>}
          </div>
          <ul className="hl-spot-list">
            {C.map((x, k) => (
              <li key={x.id}><button type="button" className={k === i ? "is-on" : ""} onClick={() => setI(k)}>{x.title}</button></li>
            ))}
          </ul>
        </div>
      </div>
    </div>
  );
}

const DESIGNS: { no: number; name: string; note: string; El: () => ReactNode; modern?: boolean }[] = [
  { no: 1, name: "Original", note: "Today's live hero, the baseline.", El: Original },
  { no: 2, name: "Departure board", note: "Every course in a list, each lit in turn.", El: Board },
  { no: 3, name: "Course marquee", note: "The original hero, with course cards gliding under it.", El: Marquee },
  { no: 4, name: "Bento grid", note: "FDE large, the built labs medium, the five coming soon as chips.", El: Bento },
  { no: 5, name: "Lab terminal", note: "A terminal starts each course's lab machine.", El: Terminal },
  { no: 6, name: "Film strip", note: "The centre card large, its neighbours smaller.", El: Strip },
  { no: 7, name: "Aurora (modern)", note: "Soft glowing colour, big type, glass course cards.", El: Aurora, modern: true },
  { no: 8, name: "Spotlight (modern)", note: "A dark grid, one big feature card, the course list beside it.", El: Spotlight, modern: true },
];

/* The card styles for the home page carousel (owner, 30 November), each in the real hero. */
const CARD_LOOKS: { look: CardLook; name: string; note: string }[] = [
  { look: "code", name: "A. Code", note: "Each card shows a few lines of that course's kind of code." },
  { look: "editorial", name: "B. Editorial", note: "One plain colour per course, a big number, the technologies in small print." },
  { look: "terminal", name: "C. Terminal", note: "A terminal starting that course's lab machine." },
  { look: "art", name: "D. Artwork", note: "The woodblock-style pictures made for the built courses." },
  { look: "gradient", name: "E. Gradient", note: "Today's version, for comparison." },
];

/* Poster styles for the chosen hero shape (owner, 30 November: "make these cards extremely attractive ... try all"). */
function PosterStyles() {
  return (
    <>
      {POSTER_LOOKS.map(({ look, name, note }, i) => (
        <section key={look} id={`posters-${look}`} className="hl-design">
          <header className="hl-design-head"><span className="hl-no">P{i + 1}</span><strong>{name}</strong><span>{note}</span></header>
          <div className="hl-frame u-home"><div className="uh-hero is-screen" style={{ width: "auto", marginLeft: 0, padding: "40px clamp(20px, 3vw, 48px)" }}>
            <h1 className="uh-hero-vert"><span className="uh-line">The AI wave is here.</span> <em className="uh-line">Learn to ride it.</em></h1>
            <div style={{ gridArea: "screen", minWidth: 0 }}><HeroPosters look={look} /></div>
          </div></div>
        </section>
      ))}
    </>
  );
}

function CardStyles() {
  return (
    <>
      {CARD_LOOKS.map(({ look, name, note }) => (
        <section key={look} id={`cards-${look}`} className="hl-design">
          <header className="hl-design-head"><span className="hl-no">{name[0]}</span><strong>{name.slice(3)}</strong><span>{note}</span></header>
          <div className="hl-frame u-home"><div className="uh-hero is-strip" style={{ padding: "48px clamp(20px, 5vw, 80px)" }}>
            <div className="uh-hero-text">
              <p className="uh-for">Only for serious upskillers and learners</p>
              <h1><span className="uh-line">The AI wave is here.</span> <em className="uh-line">Learn to ride it.</em></h1>
              <p className="uh-lead">Build real AI apps in your browser. A lab machine with an editor, a terminal and real models is ready in about a minute.</p>
            </div>
            <HeroStrip look={look} />
          </div></div>
        </section>
      ))}
    </>
  );
}

export default function HeroLab() {
  const top = useRef<HTMLDivElement>(null);
  useEffect(() => { document.title = "Hero designs · LabBox"; }, []);
  return (
    <div className="hl-page" ref={top}>
      <nav className="hl-nav">
        <strong>Poster styles</strong>
        {POSTER_LOOKS.map((d, i) => <a key={d.look} href={`#posters-${d.look}`} style={{ width: 38 }}>P{i + 1}</a>)}
        <strong style={{ marginLeft: 18 }}>Card styles</strong>
        {CARD_LOOKS.map((d) => <a key={d.look} href={`#cards-${d.look}`}>{d.name[0]}</a>)}
        <strong style={{ marginLeft: 18 }}>Hero designs</strong>
        {DESIGNS.map((d) => <a key={d.no} href={`#design-${d.no}`}>{d.no}</a>)}
      </nav>
      <PosterStyles />
      <CardStyles />
      {DESIGNS.map(({ no, name, note, El }) => (
        <section key={no} id={`design-${no}`} className="hl-design">
          <header className="hl-design-head"><span className="hl-no">{no}</span><strong>{name}</strong><span>{note}</span></header>
          <div className="hl-frame" style={{ "--n": no } as CSSProperties}><El /></div>
        </section>
      ))}
    </div>
  );
}

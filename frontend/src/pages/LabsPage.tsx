import { Fragment, useEffect, useState, type CSSProperties } from "react";
import Jarvis from "../components/Jarvis";
import { Link } from "react-router-dom";
import { api, type LabDetail, type LabSummary, type NextStep, type Slots } from "../api";
import { inkOn, labDeck, labTone, mix } from "../brand";
import RetroComputer from "../components/RetroComputer";
import { chapterNumber } from "../components/StatusBar";
import { useAuth } from "../auth";
import DrillCard from "../components/DrillCard";
import LabCover from "../components/LabCover";
import ProfileMenu from "../components/ProfileMenu";
import { LeagueCard, Ticker } from "../components/LeagueCard";
import Logo from "../components/Logo";
import Lost, { whyLost } from "../components/Lost";
import { useToast } from "../components/Toasts";
import ThemeButton from "../components/ThemeButton";
import LockIcon from "../components/LockIcon";
import { SHOW_UPCOMING, UPCOMING as COMING_FEATURES } from "../components/Upcoming";

export const TRACK_LABEL: Record<string, string> = {
  languages: "Languages",
  frameworks: "Frameworks",
  databases: "Databases",
  devops: "DevOps",
  "system-design": "System design",
  ai: "AI",
  cloud: "Cloud",
  aws: "AWS",
  interview: "Interview",
};

// The dashboard shows labs by category, in this order (owner, 23 November); a track missing here still shows, after these. A
// category in UPCOMING shows a quiet "coming soon" line without labs: "cloud" and "aws" stood there until 25 December, and go
// back in when a lab of theirs is being written.
export const CATEGORY_ORDER = ["ai", "languages", "frameworks", "system-design", "databases", "devops", "cloud", "aws", "interview"];
const UPCOMING = new Set<string>();
const LEVEL_ORDER: Record<string, number> = { beginner: 0, intermediate: 1, advanced: 2 };

type Listed = LabSummary & { listed?: boolean };
/** How many of these labs the site offers: an old short lab that only this learner still sees is shown, not counted. */
const offered = (labs: Listed[]) => labs.filter((l) => l.listed !== false).length;

function byCategory(labs: Listed[]): { id: string; labs: Listed[] }[] {
  const ids = [...CATEGORY_ORDER, ...labs.map((l) => l.track).filter((t) => !CATEGORY_ORDER.includes(t))];
  return [...new Set(ids)]
    .map((id) => ({
      id,
      labs: labs
        .filter((l) => l.track === id)
        // From the easiest on: beginner courses first, the shorter one first, then A to Z (Docker above Kubernetes, Python
        // above Rust). Old short labs a learner still has come last.
        .sort((a, b) => Number(a.listed === false) - Number(b.listed === false)
          || (LEVEL_ORDER[a.level ?? ""] ?? 9) - (LEVEL_ORDER[b.level ?? ""] ?? 9) || a.chapter_count - b.chapter_count || a.title.localeCompare(b.title)),
    }))
    .filter((g) => g.labs.length > 0 || UPCOMING.has(g.id));
}

export default function LabsPage() {
  const { user } = useAuth();
  const toast = useToast();
  const [labs, setLabs] = useState<LabSummary[] | null>(null);
  const [next, setNext] = useState<NextStep | null>(null);
  const [nextLab, setNextLab] = useState<LabDetail | null>(null);   // the lab of the next step (deck keys, rail)
  const [slots, setSlots] = useState<Slots | null>(null);

  const [lost, setLost] = useState("");  // the labs did not arrive: said in their place, and asked again
  const [tries, setTries] = useState(0);
  const [arrived, setArrived] = useState(0);  // at which try: after a loss the cards above the labs ask once more too

  useEffect(() => {
    api.labs().then((l) => { setLabs(l); setLost(""); setArrived(tries); }).catch((e) => {
      const why = whyLost(e);
      setLost(why ?? "");
      if (!why) toast(e.message);
    });
    api.next().then(setNext).catch(() => {});
    api.slots().then(setSlots).catch(() => {});
  }, [toast, tries]);

  useEffect(() => {
    if (next) api.lab(next.lab_id).then(setNextLab).catch(() => setNextLab(null));
  }, [next]);

  // The onboarding questions (/welcome) are off for now (owner, 30 November: "i will design it later"); the page stays.

  return (
    <div className="labs-page">
      <header className="topbar">
        <Logo to="/" />
        <span className="spacer" />
        <ThemeButton />
        <Link className="btn btn-small btn-ghost" to="/challenges">Challenges</Link>
        <Link className="btn btn-small btn-ghost" to="/quiz">Quiz battles</Link>
        <Link className="btn btn-small btn-ghost" to="/leaderboard">Leaderboard</Link>
        <Link className="btn btn-small btn-ghost" to="/library">Premium Reads</Link>
        {user?.is_admin && <Link className="btn btn-small btn-ghost" to="/admin">Admin</Link>}
        <ProfileMenu username={user?.username ?? ""} />
      </header>
      {/* Wide screens: the next step sits in a sidebar on the left (owner: "ample of space"); narrow ones: on top. */}
      <div className={`labs-layout ${next ? "has-side" : ""}`}>
      {next && (
        <aside className="labs-side">
          <NextCard next={next} lab={nextLab} />
          {nextLab && nextLab.access !== "locked" && <NextRail next={next} lab={nextLab} />}
        </aside>
      )}
      <main className="labs-main">
        {/* Level, streak and today's XP live in the profile panel (top right); the drill has the full width. */}
        <Fragment key={arrived}>
          <LeagueCard />
          <Ticker />
          <DrillCard />
        </Fragment>
        <h2>Your labs</h2>
        {labs && slots?.limit != null && <SlotStrip slots={slots} labs={labs} />}
        {!labs && (lost ? <Lost what="Your labs" why={lost} onAgain={() => setTries((n) => n + 1)} /> : <p className="muted">Loading...</p>)}
        {labs && <CategoryChips groups={byCategory(labs)} />}
        {labs && byCategory(labs).map((g) => (
          <section key={g.id} id={`category-${g.id}`} className="lab-group" aria-label={TRACK_LABEL[g.id] ?? g.id}>
            <h3 className="lab-group-title">
              {TRACK_LABEL[g.id] ?? g.id}
              <span>{g.labs.length ? `${offered(g.labs)} lab${offered(g.labs) === 1 ? "" : "s"}` : "coming soon"}</span>
            </h3>
            {g.labs.length ? (
              <div className="h-labs labs-tiles">
                {g.labs.map((lab) => <LabTile key={lab.id} lab={lab} limited={slots?.limit != null} />)}
              </div>
            ) : (
              <p className="lab-group-soon">{TRACK_LABEL[g.id] ?? g.id} labs are being written. They will appear here.</p>
            )}
          </section>
        ))}
        {labs && SHOW_UPCOMING && <SoonStrip />}
      </main>
      </div>
      <Jarvis />
    </div>
  );
}

/** What is coming (owner, 29 November): one slim card under the labs; signed-in learners never see the home page. */
function SoonStrip() {
  return (
    <Link to="/coming-soon" className="soon-strip" aria-label="Coming soon to LabBox">
      <span className="soon-chip">Coming soon</span>
      <span className="soon-strip-list">{COMING_FEATURES.map((u) => <span key={u.id} style={{ "--ink": u.ink } as CSSProperties}>{u.title}</span>)}</span>
      <span className="soon-strip-go">See what is next →</span>
    </Link>
  );
}

/*
 * The first thing on the dashboard: one clear next step, styled as a tape deck (owner, 21 November, after a
 * red-and-silver cassette design): a dark dotted panel, a bold title with a red initial, and a silver deck playing a
 * red cassette whose tape winds from the left reel to the right one as the chapter goes on. The keys work:
 * previous chapter, the lab's course page (with its skill map), Continue (the red play key) and next chapter.
 * Labs where you write code (languages, frameworks, AI) show a retro computer instead, its screen showing the step
 * the learner stopped at (owner, 22 November; RetroComputer.tsx, labDeck in brand.ts).
 */
/** Jump links to each category, with how many labs it has. */
function CategoryChips({ groups }: { groups: { id: string; labs: LabSummary[] }[] }) {
  return (
    <nav className="lab-chips" aria-label="Categories">
      {groups.map((g) => (
        <a key={g.id} href={`#category-${g.id}`} className={g.labs.length ? "" : "is-soon"}>
          {TRACK_LABEL[g.id] ?? g.id}
          <span>{offered(g.labs) || "soon"}</span>
        </a>
      ))}
    </nav>
  );
}

/*
 * At most a few labs at a time (owner, 26 November), shown when an admin has turned the limit on: the labs that
 * hold a slot, the free slots, and how a slot frees itself.
 */
function SlotStrip({ slots, labs }: { slots: Slots; labs: LabSummary[] }) {
  const mine = labs.filter((l) => slots.labs[l.id] === "unlocked");
  const free = slots.free ?? 0;
  const swapDay = new Date(slots.next_swap).toLocaleDateString(undefined, { weekday: "long", day: "numeric", month: "long" });
  return (
    <section className="slot-strip" aria-label="Your lab slots">
      <div className="slot-strip-head">
        <strong>Your lab slots: {slots.used} of {slots.limit} in use</strong>
        <span>{slots.swap_open ? "Today is swap day: open a lab to swap it out." : `Next swap day: ${swapDay}`}</span>
      </div>
      <ul>
        {mine.map((l) => (
          <li key={l.id}>
            <Link to={`/courses/${l.id}`}>
              <span className="slot-dot" style={{ background: labTone(l.id, l.cover_credit) }} aria-hidden="true" />
              {l.title}
            </Link>
          </li>
        ))}
        {Array.from({ length: free }, (_, i) => <li key={`free-${i}`}><span className="is-free">Free slot</span></li>)}
      </ul>
      <p>Pick a locked lab below to unlock it. A lab frees its slot when you finish 80% of its tasks; on Mondays you can also swap one out.</p>
    </section>
  );
}

/** The same tile as the home page's lab grid, plus a quiet progress line (and a lock while a limit is on). */
function LabTile({ lab, limited }: { lab: LabSummary; limited: boolean }) {
  const { passed_tasks: done, total_tasks: total } = lab.progress;
  const pct = total ? (100 * done) / total : 0;
  const locked = lab.access === "locked";
  return (
    <Link to={`/courses/${lab.id}`} className={`h-lab ${total && done === total ? "is-done" : ""} ${locked ? "is-locked" : ""}`}>
      <div className="h-lab-img">
        {lab.cover_url ? <img src={lab.cover_url} alt="" loading="lazy" /> : (
          <LabCover id={lab.id} title={lab.title} track={lab.track} tags={lab.tags} coverUrl={null} credit={null} />
        )}
        {locked && <span className="h-lab-lock"><LockIcon size={12} />Locked</span>}
        {limited && lab.access === "unlocked" && <span className="h-lab-lock is-open">Unlocked</span>}
      </div>
      <div className="h-lab-text">
        <strong>{lab.title}</strong>
        <span>{TRACK_LABEL[lab.track] ?? lab.track}{lab.level ? ` · ${lab.level[0].toUpperCase()}${lab.level.slice(1)}` : ""}{lab.estimated_minutes ? ` · about ${Math.round(lab.estimated_minutes / 60)} h` : ""}</span>
        <div className="h-lab-progress" title={`${done} of ${total} tasks`}>
          <div className="h-lab-track"><div style={{ width: `${pct}%` }} /></div>
          <span>{total && done === total ? "✓ Done" : done ? `${done} / ${total} tasks` : `${total} task${total === 1 ? "" : "s"} · ${lab.chapter_count} chapter${lab.chapter_count === 1 ? "" : "s"}`}</span>
        </div>
      </div>
    </Link>
  );
}

function NextCard({ next, lab }: { next: NextStep; lab: LabDetail | null }) {
  const cont = next.kind === "continue";
  const pct = cont ? Math.round((100 * (next.step - 1)) / Math.max(1, next.steps)) : 0;
  const idx = lab?.chapters.findIndex((c) => c.id === next.chapter_id) ?? -1;
  const prev = idx > 0 ? lab!.chapters[idx - 1] : null;
  const after = lab && idx >= 0 && idx < lab.chapters.length - 1 ? lab.chapters[idx + 1] : null;
  // A locked lab's keys all go to its course page, where it can be unlocked.
  const chapterUrl = (id: string) => lab?.access === "locked" ? `/courses/${next.lab_id}` : `/labs/${next.lab_id}?chapter=${encodeURIComponent(id)}`;
  const title = next.lab_title;
  const tone = labTone(next.lab_id, lab?.cover_credit);
  return (
    <section className={`next-card deck-card ${cont ? "is-continue" : "is-start"}`} aria-label={cont ? "Continue where you left off" : "Start here"}
      style={deckVars(tone)}>
      <div className="next-text">
        <div className="next-kicker">{cont ? "Continue where you left off" : "Start here"}{!cont && lab?.level ? ` · ${lab.level}` : ""}</div>
        <h1 className="next-title"><span className="deck-initial">{title.slice(0, 1)}</span>{title.slice(1)}</h1>
        <div className="next-where">
          Chapter {next.chapter_number} of {next.chapters}: {next.chapter_title}
          {cont && <> · scene {next.step} of {next.steps}</>}
        </div>
        {!cont && next.reason && <p className="next-reason">{next.reason}</p>}
      </div>
      {labDeck(next.track) === "computer" ? (
        <RetroComputer
          screen={{
            path: `${(lab?.language ?? "code").toUpperCase()} / CHAPTER ${String(next.chapter_number).padStart(2, "0")}`,
            clock: `${String(next.chapter_number).padStart(2, "0")}:${String(next.step).padStart(2, "0")}`,
            title: next.step_title || next.chapter_title,
            code: next.code?.length ? next.code : [`// ${next.chapter_title}`],
          }}
          progress={pct / 100}
          playTo={chapterUrl(next.chapter_id)}
          playLabel={cont ? "Continue" : "Start the first chapter"}
          courseTo={`/courses/${next.lab_id}`}
          stepText={`Scene ${next.step} / ${next.steps}`}
          chapterText={`Chapter ${String(next.chapter_number).padStart(2, "0")} / ${String(next.chapters).padStart(2, "0")}`}
        />
      ) : (
      <div className="deck">
        <div className="deck-keys">
          {prev ? <Link className="deck-key" to={chapterUrl(prev.id)} aria-label={`Previous chapter: ${prev.title}`} title={prev.title}>◀◀</Link>
            : <span className="deck-key is-off" aria-hidden="true">◀◀</span>}
          <Link className="deck-key" to={`/courses/${next.lab_id}`} aria-label="Course page and skill map" title="Course page and skill map">■</Link>
          <Link className="deck-key deck-play next-go" to={chapterUrl(next.chapter_id)}>
            <span aria-hidden="true">▶ </span>{cont ? "Continue →" : "Start the first chapter →"}
          </Link>
          {after ? <Link className="deck-key" to={chapterUrl(after.id)} aria-label={`Next chapter: ${after.title}`} title={after.title}>▶▶</Link>
            : <span className="deck-key is-off" aria-hidden="true">▶▶</span>}
        </div>
        <div className="deck-body">
          <div className="deck-window">
            <Cassette progress={pct / 100} playing={cont} tone={tone} />
          </div>
          <div className="deck-label" role="progressbar" aria-label="Progress in this chapter" aria-valuenow={pct} aria-valuemin={0} aria-valuemax={100}>
            <span className="deck-arrows" aria-hidden="true">⇄</span>
            <span>Chapter {String(next.chapter_number).padStart(2, "0")} / {String(next.chapters).padStart(2, "0")}</span>
            <span className={`deck-led ${cont ? "is-on" : ""}`} aria-hidden="true" />
          </div>
        </div>
      </div>
      )}
    </section>
  );
}

/** The deck's colours as CSS variables: the lab's tone, and text that reads on it. */
function deckVars(tone: string): CSSProperties {
  return { "--deck": tone, "--deck-ink": inkOn(tone), "--deck-hi": mix(tone, "#ffffff", 0.2), "--deck-lo": mix(tone, "#000000", 0.25) } as CSSProperties;
}

/** A cassette in the lab's colour: the tape winds from the left reel (to come) to the right one (done). */
function Cassette({ progress, playing, tone }: { progress: number; playing: boolean; tone: string }) {
  const shade = (t: number) => mix(tone, "#000000", t);
  const left = 9 + 13 * (1 - progress);
  const right = 9 + 13 * progress;
  const reel = (cx: number, r: number) => (
    <g>
      <circle cx={cx} cy={50} r={r} fill={shade(0.82)} />
      <circle cx={cx} cy={50} r={r} fill="none" stroke="#000" strokeOpacity=".35" />
      <g className={playing ? "deck-spin" : ""} style={{ transformOrigin: `${cx}px 50px` }}>
        <circle cx={cx} cy={50} r={8.5} fill="#e9e9ea" />
        <circle cx={cx} cy={50} r={8.5} fill="none" stroke="#9a9a9f" strokeWidth="1" />
        {[0, 60, 120, 180, 240, 300].map((a) => (
          <rect key={a} x={cx - 1.3} y={42.8} width={2.6} height={3.4} rx={0.6} fill="#8d8d93" transform={`rotate(${a} ${cx} 50)`} />
        ))}
        <circle cx={cx} cy={50} r={3} fill="#3a3a3f" />
      </g>
    </g>
  );
  return (
    <svg className="cassette" viewBox="0 0 220 112" aria-hidden="true">
      <defs>
        <linearGradient id="cas-body" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor={mix(tone, "#ffffff", 0.12)} /><stop offset="1" stopColor={shade(0.3)} />
        </linearGradient>
        <linearGradient id="cas-glass" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor="#fff" stopOpacity=".16" /><stop offset=".45" stopColor="#fff" stopOpacity="0" />
        </linearGradient>
      </defs>
      <rect x="2" y="2" width="216" height="108" rx="9" fill="url(#cas-body)" />
      <rect x="2" y="2" width="216" height="108" rx="9" fill="none" stroke={shade(0.62)} strokeWidth="2" />
      <rect x="14" y="12" width="192" height="66" rx="6" fill={shade(0.12)} stroke={shade(0.5)} />
      <rect x="44" y="30" width="132" height="40" rx="20" fill={shade(0.9)} />
      {reel(78, left)}
      {reel(142, right)}
      <rect x="98" y="38" width="24" height="24" rx="2" fill={shade(0.86)} stroke={shade(0.62)} />
      <path d="M 44 112 L 58 86 L 162 86 L 176 112 Z" fill={shade(0.4)} />
      {[78, 100, 120, 142].map((x) => <circle key={x} cx={x} cy={99} r={3.2} fill={shade(0.76)} />)}
      {[[10, 10], [210, 10], [10, 102], [210, 102]].map(([x, y]) => <circle key={`${x}${y}`} cx={x} cy={y} r={2.4} fill={shade(0.62)} />)}
      <rect x="2" y="2" width="216" height="108" rx="9" fill="url(#cas-glass)" />
    </svg>
  );
}

/**
 * The sidebar's long vertical rail: every chapter of the lab you are in, as a timeline. Done chapters are
 * ticked, the current one glows, upcoming ones are faint; each one opens that chapter.
 */
function NextRail({ next, lab }: { next: NextStep; lab: LabDetail }) {
  return (
    <nav className="next-rail" aria-label={`Chapters of ${lab.title}`} style={deckVars(labTone(lab.id, lab.cover_credit))}>
      <div className="next-rail-head">
        <span>Chapters</span>
        <span className="muted">{lab.progress.passed_tasks}/{lab.progress.total_tasks} tasks</span>
      </div>
      <ol>
        {lab.chapters.map((c, i) => {
          const done = c.tasks.length > 0 && c.tasks.every((t) => t.passed);
          const now = c.id === next.chapter_id;
          return (
            <li key={c.id} className={`rail-step ${done ? "is-done" : ""} ${now ? "is-now" : ""}`}>
              <Link to={`/labs/${lab.id}?chapter=${encodeURIComponent(c.id)}`} ref={now ? (el) => el?.scrollIntoView({ block: "nearest" }) : undefined}>
                <span className="rail-dot" aria-hidden="true">{done ? "✓" : chapterNumber(lab.chapters, i)}</span>
                <span className="rail-title">{c.title}</span>
              </Link>
            </li>
          );
        })}
      </ol>
    </nav>
  );
}

import { Fragment, useEffect, useMemo, useState, type CSSProperties } from "react";
import Jarvis from "../components/Jarvis";
import { Link, useSearchParams } from "react-router-dom";
import { api, type LabDetail, type LabSummary, type NextStep, type Slots } from "../api";
import { chapterNumber } from "../components/StatusBar";
import { InkProgress, LabPrint, Seal, TRACK_INK } from "../components/UkiyoArt";
import { byCategory, Directory, offered, TRACK_LABEL } from "../components/UkiyoDirectory";
import { useAuth, firstName } from "../auth";
import DrillCard from "../components/DrillCard";
import ProfileMenu from "../components/ProfileMenu";
import { LeagueCard, Ticker } from "../components/LeagueCard";
import Logo from "../components/Logo";
import Lost, { whyLost } from "../components/Lost";
import { useToast } from "../components/Toasts";
import ThemeButton from "../components/ThemeButton";
import { SHOW_UPCOMING, UPCOMING as COMING_FEATURES } from "../components/Upcoming";

// The directory (category tiles and lab rows) is shared with the home page: components/UkiyoDirectory.tsx.
export { CATEGORY_ORDER, TRACK_LABEL } from "../components/UkiyoDirectory";

export default function LabsPage() {
  const { user } = useAuth();
  const toast = useToast();
  // /labs?category=ai opens the directory on that category (the home page menu's "AI labs" links here).
  const category = useSearchParams()[0].get("category") ?? "";
  const [labs, setLabs] = useState<LabSummary[] | null>(null);
  const [next, setNext] = useState<NextStep | null>(null);
  const [nextLab, setNextLab] = useState<LabDetail | null>(null);   // the lab of the next step (chapters, track)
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

  // With a category asked for, scroll to the directory once the labs are in.
  useEffect(() => {
    if (category && labs) document.getElementById(`category-${category}`)?.scrollIntoView({ block: "start" });
  }, [category, labs]);

  // The onboarding questions (/welcome) are off for now (owner, 30 November: "i will design it later"); the page stays.

  const groups = useMemo(() => (labs ? byCategory(labs) : []), [labs]);
  const withLabs = groups.filter((g) => g.labs.length);
  const hello = next?.kind === "continue" ? "Welcome back" : "Welcome"; // a new account has nothing to come back to yet

  return (
    <div className="labs-page u-dash-page">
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
      <main className="u-dash">
        <header className="u-dash-head">
          <span className="u-vertical" aria-hidden="true">The lab index</span>
          <div>
            <p className="u-kicker">{greeting()}</p>
            <h1 className="u-dash-title">{firstName(user) ? <>{hello}, <em>{firstName(user)}</em>.</> : user ? `${hello}.` : "Your labs."}</h1>
            {labs && <p className="u-dash-sub">{offered(labs)} labs in {withLabs.length} categories. Every one runs in a real machine; you learn by building.</p>}
          </div>
        </header>

        {next && <Feature next={next} lab={nextLab} />}

        <Fragment key={arrived}>
          <LeagueCard />
          <Ticker />
          <DrillCard />
        </Fragment>

        <section className="u-section" aria-labelledby="your-labs">
          <div className="u-section-head">
            <h2 id="your-labs">Your labs</h2>
            <span className="u-rule-fill" aria-hidden="true" />
          </div>
          {labs && slots?.limit != null && <SlotStrip slots={slots} labs={labs} />}
          {!labs && (lost ? <Lost what="Your labs" why={lost} onAgain={() => setTries((n) => n + 1)} /> : <p className="muted">Loading...</p>)}
          {labs && <Directory labs={labs} link={(lab) => `/courses/${lab.id}`} initial={category || "all"} />}
          {labs && SHOW_UPCOMING && <SoonStrip />}
        </section>
      </main>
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
              <span className="slot-dot" style={{ background: TRACK_INK[l.track] ?? "var(--text)" }} aria-hidden="true" />
              {l.title}
            </Link>
          </li>
        ))}
        {Array.from({ length: free }, (_, i) => <li key={`free-${i}`}><span className="is-free">Open slot</span></li>)}
      </ul>
      <p>Pick a locked lab below to unlock it. A lab frees its slot when you finish 80% of its tasks; on Mondays you can also swap one out.</p>
    </section>
  );
}

function greeting(): string {
  const h = new Date().getHours();
  return h < 5 ? "Working late" : h < 12 ? "Good morning" : h < 17 ? "Good afternoon" : "Good evening";
}

/**
 * The first thing on the dashboard: one clear next step, as an editorial feature. The lab's own print on one side;
 * the lab, the chapter, the step, an ink progress line and the chapter ladder on the other. The red button continues.
 */
function Feature({ next, lab }: { next: NextStep; lab: LabDetail | null }) {
  const cont = next.kind === "continue";
  const pct = cont ? (next.step - 1) / Math.max(1, next.steps) : 0;
  // A locked lab's buttons go to its course page, where it can be unlocked.
  const locked = lab?.access === "locked";
  const chapterUrl = (id: string) => locked ? `/courses/${next.lab_id}` : `/labs/${next.lab_id}?chapter=${encodeURIComponent(id)}`;
  const track = lab?.track ?? next.track ?? "languages";
  return (
    <section className={`u-feature ${cont ? "is-continue" : "is-start"}`} aria-label={cont ? "Continue where you left off" : "Start here"}
      style={{ "--ink": TRACK_INK[track] ?? "var(--text)" } as CSSProperties}>
      <div className="u-feature-art">
        <LabPrint lab={next.lab_id} track={track} />
        <span className="u-feature-seal"><Seal lines={cont ? ["NEXT"] : ["START"]} size={58} /></span>
      </div>
      <div className="u-feature-text">
        <p className="u-kicker">{cont ? "Continue where you left off" : "Start here"} · {TRACK_LABEL[track] ?? track}{!cont && lab?.level ? ` · ${lab.level}` : ""}</p>
        <h2 className="u-feature-title">{next.lab_title}</h2>
        <p className="u-feature-where">
          Chapter {next.chapter_number} of {next.chapters}: <strong>{next.chapter_title}</strong>
          {cont && <> · scene {next.step} of {next.steps}</>}
        </p>
        {!cont && next.reason && <p className="u-feature-reason">{next.reason}</p>}
        {cont && <InkProgress value={pct} label="Progress in this chapter" />}
        <div className="u-feature-actions">
          <Link className="btn u-btn-seal u-feature-go" to={chapterUrl(next.chapter_id)}>{cont ? "Continue" : "Start the first chapter"}</Link>
          <Link className="btn btn-ghost" to={`/courses/${next.lab_id}`}>Course page</Link>
        </div>
        {lab && !locked && (
          <nav className="u-ladder" aria-label={`Chapters of ${lab.title}`}>
            {lab.chapters.map((c, i) => {
              const done = c.tasks.length > 0 && c.tasks.every((t) => t.passed);
              const now = c.id === next.chapter_id;
              return (
                <Link key={c.id} to={chapterUrl(c.id)} title={c.title}
                  className={`u-rung ${done ? "is-done" : ""} ${now ? "is-now" : ""}`} aria-current={now ? "step" : undefined}>
                  {chapterNumber(lab.chapters, i)}
                </Link>
              );
            })}
          </nav>
        )}
      </div>
    </section>
  );
}

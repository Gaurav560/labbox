/* The arena pages (owner, 8 December): the leaderboard, challenges and quiz battles (hackathons later) share one look of
   their own, game-like and dark in both themes, whatever the site's design. A strip links them; a header gives a kicker,
   a big title, a line in the page's colour, the intro, scoreboard numbers and, on the right, one live thing (the week's
   leader, a ticking clock, a timer ring). Styles: the "arena" block in styles.css. Same file on both designs. */
import { useEffect, useState, type ReactNode } from "react";
import { Link } from "react-router-dom";

export type ArenaPage = "leaderboard" | "challenges" | "quiz";

const PAGES: [ArenaPage, string, string][] = [
  ["leaderboard", "/leaderboard", "Leaderboard"],
  ["challenges", "/challenges", "Challenges"],
  ["quiz", "/quiz", "Quiz battles"],
];

export function ArenaNav({ page }: { page: ArenaPage }) {
  return (
    <nav className="ar-nav" aria-label="Compete">
      {PAGES.map(([id, to, label]) => (
        <Link key={id} to={to} className={`ar-nav-link ar-nav-${id} ${id === page ? "on" : ""}`} aria-current={id === page ? "page" : undefined}>
          {label}
        </Link>
      ))}
    </nav>
  );
}

export interface ArenaStat { label: string; value: ReactNode }

export function ArenaHero({ page, kicker, title, tagline, intro, stats, live, aside }: {
  page: ArenaPage; kicker: string; title: string; tagline: ReactNode; intro: ReactNode; stats: ArenaStat[]; live?: boolean; aside?: ReactNode;
}) {
  return (
    <header className={`ar-hero ar-${page}`}>
      <div className="ar-hero-text">
        <p className="ar-kicker">{live && <span className="ar-live" aria-hidden="true" />}{kicker}</p>
        <h1 className="ar-title lb-title">{title}</h1>
        <p className="ar-tagline">{tagline}</p>
        <p className="muted lb-intro ar-intro">{intro}</p>
        {stats.length > 0 && (
          <dl className="ar-stats">
            {stats.map((s) => <div key={s.label}><dt>{s.label}</dt><dd>{s.value}</dd></div>)}
          </dl>
        )}
      </div>
      {aside && <div className="ar-aside">{aside}</div>}
    </header>
  );
}

/** Re-renders every second while mounted (for ticking clocks). */
export function useSecond(): number {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    const t = window.setInterval(() => setNow(Date.now()), 1000);
    return () => window.clearInterval(t);
  }, []);
  return now;
}

/** A ticking clock to a moment: "19:11:04", or "5d 19:11:04" past a day. */
export function Countdown({ until, className }: { until: string; className?: string }) {
  const now = useSecond();
  const left = Math.max(0, Math.floor((new Date(until).getTime() - now) / 1000));
  const d = Math.floor(left / 86400), h = Math.floor((left % 86400) / 3600), m = Math.floor((left % 3600) / 60), s = left % 60;
  const hms = [h, m, s].map((n) => String(n).padStart(2, "0")).join(":");
  return <span className={`ar-clock ${className ?? ""}`}>{d > 0 ? `${d}d ${hms}` : hms}</span>;
}

const IST_MS = 5.5 * 3600_000;

/** The next midnight in India (a new daily challenge), as an ISO string. */
export function nextMidnightIST(now = Date.now()): string {
  const d = new Date(now + IST_MS);
  return new Date(Date.UTC(d.getUTCFullYear(), d.getUTCMonth(), d.getUTCDate() + 1) - IST_MS).toISOString();
}

/** The next Monday 00:00 in India (a new week: boards, leagues, the weekly challenge), as an ISO string. */
export function nextMondayIST(now = Date.now()): string {
  const d = new Date(now + IST_MS);
  const days = ((8 - d.getUTCDay()) % 7) || 7;
  return new Date(Date.UTC(d.getUTCFullYear(), d.getUTCMonth(), d.getUTCDate() + days) - IST_MS).toISOString();
}

/** The first day of next month in India, as an ISO string. */
export function nextMonthIST(now = Date.now()): string {
  const d = new Date(now + IST_MS);
  return new Date(Date.UTC(d.getUTCFullYear(), d.getUTCMonth() + 1, 1) - IST_MS).toISOString();
}

/** A round letter (or a figure for a hidden name), coloured from the name so a person keeps one colour. */
export function Avatar({ name, size }: { name: string; size?: "big" | "huge" }) {
  const hidden = name === "A learner" || name === "You (name hidden)";
  const letter = name.replace(/[^A-Za-z0-9]/g, "").charAt(0).toUpperCase() || "?";
  let h = 0;
  for (const c of name) h = (h * 31 + c.charCodeAt(0)) >>> 0;
  return (
    <span className={`ar-ava ar-ava-${h % 6} ${hidden ? "is-hidden" : ""} ${size ? `is-${size}` : ""}`} aria-hidden="true">
      {hidden ? (
        <svg viewBox="0 0 20 20" width="58%" height="58%"><circle cx="10" cy="6.5" r="3.6" fill="currentColor" /><path d="M3 18c.6-4 3.4-6 7-6s6.4 2 7 6z" fill="currentColor" /></svg>
      ) : letter}
    </span>
  );
}

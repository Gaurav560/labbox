/* The arena pages' shared parts (owner, 8 December: the leaderboard, challenges and quiz pages looked plain). A strip
   that links the three pages, and a header like the dashboard's: a kicker, a big title, one line in colour, the intro,
   live numbers, and a picture. Ukiyo puts a woodblock print in the picture (ukiyo.css); the other design a colour
   panel. Same file on both designs. */
import type { ReactNode } from "react";
import { Link } from "react-router-dom";

export type ArenaPage = "leaderboard" | "challenges" | "quiz";

const PAGES: [ArenaPage, string, string][] = [
  ["leaderboard", "/leaderboard", "Leaderboard"],
  ["challenges", "/challenges", "Challenges"],
  ["quiz", "/quiz", "Quiz battles"],
];

/** Public domain prints (shown on Ukiyo only). */
const CREDITS: Record<ArenaPage, string> = {
  leaderboard: "Hokusai, Fine Wind, Clear Morning, about 1831",
  challenges: "Hokusai, The Great Wave off Kanagawa, about 1831",
  quiz: "Hiroshige, A Great Wave by the Coast, about 1835",
};

export function ArenaNav({ page }: { page: ArenaPage }) {
  return (
    <nav className="ar-nav" aria-label="Compete">
      {PAGES.map(([id, to, label]) => (
        <Link key={id} to={to} className={`ar-nav-link ${id === page ? "on" : ""}`} aria-current={id === page ? "page" : undefined}>
          {label}
        </Link>
      ))}
    </nav>
  );
}

export interface ArenaStat { label: string; value: ReactNode }

export function ArenaHero({ page, kicker, title, tagline, intro, stats, live }: {
  page: ArenaPage; kicker: string; title: string; tagline: ReactNode; intro: ReactNode; stats: ArenaStat[]; live?: boolean;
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
      <figure className="ar-art" aria-hidden="true">
        <span className="ar-art-img" />
        <figcaption>{CREDITS[page]}</figcaption>
      </figure>
    </header>
  );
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
export function Avatar({ name, size }: { name: string; size?: "big" }) {
  const hidden = name === "A learner" || name === "You (name hidden)";
  const letter = name.replace(/[^A-Za-z0-9]/g, "").charAt(0).toUpperCase() || "?";
  let h = 0;
  for (const c of name) h = (h * 31 + c.charCodeAt(0)) >>> 0;
  return (
    <span className={`ar-ava ar-ava-${h % 6} ${hidden ? "is-hidden" : ""} ${size === "big" ? "is-big" : ""}`} aria-hidden="true">
      {hidden ? (
        <svg viewBox="0 0 20 20" width="58%" height="58%"><circle cx="10" cy="6.5" r="3.6" fill="currentColor" /><path d="M3 18c.6-4 3.4-6 7-6s6.4 2 7 6z" fill="currentColor" /></svg>
      ) : letter}
    </span>
  );
}

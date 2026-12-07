/* Challenges (owner, 6 December; backend/app/challenges.py): today's daily challenge and this week's weekly one, each
   with its board of the fastest correct solves, and every past challenge in the archive. A challenge opens in the lab
   page (the hidden lab "challenges"), checked on a real machine like any task. Same file on both designs. */
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { challengesApi, type ChallengeInfo, type ChallengesToday } from "../api";
import { useAuth } from "../auth";
import Logo from "../components/Logo";
import ProfileMenu from "../components/ProfileMenu";
import { Copyright, SiteLinks } from "../components/SiteFooter";
import ThemeButton from "../components/ThemeButton";

function clock(seconds: number): string {
  const h = Math.floor(seconds / 3600), m = Math.floor((seconds % 3600) / 60), s = seconds % 60;
  return h ? `${h} h ${m} min` : `${m}:${String(s).padStart(2, "0")}`;
}

function open(c: ChallengeInfo): string {
  return `/labs/challenges?chapter=${encodeURIComponent(c.chapter_id)}`;
}

function Card({ c, label }: { c: ChallengeInfo; label: string }) {
  const { user } = useAuth();
  const rows = c.my_solve && !c.board.some((r) => r.me) ? [...c.board, c.my_solve] : c.board;
  return (
    <section className={`ch-card ch-${c.kind}`} aria-label={label}>
      <p className="ch-kind">{label}</p>
      <h2 className="ch-title">{c.title}</h2>
      <p className="muted small-text">About {c.minutes} minutes · ⭐ {c.xp} XP · {c.solvers} solved{c.solved ? " · you solved it ✓" : ""}</p>
      <Link className="btn btn-primary" to={user ? open(c) : `/login?next=${encodeURIComponent(open(c))}`}>{c.solved ? "Open it again" : "Start the challenge"}</Link>
      {rows.length > 0 && (
        <ol className="lb-mini ch-board" aria-label="Fastest solves">
          {rows.map((r) => (
            <li key={`${r.rank}-${r.name}`} className={r.me ? "lb-me" : ""}>
              <span className="lb-rank">{r.rank}</span>
              <span className="lb-name">{r.me ? (r.name === "A learner" ? "You (name hidden)" : `${r.name} (you)`) : r.name}</span>
              <span>{clock(r.seconds)}</span>
            </li>
          ))}
        </ol>
      )}
      {rows.length === 0 && <p className="muted small-text">No one has solved it yet. The clock starts when you open it.</p>}
    </section>
  );
}

export default function ChallengesPage() {
  const { user } = useAuth();
  const [data, setData] = useState<ChallengesToday | null>(null);
  const [error, setError] = useState("");
  useEffect(() => {
    document.title = "Challenges | LabBox by Telusko";
    challengesApi.today().then(setData).catch(() => setError("The challenges could not load."));
  }, []);
  return (
    <div className="lb-page">
      <header className="topbar">
        <Logo to="/" />
        <span className="spacer" />
        <ThemeButton />
        {user ? (<><Link className="btn btn-small btn-ghost" to="/labs">Labs</Link><ProfileMenu username={user.username} /></>)
          : <Link className="btn btn-small" to="/login">Log in</Link>}
      </header>
      <main className="lb-main">
        <h1 className="lb-title">Challenges</h1>
        <p className="muted lb-intro">A short coding problem every day and a bigger one every week, in Python, checked on a real
          machine like every LabBox task. The clock starts when you open a challenge; the fastest correct solves are on its board.
          New daily challenge at midnight, new weekly one on Monday (India time).</p>
        {error && <p className="error">{error}</p>}
        {data && (
          <>
            <div className="ch-grid">
              <Card c={data.daily} label="Today's challenge" />
              <Card c={data.weekly} label="This week's challenge" />
            </div>
            <h2 className="ch-sub">Every challenge</h2>
            <ul className="ch-archive">
              {data.archive.map((c) => (
                <li key={c.chapter_id}>
                  <Link to={user ? open(c) : `/login?next=${encodeURIComponent(open(c))}`}>
                    <span className={`ch-dot ch-${c.kind}`} aria-hidden="true" />
                    {c.title}
                    <small className="muted"> · {c.kind} · {c.minutes} min</small>
                    {c.solved && <span className="ch-done" aria-label="solved"> ✓</span>}
                  </Link>
                </li>
              ))}
            </ul>
          </>
        )}
      </main>
      <footer className="lib-footer"><SiteLinks /><Copyright /></footer>
    </div>
  );
}

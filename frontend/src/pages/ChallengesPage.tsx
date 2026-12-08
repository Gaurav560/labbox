/* Challenges (owner, 6 December; backend/app/challenges.py): today's daily challenge and this week's weekly one, each
   with its board of the fastest correct solves, and every challenge in a list grouped like the dashboard's labs. A
   challenge opens in the lab page (the hidden lab "challenges"), checked on a real machine like any task. Open to look
   at; starting one needs a login (owner, 8 December). Same file on both designs. */
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { challengesApi, type ChallengeInfo, type ChallengesToday } from "../api";
import { useAuth } from "../auth";
import { ArenaHero, ArenaNav, Avatar, Countdown, nextMidnightIST, nextMondayIST } from "../components/Arena";
import Logo from "../components/Logo";
import ProfileMenu from "../components/ProfileMenu";
import { Copyright, SiteLinks } from "../components/SiteFooter";

function clock(seconds: number): string {
  const h = Math.floor(seconds / 3600), m = Math.floor((seconds % 3600) / 60), s = seconds % 60;
  return h ? `${h} h ${m} min` : `${m}:${String(s).padStart(2, "0")}`;
}

function open(c: ChallengeInfo): string {
  return `/labs/challenges?chapter=${encodeURIComponent(c.chapter_id)}`;
}

function Card({ c, label, renews }: { c: ChallengeInfo; label: string; renews: string /* ISO time */ }) {
  const { user } = useAuth();
  const rows = c.my_solve && !c.board.some((r) => r.me) ? [...c.board, c.my_solve] : c.board;
  return (
    <section className={`ch-card ch-${c.kind} ${c.solved ? "is-solved" : ""}`} aria-label={label}>
      <div className="ch-card-top">
        <p className="ch-kind">{label}</p>
        <span className="ch-renew">new in <Countdown until={renews} /></span>
      </div>
      <h2 className="ch-title">{c.title}</h2>
      <ul className="ch-meta" aria-label="About this challenge">
        <li>About {c.minutes} min</li>
        <li>{c.xp} XP</li>
        <li>{c.solvers} solved</li>
        {c.solved && <li className="ch-meta-done">You solved it ✓</li>}
      </ul>
      <Link className="btn btn-primary ch-go" to={user ? open(c) : `/login?next=${encodeURIComponent(open(c))}`}>
        {c.solved ? "Open it again" : "Start the challenge"} <span aria-hidden="true">▶</span>
      </Link>
      <div className="ch-board-wrap">
        <p className="ch-board-title">Fastest correct solves</p>
        {rows.length > 0 ? (
          <ol className="lb-mini ch-board" aria-label="Fastest solves">
            {rows.map((r) => (
              <li key={`${r.rank}-${r.name}`} className={r.me ? "lb-me" : ""}>
                <span className="lb-rank">{r.rank}</span>
                <span className="lb-name"><Avatar name={r.name} /> {r.me ? (r.name === "A learner" ? "You (name hidden)" : `${r.name} (you)`) : r.name}</span>
                <span className="ch-time">{clock(r.seconds)}</span>
              </li>
            ))}
          </ol>
        ) : (
          <p className="ch-board-empty">No one has solved it yet. The clock starts when you open it: be the first name here.</p>
        )}
      </div>
    </section>
  );
}

function Group({ title, kind, items, now }: { title: string; kind: "daily" | "weekly"; items: ChallengeInfo[]; now: Set<string> }) {
  const { user } = useAuth();
  if (items.length === 0) return null;
  const mins = items.map((c) => c.minutes ?? 0).filter(Boolean);
  const lo = Math.min(...mins), hi = Math.max(...mins);
  const note = mins.length === 0 ? "" : lo === hi ? ` · ${lo} min each` : ` · ${lo} to ${hi} min each`;
  return (
    <section className={`ch-group ch-group-${kind}`} aria-label={title}>
      <h2 className="ch-group-title"><span>{title}</span><span className="ch-group-count">{items.length}{note}</span></h2>
      <ol className="ch-archive">
        {items.map((c, i) => (
          <li key={c.chapter_id} className={c.solved ? "is-solved" : ""}>
            <Link className="ch-row" to={user ? open(c) : `/login?next=${encodeURIComponent(open(c))}`}>
              <span className="ch-num" aria-hidden="true">{String(i + 1).padStart(2, "0")}</span>
              <span className="ch-row-title">
                {c.title}
                {now.has(c.chapter_id) && <span className="ch-now">{c.kind === "daily" ? "Today" : "This week"}</span>}
              </span>
              <span className="ch-row-meta">{c.minutes} min · {c.xp} XP</span>
              <span className="ch-row-state">{c.solved ? <span className="ch-done" aria-label="solved">✓ Solved</span> : null}</span>
              <span className="ch-row-go" aria-hidden="true">→</span>
            </Link>
          </li>
        ))}
      </ol>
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
  const solved = data ? data.archive.filter((c) => c.solved).length : 0;
  const now = new Set(data ? [data.daily.chapter_id, data.weekly.chapter_id] : []);
  return (
    <div className="lb-page arena arena-challenges">
      <header className="topbar">
        <Logo to="/" />
        <span className="spacer" />
        {user ? (<><Link className="btn btn-small btn-ghost" to="/labs">Labs</Link><ProfileMenu username={user.username} /></>)
          : <Link className="btn btn-small" to="/login">Log in</Link>}
      </header>
      <main className="lb-main ar-main">
        <ArenaNav page="challenges" />
        <ArenaHero page="challenges" kicker="Daily · weekly · timed" title="Challenges"
          tagline="One small problem a day, a bigger one every week."
          intro={<>Real Python problems, checked on a real machine like every LabBox task. The clock starts when you open a
            challenge; the fastest correct solves go on its board. New daily challenge at midnight, new weekly one on Monday
            (India time).</>}
          stats={[
            { label: "Challenges", value: data ? data.archive.length : "..." },
            { label: "Daily", value: data ? `${data.daily.xp} XP` : "..." },
            { label: "Weekly", value: data ? `${data.weekly.xp} XP` : "..." },
            ...(user ? [{ label: "You solved", value: `${solved} of ${data?.archive.length ?? "..."}` }] : []),
          ]}
          aside={
            <div className="ar-spot ar-spot-clock">
              <p className="ar-spot-k">Next daily challenge in</p>
              <Countdown until={nextMidnightIST()} className="ar-clock-big" />
              <p className="ar-spot-foot">Next weekly in <Countdown until={nextMondayIST()} /></p>
            </div>
          } />
        {error && <p className="error">{error}</p>}
        {data && (
          <>
            <div className="ch-grid">
              <Card c={data.daily} label="Today's challenge" renews={nextMidnightIST()} />
              <Card c={data.weekly} label="This week's challenge" renews={nextMondayIST()} />
            </div>
            <Group title="Daily challenges" kind="daily" items={data.archive.filter((c) => c.kind === "daily")} now={now} />
            <Group title="Weekly challenges" kind="weekly" items={data.archive.filter((c) => c.kind === "weekly")} now={now} />
          </>
        )}
      </main>
      <footer className="lib-footer"><SiteLinks /><Copyright /></footer>
    </div>
  );
}

/* The leaderboards (owner, 6 December; backend/app/leaderboard.py). Overall: XP this week (Monday to Sunday, India
   time), this month or all time; ties go to whoever got there first. First-try accuracy: tasks solved with no hint and
   no failed check. Names are opt-in. Refreshes itself every 30 seconds. Same file on both designs; also a visitor's page. */
import { useCallback, useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { boards, type Board, type BoardPeriod, type BoardRow } from "../api";
import { useAuth } from "../auth";
import Logo from "../components/Logo";
import ProfileMenu from "../components/ProfileMenu";
import { Copyright, SiteLinks } from "../components/SiteFooter";
import ThemeButton from "../components/ThemeButton";

type Kind = "overall" | "accuracy";
const PERIODS: [BoardPeriod, string][] = [["week", "This week"], ["month", "This month"], ["all", "All time"]];
const REFRESH_MS = 30_000;

function who(r: BoardRow): string {
  return r.me ? (r.name === "A learner" ? "You (name hidden)" : `${r.name} (you)`) : r.name;
}

function Medal({ rank }: { rank: number }) {
  return <span className={`lb-medal lb-medal-${rank}`} aria-label={`Rank ${rank}`}>{rank}</span>;
}

function Podium({ rows, kind }: { rows: BoardRow[]; kind: Kind }) {
  const top = rows.slice(0, 3);
  if (top.length === 0) return null;
  const order = [top[1], top[0], top[2]].filter(Boolean) as BoardRow[]; // second, first, third: the winner in the middle
  return (
    <ol className="lb-podium" aria-label="Top three">
      {order.map((r) => (
        <li key={r.rank} className={`lb-step lb-step-${r.rank} ${r.me ? "lb-me" : ""}`}>
          <Medal rank={r.rank} />
          <strong className="lb-step-name">{who(r)}</strong>
          <span className="lb-step-score">{kind === "overall" ? `⭐ ${r.xp} XP` : `${r.accuracy}% first try`}</span>
          <span className="lb-step-base" aria-hidden="true" />
        </li>
      ))}
    </ol>
  );
}

function Table({ board, kind, moved }: { board: Board; kind: Kind; moved: Set<string> }) {
  const rows = board.me ? [...board.rows, board.me] : board.rows;
  return (
    <table className="lb-table">
      <thead>
        {kind === "overall" ? (
          <tr><th>#</th><th>Learner</th><th>XP</th><th className="lb-wide">Tasks</th><th className="lb-wide">Streak</th><th className="lb-wide">Labs</th></tr>
        ) : (
          <tr><th>#</th><th>Learner</th><th>First try</th><th className="lb-wide">Solved</th><th>Accuracy</th></tr>
        )}
      </thead>
      <tbody>
        {rows.map((r, i) => (
          <tr key={`${r.rank}-${r.name}`} className={`${r.me ? "lb-me" : ""} ${board.me && i === rows.length - 1 ? "lb-gap" : ""} ${moved.has(`${r.rank}:${r.name}`) ? "lb-moved" : ""}`}>
            <td className="lb-rank">{r.rank}</td>
            <td className="lb-name">{who(r)}</td>
            {kind === "overall" ? (
              <>
                <td>⭐ {r.xp}</td>
                <td className="lb-wide">{r.tasks}</td>
                <td className="lb-wide">{r.streak > 0 ? `🔥 ${r.streak}` : "-"}</td>
                <td className="lb-wide">{r.labs}</td>
              </>
            ) : (
              <>
                <td>{r.first_try}</td>
                <td className="lb-wide">{r.solved}</td>
                <td>{r.accuracy}%</td>
              </>
            )}
          </tr>
        ))}
      </tbody>
    </table>
  );
}

function NameSwitch() {
  const [show, setShow] = useState<boolean | null>(null);
  useEffect(() => { boards.myChoice().then((c) => setShow(c.show_name)).catch(() => {}); }, []);
  if (show === null) return null;
  return (
    <label className="lb-switch">
      <input type="checkbox" checked={show} onChange={(e) => {
        const next = e.target.checked;
        setShow(next);
        boards.setChoice(next).then((c) => setShow(c.show_name)).catch(() => setShow(!next));
      }} />
      <span>Show my name on the leaderboards</span>
      <small className="muted">Off: you are still ranked, as "A learner".</small>
    </label>
  );
}

export default function LeaderboardPage() {
  const { user } = useAuth();
  const [kind, setKind] = useState<Kind>("overall");
  const [period, setPeriod] = useState<BoardPeriod>("week");
  const [board, setBoard] = useState<Board | null>(null);
  const [error, setError] = useState("");
  const [moved, setMoved] = useState<Set<string>>(new Set());
  const last = useRef<Map<string, number>>(new Map());

  const load = useCallback((fresh: boolean) => {
    boards.get(kind, period).then((b) => {
      // A row whose rank changed since the last refresh glows for a moment (the board is live).
      const before = last.current, now = new Map<string, number>(), changed = new Set<string>();
      for (const r of b.rows) {
        now.set(r.name + (r.me ? ":me" : ""), r.rank);
        const was = before.get(r.name + (r.me ? ":me" : ""));
        if (!fresh && was !== undefined && was !== r.rank && r.name !== "A learner") changed.add(`${r.rank}:${r.name}`);
      }
      last.current = now;
      setMoved(changed);
      setBoard(b);
      setError("");
    }).catch((e) => setError(e instanceof Error ? e.message : "The leaderboard could not load."));
  }, [kind, period]);

  useEffect(() => {
    document.title = "Leaderboard | LabBox by Telusko";
    setBoard(null);
    last.current = new Map();
    load(true);
    const t = window.setInterval(() => { if (document.visibilityState === "visible") load(false); }, REFRESH_MS);
    return () => window.clearInterval(t);
  }, [load]);

  return (
    <div className="lb-page">
      <header className="topbar">
        <Logo to="/" />
        <span className="spacer" />
        <ThemeButton />
        {user ? (
          <>
            <Link className="btn btn-small btn-ghost" to="/labs">Labs</Link>
            <ProfileMenu username={user.username} />
          </>
        ) : (
          <Link className="btn btn-small" to="/login">Log in</Link>
        )}
      </header>
      <main className="lb-main">
        <h1 className="lb-title">Leaderboard</h1>
        <p className="muted lb-intro">
          {kind === "overall"
            ? "XP from real work: tasks passed on a real machine, chapters and labs finished, the daily drill. Every reward is paid once, so re-running a check never adds points. The week starts on Monday, India time."
            : `Tasks solved on the first try: no hint used and no failed check while it was the task you were on. At least ${board?.min_solved ?? 5} solved to be ranked.`}
        </p>
        <div className="lb-controls">
          <div className="lb-tabs" role="tablist" aria-label="Board">
            {([["overall", "Overall"], ["accuracy", "First-try accuracy"]] as [Kind, string][]).map(([k, label]) => (
              <button key={k} role="tab" aria-selected={kind === k} className={`lb-tab ${kind === k ? "on" : ""}`} onClick={() => setKind(k)}>{label}</button>
            ))}
          </div>
          <div className="lb-tabs" role="tablist" aria-label="Period">
            {PERIODS.map(([p, label]) => (
              <button key={p} role="tab" aria-selected={period === p} className={`lb-tab ${period === p ? "on" : ""}`} onClick={() => setPeriod(p)}>{label}</button>
            ))}
          </div>
        </div>
        {user && <NameSwitch />}
        {error && <p className="error">{error}</p>}
        {!board && !error && <p className="muted">Loading the board...</p>}
        {board && board.rows.length === 0 && (
          <p className="lb-empty">No one is on this board yet. {user ? "Pass a task and you are first." : <Link to="/login?signup=1">Start free and be first.</Link>}</p>
        )}
        {board && board.rows.length > 0 && (
          <>
            <Podium rows={board.rows} kind={kind} />
            <Table board={board} kind={kind} moved={moved} />
            <p className="muted small-text lb-foot">{board.total} learner{board.total === 1 ? "" : "s"} ranked. Updates every 30 seconds.</p>
          </>
        )}
      </main>
      <footer className="lib-footer">
        <SiteLinks />
        <Copyright />
      </footer>
    </div>
  );
}

/** The course page's two small boards: the most XP in this lab this month, and the fastest to finish it. */
export function CourseBoardsSection({ labId }: { labId: string }) {
  const [data, setData] = useState<{ month: Board; fastest: Board } | null>(null);
  useEffect(() => { boards.course(labId).then(setData).catch(() => setData(null)); }, [labId]);
  if (!data || (data.month.rows.length === 0 && data.fastest.rows.length === 0)) return null;
  const list = (b: Board, value: (r: BoardRow) => string) => (
    <ol className="lb-mini">
      {[...b.rows.slice(0, 5), ...(b.me ? [b.me] : [])].map((r) => (
        <li key={`${r.rank}-${r.name}`} className={r.me ? "lb-me" : ""}><span className="lb-rank">{r.rank}</span><span className="lb-name">{who(r)}</span><span>{value(r)}</span></li>
      ))}
    </ol>
  );
  return (
    <section className="lb-course" aria-labelledby="lb-course-title">
      <h2 id="lb-course-title">Leaderboard for this course</h2>
      <div className="lb-course-grid">
        {data.month.rows.length > 0 && (
          <div><h3>Most XP this month</h3>{list(data.month, (r) => `⭐ ${r.xp}`)}</div>
        )}
        {data.fastest.rows.length > 0 && (
          <div><h3>Fastest to finish</h3>{list(data.fastest, (r) => (r.hours ?? 0) < 48 ? `${r.hours} h` : `${Math.round((r.hours ?? 0) / 24)} days`)}</div>
        )}
      </div>
      <Link className="link small" to="/leaderboard">The full leaderboard →</Link>
    </section>
  );
}

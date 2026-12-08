/* The leaderboards (owner, 6 December; backend/app/leaderboard.py). Overall: XP this week (Monday to Sunday, India
   time), this month or all time; ties go to whoever got there first. First-try accuracy: tasks solved with no hint and
   no failed check. Names are opt-in. Refreshes itself every 30 seconds. Same file on both designs; also a visitor's page. */
import { useCallback, useEffect, useRef, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { ApiError, boards, teams, type Board, type BoardPeriod, type BoardRow, type GroupRow, type MyLeague, type TeamInfo } from "../api";
import { useAuth } from "../auth";
import Logo from "../components/Logo";
import ProfileMenu from "../components/ProfileMenu";
import { Copyright, SiteLinks } from "../components/SiteFooter";
import { ArenaHero, ArenaNav, Avatar, Countdown, nextMondayIST, nextMonthIST } from "../components/Arena";

type Kind = "overall" | "accuracy";
type View = Kind | "league" | "teams" | "tracks";
const TRACKS: Record<string, string> = { ai: "AI engineers", languages: "Language learners", frameworks: "Framework builders",
  databases: "Database people", devops: "DevOps", "system-design": "System designers" };

function GroupTable({ rows, unit }: { rows: GroupRow[]; unit: string }) {
  return (
    <table className="lb-table">
      <thead><tr><th>#</th><th>Name</th><th>Average XP</th><th>{unit}</th></tr></thead>
      <tbody>
        {rows.map((r) => (
          <tr key={r.name} className={r.mine ? "lb-me" : ""}>
            <td className="lb-rank">{r.rank}</td>
            <td className="lb-name">{TRACKS[r.name] ?? r.name}{r.mine ? " (your team)" : ""}</td>
            <td>⭐ {r.score}</td>
            <td>{r.active}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

function MyTeamPanel({ onChange }: { onChange: () => void }) {
  const [team, setTeam] = useState<TeamInfo | null | undefined>(undefined);
  const [name, setName] = useState("");
  const [code, setCode] = useState("");
  const [msg, setMsg] = useState("");
  const load = () => teams.me().then(setTeam).catch(() => setTeam(null));
  useEffect(() => { void load(); }, []);
  const act = (p: Promise<unknown>) => p.then(() => { setMsg(""); void load(); onChange(); })
    .catch((e) => setMsg(e instanceof ApiError ? e.message : "That did not work. Try again."));
  if (team === undefined) return null;
  if (team === null) {
    return (
      <div className="tm-panel">
        <p><strong>You are not in a team.</strong> Make one for your class, your office or your friends, and share its code.</p>
        <form className="tm-form" onSubmit={(e) => { e.preventDefault(); act(teams.create(name)); }}>
          <label className="sr-only" htmlFor="tm-name">Team name</label>
          <input id="tm-name" placeholder="Team name, e.g. Infosys Pune batch" value={name} onChange={(e) => setName(e.target.value)} maxLength={40} />
          <button className="btn btn-small" type="submit" disabled={name.trim().length < 3}>Make a team</button>
        </form>
        <form className="tm-form" onSubmit={(e) => { e.preventDefault(); act(teams.join(code)); }}>
          <label className="sr-only" htmlFor="tm-code">Team code</label>
          <input id="tm-code" placeholder="Have a code? e.g. K7Q4M2XA" value={code} onChange={(e) => setCode(e.target.value.toUpperCase())} maxLength={16} />
          <button className="btn btn-small" type="submit" disabled={code.trim().length < 4}>Join</button>
        </form>
        {msg && <p className="error">{msg}</p>}
      </div>
    );
  }
  return (
    <div className="tm-panel">
      <p><strong>{team.name}</strong> · invite code <code className="tm-code">{team.code}</code>
        {" "}<button className="btn btn-small btn-ghost" onClick={() => navigator.clipboard?.writeText(team.code)}>Copy</button></p>
      <p className="muted small-text">A team is on the board once 3 members earn XP in the period; its score is the average of its top 5.</p>
      <ul className="tm-members">
        {team.members.map((m, i) => <li key={i} className={m.me ? "lb-me" : ""}>{m.me ? "You" : m.name}<span>⭐ {m.xp_week} this week</span></li>)}
      </ul>
      <button className="btn btn-small btn-ghost" onClick={() => act(teams.leave())}>Leave the team</button>
      {msg && <p className="error">{msg}</p>}
    </div>
  );
}

function GroupsView({ which, period }: { which: "teams" | "tracks"; period: BoardPeriod }) {
  const { user } = useAuth();
  const [rows, setRows] = useState<GroupRow[] | null>(null);
  const [tick, setTick] = useState(0);
  useEffect(() => {
    const load = () => (which === "teams" ? teams.board(period) : teams.tracks()).then(setRows).catch(() => setRows([]));
    void load();
    const t = window.setInterval(() => { if (document.visibilityState === "visible") void load(); }, REFRESH_MS);
    return () => window.clearInterval(t);
  }, [which, period, tick]);
  return (
    <>
      {which === "teams" && user && <MyTeamPanel onChange={() => setTick((n) => n + 1)} />}
      {rows === null && <p className="muted">Loading...</p>}
      {rows && rows.length === 0 && <p className="lb-empty">{which === "teams" ? "No team has 3 active members yet. Make one and bring two friends." : "No one has earned XP this week yet."}</p>}
      {rows && rows.length > 0 && <GroupTable rows={rows} unit={which === "teams" ? "Active members" : "Learners"} />}
    </>
  );
}
const TAGLINES: Record<View, string> = {
  overall: "Who is building the most.", accuracy: "Right the first time.", league: "Your group, this week.",
  teams: "Your class, your office, your friends.", tracks: "Which track is busiest.",
};
/** The header's live panel: who leads this board, and the clock to the end of the period. */
function LeaderSpot({ board, kind, period }: { board: Board | null; kind: Kind; period: BoardPeriod }) {
  const leader = board?.rows[0];
  const until = period === "month" ? nextMonthIST() : nextMondayIST();
  return (
    <div className="ar-spot">
      <p className="ar-spot-k">{period === "all" ? "Leading of all time" : period === "month" ? "Leading this month" : "Leading this week"}</p>
      {leader ? (
        <>
          <span className="ar-spot-ava"><Avatar name={leader.name} size="huge" /></span>
          <p className="ar-spot-name">{who(leader)}</p>
          <p className="ar-spot-val">{kind === "overall" ? `${leader.xp} XP` : `${leader.accuracy}% first try`}</p>
        </>
      ) : (
        <p className="ar-spot-name ar-spot-empty">{board ? "No one yet. Be first." : "Every week, a new race."}</p>
      )}
      {period !== "all" && <p className="ar-spot-foot">{period === "month" ? "Month" : "Week"} ends in <Countdown until={until} /></p>}
    </div>
  );
}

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
          <span className="lb-step-who"><Avatar name={r.name} size="big" /><Medal rank={r.rank} /></span>
          <strong className="lb-step-name">{who(r)}</strong>
          <span className="lb-step-score">{kind === "overall" ? `${r.xp} XP` : `${r.accuracy}% first try`}</span>
          <span className="lb-step-base" aria-hidden="true"><span className="lb-step-num">{r.rank}</span></span>
        </li>
      ))}
    </ol>
  );
}

function Score({ value, top, children }: { value: number; top: number; children: React.ReactNode }) {
  return (
    <span className="lb-score">
      <span className="lb-score-num">{children}</span>
      <span className="lb-bar" aria-hidden="true"><i style={{ width: `${top > 0 ? Math.max(3, Math.round((value / top) * 100)) : 0}%` }} /></span>
    </span>
  );
}

function Table({ board, kind, moved }: { board: Board; kind: Kind; moved: Set<string> }) {
  const rows = board.me ? [...board.rows, board.me] : board.rows;
  const top = Math.max(0, ...board.rows.map((r) => (kind === "overall" ? r.xp : r.accuracy)));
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
            <td className="lb-name"><span className="lb-who"><Avatar name={r.name} /><span>{who(r)}</span></span></td>
            {kind === "overall" ? (
              <>
                <td><Score value={r.xp} top={top}>{r.xp}</Score></td>
                <td className="lb-wide">{r.tasks}</td>
                <td className="lb-wide">{r.streak > 0 ? `🔥 ${r.streak}` : "-"}</td>
                <td className="lb-wide">{r.labs}</td>
              </>
            ) : (
              <>
                <td>{r.first_try}</td>
                <td className="lb-wide">{r.solved}</td>
                <td><Score value={r.accuracy} top={top}>{r.accuracy}%</Score></td>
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

/** "2 days 4 h", "5 h 10 min", "a minute" */
export function timeLeft(until: string): string {
  const ms = new Date(until.endsWith("Z") ? until : until + "Z").getTime() - Date.now();
  if (ms <= 60_000) return "a minute";
  const m = Math.floor(ms / 60_000), d = Math.floor(m / 1440), h = Math.floor((m % 1440) / 60);
  return d > 0 ? `${d} day${d === 1 ? "" : "s"} ${h} h` : h > 0 ? `${h} h ${m % 60} min` : `${m} min`;
}

function LeagueView() {
  const [league, setLeague] = useState<MyLeague | null>(null);
  const [error, setError] = useState("");
  useEffect(() => {
    const load = () => boards.myLeague().then(setLeague).catch((e) => setError(e instanceof Error ? e.message : "Your league could not load."));
    load();
    const t = window.setInterval(() => { if (document.visibilityState === "visible") load(); }, REFRESH_MS);
    return () => window.clearInterval(t);
  }, []);
  if (error) return <p className="error">{error}</p>;
  if (!league) return <p className="muted">Loading your league...</p>;
  const lastLine = league.last_week === "season" ? "A new season began: everyone starts again in Hello World."
    : league.last_week === "up" ? `Last week you moved up to ${league.tier_name}.`
    : league.last_week === "down" ? `Last week you moved down to ${league.tier_name}.` : null;
  return (
    <section className="lg-view" aria-label="My league">
      <ol className="lg-ladder" aria-label="The six leagues">
        {league.tiers.map((t, i) => (
          <li key={t} className={i + 1 === league.tier ? "on" : i + 1 < league.tier ? "past" : ""}>{t}</li>
        ))}
      </ol>
      <p className="muted small-text lg-season">{league.season}{league.season_ends ? `: leagues reset after ${new Date(league.season_ends + "T00:00:00").toLocaleDateString(undefined, { day: "numeric", month: "long" })}, and you keep a badge for the highest league you reached` : ""}</p>
      {league.badges.length > 0 && (
        <ul className="lg-badges" aria-label="Your season badges">
          {league.badges.map((b) => <li key={b.season}>🏅 {b.label}: {b.tier_name}</li>)}
        </ul>
      )}
      <p className="lg-head">
        <strong className="lg-tier">{league.tier_name} league</strong>
        <span className="muted"> · this week ends in {timeLeft(league.ends_at)} (Monday 00:00, India time)</span>
      </p>
      {lastLine && <p className="lg-last">{lastLine}</p>}
      {!league.in_group ? (
        <p className="lb-empty">Earn XP this week (pass a task, answer a "Guess first" question right, or do the daily drill) and you join a group of up to 30 in {league.tier_name}. The top 7 move up each week.</p>
      ) : (
        <>
          {league.rival && (
            <p className="lg-rival">
              Your rival this week: <strong>{league.rival.name === "A learner" ? "a learner at your level" : league.rival.name}</strong>
              {" · "}{league.rival.gap > 0 ? `you are ${league.rival.gap} XP behind` : league.rival.gap < 0 ? `you are ${-league.rival.gap} XP ahead` : "level with you"}
            </p>
          )}
          <p className="muted small-text">
            You are #{league.rank} of {league.group.length}. The top {league.up} move up
            {league.down ? `, the bottom ${league.down} move down` : ""}{league.tier === league.tiers.length ? " (top league: stay at the top)" : ""}.
          </p>
          <table className="lb-table lg-table">
            <thead><tr><th>#</th><th>Learner</th><th>XP this week</th></tr></thead>
            <tbody>
              {league.group.map((r) => (
                <tr key={`${r.rank}-${r.name}`} className={`lg-${r.zone} ${r.me ? "lb-me" : ""}`}>
                  <td className="lb-rank">{r.rank}</td>
                  <td className="lb-name"><Avatar name={r.name} /> {r.me ? (r.name === "A learner" ? "You (name hidden)" : `${r.name} (you)`) : r.name}
                    {r.zone === "up" && <span className="lg-tag lg-tag-up">moves up</span>}
                    {r.zone === "down" && <span className="lg-tag lg-tag-down">moves down</span>}
                  </td>
                  <td>⭐ {r.xp}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </>
      )}
    </section>
  );
}

export default function LeaderboardPage() {
  const { user } = useAuth();
  const [params, setParams] = useSearchParams();
  const asked = params.get("tab") as View | null;
  const [view, setViewState] = useState<View>(asked && ["accuracy", "league", "teams", "tracks"].includes(asked) ? asked : "overall");
  const setView = (v: View) => { setViewState(v); setParams(v === "overall" ? {} : { tab: v }, { replace: true }); };
  const kind: Kind = view === "accuracy" ? "accuracy" : "overall";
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
    if (view === "league" || view === "teams" || view === "tracks") return;
    setBoard(null);
    last.current = new Map();
    load(true);
    const t = window.setInterval(() => { if (document.visibilityState === "visible") load(false); }, REFRESH_MS);
    return () => window.clearInterval(t);
  }, [load, view]);

  const views: [View, string][] = [["overall", "Overall"], ["accuracy", "First-try accuracy"],
    ...(user ? [["league", "My league"] as [View, string]] : []), ["teams", "Teams"], ["tracks", "Tracks"]];
  const boardView = view === "overall" || view === "accuracy";

  return (
    <div className="lb-page arena arena-leaderboard">
      <header className="topbar">
        <Logo to="/" />
        <span className="spacer" />
        {user ? (
          <>
            <Link className="btn btn-small btn-ghost" to="/labs">Labs</Link>
            <ProfileMenu username={user.username} />
          </>
        ) : (
          <Link className="btn btn-small" to="/login">Log in</Link>
        )}
      </header>
      <main className="lb-main ar-main">
        <ArenaNav page="leaderboard" />
        <ArenaHero page="leaderboard" live kicker="Live · updates every 30 seconds" title="Leaderboard"
          tagline={TAGLINES[view]}
          intro={view === "teams"
            ? "Teams of any kind (a class, an office team, friends) made and joined with a code. A team's score is the average XP of its top 5 members, so a small team can win."
            : view === "tracks"
            ? "This week, everyone counts for the track they learned most in. A track's score is its learners' average XP."
            : view === "league"
            ? "Every week you play in a group of up to 30 learners in your league: Hello World, Script, Compiler, Kernel, Cluster, Mainframe. The top 7 move up, the bottom 5 move down (in groups of 15 or more). A week off never moves you down."
            : kind === "overall"
            ? "XP from real work: tasks passed on a real machine, chapters and labs finished, the daily drill. Every reward is paid once, so re-running a check never adds points. The week starts on Monday, India time."
            : `Tasks solved on the first try: no hint used and no failed check while it was the task you were on. At least ${board?.min_solved ?? 5} solved to be ranked.`}
          stats={[
            { label: "Ranked", value: boardView ? (board ? board.total : "...") : "Live" },
            { label: "Leagues", value: "6 tiers" },
            { label: "Refresh", value: "30 s" },
          ]}
          aside={<LeaderSpot board={boardView ? board : null} kind={kind} period={period} />} />
        <div className="lb-controls">
          <div className="lb-tabs" role="tablist" aria-label="Board">
            {views.map(([k, label]) => (
              <button key={k} role="tab" aria-selected={view === k} className={`lb-tab ${view === k ? "on" : ""}`} onClick={() => setView(k)}>{label}</button>
            ))}
          </div>
          {(boardView || view === "teams") && <div className="lb-tabs" role="tablist" aria-label="Period">
            {PERIODS.map(([p, label]) => (
              <button key={p} role="tab" aria-selected={period === p} className={`lb-tab ${period === p ? "on" : ""}`} onClick={() => setPeriod(p)}>{label}</button>
            ))}
          </div>}
        </div>
        {user && <NameSwitch />}
        {view === "league" && <LeagueView />}
        {(view === "teams" || view === "tracks") && <GroupsView which={view} period={period} />}
        {boardView && error && <p className="error">{error}</p>}
        {boardView && !board && !error && <p className="muted">Loading the board...</p>}
        {boardView && board && board.rows.length === 0 && (
          <p className="lb-empty">No one is on this board yet. {user ? "Pass a task and you are first." : <Link to="/login?signup=1">Start free and be first.</Link>}</p>
        )}
        {boardView && board && board.rows.length > 0 && (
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

/* Hackathons (owner, 9 December; backend app/hackathons.py): timed events, auto-checked on real machines, free to every
   account, XP and a badge at the end. The arena look (components/Arena.tsx): a title, one line, then the events.
   Same file on both designs. */
import { useEffect, useState, type FormEvent } from "react";
import { Link, useParams } from "react-router-dom";
import { ApiError, hackathonsApi, type HackathonBadge, type HackathonEvent } from "../api";
import { useAuth } from "../auth";
import { ArenaHero, ArenaNav, Countdown } from "../components/Arena";
import Logo from "../components/Logo";
import ProfileMenu from "../components/ProfileMenu";
import { Copyright, SiteLinks } from "../components/SiteFooter";

const when = (iso: string) => new Date(/Z|\+/.test(iso) ? iso : `${iso}Z`).toLocaleString("en-IN", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
const iso = (s: string) => (/Z|\+/.test(s) ? s : `${s}Z`);

function Shell({ children }: { children: React.ReactNode }) {
  const { user } = useAuth();
  return (
    <div className="lb-page arena arena-hackathons">
      <header className="topbar">
        <Logo to="/" />
        <span className="spacer" />
        {user ? (<><Link className="btn btn-small btn-ghost" to="/labs">Labs</Link><ProfileMenu username={user.username} /></>)
          : <Link className="btn btn-small" to="/login">Log in</Link>}
      </header>
      <main className="lb-main ar-main">
        <ArenaNav page="hackathons" />
        {children}
      </main>
      <footer className="lib-footer"><SiteLinks /><Copyright /></footer>
    </div>
  );
}

export function HackathonsPage() {
  const { user } = useAuth();
  const [events, setEvents] = useState<HackathonEvent[] | null>(null);
  const [badges, setBadges] = useState<HackathonBadge[]>([]);
  const [error, setError] = useState("");
  useEffect(() => {
    document.title = "Hackathons | LabBox by Telusko";
    hackathonsApi.list().then(setEvents).catch(() => setError("The hackathons could not load."));
    if (user) hackathonsApi.badges().then(setBadges).catch(() => setBadges([]));
  }, [user]);
  const by = (s: string) => (events ?? []).filter((e) => e.state === s);
  return (
    <Shell>
      <ArenaHero page="hackathons" title="Hackathons" intro="Timed events on real machines. Solve the problems, the checks score you, the fastest teams win XP and a badge. Free to join." />
      {error && <p className="error">{error}</p>}
      {events && events.length === 0 && <p className="hk-empty">No hackathon is scheduled yet. The next one will be announced here.</p>}
      {(["live", "upcoming", "ended"] as const).map((s) => by(s).length > 0 && (
        <section key={s} className="hk-group">
          <h2>{s === "live" ? "Live now" : s === "upcoming" ? "Coming up" : "Past"}</h2>
          <ul className="hk-list">
            {by(s).map((e) => (
              <li key={e.slug}>
                <Link className={`hk-card is-${e.state}`} to={`/hackathons/${e.slug}`}>
                  <span className="hk-title">{e.title}</span>
                  <span className="hk-meta">
                    {e.state === "live" ? <>Ends in <Countdown until={iso(e.ends_at)} /></> : e.state === "upcoming" ? <>Starts in <Countdown until={iso(e.starts_at)} /></> : `Ended ${when(e.ends_at)}`}
                    {" · "}{e.problems.length} problems · {e.entrants} joined{e.joined ? " · you are in" : ""}
                  </span>
                </Link>
              </li>
            ))}
          </ul>
        </section>
      ))}
      {badges.length > 0 && (
        <section className="hk-group">
          <h2>Your badges</h2>
          <ul className="hk-badges">
            {badges.map((b) => <li key={b.slug}><Link to={`/hackathons/${b.slug}`}>{b.place ? `Place ${b.place}` : "Took part"} · {b.title}</Link></li>)}
          </ul>
        </section>
      )}
    </Shell>
  );
}

export function HackathonPage() {
  const { slug = "" } = useParams();
  const { user } = useAuth();
  const [ev, setEv] = useState<HackathonEvent | null>(null);
  const [error, setError] = useState("");
  const [teamName, setTeamName] = useState("");
  const [teamCode, setTeamCode] = useState("");
  const [busy, setBusy] = useState(false);
  const load = () => hackathonsApi.get(slug).then((e) => { setEv(e); document.title = `${e.title} | LabBox Hackathons`; }).catch((e) => setError(e instanceof ApiError ? e.message : "This hackathon could not load."));
  useEffect(() => {
    void load();
    const t = window.setInterval(() => { if (document.visibilityState === "visible") void load(); }, 30_000);
    return () => window.clearInterval(t);
  }, [slug]); // eslint-disable-line react-hooks/exhaustive-deps

  const join = async (body: { team_name?: string; team_code?: string }) => {
    setBusy(true);
    setError("");
    try { setEv(await hackathonsApi.join(slug, body)); } catch (e) { setError(e instanceof ApiError ? e.message : "Could not join."); } finally { setBusy(false); }
  };
  if (!ev) return <Shell>{error ? <p className="error">{error}</p> : <p className="muted">Loading...</p>}</Shell>;
  const next = encodeURIComponent(`/hackathons/${slug}`);
  return (
    <Shell>
      <ArenaHero page="hackathons" title={ev.title} intro={ev.description || `${ev.problems.length} problems, checked on a real machine. Teams of up to ${ev.team_max}.`} />
      <p className="hk-when">
        {ev.state === "live" ? <>Live. Ends in <Countdown until={iso(ev.ends_at)} className="hk-clock" /></>
          : ev.state === "upcoming" ? <>Starts in <Countdown until={iso(ev.starts_at)} className="hk-clock" /> · {when(ev.starts_at)} to {when(ev.ends_at)}</>
          : <>Ended {when(ev.ends_at)}</>}
        <span className="muted"> · {ev.entrants} joined</span>
      </p>
      {error && <p className="error">{error}</p>}
      {ev.state !== "ended" && !ev.joined && (
        !user ? <Link className="btn btn-primary" to={`/login?next=${next}`}>Log in to join</Link> : (
          <div className="hk-join">
            <button className="btn btn-primary" disabled={busy} onClick={() => void join({})}>Join solo</button>
            <form onSubmit={(e: FormEvent) => { e.preventDefault(); if (teamName.trim()) void join({ team_name: teamName }); }}>
              <input value={teamName} onChange={(e) => setTeamName(e.target.value)} maxLength={40} placeholder="Team name" aria-label="Team name" />
              <button className="btn" disabled={busy || !teamName.trim()}>Make a team</button>
            </form>
            <form onSubmit={(e: FormEvent) => { e.preventDefault(); if (teamCode.trim()) void join({ team_code: teamCode }); }}>
              <input value={teamCode} onChange={(e) => setTeamCode(e.target.value.toUpperCase())} maxLength={6} placeholder="Team code" aria-label="Team code" />
              <button className="btn" disabled={busy || teamCode.trim().length < 6}>Join a team</button>
            </form>
          </div>
        )
      )}
      {ev.joined && <p className="hk-in">You are in{ev.team_name ? <> with team <strong>{ev.team_name}</strong>. Invite with the code <code>{ev.team_code}</code></> : " solo"}.</p>}
      <section className="hk-group">
        <h2>Problems</h2>
        <ol className="hk-problems">
          {ev.problems.map((p) => (
            <li key={p.chapter_id}>
              {p.link ? <Link to={p.link}>{p.title}</Link> : <span>{p.title}</span>}
              <span className="muted"> · {p.tasks} {p.tasks === 1 ? "task" : "tasks"}, 100 points each</span>
            </li>
          ))}
        </ol>
        {ev.state === "upcoming" && <p className="muted small-text">The problems open when the event starts.</p>}
      </section>
      <section className="hk-group">
        <h2>Standings</h2>
        {ev.standings.length === 0 ? <p className="muted">No one has joined yet.</p> : (
          <table className="lb-table hk-table">
            <thead><tr><th>#</th><th>Name</th><th>Points</th><th>Time</th></tr></thead>
            <tbody>
              {ev.standings.map((r) => (
                <tr key={`${r.rank}-${r.name}`} className={r.me ? "lb-me" : ""}>
                  <td className="lb-rank">{r.rank}</td>
                  <td className="lb-name">{r.name}{r.team ? <span className="muted"> · team of {r.members}</span> : null}</td>
                  <td>{r.points}</td>
                  <td>{r.points ? `${r.minutes} min` : ""}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </section>
    </Shell>
  );
}

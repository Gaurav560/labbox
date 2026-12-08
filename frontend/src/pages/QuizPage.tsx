/* Live quiz battles (owner, 6 December; backend/app/quiz.py). The lobby (quick match by topic, a private room with a
   code, joining by code), then the room: every second the page asks the server where the battle is, so every player
   sees the same question at the same moment. Same file on both designs. */
import { useEffect, useRef, useState, type FormEvent } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { ApiError, quizApi, type QuizState, type QuizTopic } from "../api";
import { useAuth } from "../auth";
import Logo from "../components/Logo";
import ProfileMenu from "../components/ProfileMenu";
import { ArenaHero, ArenaNav, Avatar, useSecond } from "../components/Arena";
import { Copyright, SiteLinks } from "../components/SiteFooter";
import LessonMarkdown from "../lesson/LessonMarkdown";

const QUESTION_SECONDS = 15;

function Shell({ children, lobby }: { children: React.ReactNode; lobby?: boolean }) {
  const { user } = useAuth();
  return (
    <div className="lb-page arena arena-quiz">
      <header className="topbar">
        <Logo to="/" />
        <span className="spacer" />
        {user ? (<><Link className="btn btn-small btn-ghost" to="/labs">Labs</Link><ProfileMenu username={user.username} /></>)
          : <Link className="btn btn-small" to="/login?next=%2Fquiz">Log in</Link>}
      </header>
      <main className={`lb-main ar-main qz-main ${lobby ? "" : "qz-room-main"}`}>
        <ArenaNav page="quiz" />
        {children}
      </main>
      {lobby && <footer className="lib-footer"><SiteLinks /><Copyright /></footer>}
    </div>
  );
}

/** The lobby's live panel: a 15 second question clock running on a loop. */
function TimerRing() {
  const now = useSecond();
  const left = QUESTION_SECONDS - (Math.floor(now / 1000) % (QUESTION_SECONDS + 1));
  const r = 52, c = 2 * Math.PI * r;
  return (
    <div className="ar-spot qz-ring">
      <p className="ar-spot-k">Every question</p>
      <svg viewBox="0 0 120 120" width="150" height="150" aria-hidden="true">
        <circle cx="60" cy="60" r={r} className="qz-ring-track" />
        <circle cx="60" cy="60" r={r} className="qz-ring-run" strokeDasharray={c} strokeDashoffset={c * (1 - left / QUESTION_SECONDS)} />
        <text x="60" y="70" textAnchor="middle" className="qz-ring-num">{left}</text>
      </svg>
      <p className="ar-spot-foot">seconds. The faster you answer, the more you score.</p>
    </div>
  );
}

function Lobby() {
  const { user } = useAuth(); // visitors see the lobby; playing needs a login (owner, 8 December)
  const nav = useNavigate();
  const [topics, setTopics] = useState<QuizTopic[]>([]);
  const [topic, setTopic] = useState("mixed");
  const [nickname, setNickname] = useState("");
  const [code, setCode] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  useEffect(() => {
    document.title = "Quiz battles | LabBox by Telusko";
    quizApi.topics().then(setTopics).catch(() => setTopics([]));
  }, []);
  const go = (p: Promise<{ code: string }>) => {
    setBusy(true);
    setError("");
    p.then((r) => nav(`/quiz/${r.code}`)).catch((e) => setError(e instanceof ApiError ? e.message : "That did not work."))
      .finally(() => setBusy(false));
  };
  const nick = nickname.trim() || undefined;
  return (
    <Shell lobby>
      <ArenaHero page="quiz" live kicker="Live · real time · up to 20 players" title="Quiz battles"
        tagline="Ten questions. Fifteen seconds each."
        intro="Questions from LabBox's own courses, the same one for every player at the same moment. Play a stranger in a quick match, or make a room and send the code to friends."
        stats={[
          { label: "Questions", value: topics.length ? (topics.find((t) => t.id === "mixed")?.questions ?? "...") : "..." },
          { label: "Topics", value: topics.length || "..." },
          { label: "XP a day", value: "Up to 20" },
        ]}
        aside={<TimerRing />} />
      <div className="qz-layout">
      <ol className="qz-how" aria-label="How a battle works">
        <li><strong>Pick a topic.</strong> Every course mixed, one track, or a single course you are taking.</li>
        <li><strong>Same question, same moment.</strong> 15 seconds each. A right answer scores 500 to 1000 points: the faster, the more.</li>
        <li><strong>Learn from every answer.</strong> After each question you see the right one, why, and how many got it.</li>
        <li><strong>Earn XP.</strong> 10 XP a day for playing, 10 more for winning. It counts on the leaderboard.</li>
      </ol>
      <div className="qz-lobby qz-card">
        <p className="ar-kicker">{user ? "Play now" : "Have a look, then play"}</p>
        {user && (
          <label className="qz-field">Your name in the battle
            <input value={nickname} onChange={(e) => setNickname(e.target.value)} maxLength={20} placeholder="Your display name" />
          </label>
        )}
        <label className="qz-field">Topic
          <select value={topic} onChange={(e) => setTopic(e.target.value)}>
            {topics.filter((t) => t.kind !== "lab").map((t) => <option key={t.id} value={t.id}>{t.title} ({t.questions} questions)</option>)}
            <optgroup label="One course">
              {topics.filter((t) => t.kind === "lab").map((t) => <option key={t.id} value={t.id}>{t.title} ({t.questions})</option>)}
            </optgroup>
          </select>
        </label>
        {!user ? (
          <div className="qz-actions">
            <Link className="btn btn-primary" to="/login?next=%2Fquiz">Log in to play</Link>
            <span className="muted small-text">Free with Google or GitHub. Then quick match, a room for friends, or a room code.</span>
          </div>
        ) : (<>
        <div className="qz-actions">
          <button className="btn btn-primary" disabled={busy} onClick={() => go(quizApi.quick(topic, nick))}>Quick match</button>
          <button className="btn" disabled={busy} onClick={() => go(quizApi.create(topic, nick))}>Make a room for friends</button>
        </div>
        <form className="tm-form" onSubmit={(e: FormEvent) => { e.preventDefault(); go(quizApi.join(code, nick)); }}>
          <label className="sr-only" htmlFor="qz-code">Room code</label>
          <input id="qz-code" placeholder="Have a room code? e.g. K7Q4M2" value={code} onChange={(e) => setCode(e.target.value.toUpperCase())} maxLength={8} />
          <button className="btn btn-small" type="submit" disabled={busy || code.trim().length < 6}>Join</button>
        </form>
        </>)}
        {error && <p className="error">{error}</p>}
      </div>
      </div>
    </Shell>
  );
}

function CopyLink({ code }: { code: string }) {
  const [done, setDone] = useState(false);
  return (
    <button className="btn btn-small" onClick={() => {
      void navigator.clipboard?.writeText(`${window.location.origin}/quiz/${code}`).then(() => { setDone(true); window.setTimeout(() => setDone(false), 2000); });
    }}>{done ? "Copied ✓" : "Copy the invite link"}</button>
  );
}

function Room({ code }: { code: string }) {
  const [st, setSt] = useState<QuizState | null>(null);
  const [error, setError] = useState("");
  const [picked, setPicked] = useState<number | null>(null);
  const [xp, setXp] = useState(0);
  const lastIndex = useRef(-1);
  useEffect(() => {
    let stop = false;
    const tick = () => quizApi.state(code).then((s) => {
      if (stop) return;
      if (s.index !== lastIndex.current) { lastIndex.current = s.index; setPicked(s.my_choice); }
      if (s.xp) setXp((x) => Math.max(x, s.xp));
      setSt(s);
    }).catch((e) => { if (!stop) setError(e instanceof ApiError ? e.message : "The battle could not load."); });
    void tick();
    const t = window.setInterval(() => { void tick(); }, 1000);
    return () => { stop = true; window.clearInterval(t); };
  }, [code]);
  if (error) return <Shell><p className="error">{error}</p><Link to="/quiz">Back to quiz battles</Link></Shell>;
  if (!st) return <Shell><p className="muted">Joining...</p></Shell>;
  const choose = (i: number) => {
    if (st.phase !== "question" || picked !== null) return;
    setPicked(i);
    quizApi.answer(code, st.index, i).catch(() => {});
  };
  const board = (
    <ol className="qz-scores" aria-label="Scores">
      {st.players.map((p, i) => (
        <li key={i} className={p.me ? "lb-me" : ""}>
          <span className="qz-who"><span className="lb-rank">{i + 1}</span><Avatar name={p.nickname} />{p.nickname}{p.me ? " (you)" : ""}</span>
          <strong>{p.score}</strong>
        </li>
      ))}
    </ol>
  );
  return (
    <Shell>
      <h1 className="lb-title qz-room-title">Quiz battle{st.phase !== "waiting" && <> <code className="tm-code">{st.code}</code></>}</h1>
      {st.phase === "waiting" && (
        <section className="qz-wait">
          <div className="qz-code-card">
            <div>
              <p className="ar-kicker">{st.public ? "Quick match" : "Room code"}</p>
              <p className="qz-code">{st.code}</p>
            </div>
            {!st.public && <CopyLink code={st.code} />}
          </div>
          {st.starts_in !== null && st.starts_in !== undefined
            ? <p className="qz-big">Starting in {Math.max(0, Math.ceil(st.starts_in))} s</p>
            : st.public
              ? <p className="qz-wait-line"><span className="ar-live" aria-hidden="true" /> Waiting for a second player. The battle starts 15 seconds after someone joins.</p>
              : <p className="qz-wait-line">Share the code with your friends: they type it in Quiz battles, or open the invite link. {st.host ? "Start when everyone is in." : "The host starts the battle."}</p>}
          {st.host && !st.public && st.starts_in == null && (
            <button className="btn btn-primary qz-start" onClick={() => quizApi.start(code).catch(() => {})}>Start the battle</button>
          )}
          <h2 className="qz-sub">Players ({st.players.length})</h2>
          {board}
        </section>
      )}
      {(st.phase === "question" || st.phase === "reveal") && st.question && (
        <section className="qz-play" aria-live="polite">
          <div className="qz-head">
            <p className="ar-kicker">Question {st.index + 1} of {st.total} · {st.question.course}</p>
            {st.phase === "question" && <span className="qz-secs" aria-hidden="true">{Math.max(0, Math.ceil(st.seconds_left))}</span>}
          </div>
          <ol className="qz-dots" aria-hidden="true">
            {Array.from({ length: st.total }, (_, i) => <li key={i} className={i < st.index ? "done" : i === st.index ? "now" : ""} />)}
          </ol>
          {st.phase === "question" && (
            <div className={`qz-timer ${st.seconds_left <= 5 ? "is-low" : ""}`} aria-label={`${Math.ceil(st.seconds_left)} seconds left`}>
              <span style={{ width: `${Math.max(0, Math.min(100, (st.seconds_left / QUESTION_SECONDS) * 100))}%` }} />
            </div>
          )}
          <div className="qz-question"><LessonMarkdown markdown={st.question.text} /></div>
          <div className="qz-options">
            {st.question.options.map((o, i) => {
              const right = st.phase === "reveal" && i === st.answer;
              const wrong = st.phase === "reveal" && i === picked && i !== st.answer;
              return (
                <button key={i} className={`predict-option ${right ? "is-right" : ""} ${wrong ? "is-wrong" : ""} ${picked === i ? "qz-picked" : ""}`}
                  disabled={st.phase !== "question" || picked !== null} onClick={() => choose(i)}>
                  <span className="predict-mark" aria-hidden="true">{right ? "✓" : wrong ? "✗" : String.fromCharCode(65 + i)}</span>
                  <LessonMarkdown markdown={o} inline />
                </button>
              );
            })}
          </div>
          {st.phase === "reveal" && (
            <div className="qz-reveal">
              <p><strong>{picked === st.answer ? "Right!" : picked === null ? "Time ran out." : "Not this time."}</strong> {st.right_now} of {st.players.length} got it right.</p>
              {st.explain && <LessonMarkdown markdown={st.explain} />}
            </div>
          )}
          {board}
        </section>
      )}
      {st.phase === "done" && (
        <section className="qz-done">
          <p className="ar-kicker">The final scores</p>
          <p className="qz-big">{st.players[0]?.me && st.players.length > 1 ? "You won!" : "Battle over"}</p>
          {xp > 0 && <p className="lg-last">+{xp} XP</p>}
          {board}
          <Link className="btn btn-primary" to="/quiz">Play again</Link>
        </section>
      )}
    </Shell>
  );
}

export default function QuizPage() {
  const { code } = useParams();
  return code ? <Room key={code} code={code} /> : <Lobby />;
}

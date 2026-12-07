/* Live quiz battles (owner, 6 December; backend/app/quiz.py). The lobby (quick match by topic, a private room with a
   code, joining by code), then the room: every second the page asks the server where the battle is, so every player
   sees the same question at the same moment. Same file on both designs. */
import { useEffect, useRef, useState, type FormEvent } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { ApiError, quizApi, type QuizState, type QuizTopic } from "../api";
import { useAuth } from "../auth";
import Logo from "../components/Logo";
import ProfileMenu from "../components/ProfileMenu";
import ThemeButton from "../components/ThemeButton";
import LessonMarkdown from "../lesson/LessonMarkdown";

const QUESTION_SECONDS = 15;

function Shell({ children }: { children: React.ReactNode }) {
  const { user } = useAuth();
  return (
    <div className="lb-page">
      <header className="topbar">
        <Logo to="/" />
        <span className="spacer" />
        <ThemeButton />
        <Link className="btn btn-small btn-ghost" to="/leaderboard">Leaderboard</Link>
        {user ? (<><Link className="btn btn-small btn-ghost" to="/labs">Labs</Link><ProfileMenu username={user.username} /></>)
          : <Link className="btn btn-small" to="/login?next=%2Fquiz">Log in</Link>}
      </header>
      <main className="lb-main qz-main">{children}</main>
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
    <Shell>
      <h1 className="lb-title">Quiz battles</h1>
      <p className="muted lb-intro">Ten questions from LabBox's courses, the same one for everyone at the same moment. 15 seconds each:
        a right answer scores 500 to 1000 points, more the faster you are. Playing earns 10 XP a day, winning 10 more.</p>
      <div className="qz-lobby">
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
    </Shell>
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
      {st.players.map((p, i) => <li key={i} className={p.me ? "lb-me" : ""}><span>{i + 1}. {p.nickname}{p.me ? " (you)" : ""}</span><strong>{p.score}</strong></li>)}
    </ol>
  );
  return (
    <Shell>
      <h1 className="lb-title">Quiz battle <code className="tm-code">{st.code}</code></h1>
      {st.phase === "waiting" && (
        <section className="qz-wait">
          {st.starts_in !== null && st.starts_in !== undefined
            ? <p className="qz-big">Starting in {Math.max(0, Math.ceil(st.starts_in))} s</p>
            : st.public
              ? <p>Waiting for a second player. The battle starts 15 seconds after someone joins.</p>
              : <p>Share the code <code className="tm-code">{st.code}</code> with your friends. {st.host ? "Start when everyone is in." : "The host starts the battle."}</p>}
          {st.host && !st.public && st.starts_in == null && (
            <button className="btn btn-primary" onClick={() => quizApi.start(code).catch(() => {})}>Start the battle</button>
          )}
          <h2 className="qz-sub">Players ({st.players.length})</h2>
          {board}
        </section>
      )}
      {(st.phase === "question" || st.phase === "reveal") && st.question && (
        <section className="qz-play" aria-live="polite">
          <p className="muted small-text">Question {st.index + 1} of {st.total} · {st.question.course}</p>
          {st.phase === "question" && (
            <div className="qz-timer" aria-label={`${Math.ceil(st.seconds_left)} seconds left`}>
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
                  <LessonMarkdown markdown={o} />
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

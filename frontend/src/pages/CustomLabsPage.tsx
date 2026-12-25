/* Custom labs (owner, 9 December; backend app/custom_labs.py): a Pro learner answers questions about what they want to
   learn, answers three follow-ups the model asks, and LabBox builds a private lab for them, checked on a real machine.
   Two a month. Same file on both designs. */
import { useEffect, useRef, useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { ApiError, customLabsApi, type CustomLab, type CustomLabsMine } from "../api";
import ProWall from "../components/ProWall";
import { InfoLayout } from "./InfoPages";

const EMPTY = { topic: "", goal: "work", goal_detail: "", level: "some", language: "python", project: "", known: "", chapters: 4, avoid: "" };
const WORKING = new Set(["queued", "generating", "testing"]);

export default function CustomLabsPage() {
  const [mine, setMine] = useState<CustomLabsMine | null>(null);
  const [form, setForm] = useState(EMPTY);
  const [draft, setDraft] = useState<CustomLab | null>(null);
  const [replies, setReplies] = useState<string[]>(["", "", ""]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const poll = useRef<number | null>(null);

  const load = () => customLabsApi.mine().then(setMine).catch((e) => setError(e instanceof ApiError ? e.message : "Your custom labs could not load."));
  useEffect(() => {
    document.title = "Custom labs | LabBox by Telusko";
    void load();
    return () => { if (poll.current) window.clearInterval(poll.current); };
  }, []);
  // While a build runs, check on it every 5 seconds.
  useEffect(() => {
    if (poll.current) window.clearInterval(poll.current);
    if (mine?.labs.some((l) => WORKING.has(l.status))) poll.current = window.setInterval(() => void load(), 5000);
  }, [mine]);

  const set = (k: keyof typeof EMPTY, v: string | number) => setForm((f) => ({ ...f, [k]: v }));
  const begin = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      const d = await customLabsApi.begin(form);
      setDraft(d);
      setReplies(d.followups.map(() => ""));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "That did not work. Try again.");
    } finally {
      setBusy(false);
    }
  };
  const build = async (e: FormEvent) => {
    e.preventDefault();
    if (!draft) return;
    setBusy(true);
    setError("");
    try {
      await customLabsApi.build(draft.id, replies);
      setDraft(null);
      setForm(EMPTY);
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "The build could not start. Try again.");
    } finally {
      setBusy(false);
    }
  };

  if (mine && !mine.pro) {
    return (
      <InfoLayout title="Custom labs">
        <p>Tell LabBox what you want to learn, answer a few questions, and it builds a lab just for you: lessons, tasks and real checks on your own machine.</p>
        {/* The limits stand before the prices, not after the purchase. */}
        <p>A custom lab is in {Object.values(mine.languages).join(" or ")}. Pro includes {mine.monthly} of them a month.</p>
        <ProWall title="Custom labs are part of Pro" />
      </InfoLayout>
    );
  }
  const left = mine ? Math.max(0, mine.monthly - mine.used) : 0;
  return (
    <InfoLayout wide title="Custom labs" intro={<p>Tell LabBox what you want to learn. It asks a few questions, then builds a lab just for you: lessons, tasks and real checks, on your own machine. {mine ? <strong>{left} of {mine.monthly} left this month.</strong> : null}</p>}>
      {error && <p className="error">{error}</p>}
      {mine && left > 0 && !draft && (
        <form className="cl-form" onSubmit={begin}>
          <label className="cl-wide">What do you want to learn or practise?
            <textarea required minLength={3} maxLength={300} rows={2} value={form.topic} onChange={(e) => set("topic", e.target.value)}
              placeholder="For example: parsing log files, recursion, REST calls with retries, binary search on real data" />
          </label>
          <label>Why
            <select value={form.goal} onChange={(e) => set("goal", e.target.value)}>
              {Object.entries(mine.goals).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
            </select>
          </label>
          <label>Your level in this
            <select value={form.level} onChange={(e) => set("level", e.target.value)}>
              {Object.entries(mine.levels).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
            </select>
          </label>
          <label>Language
            <select value={form.language} onChange={(e) => set("language", e.target.value)}>
              {Object.entries(mine.languages).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
            </select>
          </label>
          <label>Chapters (about 15 minutes each)
            <select value={form.chapters} onChange={(e) => set("chapters", Number(e.target.value))}>
              {[3, 4, 5].map((n) => <option key={n} value={n}>{n}</option>)}
            </select>
          </label>
          <label className="cl-wide">Tell us more about why (optional)
            <input maxLength={400} value={form.goal_detail} onChange={(e) => set("goal_detail", e.target.value)} placeholder="For example: my team is moving our reports to Python" />
          </label>
          <label className="cl-wide">A project or a domain you care about (optional)
            <input maxLength={400} value={form.project} onChange={(e) => set("project", e.target.value)} placeholder="For example: a bus timetable, a cricket scorer, my shop's stock" />
          </label>
          <label className="cl-wide">What you already know well (optional)
            <input maxLength={400} value={form.known} onChange={(e) => set("known", e.target.value)} placeholder="For example: loops, lists and dictionaries" />
          </label>
          <label className="cl-wide">Anything to include or avoid (optional)
            <input maxLength={400} value={form.avoid} onChange={(e) => set("avoid", e.target.value)} />
          </label>
          <div className="cl-wide"><button className="btn btn-primary" disabled={busy}>{busy ? "Thinking of questions..." : "Next: a few questions"}</button></div>
        </form>
      )}
      {draft && (
        <form className="cl-form" onSubmit={build}>
          <p className="cl-wide"><strong>A few questions so the lab fits you.</strong> Answer what you can; skip any.</p>
          {draft.followups.map((q, i) => (
            <label key={i} className="cl-wide">{q}
              <textarea rows={2} maxLength={600} value={replies[i] ?? ""} onChange={(e) => setReplies((r) => r.map((x, j) => (j === i ? e.target.value : x)))} />
            </label>
          ))}
          <div className="cl-wide cl-actions">
            <button className="btn btn-primary" disabled={busy}>{busy ? "Starting..." : "Build my lab"}</button>
            <span className="muted small-text">It takes a few minutes: LabBox writes the lab, then checks every task on a real machine.</span>
          </div>
        </form>
      )}
      {mine && mine.labs.filter((l) => l.status !== "interview").length > 0 && (
        <section className="cl-list" aria-label="Your custom labs">
          <h2>Your custom labs</h2>
          <ul>
            {mine.labs.filter((l) => l.status !== "interview").map((l) => (
              <li key={l.id} className={`cl-item is-${l.status}`}>
                <div>
                  <strong>{l.title || l.topic}</strong>
                  <span className="muted small-text"> · {l.language === "javascript" ? "JavaScript" : "Python"}</span>
                  {WORKING.has(l.status) && <p className="cl-progress"><span className="spinner" /> {l.progress || "Working"}</p>}
                  {l.status === "failed" && <p className="cl-failed">This build did not work out, and it does not count. {l.error?.startsWith("The build stopped") ? l.error : "Try again with a little more detail."}</p>}
                </div>
                {l.status === "ready" && <Link className="btn btn-primary" to={`/labs/${l.lab_id}`}>Open the lab</Link>}
              </li>
            ))}
          </ul>
        </section>
      )}
    </InfoLayout>
  );
}

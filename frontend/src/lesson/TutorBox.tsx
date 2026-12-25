import { useEffect, useRef } from "react";
import { api, ApiError, type Task, type TutorReply } from "../api";
import { useKept } from "./kept";
import LessonMarkdown from "./LessonMarkdown";
import { noteToJarvis, useScreenSource } from "../components/jarvisScreen";

// The AI tutor for a task: "Ask the tutor" until it passes, then "Review my code".
// Both use the learner's daily AI budget; the tutor nudges and asks, it never hands over the solution.
let handedOver = 0; // when the box in the bar below last went over to another task, or was closed
export default function TutorBox({ labId, chapterId, task, startOpen = false, onClose }: {
  labId: string; chapterId: string; task: Task; startOpen?: boolean; onClose?: () => void;
}) {
  const review = task.passed === true;
  // The box starts afresh when the task passes (tutor becomes review), and not because the learner looked at another scene.
  const box = `${startOpen ? "footer" : "scene"}/${labId}/${chapterId}/${task.id}/${review}`;
  const [open, setOpen] = useKept(`${box}/open`, startOpen);
  const [question, setQuestion] = useKept(`${box}/question`, "");
  const [busy, setBusy] = useKept(`${box}/busy`, false);
  const [answer, setAnswer] = useKept<TutorReply | null>(`${box}/answer`, null);
  const [error, setError] = useKept<string | null>(`${box}/error`, null);
  const [asked, setAsked] = useKept(`${box}/asked`, "");
  // What Jarvis sees of the tutor when he looks: the last question and the tutor's answer on screen.
  useScreenSource("tutor", () => (open ? {
    kind: review ? "code review" : "tutor",
    task: task.title,
    last_question: asked || null,
    answer_on_screen: answer ? answer.reply.slice(0, 2000) : null,
  } : null));

  const run = async () => {
    setBusy(true);
    setError(null);
    try {
      const reply = review ? await api.review(labId, chapterId, task.id) : await api.tutor(labId, chapterId, task.id, question);
      setAnswer(reply);
      setAsked(review ? "" : question);
      noteToJarvis({ kind: "tutor", text: review
        ? `They asked for a code review of "${task.title}". It said: ${reply.reply.slice(0, 400)}`
        : `They asked the tutor about "${task.title}": "${question.slice(0, 300)}". The tutor answered: ${reply.reply.slice(0, 400)}` });
      setQuestion((now) => (now === question ? "" : now)); // the next question may be half written already
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "The tutor is not available right now.");
    } finally {
      setBusy(false);
    }
  };

  // "Review with the tutor" in the bar below opens this box: the review is asked for by itself, once. When the box was open
  // already, and its task passed or another scene brought its own, nobody asked: then a button offers the review.
  const opened = useRef(false);
  useEffect(() => {
    if (!startOpen) return;
    if (review && !answer && !busy && !opened.current && performance.now() - handedOver > 100) void run();
    opened.current = true;
    return () => { handedOver = performance.now(); };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  if (!open) {
    return (
      <button className="btn btn-small btn-ghost tutor-open" onClick={() => { setOpen(true); if (review) void run(); }}>
        {review ? "✦ Review my code" : "✦ Ask the tutor"}
      </button>
    );
  }
  return (
    <div className="tutor" aria-live="polite">
      <div className="tutor-head">
        <strong>{review ? "Code review" : "Tutor"}</strong>
        <span className="tutor-task">{task.title}</span>
        <span className="muted small-text">{review ? "Like a senior engineer's PR review. No XP either way." : "Nudges and questions, never the answer."}</span>
        <span className="spacer" />
        <button className="btn btn-small btn-ghost" onClick={() => (onClose ? onClose() : setOpen(false))} aria-label="Close the tutor">✕</button>
      </div>
      {answer && (
        <div className={`tutor-reply ${answer.blocked ? "tutor-blocked" : ""}`}>
          <LessonMarkdown markdown={answer.reply} />
          <div className="muted small-text tutor-meta">AI tokens used today: {answer.tokens_used_today.toLocaleString()}</div>
        </div>
      )}
      {busy && (review || !answer) && <div className="tutor-reply muted"><span className="spinner" /> {review ? "Reading your code..." : "Thinking..."}</div>}
      {error && <div className="tutor-error" role="alert">{error}</div>}
      {review && !busy && (
        <button className="btn btn-small btn-ghost" onClick={() => void run()}>{answer ? "Review again" : error ? "Try again" : "✦ Review my code"}</button>
      )}
      {!review && (
        <form className="tutor-ask" onSubmit={(e) => { e.preventDefault(); void run(); }}>
          <input
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            maxLength={500}
            placeholder={answer ? "Ask a follow-up (optional)" : "What are you stuck on? (optional)"}
            aria-label="Your question for the tutor"
          />
          <button className="btn btn-small btn-primary" disabled={busy}>{busy ? "..." : "Ask"}</button>
        </form>
      )}
    </div>
  );
}

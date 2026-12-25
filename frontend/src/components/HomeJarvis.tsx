import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { END_EVENT, MUTE_EVENT, START_EVENT, subscribeMirror, type Mirror } from "./jarvisEvents";
import JarvisVisual from "./JarvisVisual";

/*
 * Jarvis on the home page (owner, 1 December: "add Jarvis to the homepage"): what he is, in a few plain lines, and his
 * panel playing a short sample conversation in a loop until a talk starts; then the same panel is the real Jarvis (his
 * orb moving with his voice, the real lines, Mute and End), the corner card staying closed. The lines are true of the Jarvis the app runs (he looks up the step, points at
 * lines and buttons, opens chapters where they left off, says "Sir" now and then).
 */
const SAMPLE: { who: "you" | "jarvis"; text: string }[] = [
  { who: "you", text: "Why is my check failing?" },
  { who: "jarvis", text: "Line 14 returns the claim before the checks run, Sir. Move that return below them." },
  { who: "you", text: "Done. Open the next chapter." },
  { who: "jarvis", text: "Opened chapter 4, Reading the customer's messy data. Step 1 is the export they sent." },
];
const LINES = [
  "He knows your labs, your code and where you are stuck",
  "Talk out loud; he answers in a calm voice, and you can interrupt him",
  "He points at the exact line or button on your screen",
  "He opens labs and chapters for you, right where you left off",
  "He remembers what you found hard, and checks in when you seem stuck",
];

const talk = () => window.dispatchEvent(new CustomEvent(START_EVENT, { detail: { inline: true } }));

export default function HomeJarvis({ signedIn }: { signedIn: boolean }) {
  const [shown, setShown] = useState(0);
  // The real Jarvis, once a talk starts here (owner, 1 December: "put the actual Jarvis in this UI also")
  const [live, setLive] = useState<Mirror | null>(null);
  useEffect(() => subscribeMirror((m) => setLive(m.active ? { ...m } : null)), []);
  const still = typeof window !== "undefined" && window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
  useEffect(() => {
    if (still) { setShown(SAMPLE.length); return; }
    const t = window.setTimeout(() => setShown((n) => (n >= SAMPLE.length + 2 ? 0 : n + 1)), shown === 0 ? 700 : 2200);
    return () => window.clearTimeout(t);
  }, [shown, still]);
  // The panel keeps its size, so with four lines (or a long answer) the newest one is brought into sight.
  const log = useRef<HTMLDivElement>(null);
  useEffect(() => { log.current?.scrollTo({ top: log.current.scrollHeight }); }, [shown, live?.lines]);
  const last = SAMPLE[Math.min(shown, SAMPLE.length) - 1];
  const state = shown === 0 ? "idle" : last?.who === "jarvis" ? "speaking" : "listening";
  return (
    <section id="jarvis" className="uh-section uh-jarvis" aria-labelledby="jarvis-title">
      <div className="hj-text">
        <p className="u-kicker">Jarvis</p>
        <h2 id="jarvis-title">Your personal AI voice agent. <em>24/7.</em></h2>
        <p className="uh-section-lead">Jarvis sits beside every lab. Ask him anything out loud, the way you would ask a senior engineer next to you.</p>
        <ul className="hj-list">{LINES.map((l) => <li key={l}>{l}</li>)}</ul>
        <div className="hj-cta">
          {/* Visitors talk to him right here for two minutes, no sign-up (owner, 1 December) */}
          <button type="button" className="h-btn h-btn-primary hj-talk" onClick={talk} disabled={!!live && (live.guestDone || live.state !== "idle")}>
            <span className="hj-mic" aria-hidden="true" />{live?.guestDone ? "Two minutes used today" : "Talk to Jarvis now"}
          </button>
          <span className="hj-note">{signedIn ? "Up to 20 minutes of voice a day with Pro." : "2 minutes, no sign-up. Allow the microphone when asked."}</span>
        </div>
      </div>
      {live ? (
        <div className={`hj-panel is-live is-${live.state}`} aria-label="Talking with Jarvis" aria-live="polite">
          <div className="hj-top"><b>JARVIS</b><span className={live.guestDone || live.refused ? "" : "hj-live-tag"}>
            {live.guestDone ? "Time used" : live.refused ? "Not now" : <><i />Live · {live.label}</>}</span></div>
          <div className="hj-orb"><JarvisVisual audio={live.audio} state={live.state} /></div>
          {live.guestDone ? (
            <div className="hj-end">
              <strong>Your two minutes with Jarvis are used for today.</strong>
              <p>Sign up to keep talking: he sits beside every lab, knows your code and points at the line that matters. Without an account, come back tomorrow for two more minutes.</p>
              <Link className="h-btn h-btn-primary" to="/login?signup=1">Sign up with Google or GitHub →</Link>
            </div>
          ) : live.refused ? (
            <div className="hj-end">
              <strong>{live.refused}</strong>
              <p>{signedIn ? "Your labs work without him." : "The labs work without him: sign up and start one."}</p>
              {signedIn ? <Link className="h-btn h-btn-primary" to="/labs">Your labs →</Link>
                : <Link className="h-btn h-btn-primary" to="/login?signup=1">Sign up with Google or GitHub →</Link>}
            </div>
          ) : (
            <div className="hj-log" ref={log}>
              {live.lines.length === 0 && <p className="hj-hint">{live.note || (live.state === "connecting" ? "Waking Jarvis up..." : "Say hello. He is listening.")}</p>}
              {live.lines.map((m) => <p key={m.id} className={`hj-line is-${m.who}`}><span>{m.who === "you" ? "You" : "Jarvis"}</span>{m.text}</p>)}
            </div>
          )}
          {!live.guestDone && !live.refused && (
            <div className="hj-bar">
              <button type="button" className="hj-btn" onClick={() => window.dispatchEvent(new CustomEvent(MUTE_EVENT))}>{live.muted ? "Unmute" : "Mute"}</button>
              <span className="hj-used">{live.used}</span>
              <button type="button" className="hj-btn is-end" onClick={() => window.dispatchEvent(new CustomEvent(END_EVENT))}>End</button>
            </div>
          )}
        </div>
      ) : (
        <button type="button" className="hj-panel is-sample" onClick={talk} aria-label="Talk to Jarvis now (a sample conversation plays until you start)">
          <div className="hj-top"><b>JARVIS</b><span className="hj-sample-tag">Sample conversation</span></div>
          <div className="hj-orb"><JarvisVisual audio={null} state={state} /></div>
          <div className="hj-log" aria-hidden="true" ref={log}>
            {SAMPLE.slice(0, Math.min(shown, SAMPLE.length)).map((m, i) => (
              <p key={i} className={`hj-line is-${m.who}`}><span>{m.who === "you" ? "You" : "Jarvis"}</span>{m.text}</p>
            ))}
          </div>
          <span className="hj-tap"><i className="hj-mic" aria-hidden="true" />Tap to talk to the real Jarvis</span>
        </button>
      )}
    </section>
  );
}

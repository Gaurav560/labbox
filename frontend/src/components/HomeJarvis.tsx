import { useEffect, useState } from "react";
import { START_EVENT } from "./jarvisEvents";
import JarvisVisual from "./JarvisVisual";

/*
 * Jarvis on the home page (owner, 1 December: "add Jarvis to the homepage"): what he is, in a few plain lines, and his
 * panel playing a short sample conversation in a loop (his orb turns while he "speaks"). Display only: visitors do not
 * talk to him here, and no audio plays. The lines are true of the Jarvis the app runs (he looks up the step, points at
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

export default function HomeJarvis({ signedIn }: { signedIn: boolean }) {
  const [shown, setShown] = useState(0);
  const still = typeof window !== "undefined" && window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
  useEffect(() => {
    if (still) { setShown(SAMPLE.length); return; }
    const t = window.setTimeout(() => setShown((n) => (n >= SAMPLE.length + 2 ? 0 : n + 1)), shown === 0 ? 700 : 2200);
    return () => window.clearTimeout(t);
  }, [shown, still]);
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
          <button type="button" className="h-btn h-btn-primary hj-talk" onClick={() => window.dispatchEvent(new CustomEvent(START_EVENT))}>
            <span className="hj-mic" aria-hidden="true" />Talk to Jarvis now
          </button>
          <span className="hj-note">{signedIn ? "Up to 20 minutes of voice a day with Pro." : "2 minutes, no sign-up. Allow the microphone when asked."}</span>
        </div>
      </div>
      <div className="hj-panel" aria-label="A sample conversation with Jarvis" role="img">
        <div className="hj-top"><b>JARVIS</b><span>{state === "speaking" ? "Speaking" : state === "listening" ? "Listening" : "Ready"}</span></div>
        <div className="hj-orb"><JarvisVisual audio={null} state={state} /></div>
        <div className="hj-log" aria-hidden="true">
          {SAMPLE.slice(0, Math.min(shown, SAMPLE.length)).map((m, i) => (
            <p key={i} className={`hj-line is-${m.who}`}><span>{m.who === "you" ? "You" : "Jarvis"}</span>{m.text}</p>
          ))}
        </div>
      </div>
    </section>
  );
}

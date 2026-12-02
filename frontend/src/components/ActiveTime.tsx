import { useEffect } from "react";
import { api } from "../api";
import { useAuth } from "../auth";

/*
 * Time on LabBox (owner, 2 December: "how many minutes one person has stayed active"). Once a minute, while this tab is
 * in front and the learner moved, typed, scrolled or touched it in the last two minutes, the page tells the server; each
 * signal is one minute on Admin, Learners. A tab left open in the background, or a learner who walked away, adds
 * nothing. Several tabs count once (the server takes at most one signal a minute). Renders nothing.
 */
const EVERY = 60_000;
const IDLE_AFTER = 120_000;
const INPUTS = ["pointermove", "pointerdown", "keydown", "wheel", "scroll", "touchstart"] as const;

export default function ActiveTime() {
  const { user } = useAuth();
  useEffect(() => {
    if (!user) return;
    let lastInput = Date.now();
    const seen = () => { lastInput = Date.now(); };
    INPUTS.forEach((e) => window.addEventListener(e, seen, { passive: true, capture: true }));
    const t = window.setInterval(() => {
      if (document.visibilityState === "visible" && Date.now() - lastInput < IDLE_AFTER) api.active().catch(() => {});
    }, EVERY);
    return () => {
      window.clearInterval(t);
      INPUTS.forEach((e) => window.removeEventListener(e, seen, { capture: true }));
    };
  }, [user]);
  return null;
}

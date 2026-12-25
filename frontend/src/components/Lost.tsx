/* What a page shows in the place of something that did not arrive, as the lab page does for a lesson: why, with Try again; and
   it asks again by itself every few seconds (a phone finds its network, a server starts again after a release). */
import { useEffect, useRef } from "react";
import { ApiError } from "../api";

/** Why it did not arrive; null when the server did answer, with a no of its own (not found, not allowed). */
export function whyLost(e: unknown): string | null {
  if (e instanceof ApiError && e.status >= 400 && e.status < 500) return null;
  return e instanceof ApiError && e.status ? "LabBox is not answering right now." : "LabBox could not be reached. Check your internet connection.";
}

export default function Lost({ what, why, onAgain }: { what: string; why: string; onAgain: () => void }) {
  const again = useRef(onAgain);
  again.current = onAgain;
  useEffect(() => {
    const t = window.setInterval(() => again.current(), 6000);
    return () => window.clearInterval(t);
  }, []);
  return (
    <div className="limit-banner lost-note" role="alert">
      <p>{what} did not arrive: {why}</p>
      <button type="button" className="btn btn-small" onClick={onAgain}>Try again</button>
    </div>
  );
}

import type { LiveAudio } from "./liveAudio";

/** The home page's "Talk to Jarvis" button opens his panel and starts the talk (owner, 1 December). In its own file so the
 * home page need not import the Jarvis panel itself. detail.inline: the talk shows in the home page's own Jarvis panel. */
export const START_EVENT = "labbox:jarvis-start";
/** The home page's panel ends the talk, or mutes the microphone. */
export const END_EVENT = "labbox:jarvis-end";
export const MUTE_EVENT = "labbox:jarvis-mute";

/* What the live Jarvis is doing, mirrored for the home page's panel (owner, 1 December: "why don't you put the actual
 * Jarvis in this UI also"): its state, the last lines, his audio (for the orb), the time used, and whether a visitor's
 * two minutes are up. */
export type Mirror = {
  active: boolean; // a talk is going on (or just ended with a visitor's two minutes up)
  state: string; // listening, speaking, processing, connecting, limit...
  label: string;
  lines: { id: number; who: "you" | "jarvis"; text: string }[];
  audio: LiveAudio | null;
  used: string;
  muted: boolean;
  guestDone: boolean;
  note: string;
  refused: string; // why no talk began (many visitors today, the day's budget, too many tries): the server's own words
};
let mirror: Mirror = { active: false, state: "idle", label: "", lines: [], audio: null, used: "", muted: false, guestDone: false, note: "", refused: "" };
const listeners = new Set<(m: Mirror) => void>();
export function publishMirror(m: Mirror): void {
  mirror = m;
  listeners.forEach((f) => f(m));
}
export function subscribeMirror(f: (m: Mirror) => void): () => void {
  listeners.add(f);
  f(mirror);
  return () => { listeners.delete(f); };
}

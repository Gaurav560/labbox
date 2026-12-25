/*
 * Jarvis live (specs/jarvis.md; owner, 28 November, night: "switch back to fish audio"). Mounted once for the whole
 * app, so moving between pages never touches the conversation. One WebSocket per tab carries the learner's speech up
 * (only while they speak) and Jarvis's Fish Audio voice down, tagged with turn numbers: after an interruption no
 * frame of the old turn can play. The server does everything that costs money or needs a key (backend
 * app/jarvis_live/session.py); this page never sees a provider key.
 *
 * Browsers allow sound only after a click or tap on the page: the login greeting is fetched at once and plays on the
 * learner's first click anywhere (or on "Tap to hear Jarvis"); the microphone opens then too.
 */
import { useCallback, useEffect, useRef, useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import {
  ApiError, jarvisApi, jarvisLiveApi, type JarvisLiveMemory, type JarvisLiveStatus, type JarvisLiveTurn, type JarvisLiveUsage, type JarvisStatus,
} from "../api";
import { useAuth } from "../auth";
import { END_EVENT, MUTE_EVENT, publishMirror, START_EVENT } from "./jarvisEvents";
import JarvisVisual from "./JarvisVisual";
import { autoTargets, NOTE_EVENT, OPEN_EVENT, setPendingOpen, snapshot, type JarvisNote, type OpenTarget, type PointTarget } from "./jarvisScreen";
import { pointAt } from "./jarvisLaser";
import { isPhone, LiveAudio, VOLUME_DEFAULT, VOLUME_MAX } from "./liveAudio";

/* The specification's states (Part 9), plus "idle" when no conversation is open. */
type LState = "idle" | "initialising" | "connecting" | "greeting" | "listening" | "processing" | "speaking" | "interrupted"
  | "muted" | "disconnected" | "limit" | "permission" | "error";
const LABEL: Record<LState, string> = {
  idle: "Talk to Jarvis", initialising: "Getting ready", connecting: "Connecting", greeting: "Greeting you", listening: "Listening",
  processing: "Thinking", speaking: "Speaking", interrupted: "Go ahead", muted: "Muted", disconnected: "Disconnected",
  limit: "Daily limit reached", permission: "Microphone blocked", error: "Something went wrong",
};

export const PAGE_EVENT = "labbox:jarvis-page"; // the lab page says where the learner is: {lab, chapter, step}
const SETTINGS_EVENT = "labbox:jarvis-settings"; // the profile menu's on and off switch
const HIDDEN = ["/login", "/welcome"];
const TAB_ID = Math.random().toString(36).slice(2, 10);
const VOLUME_KEY = "labbox.jarvis.volume"; // the volume knob, remembered in this browser

function storedVolume(): number {
  try {
    const v = Number(localStorage.getItem(VOLUME_KEY));
    return Number.isFinite(v) && v > 0 && v <= VOLUME_MAX ? v : VOLUME_DEFAULT;
  } catch { return VOLUME_DEFAULT; }
}

const ERRORS: Record<string, string> = {
  voice_unavailable: "Jarvis's voice is not available just now; his words are shown here.",
  stt_unavailable: "Jarvis could not hear you just now. Try again in a moment.",
  stt_failed: "Jarvis did not catch that. Try saying it again.",
  thinking_unavailable: "Jarvis could not think of an answer just now. Try again.",
  ai_resting: "Jarvis is resting for a while: LabBox's AI credit has run out. Your labs still work.",
};

const mmss = (s: number) => `${Math.floor(Math.max(0, s) / 60)}:${String(Math.round(Math.max(0, s) % 60)).padStart(2, "0")}`;

type Page = { lab?: string; chapter?: string; step?: number };
type Line = { id: number; who: "you" | "jarvis"; text: string; turn?: number; item?: string; cut?: boolean };
let lineId = 0;

/* The lab page announces where the learner is (PAGE_EVENT) in its own effects, which can run before this panel's: a
 * listener installed when this module loads keeps the last announcement, so the first connection knows the page (owner's
 * test, 29 November: on a lab page his greeting said "nice to see you on the dashboard"). */
let lastPage: Page = {};
if (typeof window !== "undefined") window.addEventListener(PAGE_EVENT, (e) => { lastPage = (e as CustomEvent<Page>).detail ?? {}; });

export default function JarvisLive() {
  const { user } = useAuth();
  const { pathname } = useLocation();
  // Phones too (owner, 30 November: "keep it on; I will check myself on iPhone and Mac"): he talks, reads the lesson and
  // opens places; there is no lab machine on a phone, so nothing of the editor or terminal to look at.
  // A visitor with no account gets him on the home page only, for two minutes (owner, 1 December).
  if (!user) return pathname === "/" ? <Live guest /> : null;
  if (HIDDEN.includes(pathname)) return null;
  return <Live />;
}


function Live({ guest = false }: { guest?: boolean }) {
  const { user: me } = useAuth(); // their first name, for the one-time "how should I address you?"
  const { pathname: here } = useLocation();
  const [base, setBase] = useState<JarvisStatus | null>(null);
  const [st, setSt] = useState<JarvisLiveStatus | null>(null);
  const goTo = useNavigate();
  /* Jarvis opens a place (the server's "navigate"): the lab page takes it, now if it shows that lab, else once it has
   * loaded the lab this moves to. No reload: the conversation goes on. */
  const openPlace = (t: OpenTarget) => {
    if (t.path) { goTo(t.path); return; } // the dashboard, or a course page (out of the lab)
    setPendingOpen(t);
    if (window.location.pathname === `/labs/${t.lab}`) window.dispatchEvent(new CustomEvent<OpenTarget>(OPEN_EVENT, { detail: t }));
    else goTo(`/labs/${t.lab}`);
  };
  const openPlaceRef = useRef(openPlace);
  openPlaceRef.current = openPlace;
  useEffect(() => {
    if (import.meta.env.DEV) {
      (window as unknown as { labboxOpen?: (t: OpenTarget) => void }).labboxOpen = (t) => openPlaceRef.current(t);
      (window as unknown as { labboxPoint?: (t: PointTarget) => boolean }).labboxPoint = (t) => pointAt(t); // browser tests
      (window as unknown as { labboxSay?: (s: string) => PointTarget[] }).labboxSay = (s) => { // what a sentence would point at
        const ts = autoTargets(s);
        ts.forEach((t) => pointAt(t));
        return ts;
      };
    }
  }, []);
  const seesScreen = useRef(true); // their switch "Let Jarvis see my LabBox screen and terminal" (the server checks it too)
  seesScreen.current = st?.preferences.screen ?? true;
  const [usage, setUsage] = useState<JarvisLiveUsage | null>(null);
  const [phase, setPhase] = useState<"idle" | "connecting" | "live" | "lost">("idle");
  const [server, setServer] = useState("listening"); // the server's state for the conversation
  const [playing, setPlaying] = useState(false);
  const [interrupted, setInterrupted] = useState(false);
  const [greetingTurn, setGreetingTurn] = useState<number | null>(null);
  const [turn, setTurn] = useState(0);
  const [muted, setMuted] = useState(false);
  const [micOpen, setMicOpen] = useState(false);
  const [problem, setProblem] = useState<"" | "permission" | "limit" | "error">("");
  const [moved, setMoved] = useState(false);
  const [lines, setLines] = useState<Line[]>([]); // the conversation so far (the last few lines)
  const [hint, setHint] = useState("");
  const [note, setNote] = useState("");
  const [refused, setRefused] = useState(""); // the server's no to a talk, for the home page's panel
  const [needTap, setNeedTap] = useState(false);
  const [open, setOpen] = useState(false);
  const openRef = useRef(open);
  openRef.current = open;
  const [bubble, setBubble] = useState(""); // what he is saying, beside the orb, when the panel is closed
  const bubbleTimer = useRef(0);
  const retries = useRef(0); // reconnecting after a drop: tries so far (he leads, so he keeps trying)
  const connectRef = useRef<(greet: boolean, opening?: boolean) => Promise<void>>(async () => {});
  const leadsRef = useRef(true);
  const [view, setView] = useState<"main" | "settings" | "history" | "memory">("main");
  const [history, setHistory] = useState<JarvisLiveTurn[] | null>(null);
  const [memories, setMemories] = useState<JarvisLiveMemory[] | null>(null);
  const [voiceReady, setVoiceReady] = useState(true);
  const [volume, setVolume] = useState(storedVolume);

  const ws = useRef<WebSocket | null>(null);
  const audio = useRef<LiveAudio | null>(null);
  const current = useRef(0); // the turn whose audio may play
  const dead = useRef(0); // turns up to this one were interrupted: their frames are dropped
  /* The laser, timed to his voice: a sentence's marks fire when that sentence is spoken, estimated from when the reply
   * began to play, how many characters come before the sentence, and his speaking rate (characters a second, measured
   * on his earlier replies and remembered). */
  const playStart = useRef<{ turn: number; t: number } | null>(null);
  const turnChars = useRef<Record<number, number>>({});
  const pointQueue = useRef<{ turn: number; at: number; targets: PointTarget[] }[]>([]);
  const pointTimers = useRef<number[]>([]);
  const cps = useRef((() => { try { return Number(localStorage.getItem("labbox.jarvis.cps")) || 15; } catch { return 15; } })());
  const schedulePoints = () => {
    const ps = playStart.current;
    if (!ps) return;
    pointQueue.current = pointQueue.current.filter((q) => {
      if (q.turn !== ps.turn) return q.turn > ps.turn; // a reply that has not started yet waits; older ones are dropped
      const delay = ps.t + (q.at / cps.current) * 1000 - performance.now();
      pointTimers.current.push(window.setTimeout(() => {
        if (current.current === q.turn) q.targets.forEach((t) => pointAt(t));
      }, Math.max(0, delay)));
      return false;
    });
  };
  const page = useRef<Page>(lastPage); // where they are, even if the lab page said so before this panel listened
  const closing = useRef(false);
  const retried = useRef(false);
  const greetPending = useRef(false);
  const autoTried = useRef(false);
  // They ended him (End, or the panel's close button): no click or key brings him back until they click his orb
  // (owner, 30 November: "first end button then cross button then again cross button").
  const userEnded = useRef(false);
  const movedRef = useRef(false);
  const logRef = useRef<HTMLDivElement | null>(null);
  const [audioObj, setAudioObj] = useState<LiveAudio | null>(null);

  const addLine = (l: Omit<Line, "id">) => setLines((ls) => [...ls, { ...l, id: ++lineId }].slice(-12));
  useEffect(() => { logRef.current?.scrollTo({ top: logRef.current.scrollHeight, behavior: "smooth" }); }, [lines]);
  const flashHint = (text: string) => { setHint(text); window.setTimeout(() => setHint(""), 3500); };

  const load = useCallback(() => {
    if (guest) { // a visitor: no account settings; he waits to be asked, sees nothing, remembers nothing
      jarvisLiveApi.guest().then((g) => {
        setBase({ enabled: true, plan: "free", kind: "trial", reason: g.reason, seconds_left: g.voice_limit_seconds, trial_used: false, mode: "tap",
          note_seen: true, memories: 0, voice_fx: "", engine: "fish" });
        const u = { voice_seconds: 0, voice_limit_seconds: g.voice_limit_seconds, initiations: 0, initiation_limit: 0, resets_at: "" };
        setSt({ availability: { available: g.available, reason: g.reason, voice: true }, usage: u,
          preferences: { address: null, timezone: null, proactive: false, memory: false, screen: false, chattiness: "quiet", address_asked: true } });
        setUsage(u);
      }).catch(() => setSt(null));
      return;
    }
    jarvisApi.status().then(setBase).catch(() => setBase(null));
    jarvisLiveApi.status().then((s) => { setSt(s); setUsage(s.usage); }).catch(() => setSt(null));
  }, []);
  useEffect(load, [load]);
  useEffect(() => {
    window.addEventListener(SETTINGS_EVENT, load);
    return () => window.removeEventListener(SETTINGS_EVENT, load);
  }, [load]);

  const send = (msg: object | ArrayBuffer) => {
    const w = ws.current;
    if (w?.readyState !== WebSocket.OPEN) return;
    w.send(msg instanceof ArrayBuffer ? msg : JSON.stringify(msg));
  };

  // Where the learner is (the lab page announces it), passed on to Jarvis.
  useEffect(() => {
    const on = (e: Event) => {
      page.current = (e as CustomEvent<Page>).detail ?? {};
      send({ type: "page", page: page.current });
    };
    window.addEventListener(PAGE_EVENT, on);
    // Live notes (a Check, a new chapter, a failed command, a tutor answer): passed on while a conversation is open,
    // and only if they let him see their LabBox screen (the server checks too).
    const onNote = (e: Event) => {
      if (seesScreen.current) send({ type: "note", ...(e as CustomEvent<JarvisNote>).detail });
    };
    window.addEventListener(NOTE_EVENT, onNote);
    return () => { window.removeEventListener(PAGE_EVENT, on); window.removeEventListener(NOTE_EVENT, onNote); };
  }, []);
  // Out of a lab (the dashboard, a course page): no lab is open. The lab page says where it is itself; other pages do
  // not, so the panel tells the server, and "go to the dashboard" knows it has arrived.
  useEffect(() => {
    if (/^\/labs\/[^/]+/.test(here)) return;
    lastPage = {};
    page.current = {};
    send({ type: "page", page: {} });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [here]);

  /* Interruption: silence him here at once, drop the rest of that turn, then tell the server. */
  const cutOff = () => {
    audio.current?.flush();
    pointTimers.current.forEach((t) => window.clearTimeout(t)); // no laser for words he will not say
    pointTimers.current = [];
    pointQueue.current = [];
    dead.current = Math.max(dead.current, current.current);
    const cut = dead.current;
    setLines((ls) => ls.map((l) => (l.who === "jarvis" && l.turn === cut ? { ...l, cut: true } : l)));
    current.current = -1;
    setInterrupted(true);
    window.setTimeout(() => setInterrupted(false), 1500);
  };

  const ensureAudio = useCallback(async (): Promise<LiveAudio> => {
    if (audio.current) return audio.current;
    const a = new LiveAudio({
      frame: (pcm) => send(pcm), // continuously: OpenAI decides the turns
      playing: (on) => {
        setPlaying(on);
        send({ type: "playing", on }); // the server must know he can still be heard
        const n = current.current, now = performance.now();
        if (on && playStart.current?.turn !== n) { playStart.current = { turn: n, t: now }; schedulePoints(); }
        if (!on && playStart.current?.turn === n) { // his speaking rate, for timing the laser next time
          const secs = (now - playStart.current.t) / 1000, chars = turnChars.current[n] ?? 0;
          if (secs > 2 && chars > 30) {
            cps.current = 0.7 * cps.current + 0.3 * Math.min(30, Math.max(8, chars / secs));
            try { localStorage.setItem("labbox.jarvis.cps", cps.current.toFixed(2)); } catch { /* fine */ }
          }
        }
      },
      voice: (n) => send({ type: "voice", n }), // voice-like sound (pitch), so a rustle or a creak never stops him
    });
    audio.current = a;
    a.setVolume(storedVolume());
    await a.init();
    setAudioObj(a);
    return a;
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  /* The microphone: after a click (browsers), and only with permission. Never shown as on when it is not. */
  const ensureMic = useCallback(async () => {
    const a = await ensureAudio();
    if (!(await a.resume())) { setNeedTap(true); return; }
    setNeedTap(false);
    if (a.micOpen) return;
    try {
      await a.startMic();
      setMicOpen(a.micOpen);
      setProblem((p) => (p === "permission" ? "" : p));
    } catch (err) {
      const name = err instanceof DOMException ? err.name : "";
      if (name === "NotAllowedError" || name === "SecurityError") {
        setProblem("permission");
        setNote("Jarvis needs your microphone. Allow it for this site (the icon left of the address), then press Try again.");
      } else if (name === "NotFoundError") {
        setNote("No microphone was found. Plug one in and press Try again.");
      } else {
        setNote("The microphone could not be opened.");
      }
      setMicOpen(false);
    }
  }, [ensureAudio]);

  const onEvent = (ev: Record<string, unknown>) => {
    switch (ev.type) {
      case "ready": {
        // A new conversation numbers its replies from 1 again (owner, 28 November, night: "..." and silence after
        // reconnecting). Forget the last one's numbers, its queued audio, and which lines its replies belong to.
        dead.current = 0;
        current.current = -1;
        audio.current?.flush();
        setLines((ls) => ls.map((l) => (l.who === "jarvis" && l.turn !== undefined ? { ...l, turn: -1 } : l)));
        setPhase("live");
        setUsage(ev.usage as JarvisLiveUsage);
        setVoiceReady(Boolean(ev.voice));
        retried.current = false;
        retries.current = 0;
        setNote("");
        send({ type: "presence", visible: document.visibilityState === "visible", focused: document.hasFocus() });
        // If they have clicked anywhere on the page already, sound and the microphone may start now.
        const nav = navigator as Navigator & { userActivation?: { hasBeenActive: boolean } };
        if (nav.userActivation?.hasBeenActive) ensureMic();
        else {
          // After a refresh there has been no click yet (owner, 29 November: "voice is silent now"). If the microphone
          // was allowed before, Chrome lets it start now; his voice may still wait for a click (asked for beside the orb).
          navigator.permissions?.query({ name: "microphone" as PermissionName })
            .then((p) => { if (p.state === "granted") ensureMic(); })
            .catch(() => {});
          setNeedTap(true);
        }
        break;
      }
      case "state":
        setServer(String(ev.name));
        // He is about to speak (they finished, or a reply or greeting starts): the speaker's keep-awake rumble on.
        if (ev.name === "processing" || ev.name === "speaking" || ev.name === "greeting") audio.current?.wake();
        if (ev.name === "limit") setProblem("limit");
        break;
      case "greeting":
        greetPending.current = Boolean(ev.spoken);
        if (ev.spoken) setOpen(true);
        break;
      case "turn_start": {
        const n = Number(ev.turn);
        audio.current?.duck(false);
        if (n > dead.current) current.current = n;
        setTurn(n);
        addLine({ who: "jarvis", text: "", turn: n });
        if (greetPending.current) { setGreetingTurn(n); greetPending.current = false; }
        break;
      }
      case "reply_text": {
        const n = Number(ev.turn), piece = String(ev.text);
        if (n !== current.current) break;
        const before = turnChars.current[n] ?? 0;
        turnChars.current[n] = before + piece.length + 1;
        if (seesScreen.current) {
          // His marks and what the server found, then what this page itself shows of the sentence: a button by its
          // label, quoted words, words read from the page (owner, 30 November: "laser anywhere, everywhere").
          const given = Array.isArray(ev.points) ? (ev.points as PointTarget[]) : [];
          let found: PointTarget[] = [];
          try { found = autoTargets(piece); } catch { found = []; }
          const lessonGiven = given.some((t) => t.kind === "lesson");
          const targets = [...given, ...found.filter((t) => !(lessonGiven && t.kind === "page"))].slice(0, 4);
          if (targets.length) {
            pointQueue.current.push({ turn: n, at: before, targets });
            schedulePoints();
          }
        }
        setLines((ls) => ls.map((l) => (l.who === "jarvis" && l.turn === n ? { ...l, text: l.text ? `${l.text} ${piece}` : piece } : l)));
        if (!openRef.current && !inline.current) { // the panel is closed: what he says shows beside the orb (not when the home page's panel shows him)
          window.clearTimeout(bubbleTimer.current);
          setBubble((b) => (b && before ? `${b} ${piece}` : piece));
        }
        break;
      }
      case "heard": // they finished speaking: their line takes its place now; the words follow a moment later
        addLine({ who: "you", text: "", item: String(ev.item) });
        break;
      case "transcript": {
        const item = String(ev.item ?? ""), text = String(ev.text ?? "");
        setLines((ls) => (ls.some((l) => l.item === item)
          ? ls.map((l) => (l.item === item ? { ...l, text } : l))
          : [...ls, { id: ++lineId, who: "you" as const, text, item }].slice(-12)));
        break;
      }
      case "heard_none": // noise, or his own voice from the speakers: no line
        setLines((ls) => ls.filter((l) => l.item !== String(ev.item)));
        break;
      case "turn_end": { // a reply that said nothing (cut off at once, or only looked something up) leaves no line
        window.clearTimeout(bubbleTimer.current);
        bubbleTimer.current = window.setTimeout(() => setBubble(""), 7000);
        const n = Number(ev.turn);
        setLines((ls) => ls.filter((l) => !(l.who === "jarvis" && l.turn === n && !l.text)));
        break;
      }
      case "unclear":
        flashHint("I didn't catch that. Say it again?");
        break;
      case "usage":
        setUsage((u) => ({ ...(u as JarvisLiveUsage), ...(ev as unknown as JarvisLiveUsage) }));
        break;
      case "limit":
        setProblem("limit");
        break;
      case "duck": // a sound while he speaks: lower him now; the server decides whether it was them
        audio.current?.duck(true);
        break;
      case "unduck": // it was noise, or a short "okay": he goes on at full voice
        audio.current?.duck(false);
        break;
      case "barge_in": // it was them talking over him: silence him here at once
        cutOff();
        setHint("");
        break;
      case "error":
        setNote(ERRORS[String(ev.code)] ?? String(ev.message ?? "Something went wrong."));
        if (ev.code === "voice_unavailable") setVoiceReady(false);
        break;
      case "moved":
        setMoved(true);
        movedRef.current = true;
        closing.current = true;
        break;
      case "ended":
        closing.current = true;
        break;
      case "panel": // they asked him to minimise his panel (or open it): the conversation goes on either way
        setOpen(Boolean(ev.open));
        if (ev.open) setBubble("");
        break;
      case "navigate": { // Jarvis opens a lab, chapter or step they asked for
        try {
          openPlaceRef.current({ lab: String(ev.lab ?? ""), chapter: ev.chapter ? String(ev.chapter) : null, step: typeof ev.step === "number" ? ev.step : null,
            ...(typeof ev.path === "string" && ev.path.startsWith("/") ? { path: ev.path } : {}),
            ...(ev.mode === "read" || ev.mode === "action" ? { mode: ev.mode } : {}) });
          send({ type: "navigated", id: ev.id, ok: true });
        } catch (e) {
          send({ type: "navigated", id: ev.id, ok: false, reason: String(e) });
        }
        break;
      }
      case "screen_request": { // Jarvis wants to look (components/jarvisScreen.ts): only this page, only now
        const what = ev.what === "terminal" ? "terminal" : "screen";
        if (!seesScreen.current) send({ type: "screen", id: ev.id, refused: true });
        else {
          let data: Record<string, unknown> | null = null;
          try { data = snapshot(what); } catch { data = null; }
          send({ type: "screen", id: ev.id, data });
        }
        break;
      }
    }
  };

  const disconnect = useCallback((silent = false) => {
    closing.current = true;
    send({ type: "end" });
    ws.current?.close();
    ws.current = null;
    audio.current?.stopMic();
    audio.current?.flush();
    setMicOpen(false);
    setMuted(false);
    setPlaying(false);
    if (!silent) setPhase("idle");
  }, []);

  // A visitor's two minutes are up (owner, 1 December: "how after 2 mins?"): once his goodbye has played, the microphone
  // and the connection close, and the panel shows how to keep talking (sign up).
  const [guestDone, setGuestDone] = useState(false);
  useEffect(() => {
    if (!guest || problem !== "limit" || playing) return;
    const t = window.setTimeout(() => { disconnect(true); setGuestDone(true); }, 1200);
    return () => window.clearTimeout(t);
  }, [guest, problem, playing, disconnect]);

  const connect = useCallback(async (greet: boolean, opening = false) => {
    if (ws.current && ws.current.readyState <= WebSocket.OPEN) return;
    closing.current = false;
    setMoved(false);
    movedRef.current = false;
    setProblem((p) => (p === "limit" ? p : ""));
    setNote("");
    setRefused("");
    setPhase("connecting");
    let ticket: { ticket: string; path: string };
    try {
      ticket = await (guest ? jarvisLiveApi.guestTicket() : jarvisLiveApi.ticket());
    } catch (err) {
      // The server is away (a restart, a network blip: no answer or a 5xx): he leads, so he tries again a little later
      // (owner's test, 29 November: after a restart he came back only four minutes later). A real refusal stops.
      const away = !(err instanceof ApiError) || err.status >= 500 || err.status === 0;
      if (away && leadsRef.current && retries.current < 40) {
        const wait = [1500, 3000, 6000, 12000, 30000, 60000][Math.min(retries.current, 5)];
        retries.current += 1;
        setPhase("connecting");
        if (retries.current > 2) setNote("Reconnecting to Jarvis...");
        window.setTimeout(() => { if (!ws.current && !closing.current) connectRef.current(false, false); }, wait);
        return;
      }
      setPhase("idle");
      const why = err instanceof ApiError ? err.message : "Jarvis could not start just now.";
      setNote(why);
      setRefused(why);
      return;
    }
    await ensureAudio().catch(() => {});
    const w = new WebSocket(`${location.protocol === "https:" ? "wss" : "ws"}://${location.host}${ticket.path}`);
    w.binaryType = "arraybuffer";
    ws.current = w;
    // Where they are: the lab page's own word, or, before it has spoken, the lab in the address (owner's tests: on a lab
    // page his greeting sometimes said "nice to see you on the dashboard").
    const inLab = /^\/labs\/([^/]+)$/.exec(window.location.pathname);
    const where = page.current.lab || !inLab ? (page.current.lab ? page.current : lastPage.lab ? lastPage : page.current) : { lab: inLab[1] };
    w.onopen = () => w.send(JSON.stringify({ type: "hello", ticket: ticket.ticket, tab_id: TAB_ID, greet, open: opening, page: where, phone: isPhone() }));
    w.onmessage = (m) => {
      if (m.data instanceof ArrayBuffer) {
        const head = new DataView(m.data, 0, 8);
        const n = head.getUint32(0, true);
        if (n !== current.current || n <= dead.current) return; // stale: an interrupted or older turn
        const a = audio.current;
        if (!a) return;
        a.play(m.data.slice(8));
        if (!a.running) setNeedTap(true);
        return;
      }
      try { onEvent(JSON.parse(m.data)); } catch { /* not ours */ }
    };
    w.onclose = (e) => {
      if (ws.current === w) ws.current = null;
      audio.current?.stopMic();
      setMicOpen(false);
      if (e.code === 4401) { setPhase("idle"); setNote("Jarvis's pass expired before he could connect. Try again."); return; }
      if (closing.current || e.code === 4409) { setPhase(movedRef.current || e.code === 4409 ? "lost" : "idle"); return; }
      // Unexpected (a server restart, a network blip): he leads, so he keeps coming back, waiting a little longer each
      // time (the server keeps one conversation per learner, so no duplicate). Quiet: one retry, then Reconnect.
      const wait = [1500, 3000, 6000, 12000, 30000, 60000][Math.min(retries.current, 5)];
      if (leadsRef.current || !retried.current) {
        retried.current = true;
        retries.current += 1;
        window.setTimeout(() => { if (!ws.current && !closing.current) connectRef.current(false, false); }, wait);
        setPhase("connecting");
        if (retries.current > 2) setNote("Reconnecting to Jarvis...");
      } else {
        setPhase("lost");
        setNote("The connection to Jarvis dropped.");
      }
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [ensureAudio]);

  // The login greeting: connect at once when greetings are on; sound and the microphone wait for the first click.
  const enabled = !!base && base.enabled && base.engine === "fish" && base.mode !== "off";
  // "Sir or Ma'am?" once, before his first greeting (owner, 2 December: "Jarvis asking the first time an account logs in:
  // sir or ma'am? only once"). Until it is answered (or dismissed) he does not greet, so the greeting uses the answer.
  const askAddress = !!st && !st.preferences.address && !st.preferences.address_asked;
  const onLabPage = /^\/labs\/[^/]+/.test(here); // there the card would lie on the terminal: the question waits for the dashboard
  const askingRef = useRef(askAddress);
  askingRef.current = askAddress;
  connectRef.current = connect;
  // He leads (owner, 29 November: "I want Jarvis to lead the conversation ... not like now where I have to start it"):
  // unless they chose Quiet, he connects by himself on every page load, the login greeting only if greetings are on.
  leadsRef.current = (st?.preferences.chattiness ?? "leading") !== "quiet";
  useEffect(() => {
    if (!enabled || !st?.availability.available || autoTried.current || askAddress) return;
    if (!st.preferences.proactive && st.preferences.chattiness === "quiet") return;
    autoTried.current = true;
    connect(st.preferences.proactive);
  }, [enabled, st, connect, askAddress]);

  // What the server needs to choose good moments: is the page in front of them, and are they doing something (typing,
  // clicking; never what). At most one activity report per kind every 5 s. VS Code's keys come as "labbox:activity".
  useEffect(() => {
    const presence = () => send({ type: "presence", visible: document.visibilityState === "visible", focused: document.hasFocus() });
    const lastSent: Record<string, number> = {};
    const act = (kind: string) => {
      const now = Date.now();
      if (now - (lastSent[kind] ?? 0) < 5000) return;
      lastSent[kind] = now;
      send({ type: "activity", kind });
      // after an idle end, a click or a key brings him back (he leads)
      if (!ws.current && !askingRef.current && !userEnded.current && leadsRef.current && phase === "idle" && enabled && st?.availability.available) connect(false, false);
    };
    const key = () => act("typing");
    const click = () => act("click");
    const fromIde = (e: Event) => act(String((e as CustomEvent<string>).detail || "typing"));
    document.addEventListener("visibilitychange", presence);
    window.addEventListener("focus", presence);
    window.addEventListener("blur", presence);
    document.addEventListener("keydown", key, true);
    document.addEventListener("pointerdown", click, true);
    window.addEventListener("labbox:activity", fromIde);
    return () => {
      document.removeEventListener("visibilitychange", presence);
      window.removeEventListener("focus", presence);
      window.removeEventListener("blur", presence);
      document.removeEventListener("keydown", key, true);
      document.removeEventListener("pointerdown", click, true);
      window.removeEventListener("labbox:activity", fromIde);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [phase, enabled, st]);

  useEffect(() => {
    const first = () => {
      const a = audio.current;
      if (!a) return;
      a.resume().then((ok) => { if (ok) setNeedTap(false); });
      if (ws.current?.readyState === WebSocket.OPEN && !a.micOpen) ensureMic();
    };
    // pointerdown for desktop browsers; iPhone Safari allows sound only on a tap's end or a click (owner's iPhone test)
    const kinds = ["pointerdown", "keydown", "touchend", "click"];
    kinds.forEach((k) => document.addEventListener(k, first, true)); // a key counts as the click browsers ask for
    return () => kinds.forEach((k) => document.removeEventListener(k, first, true));
  }, [ensureMic]);

  // Leaving the app (sign out, closing the tab) ends the conversation.
  useEffect(() => () => { disconnect(true); audio.current?.close(); audio.current = null; }, [disconnect]);

  /* They open him: he starts the conversation (a new one, or, if connected, the server's opener after a quiet while). */
  const spentRef = useRef(false);
  const inline = useRef(false); // the talk runs in the home page's own Jarvis panel; the corner card stays closed
  useEffect(() => {
    const go = (e: Event) => { inline.current = !!(e as CustomEvent<{ inline?: boolean }>).detail?.inline; startRef.current(); };
    const end = () => { userEnded.current = true; disconnectRef.current(); };
    const mute = () => toggleMuteRef.current();
    window.addEventListener(START_EVENT, go);
    window.addEventListener(END_EVENT, end);
    window.addEventListener(MUTE_EVENT, mute);
    return () => { window.removeEventListener(START_EVENT, go); window.removeEventListener(END_EVENT, end); window.removeEventListener(MUTE_EVENT, mute); };
  }, []);
  const start = async () => {
    if (spentRef.current) return; // a visitor with no time left: the panels already say so
    if (inline.current && st && !st.availability.available) { // known before the microphone is asked for: say why, start nothing
      setRefused(st.availability.reason || "Jarvis could not start just now.");
      load(); // for the next try: a new day may have begun
      return;
    }
    userEnded.current = false;
    if (!inline.current) setOpen(true);
    setView("main");
    await ensureMic();
    if (!ws.current) connect(false, true);
    else send({ type: "open" });
  };  const startRef = useRef(start);
  startRef.current = start;


  const turnVolume = (v: number) => {
    setVolume(v);
    audio.current?.setVolume(v);
    try { localStorage.setItem(VOLUME_KEY, String(v)); } catch { /* private mode: this visit only */ }
  };

  const toggleMute = () => {
    const next = !muted;
    audio.current?.setMuted(next);
    setMuted(next);
  };

  const interrupt = () => { cutOff(); send({ type: "interrupt" }); };
  const toggleMuteRef = useRef(toggleMute);
  toggleMuteRef.current = toggleMute;
  const disconnectRef = useRef(disconnect);
  disconnectRef.current = disconnect;

  const setPrefs = (p: Parameters<typeof jarvisLiveApi.setPreferences>[0]) =>
    jarvisLiveApi.setPreferences(p).then((prefs) => setSt((s) => (s ? { ...s, preferences: prefs } : s))).catch(() => {});

  // The home page's Jarvis panel shows this talk when it was started there (inline): state, lines, orb, time.
  // A visitor whose two minutes are used: the home page's panel says so at once, before any tap (owner, 1 December).
  const spent = guest && !!st && !st.availability.available && /two minutes/i.test(st.availability.reason);
  spentRef.current = spent;
  useEffect(() => {
    if (!inline.current && !spent) return;
    const lastJ = [...lines].reverse().find((l) => l.who === "jarvis");
    const speaking = playing || (phase === "live" && server === "speaking" && !!lastJ?.text);
    const s2 = problem === "limit" ? "limit" : problem === "permission" ? "permission" : problem === "error" ? "error"
      : phase === "connecting" ? "connecting" : phase === "lost" ? "disconnected" : phase !== "live" ? "idle"
      : muted ? "muted" : speaking ? "speaking" : server === "processing" ? "processing" : "listening";
    const lim = usage ? Math.min(usage.voice_seconds, usage.voice_limit_seconds) : 0;
    publishMirror({
      active: spent || phase !== "idle" || guestDone || problem === "limit" || problem === "permission" || !!refused,
      state: s2, label: LABEL[s2 as LState] ?? "", lines: lines.filter((l) => l.text).map(({ id, who, text }) => ({ id, who, text })).slice(-4),
      audio: audioObj, used: usage ? `${mmss(lim)} of ${mmss(usage.voice_limit_seconds)}` : "", muted, guestDone: guestDone || spent,
      note: problem === "permission" ? "Allow the microphone for this site, then try again." : note, refused,
    });
  }, [lines, playing, phase, server, problem, muted, usage, audioObj, guestDone, note, refused, spent]);

  if (!enabled || !st) return null;
  const live = phase === "live";
  const lastJarvis = [...lines].reverse().find((l) => l.who === "jarvis");
  const speakingNow = playing || (live && server === "speaking" && !!lastJarvis?.text);
  const state: LState =
    problem === "permission" ? "permission"
    : problem === "limit" ? "limit"
    : problem === "error" ? "error"
    : phase === "connecting" ? "connecting"
    : phase === "lost" ? "disconnected"
    : !live ? "idle"
    : muted ? "muted"
    : interrupted ? "interrupted"
    : speakingNow ? (greetingTurn !== null && turn === greetingTurn ? "greeting" : "speaking")
    : server === "processing" ? "processing"
    : "listening";
  const micOn = live && micOpen && !muted;
  const avail = st.availability;
  // never past the limit on screen ("2:18 of 2:00": his goodbye sentence runs a few seconds over)
  const used = usage ? `${mmss(Math.min(usage.voice_seconds, usage.voice_limit_seconds))} of ${mmss(usage.voice_limit_seconds)} today` : "";

  return (
    <div className={`jl ${open ? "is-open" : ""}`} data-state={state} data-phase={phase}>
      {open && (
        <section className="jl-card" aria-label="Jarvis">
          <header className="jl-top">
            <span className="jl-name">JARVIS</span>
            <span className="jl-state" aria-live="polite">{LABEL[state]}</span>
            <span className={`jl-mic ${micOn ? "is-on" : ""}`} title={micOn ? "Your microphone is on" : "Your microphone is off"}>
              {micOn ? "Mic on" : "Mic off"}
            </span>
            {!guest && <button type="button" className="jl-icon" aria-label="Jarvis settings" title="Settings" aria-pressed={view !== "main"}
              onClick={() => setView((v) => (v === "main" ? "settings" : "main"))}>⚙</button>}
            <button type="button" className="jl-icon jl-min" aria-label="Minimise: he keeps listening and talking" title="Minimise (he keeps talking)"
              onClick={() => setOpen(false)}>&#8722;</button>
            <button type="button" className="jl-icon" aria-label="End the conversation and close" title="End and close"
              onClick={() => { userEnded.current = true; disconnect(); setOpen(false); }}>✕</button>
          </header>

          {view === "settings" ? (
            <div className="jv-set">
              <h4>Today</h4>
              <p className="jv-small">{used || "No conversation yet today."}{usage ? ` · ${usage.initiations} of ${usage.initiation_limit} greetings` : ""}</p>
              <h4>Jarvis</h4>
              <label className="jv-choice">
                <input type="checkbox" checked={st.preferences.proactive} onChange={(e) => setPrefs({ proactive: e.target.checked })} />
                <span>Greet me when I sign in<small>At most {usage?.initiation_limit ?? 5} a day.</small></span>
              </label>
              <label className="jv-choice">
                <input type="checkbox" checked={st.preferences.memory} onChange={(e) => setPrefs({ memory: e.target.checked })} />
                <span>Remember things between conversations<small>Short facts about your learning, never recordings.</small></span>
              </label>
              <div className="jv-choice jl-chatty" role="radiogroup" aria-label="How chatty">
                <span>How chatty<small>Leading: he speaks up at good moments and from time to time. Normal: at moments (a new
                  chapter, a passed Check, when you seem stuck). Quiet: only when you speak to him.</small></span>
                <div className="jl-seg">
                  {(["leading", "normal", "quiet"] as const).map((c) => (
                    <button key={c} type="button" role="radio" aria-checked={st.preferences.chattiness === c}
                      className={st.preferences.chattiness === c ? "on" : ""} onClick={() => setPrefs({ chattiness: c })}>
                      {c[0].toUpperCase() + c.slice(1)}
                    </button>
                  ))}
                </div>
              </div>
              <label className="jv-choice">
                <input type="checkbox" checked={st.preferences.screen} onChange={(e) => setPrefs({ screen: e.target.checked })} />
                <span>Let him see my LabBox screen and terminal<small>Only LabBox, only when he looks; secrets are hidden.</small></span>
              </label>
              <label className="jv-choice jv-field">
                <span>Call me<small>Leave empty for "Sir".</small></span>
                <input type="text" maxLength={40} defaultValue={st.preferences.address ?? ""} placeholder="Your first name"
                  onBlur={(e) => { const v = e.target.value.trim(); setPrefs(v ? { address: v } : { clear_address: true }); }} />
              </label>
              <details className="jv-sees">
                <summary>What Jarvis can see</summary>
                <p className="jv-small">Your name, goal and level; your progress in every lab, your streak and certificates; where
                  you left off and what you found hard this week; short notes from earlier conversations (if memory is on).</p>
                {st.preferences.screen && <p className="jv-small">When he needs to, he looks at this LabBox page: the lesson step and
                  task, the file open in the editor with your unsaved code and cursor, the last Check, the tutor&apos;s answer, and
                  the last lines of your terminal. While you talk, he is also told when you press Check, open a chapter, a command
                  fails or the tutor answers. Never other tabs or apps, never stored, and anything that looks like a key or
                  password is hidden first.</p>}
                <p className="jv-small">Never your email, password or payment details.</p>
              </details>
              <div className="jv-row jv-offer">
                <button type="button" className="btn btn-small" onClick={() => { setView("memory"); jarvisLiveApi.memory().then(setMemories).catch(() => setMemories([])); }}>What he remembers</button>
                <button type="button" className="btn btn-small" onClick={() => { setView("history"); jarvisLiveApi.history().then(setHistory).catch(() => setHistory([])); }}>History</button>
              </div>
              <button type="button" className="jv-linkish" onClick={() => {
                disconnect();
                jarvisApi.settings({ mode: "off" }).then(() => window.dispatchEvent(new CustomEvent(SETTINGS_EVENT))).catch(() => {});
              }}>Turn Jarvis off (back on from your profile menu)</button>
            </div>
          ) : view === "memory" ? (
            <div className="jv-set">
              <h4>What he remembers</h4>
              {memories === null ? <p className="jv-small">Loading...</p> : memories.length === 0 ? <p className="jv-small">Nothing yet.</p> : (
                <ul className="jv-list">
                  {memories.map((m) => (
                    <li key={m.id}>
                      <span>{m.text}</span>
                      <button type="button" className="jv-linkish" aria-label={`Forget: ${m.text}`}
                        onClick={() => jarvisLiveApi.deleteMemory(m.id).then(() => setMemories((ms) => (ms ?? []).filter((x) => x.id !== m.id))).catch(() => {})}>Forget</button>
                    </li>
                  ))}
                </ul>
              )}
              {!!memories?.length && (
                <button type="button" className="btn btn-small" onClick={() => jarvisLiveApi.deleteAllMemory().then(() => setMemories([])).catch(() => {})}>Forget everything</button>
              )}
              <button type="button" className="jv-linkish" onClick={() => setView("settings")}>Back</button>
            </div>
          ) : view === "history" ? (
            <div className="jv-set">
              <h4>Recent conversation</h4>
              {history === null ? <p className="jv-small">Loading...</p> : history.filter((t) => t.text).length === 0 ? <p className="jv-small">Nothing yet.</p> : (
                <ul className="jv-list jv-history">
                  {history.filter((t) => t.text).slice(-30).map((t, i) => (
                    <li key={i}><b>{t.role === "user" ? "You" : "Jarvis"}</b> {t.text}{t.interrupted ? " (interrupted)" : ""}</li>
                  ))}
                </ul>
              )}
              {!!history?.length && (
                <button type="button" className="btn btn-small" onClick={() => jarvisLiveApi.clearHistory().then(() => setHistory([])).catch(() => {})}>Clear the words</button>
              )}
              <button type="button" className="jv-linkish" onClick={() => setView("settings")}>Back</button>
            </div>
          ) : (
            <>
              <JarvisVisual audio={audioObj} state={state} />
              <div className="jl-log" ref={logRef} aria-live="polite">
                {!avail.available ? <p className="jl-say">{avail.reason}</p>
                  : lines.length === 0 ? (
                    <p className="jl-say jl-quiet">
                      {phase === "connecting" ? "Waking Jarvis up..."
                        : phase === "lost" ? (moved ? "Jarvis is talking with you in another tab." : note || "The connection to Jarvis dropped.")
                        : problem === "limit" ? "Today's voice time with Jarvis is used up. He will be glad to continue tomorrow."
                        : live ? (micOn ? "Go ahead, I am listening." : "Click anywhere to let Jarvis hear you.")
                        : "Jarvis knows your labs and where you are. Just talk; you can interrupt him any time."}
                    </p>
                  ) : lines.map((l) => (
                    <p key={l.id} className={`jl-line jl-${l.who} ${l.cut ? "is-cut" : ""}`}>
                      <span>{l.who === "you" ? "You" : "Jarvis"}</span>{l.text || "..."}{l.cut ? " ..." : ""}
                    </p>
                  ))}
              </div>
              {hint && <p className="jl-hint" role="status">{hint}</p>}
              {needTap && <button type="button" className="btn btn-small btn-primary jl-tap" onClick={() => ensureMic()}>Tap to hear Jarvis</button>}
              {live && !voiceReady && <p className="jl-hint">His voice is not set up yet, so his words appear here.</p>}
              {note && phase !== "lost" && <p className="jl-hint jl-warn" role="status">{note}</p>}
              {guest && (guestDone || (st !== null && !st.availability.available && /two minutes/i.test(st.availability.reason))) ? (
                <div className="jl-guest-end">
                  <strong>That was your two minutes with Jarvis.</strong>
                  <p>Sign up to keep talking. He sits beside every lab: he knows your code, follows the lesson with you and points at the line that matters.</p>
                  <Link className="btn btn-primary" to="/login?signup=1">Sign up with Google or GitHub →</Link>
                  <small>Come back tomorrow for another two minutes without an account.</small>
                </div>
              ) : (
              <footer className="jl-bar">
                {live ? (
                  <>
                    <button type="button" className={`jl-btn ${muted ? "is-off" : ""}`} aria-pressed={muted} onClick={toggleMute}
                      title={muted ? "Unmute your microphone" : "Mute your microphone"}>{muted ? "🎙 Unmute" : "🎙 Mute"}</button>
                    {speakingNow && <button type="button" className="jl-btn" onClick={interrupt} title="Stop him talking">✋ Interrupt</button>}
                    <label className="jl-volume" title="His volume">
                      <span aria-hidden="true">🔊</span>
                      <input type="range" min={0} max={VOLUME_MAX} step={0.05} value={volume} aria-label="Jarvis's volume"
                        onChange={(e) => turnVolume(Number(e.target.value))} />
                    </label>
                    <button type="button" className="jl-btn jl-end" onClick={() => { userEnded.current = true; disconnect(); }} title="End the conversation">End</button>
                  </>
                ) : phase === "lost" ? (
                  <button type="button" className="btn btn-small btn-primary" onClick={() => connect(false, true)}>{moved ? "Talk here instead" : "Reconnect"}</button>
                ) : phase === "connecting" ? null : avail.available && problem !== "limit" ? (
                  <button type="button" className="btn btn-small btn-primary" onClick={start}>{problem || note ? "Try again" : "Start talking"}</button>
                ) : null}
                {used && <span className="jl-used" title="Voice time used today">{used}</span>}
              </footer>
              )}
            </>
          )}
        </section>
      )}
      {!open && needTap && live && !bubble && ( /* sound needs one click after a refresh: say so, never silence */
        <button type="button" className="jl-bubble" onClick={() => { audio.current?.resume().then((ok) => ok && setNeedTap(false)); ensureMic(); }}>
          Click anywhere to hear Jarvis
        </button>
      )}
      {!open && askAddress && !onLabPage && <AskAddress name={firstName(me?.display_name)} onAnswer={setPrefs} />}
      {!open && bubble && (
        <button type="button" className="jl-bubble" aria-live="polite" onClick={() => { setOpen(true); setBubble(""); }}>{bubble}</button>
      )}
      <button type="button" className="jl-orb" aria-label={LABEL[state]} aria-expanded={open} title={LABEL[state]}
        onClick={() => {
          const opening = !open;
          setOpen(opening);
          if (opening && avail.available && problem !== "limit" && phase !== "connecting") start();
        }}>
        <JarvisVisual audio={audioObj} state={state} mini />
        {micOpen && !muted && <span className="jl-orb-mic" title="Your microphone is on" aria-hidden="true" />}
      </button>
    </div>
  );
}


const firstName = (n?: string | null) => (n ?? "").trim().split(/\s+/)[0] ?? "";

/** The one-time question beside his orb: Sir, Ma'am, their first name, or Not now (which keeps "Sir"). Any answer is
 * final; "Call me" in his settings changes it later. */
function AskAddress({ name, onAnswer }: { name: string; onAnswer: (p: { address?: string; address_asked?: boolean }) => void }) {
  const [typing, setTyping] = useState(false);
  const [value, setValue] = useState(name);
  return (
    <div className="jl-ask" role="dialog" aria-label="How should Jarvis address you?">
      <p><b>I am Jarvis,</b> your voice assistant in the labs. Before we begin: how should I address you?</p>
      {typing ? (
        <form className="jl-ask-row" onSubmit={(e) => { e.preventDefault(); const v = value.trim(); if (v) onAnswer({ address: v }); }}>
          <input aria-label="Your first name" maxLength={40} value={value} autoFocus placeholder="Your first name" onChange={(e) => setValue(e.target.value)} />
          <button type="submit" className="jl-ask-btn is-main" disabled={!value.trim()}>Save</button>
          <button type="button" className="jl-ask-btn" onClick={() => setTyping(false)}>Back</button>
        </form>
      ) : (
        <div className="jl-ask-row">
          <button type="button" className="jl-ask-btn is-main" onClick={() => onAnswer({ address: "Sir" })}>Sir</button>
          <button type="button" className="jl-ask-btn is-main" onClick={() => onAnswer({ address: "Ma'am" })}>Ma'am</button>
          <button type="button" className="jl-ask-btn" onClick={() => setTyping(true)}>My first name</button>
          <button type="button" className="jl-ask-btn is-quiet" onClick={() => onAnswer({ address_asked: true })}>Not now</button>
        </div>
      )}
      <small>Asked once. You can change it later in his settings (Call me).</small>
    </div>
  );
}

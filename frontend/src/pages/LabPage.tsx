import confetti from "canvas-confetti";
import Jarvis from "../components/Jarvis";
import { useCallback, useEffect, useRef, useState, type CSSProperties, useMemo } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";
import { api, ApiError, type CheckCertificate, type CheckResponse, type FileNode, type LabDetail, type DesignAttempt, type PredictState, type ServiceStatus, type Step } from "../api";
import { useAuth } from "../auth";
import { usePhone, useViewportWidth } from "../usePhone";
import ProWall from "../components/ProWall";
import NotFoundPage from "./NotFoundPage";
import ChapterPanel from "../components/ChapterPanel";
import CheckDrawer from "../components/CheckDrawer";
import IdePane from "../components/IdePane";
import EditorPane, { type Tab } from "../components/EditorPane";
import FileTree from "../components/FileTree";
import PreviewPane from "../components/PreviewPane";
import Splitter from "../components/Splitter";
import StatusBar, { chapterNumber, type UiStatus } from "../components/StatusBar";
import TaskList from "../components/TaskList";
import TerminalPane, { type TerminalHandle } from "../components/TerminalPane";
import { useToast } from "../components/Toasts";
import LessonPanel from "../lesson/LessonPanel";
import StepCard, { NO_PREDICT } from "../lesson/StepCard";
import TutorBox from "../lesson/TutorBox";
import { labBrand } from "../brand";
import { MODEL_PREFIX, modelUri, monaco } from "../monaco";
import { dropDraft, dropDrafts, keepDraft, readDraft } from "../drafts";
import { usePersistentState } from "../persist";
import { findText, noteToJarvis, OPEN_EVENT, peekPendingOpen, takePendingOpen, usePointer, useScreenSource, type OpenTarget } from "../components/jarvisScreen";
import ReadCode from "../lesson/ReadCode";
import StepOutline, { PanelIcon } from "../lesson/StepOutline";
import { useStats } from "../stats";
import { useTextSizes } from "../textSize";

const AUTOSAVE_MS = 800;
const TREE_POLL_MS = 5000;
const STATUS_POLL_MS = 10000;
const STEP_SAVE_MS = 400;
const READ_KEEPS_MS = 10 * 60 * 1000;

/** No answer, or the server itself failed: worth asking again. Anything else is an answer (a file closed with chmod, a full disk: 507). */
const lostOnTheWay = (e: unknown) => e instanceof ApiError && [0, 500, 502, 503, 504].includes(e.status || 0);

function firstFile(nodes: FileNode[]): string | null {
  for (const n of nodes) {
    if (n.type === "file") return n.path;
  }
  for (const n of nodes) {
    const inner = n.type === "dir" && n.children ? firstFile(n.children) : null;
    if (inner) return inner;
  }
  return null;
}

const isTyping = (t: EventTarget | null) =>
  t instanceof HTMLElement && (t.isContentEditable || ["INPUT", "TEXTAREA", "SELECT"].includes(t.tagName));

function confettiBurst() {
  // Small and once; canvas-confetti skips it entirely for prefers-reduced-motion.
  confetti({ particleCount: 90, spread: 70, origin: { x: 0.2, y: 0.7 }, disableForReducedMotion: true });
}

const clamp = (v: number, lo: number, hi: number) => Math.max(lo, Math.min(hi, v));
const errMsg = (e: unknown) => (e instanceof Error ? e.message : String(e));

/*
 * At most a few labs at a time (owner, 26 November): a locked lab opens nothing but its course page, so the lab
 * page asks first and sends the learner there (with the Unlock button) before any lesson or machine is asked for.
 */
export default function LabPage() {
  const { labId = "" } = useParams();
  const navigate = useNavigate();
  const [open, setOpen] = useState(false);
  useEffect(() => {
    setOpen(false);
    api.slots()
      .then((s) => (s.labs[labId] === "locked" ? navigate(`/courses/${labId}`, { replace: true }) : setOpen(true)))
      .catch(() => setOpen(true));  // the lab's own calls still answer 403 if it is locked
  }, [labId, navigate]);
  return open ? <LabWorkspace key={labId} /> : null; // another lab starts from nothing: no chapter or scene of the lab before
}

function LabWorkspace() {
  const { labId = "" } = useParams();
  const { user } = useAuth();
  const me = user?.id ?? 0;
  const toast = useToast();
  const { celebrate } = useStats();

  const [lab, setLab] = useState<LabDetail | null>(null);
  const [noSuchLab, setNoSuchLab] = useState(false); // an old or mistyped link: said so, instead of "Loading chapter..." for ever
  const [chapterId, setChapterId] = useState("");
  // The chapter on the screen now: an answer that was asked for in another chapter (a Check can take a minute) must not
  // land in this one.
  const chapterNow = useRef(chapterId);
  chapterNow.current = chapterId;
  const [searchParams, setSearchParams] = useSearchParams();
  const phone = usePhone();
  const [markdown, setMarkdown] = useState<string | null>(null);
  const [steps, setSteps] = useState<Step[] | null>(null);
  const [lockedFrom, setLockedFrom] = useState<number | null>(null);
  const [proLocked, setProLocked] = useState(false);
  const [stepsFor, setStepsFor] = useState(""); // the chapter whose steps are loaded
  const [step, setStep] = useState(0);
  // Where the learner is, for the live Jarvis (JarvisLive.tsx). Off phones the older Jarvis panel says it; phones do not
  // show that panel, so the page says it itself (owner's iPhone, 1 December: on a lesson, Jarvis kept saying they were
  // not in a lab, and the laser had nothing to point at).
  useEffect(() => {
    if (!phone) return;
    window.dispatchEvent(new CustomEvent("labbox:jarvis-page", { detail: labId ? { lab: labId, chapter: chapterId, step } : {} }));
  }, [phone, labId, chapterId, step]);
  const [visited, setVisited] = useState(0);
  const [hints, setHints] = useState<Record<string, string[]>>({});
  const [hintBusy, setHintBusy] = useState(false);
  const [predicts, setPredicts] = useState<Record<number, PredictState>>({});
  const [designs, setDesigns] = useState<Record<number, DesignAttempt>>({});
  const [predictBusy, setPredictBusy] = useState(false);
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [bottomTab, setBottomTab] = useState<"terminal" | "preview" | "output">("terminal");
  const [services, setServices] = useState<ServiceStatus[] | undefined>(undefined);
  const [setupState, setSetupState] = useState<"idle" | "running" | "error">("idle");
  const [setupNote, setSetupNote] = useState(""); // why the chapter could not prepare itself; shown with Try again
  const [setupTry, setSetupTry] = useState(0);
  const [olderIn, setOlderIn] = useState(""); // the chapter in which a release left files of before beside their own work
  const [freshRun, setFreshRun] = useState(0); // they asked for today's: the chapter's file opens again
  // The lab's details (no chapter yet) or the chapter's lesson did not arrive, although the page asked three times: said in
  // the lesson's place, with Try again, and asked again every few seconds (a phone finds its network, a server starts again).
  const [lost, setLost] = useState<{ chapter: string; note: string } | null>(null);
  const [labTry, setLabTry] = useState(0);
  const [lessonTry, setLessonTry] = useState(0);
  // A chapter opened on a new machine may have a whole system to build first (a Kubernetes cluster with everything the
  // chapters before made: up to four minutes). After a while the banner says so, instead of "a few seconds".
  const [setupLong, setSetupLong] = useState(false);
  useEffect(() => {
    setSetupLong(false);
    if (setupState !== "running") return;
    const timer = window.setTimeout(() => setSetupLong(true), 12_000);
    return () => window.clearTimeout(timer);
  }, [setupState]);
  const [startedAt, setStartedAt] = useState<string | null>(null);
  const [chapterXp, setChapterXp] = useState(0);
  const autoOpened = useRef(false);
  const chapterFileOpened = useRef(false); // set once chapter focus opened the chapter's own file
  const [status, setStatus] = useState<UiStatus>("starting");
  const [tree, setTree] = useState<FileNode[]>([]);
  const [tabs, setTabs] = useState<Tab[]>([]);
  const [activePath, setActivePath] = useState<string | null>(null);
  const [checking, setChecking] = useState(false);
  const [result, setResult] = useState<CheckResponse | null>(null);
  const [certNote, setCertNote] = useState<CheckCertificate | null>(null); // this lab just finished: its certificate
  const [terminalKey, setTerminalKey] = useState(0);

  // Panel sizes in px and focus mode, remembered in this browser.
  const [leftW, setLeftW] = usePersistentState("panel.lesson", 460);
  const sizes = useTextSizes();
  const [treeW, setTreeW] = usePersistentState("panel.tree", 200);
  // On a tablet the saved widths would leave the editor a sliver (768 px: 460 + 200 left about 90 px), so the lesson
  // takes at most 42% of the window and the file tree 16% (never under 280 and 120 px); wide screens keep the saved sizes.
  const vw = useViewportWidth();
  const lessonCap = Math.max(280, Math.round(vw * 0.42));
  const treeCap = Math.max(120, Math.round(vw * 0.16));
  const lessonW = Math.min(leftW, lessonCap);
  const fileTreeW = Math.min(treeW, treeCap);
  const [termH, setTermH] = usePersistentState("panel.terminal", 260);
  const [focus, setFocus] = usePersistentState("focus", false);
  // Read mode: the lesson alone, no editor, terminal or machine. Action mode: the lesson beside the editor and
  // terminal, for tasks and practice. The last one used is remembered; a first visit reads (owner, 25 November).
  const [mode, setMode] = usePersistentState<"read" | "action">("mode", "read");
  const reading = phone || mode === "read";
  // Read mode's list of steps on the left; the panel button closes it and brings it back (remembered).
  const [outlineOpen, setOutlineOpen] = usePersistentState("steps-list", false);  // closed until opened (owner)
  const showOutline = reading && !phone;
  // The editor and the terminals stay on the page, unseen, when the learner goes back to reading: a server that runs in a
  // terminal must not end because they looked something up. Not for ever: an open terminal keeps the machine running.
  const [workStays, setWorkStays] = useState(!reading);
  useEffect(() => {
    if (!reading) return setWorkStays(true);
    const id = window.setTimeout(() => setWorkStays(false), READ_KEEPS_MS);
    return () => window.clearTimeout(id);
  }, [reading]);
  // Action mode can hide the whole lesson panel, so the editor and terminal get the page (owner, 25 November).
  const [lessonOpen, setLessonOpen] = usePersistentState("lesson-panel", true);
  const lessonHidden = !reading && !lessonOpen;
  // "vscode": real VS Code in the machine (when the server has it); "classic": our Monaco editor.
  const [editorKind, setEditorKind] = usePersistentState<"vscode" | "classic">("editor", "vscode");
  const [ideError, setIdeError] = useState<string | null>(null);
  // Phones and small windows always get the light editor: the IDE needs a desktop-sized screen.
  const [narrow, setNarrow] = useState(() => window.innerWidth < 900);
  useEffect(() => {
    const onResize = () => setNarrow(window.innerWidth < 900);
    window.addEventListener("resize", onResize);
    return () => window.removeEventListener("resize", onResize);
  }, []);
  // Labs without VS Code (`ide: false`, the language labs; owner, 2 December) always use the Lite editor.
  const labHasIde = !!lab && lab.ide !== false;
  const useIde = labHasIde && editorKind === "vscode" && !ideError && !narrow;
  const onIdeUnavailable = useCallback((why: string) => setIdeError(why), []);
  const switchEditor = (kind: "vscode" | "classic") => {
    if (kind === "classic" && useIde) {
      // VS Code may have changed files: reopen them fresh instead of showing (or saving) old copies.
      setTabs([]);
      setActivePath(null);
    }
    if (kind === "vscode") void saveAll();
    setIdeError(null);
    setEditorKind(kind);
  };

  // Up to three terminals (Terminal 1 runs a server, Terminal 2 sends it requests); each is its own shell.
  const [terms, setTerms] = useState<number[]>([1]);
  const [activeTerm, setActiveTerm] = useState(1);
  const terminalRefs = useRef(new Map<number, TerminalHandle>());
  const stepTimer = useRef(0);

  // Latest tabs for timers and save chains, which outlive a render.
  const tabsRef = useRef<Tab[]>([]);
  tabsRef.current = tabs;
  const timers = useRef<Map<string, number>>(new Map());
  const saveChains = useRef<Map<string, Promise<void>>>(new Map());

  // ---------- loading ----------

  const loadLab = useCallback(async () => {
    const detail = await api.lab(labId);
    setLab(detail);
    return detail;
  }, [labId]);

  /** quiet: a look that the learner did not ask for. When it fails the next one comes in a few seconds, and a message
   * every time would lie over the page for as long as the connection is away (on a phone over Back and Continue). */
  const refreshTree = useCallback(async (quiet = false) => {
    try {
      setTree(await api.tree(labId));
    } catch (e) {
      if (!quiet) toast(`Could not load files: ${errMsg(e)}`);
    }
  }, [labId, toast]);

  // A safety limit (session length, stuck CPU, disk, too many running labs) says why it stopped.
  const [stopReason, setStopReason] = useState<string | null>(null);
  // The server is short of memory and starts no new machines for now (503, owner 2 December), or the learner's connection
  // is gone: say so, with Try again.
  const [busyNote, setBusyNote] = useState<string | null>(null);

  // Every start, stop and reset counts one up, so that the regular look below never believes an answer from before it.
  const machineAct = useRef(0);
  // VS Code runs inside the machine: after a stop or a reset it must be started there again, and the frame loaded anew.
  // Without that it went on taking text and saved none of it.
  const [ideKey, setIdeKey] = useState(0);
  const machineEnded = useRef(false);
  const machineRuns = useCallback(() => {
    machineAct.current++; // a look that was asked while it started says "stopped"
    setStatus("running");
    setBusyNote(null);
    setTerminalKey((k) => k + 1);
    setIdeError(null);
    if (machineEnded.current) setIdeKey((k) => k + 1);
    machineEnded.current = false;
  }, []);

  const startMachine = useCallback(async () => {
    machineAct.current++;
    setStatus("starting");
    setStopReason(null);
    setBusyNote(null);
    try {
      await api.startWorkspace(labId);
      machineRuns();
    } catch (e) {
      setStatus("error");
      if (e instanceof ApiError && e.status === 404) setNoSuchLab(true);
      else if (e instanceof ApiError && e.status === 503) setBusyNote(e.message);
      else if (e instanceof ApiError && !e.status) setBusyNote("Your machine did not start: LabBox could not be reached. Check your internet connection, then press Try again.");
      else toast(`Could not start your machine: ${errMsg(e)}`);
    }
  }, [labId, machineRuns, toast]);

  // ?step= (from a skill map subtopic) opens that lesson step of the ?chapter= once, on arrival.
  const arrivalStep = useRef<{ chapter: string; step: number } | null>(
    searchParams.get("chapter") && /^\d+$/.test(searchParams.get("step") ?? "")
      ? { chapter: searchParams.get("chapter")!, step: Number(searchParams.get("step")) }
      : null,
  );

  // The lab a chapter was last chosen for: the lab's details can load more than once (moving between labs, development
  // mode's double mount), and a later load must not move a learner who is already in a chapter of that lab.
  const chosenFor = useRef<string | null>(null);
  const notArrived = useCallback((chapter: string, e: unknown) => {
    if (e instanceof ApiError && e.status && e.status < 500) { toast(errMsg(e)); return; } // an answer, not a loss
    const why = e instanceof ApiError && !e.status ? "LabBox could not be reached. Check your internet connection." : errMsg(e);
    setLost({ chapter, note: `The lesson did not arrive: ${why}` });
  }, [toast]);
  useEffect(() => {
    loadLab()
      .then((d) => {
        setLost(null);
        // A place Jarvis opened wins; then ?chapter= (from the dashboard's Continue card); otherwise the first unfinished chapter.
        const asked = peekPendingOpen(labId); // cleared once its chapter has loaded (below)
        if (chosenFor.current === labId && !asked) return; // already in a chapter of this lab, and nothing new was asked
        chosenFor.current = labId;
        if (asked?.mode) setMode(asked.mode);
        if (asked?.chapter && asked.step != null) arrivalStep.current = { chapter: asked.chapter, step: asked.step };
        const wanted = d.chapters.find((c) => c.id === (asked?.chapter ?? searchParams.get("chapter")));
        const firstOpen = wanted ?? d.chapters.find((c) => c.tasks.some((t) => !t.passed)) ?? d.chapters[0];
        setChapterId(firstOpen.id);
      })
      .catch((e) => (e instanceof ApiError && e.status === 404 ? setNoSuchLab(true) : notArrived("", e)));
    // searchParams is read once on arrival: later changes must not reload the lab and move the learner.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [loadLab, notArrived, labTry]);

  // The machine starts in Action mode, and in Read mode one step before a task (below), never on a phone. Its own
  // effect, so switching modes or crossing the phone width starts it without reloading the lab or moving the
  // learner to another chapter. Once started it keeps running when the learner switches back to Read.
  const machineAsked = useRef(false);
  const ensureMachine = useCallback(() => {
    if (machineAsked.current) return;
    machineAsked.current = true;
    startMachine().then(() => refreshTree(true));
  }, [startMachine, refreshTree]);
  useEffect(() => {
    if (!reading) ensureMachine();
  }, [reading, ensureMachine]);

  useEffect(() => {
    if (!chapterId) return;
    setMarkdown(null);
    setSteps(null);
    setResult(null);
    setLockedFrom(null);
    setProLocked(false);
    setDrawerOpen(false);
    setPredicts({});
    let left = false; // another chapter was opened before this one had loaded: its lesson comes too late and is not shown
    Promise.all([api.chapter(labId, chapterId), api.chapterProgress(labId, chapterId)])
      .then(([c, p]) => {
        if (left) return;
        const jump = arrivalStep.current?.chapter === chapterId ? arrivalStep.current.step : null;
        arrivalStep.current = null;
        if (peekPendingOpen(labId)?.chapter === chapterId || !peekPendingOpen(labId)?.chapter) takePendingOpen(labId); // Jarvis's place: done
        const at = Math.min(jump ?? p.current_step, c.steps.length - 1);
        setLost(null);
        setMarkdown(c.markdown);
        setSteps(c.steps);
        setLockedFrom(c.locked_from ?? null);
        setStepsFor(chapterId); // these steps are this chapter's (the note to Jarvis waits for them)
        setStep(at);
        setVisited(Math.max(at, Math.min(p.current_step, c.steps.length - 1)));  // a jump back keeps later steps open
        setHints(p.hints);
        setChapterXp(p.xp_earned);
        setPredicts(Object.fromEntries(Object.entries(p.predicts).map(([k, v]) => [Number(k), v])));
        setDesigns(Object.fromEntries(Object.entries(p.designs ?? {}).map(([k, v]) => [Number(k), v])));
      })
      .catch((e) => { if (left) return; if (e instanceof ApiError && e.status === 402) setProLocked(true); else notArrived(chapterId, e); });
    return () => { left = true; };
  }, [labId, chapterId, notArrived, lessonTry]);
  const lessonLost = lost?.chapter === chapterId ? lost : null;
  const askAgain = useCallback(() => (chapterId ? setLessonTry : setLabTry)((n) => n + 1), [chapterId]);
  useEffect(() => {
    if (!lessonLost) return;
    const t = window.setTimeout(askAgain, 6000); // a try that fails too brings a new note, and so the next try
    return () => window.clearTimeout(t);
  }, [lessonLost, askAgain]);

  // The browser tab names the chapter, so that two open labs can be told apart.
  useEffect(() => {
    const before = document.title;
    const c = lab?.chapters.find((x) => x.id === chapterId);
    if (lab && c) document.title = `${c.title} | ${lab.title} | LabBox`;
    return () => { document.title = before; };
  }, [lab, chapterId]);

  // The address names the chapter and the scene on the screen: a reload, or a copied link, opens this place, and not the one
  // they came for.
  useEffect(() => {
    if (!chapterId || stepsFor !== chapterId) return;
    if (searchParams.get("chapter") === chapterId && searchParams.get("step") === String(step)) return;
    // A moment after the last move: Safari refuses many address changes in a row, with an error that would take the page away.
    const t = window.setTimeout(() => setSearchParams({ chapter: chapterId, step: String(step) }, { replace: true }), 250);
    return () => window.clearTimeout(t);
  }, [chapterId, stepsFor, step, searchParams, setSearchParams]);

  // Chapter setup: seed data or an injected incident, once per learner. Also starts the incident timer.
  const chapterMeta = lab?.chapters.find((c) => c.id === chapterId);
  // The Files panel shows the chapters up to the one open, not every chapter the learner has looked at (owner,
  // 27 November: "why are you still showing me all the folders in chapter 1?"). A folder belongs to the first chapter
  // that names it; files outside chapter folders always show. The files stay on disk; only the panel hides them.
  const shownTree = useMemo(() => {
    const at = lab?.chapters.findIndex((c) => c.id === chapterId) ?? -1;
    if (!lab || at < 0) return tree;
    const first = new Map<string, number>();
    lab.chapters.forEach((c, i) => { if (c.folder && !first.has(c.folder)) first.set(c.folder, i); });
    if (!first.size) return tree;
    return tree.filter((n) => n.type !== "dir" || (first.get(n.name) ?? -1) <= at);
  }, [tree, lab, chapterId]);
  // Fetch every photo of this chapter in the background as soon as it opens, so each one is already there when its
  // step comes up (owner, 24 November: "sometimes it fetches, sometimes it does not").
  useEffect(() => {
    if (!steps) return;
    const srcs = new Set<string>();
    for (const st of steps) for (const m of st.markdown.matchAll(/:::photo\{src="([^"]+)"/g)) srcs.add(m[1]);
    const held = [...srcs].map((src) => { const img = new Image(); img.decoding = "async"; img.src = src; return img; });
    return () => { held.length = 0; };
  }, [steps]);

  // Challenges (6 December) time a solve from the first opening on a running machine, which this call records.
  const needsSetup = !!chapterMeta && (chapterMeta.has_setup || (stepsFor === chapterId && !!steps?.some((s) => s.type === "incident")) || labId === "challenges");
  useEffect(() => {
    if (!needsSetup || status !== "running") return;
    let cancelled = false;
    setSetupState("running");
    // Half a second first: a machine prepares one chapter at a time, and whoever skips through ten would wait for all ten.
    const start = window.setTimeout(() => api
      .chapterSetup(labId, chapterId)
      .then((r) => {
        if (cancelled) return;
        setStartedAt(r.started_at);
        setSetupState("idle");
        if (r.ran) toast("This chapter's machine is ready", "info");
        api.workspaceStatus(labId).then((s) => !cancelled && setServices(s.services)).catch(() => {});
      })
      .catch((e) => {
        if (cancelled) return;
        setSetupState("error");
        setSetupNote(e instanceof ApiError && !e.status
          ? "This chapter is not ready on your machine: LabBox could not be reached. Check your internet connection, then press Try again."
          : `This chapter is not ready on your machine: ${errMsg(e)}`);
      }), 500);
    return () => {
      // Leaving the chapter mid-setup must not leave the banner (and a disabled Check) behind.
      window.clearTimeout(start);
      cancelled = true;
      setSetupState("idle");
    };
  }, [needsSetup, status, labId, chapterId, toast, setupTry]);

  // In Read mode, start the machine quietly when a task is this step or the next one, so the usual wait is
  // mostly over by the time the learner opens Action mode.
  useEffect(() => {
    if (phone || !reading || !steps) return;
    if ([steps[step], steps[step + 1]].some((st) => st && (st.type === "task" || st.type === "incident"))) ensureMachine();
  }, [phone, reading, steps, step, ensureMachine]);

  // ---------- steps ----------

  const goStep = useCallback(
    (i: number) => {
      if (!steps) return;
      const next = Math.max(0, Math.min(i, steps.length - 1));
      setStep(next);
      setVisited((v) => Math.max(v, next));
      // Remember the position on the server (per user), a moment after the last move.
      window.clearTimeout(stepTimer.current);
      stepTimer.current = window.setTimeout(() => {
        api.saveStep(labId, chapterId, next).catch(() => {
          /* not worth a toast: the worst case is resuming one step back */
        });
      }, STEP_SAVE_MS);
    },
    [steps, labId, chapterId],
  );
  // Back and Continue between scenes, in the footer's action row (owner, 30 November). Continue is the red button
  // only when the row has no other main button (Practice or Check).
  const hasScenes = !!steps && steps.length > 1;
  const stepBack = hasScenes ? (
    <button className="btn step-btn" onClick={() => goStep(step - 1)} disabled={step === 0}>← Back</button>
  ) : null;
  const stepNext = (primary: boolean) => {
    if (!hasScenes) return null;
    const at = lab?.chapters.findIndex((c) => c.id === chapterId) ?? -1, next = at >= 0 ? lab?.chapters[at + 1] : undefined;
    // Where the free scenes end, the way on is the card under the scene (on a phone only its upper edge shows).
    if (lockedFrom != null && step >= steps!.length - 1) {
      return (
        <button className={`btn step-btn ${primary ? "btn-primary" : ""}`} onClick={() => document.querySelector(".prowall")?.scrollIntoView({ behavior: "smooth", block: "start" })}>
          How it goes on ↓
        </button>
      );
    }
    // The last scene: the way on is the next chapter, and once this one is done it is the button to press.
    if (step >= steps!.length - 1 && next && labId !== "challenges") {
      const done = lab!.chapters[at].tasks.every((t) => t.passed);
      return <button className={`btn step-btn ${primary || done ? "btn-primary" : ""}`} onClick={() => setChapterId(next.id)}>Next chapter →</button>;
    }
    return (
      <button className={`btn step-btn ${primary ? "btn-primary" : ""}`} onClick={() => goStep(step + 1)} disabled={step >= steps!.length - 1}>
        Continue →
      </button>
    );
  };

  // Jarvis opens a chapter or step of this lab (the learner asked him to): another chapter loads at that step (or where
  // they left off in it); the same chapter just moves to the step.
  useEffect(() => {
    const on = (e: Event) => {
      const t = (e as CustomEvent<OpenTarget>).detail;
      if (!t || t.lab !== labId) return;
      takePendingOpen(labId);
      if (t.mode) setMode(t.mode); // "switch to Read mode"
      if (t.chapter && t.chapter !== chapterId) {
        if (t.step != null) arrivalStep.current = { chapter: t.chapter, step: t.step };
        setChapterId(t.chapter);
      } else if (t.step != null) goStep(t.step);
    };
    window.addEventListener(OPEN_EVENT, on);
    return () => window.removeEventListener(OPEN_EVENT, on);
  }, [labId, chapterId, goStep]);

  // Arrow keys move between steps, except while typing (editor, terminal, inputs).
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.altKey || e.ctrlKey || e.metaKey || e.shiftKey || isTyping(e.target)) return;
      if (e.key === "ArrowRight") goStep(step + 1);
      else if (e.key === "ArrowLeft") goStep(step - 1);
      else return;
      e.preventDefault();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [goStep, step]);

  // Answers are checked on the server; the right one and its explanation come back once you get it.
  async function pickPredict(index: number, option: number) {
    if (predicts[index]?.solved) return;
    setPredictBusy(true);
    try {
      const state = await api.predict(labId, chapterId, index, option);
      if (chapterNow.current !== chapterId) return; // answered, then left: the server has it
      setPredicts((all) => ({ ...all, [index]: state }));
      if (state.xp_awarded?.length) {
        celebrate(state.xp_awarded);
        setChapterXp((x) => x + state.xp_awarded!.reduce((n, a) => n + a.amount, 0));
      }
    } catch (e) {
      toast(errMsg(e));
    } finally {
      setPredictBusy(false);
    }
  }

  async function revealHint(taskId: string) {
    setHintBusy(true);
    try {
      const r = await api.hint(labId, chapterId, taskId);
      setHints((h) => ({ ...h, [taskId]: r.hints }));
      // It stands at the end of the task's scene, often far below what is on the screen: the button in the bottom bar seemed
      // dead, and it costs XP (25 December).
      window.setTimeout(() => {
        const last = document.querySelector<HTMLElement>(".hints .hint-list li:last-child");
        last?.scrollIntoView({ block: "center", behavior: "smooth" });
        last?.classList.add("hint-new");
      }, 60);
      setLab((l) =>
        l && {
          ...l,
          chapters: l.chapters.map((c) => ({
            ...c,
            tasks: c.tasks.map((t) => (t.id === taskId ? { ...t, xp: r.xp, hints_used: r.hints.length } : t)),
          })),
        },
      );
    } catch (e) {
      toast(errMsg(e));
    } finally {
      setHintBusy(false);
    }
  }

  function runInTerminal(command: string) {
    setDrawerOpen(false); // the results of a Check lie over the terminal
    setBottomTab("terminal");
    // Let the terminal tab become visible first, then paste (no Enter: the learner presses it).
    window.setTimeout(() => {
      if (terminalRefs.current.get(activeTerm)?.paste(command)) sayPressEnter();
      else toast("The terminal is not connected yet");
    }, 0);
  }

  // The first three times a command is put into the terminal, say that Enter starts it: a learner who waits thinks that
  // the button does not work. Only a lab's first lesson explains it, and many start somewhere else.
  function sayPressEnter() {
    const said = Number(localStorage.getItem("labbox.enterHints") ?? 0);
    if (said >= 3) return;
    localStorage.setItem("labbox.enterHints", String(said + 1));
    toast("The command is in the terminal. Press Enter to run it.", "info");
  }

  // "Run in terminal" in Read mode opens Action mode and pastes the command once the terminal is connected.
  const pendingRun = useRef<string | null>(null);
  function runFromRead(command: string) {
    setDrawerOpen(false); // the results of a Check lie over the terminal
    pendingRun.current = command;
    setMode("action");
  }
  useEffect(() => {
    if (reading || status !== "running" || !pendingRun.current) return;
    let tries = 0;
    const id = window.setInterval(() => {
      const cmd = pendingRun.current;
      if (!cmd) return window.clearInterval(id);
      setBottomTab("terminal");
      const pasted = terminalRefs.current.get(activeTerm)?.paste(cmd);
      if (pasted) sayPressEnter();
      if (pasted || ++tries > 40) {
        pendingRun.current = null;
        window.clearInterval(id);
      }
    }, 300);
    return () => window.clearInterval(id);
  }, [reading, status, activeTerm]);

  // Files created in the terminal show up after a poll.
  useEffect(() => {
    if (reading) return;
    const id = window.setInterval(() => document.visibilityState === "visible" && refreshTree(true), TREE_POLL_MS);
    return () => window.clearInterval(id);
  }, [refreshTree, reading]);

  // Notice when the idle reaper (or anything else) stopped the machine.
  const statusNow = useRef(status);
  statusNow.current = status;
  useEffect(() => {
    const id = window.setInterval(async () => {
      if (document.visibilityState !== "visible") return;
      const act = machineAct.current;
      try {
        const s = await api.workspaceStatus(labId);
        if (act !== machineAct.current) return; // asked before the last start, stop or reset
        if (statusNow.current === "running" && s.status !== "running") {
          machineEnded.current = true;
          setStatus("stopped");
        } else if ((statusNow.current === "stopped" || statusNow.current === "error") && s.status === "running") {
          machineRuns(); // started from another window, or by VS Code
        }
        setStopReason(s.status !== "running" ? s.stopped_reason ?? null : null);
        setServices(s.services);
      } catch {
        /* toast-worthy errors surface elsewhere */
      }
    }, STATUS_POLL_MS);
    return () => window.clearInterval(id);
  }, [labId, machineRuns]);

  // Open the first file once, so a new learner lands with code in front of them.
  useEffect(() => {
    if (autoOpened.current || shownTree.length === 0) return;
    autoOpened.current = true;
    // The chapter's own file (chapter focus) beats "the first file": skip it once that file is open.
    // (If the chapter's file is asked for later, it still wins: the last file asked for is shown.)
    if (chapterFileOpened.current) return;
    const first = firstFile(shownTree);
    if (first && tabsRef.current.length === 0) openFile(first);
    // Only the files are a dependency on purpose: this runs once per page, when the files first arrive.
  }, [shownTree]);

  // Free Monaco models of closed tabs so reopening a file shows fresh content.
  useEffect(() => {
    const open = new Set(tabs.map((t) => t.path));
    for (const m of monaco.editor.getModels()) {
      const uri = m.uri.toString(true);
      if (uri.startsWith(MODEL_PREFIX) && !open.has(uri.slice(MODEL_PREFIX.length))) m.dispose();
    }
  }, [tabs]);

  // ---------- tabs and saving ----------

  const patchTab = (path: string, patch: (t: Tab) => Partial<Tab>) =>
    setTabs((ts) => ts.map((t) => (t.path === path ? { ...t, ...patch(t) } : t)));

  /** The editor shows what is on disk now. */
  const fromDisk = useRef(false);
  function showFromDisk(path: string, content: string, version?: string | null) {
    const now = { content, saved: content, version, status: "idle" as const };
    tabsRef.current = tabsRef.current.map((t) => (t.path === path ? { ...t, ...now } : t));
    patchTab(path, () => now);
    // Monaco keeps its own text per file and never reads the tab again, so the new text goes in here. This is not typing:
    // onChange must not save it back.
    const model = monaco.editor.getModel(monaco.Uri.parse(modelUri(path)));
    if (!model || model.getValue() === content) return;
    const editors = monaco.editor.getEditors().filter((e) => e.getModel() === model);
    const views = editors.map((e) => e.saveViewState());
    fromDisk.current = true;
    try {
      // One edit, not a new text: Ctrl+Z brings back what stood here before.
      model.pushStackElement();
      model.pushEditOperations([], [{ range: model.getFullModelRange(), text: content }], () => null);
      model.pushStackElement();
    } finally {
      fromDisk.current = false;
    }
    editors.forEach((e, i) => views[i] && e.restoreViewState(views[i])); // the cursor and the scroll position stay
  }

  // A command in the terminal can change a file that is open here: git switch, git merge, a formatter, a generator. The
  // file list says so with a new version. A tab without unsaved text then shows the new file (or closes, if the file is
  // gone); one with unsaved text is left alone, and its save asks (below).
  const unlisted = useRef(new Set<string>());
  useEffect(() => {
    if (!tree.length) return;
    const versions = new Map<string, string | undefined>();
    const walk = (nodes: FileNode[]) => nodes.forEach((n) => (n.type === "dir" ? walk(n.children ?? []) : versions.set(n.path, n.version)));
    walk(tree);
    for (const tab of tabsRef.current) {
      const listed = versions.has(tab.path);
      if (tab.content !== tab.saved || (listed && versions.get(tab.path) === tab.version)) continue;
      if (listed) unlisted.current.delete(tab.path);
      else if (unlisted.current.has(tab.path)) continue; // gone, or too big for the list: one look is enough
      else unlisted.current.add(tab.path);
      api.readFile(labId, tab.path)
        .then(({ content, version }) => {
          const now = tabsRef.current.find((t) => t.path === tab.path);
          if (now && now.content === now.saved && (now.saved !== content || now.version !== version)) showFromDisk(tab.path, content, version);
        })
        .catch((e) => {
          const now = tabsRef.current.find((t) => t.path === tab.path);
          if (e instanceof ApiError && e.status === 404 && now && now.content === now.saved) dropTabs((p) => p === tab.path);
        });
    }
    // Only a new file list starts this look; the tabs are read through their ref.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [tree]);

  // A file that was changed outside the editor (a command in the terminal, another window) while text for it was typed here:
  // what the disk holds now, or null when it is gone. The learner decides in a line above the text; until then nothing is
  // saved, and nothing is thrown away. (It was a question of the browser before. Chrome answers such a question with Cancel
  // by itself when another browser tab is in front, and Cancel meant: throw my text away.)
  const [clashes, setClashes] = useState<Record<string, { content: string; version?: string | null } | null>>({});
  const clashNow = useRef(clashes);
  clashNow.current = clashes;
  const setClash = (path: string, disk: { content: string; version?: string | null } | null | undefined) => {
    const next = { ...clashNow.current };
    if (disk === undefined) delete next[path];
    else next[path] = disk;
    clashNow.current = next;
    setClashes(next);
  };
  const failures = useRef(new Map<string, number>()); // saves in a row that did not reach the server
  const unanswered = useRef(new Map<string, string>()); // the text of a save whose answer got lost: the file may hold it
  const refused = useRef(new Map<string, string>()); // why the server did not take a file's last text (a full disk, a file closed with chmod)
  const sent = useRef(new Map<string, string>()); // the text of the last save on its way: after a reload the file may hold it

  // Saves for one path run one after another so an older write never lands last.
  const save = useCallback(
    (path: string): Promise<void> => {
      const timer = timers.current.get(path);
      if (timer) window.clearTimeout(timer);
      timers.current.delete(path);
      const run = async () => {
        const tab = tabsRef.current.find((t) => t.path === path);
        if (!tab || tab.content === tab.saved) return;
        const content = tab.content;
        keepDraft(me, labId, path, content, tab.saved, sent.current.get(path));
        if (path in clashNow.current) return;
        sent.current.set(path, content);
        patchTab(path, () => ({ status: "saving" }));
        const saved = (version?: string | null) => {
          patchTab(path, () => ({ saved: content, version, status: "idle" }));
          tabsRef.current = tabsRef.current.map((t) => (t.path === path ? { ...t, saved: content, version } : t));
          failures.current.delete(path);
          unanswered.current.delete(path);
          refused.current.delete(path);
          dropDraft(me, labId, path);
        };
        try {
          return saved((await api.writeFile(labId, path, content, tab.version)).version);
        } catch (first) {
          let e = first;
          if (e instanceof ApiError && e.status === 409) {
            // The file is another one than the text was typed on. Look before asking: it may be this very text, or the one
            // before it, saved a moment ago by a request whose answer got lost; or a command that changed nothing in it.
            try {
              const disk = await api.readFile(labId, path);
              if (disk.content === content) return saved(disk.version);
              if (disk.content === tab.saved || disk.content === unanswered.current.get(path)) {
                return saved((await api.writeFile(labId, path, content, disk.version)).version);
              }
              setClash(path, disk);
              return patchTab(path, () => ({ status: "error" }));
            } catch (again) {
              if (again instanceof ApiError && again.status === 404) {
                setClash(path, null);
                return patchTab(path, () => ({ status: "error" }));
              }
              e = again;
            }
          }
          patchTab(path, () => ({ status: "error" }));
          const lost = lostOnTheWay(e), before = failures.current.get(path) ?? 0;
          failures.current.set(path, before + 1);
          refused.current.delete(path);
          if (!lost) refused.current.set(path, errMsg(e));
          if (lost) {
            unanswered.current.set(path, content);
            // Asked again until it works, also when the learner types nothing more.
            if (!timers.current.has(path)) timers.current.set(path, window.setTimeout(() => save(path), before ? 5000 : 2000));
          }
          if (!lost || !before) toast(`Could not save ${path}: ${errMsg(e)}${lost ? ". Your text is kept here, and saved as soon as LabBox answers." : ""}`);
        }
      };
      const chain = (saveChains.current.get(path) ?? Promise.resolve()).then(run);
      saveChains.current.set(path, chain);
      return chain;
    },
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [labId, me, toast],
  );

  /** The learner has decided about a file that was changed outside the editor. */
  async function settleClash(path: string, mine: boolean) {
    const disk = clashNow.current[path];
    if (disk === undefined) return;
    setClash(path, undefined);
    if (!mine) {
      dropDraft(me, labId, path);
      if (disk) showFromDisk(path, disk.content, disk.version);
      else dropTabs((p) => p === path);
      return;
    }
    const version = disk ? disk.version : undefined; // gone: written anew, whatever stands there by now
    const base = { saved: disk?.content ?? "", version, status: "idle" as const };
    tabsRef.current = tabsRef.current.map((t) => (t.path === path ? { ...t, ...base } : t));
    patchTab(path, () => base);
    await save(path);
  }

  const saveAll = useCallback(() => Promise.all(tabsRef.current.map((t) => save(t.path))), [save]);

  function onChange(path: string, value: string) {
    if (fromDisk.current) return;
    focusWish.current++; // they are writing: a file that a scene asked for a moment ago no longer opens over it
    tabsRef.current = tabsRef.current.map((t) => (t.path === path ? { ...t, content: value } : t));
    patchTab(path, () => ({ content: value }));
    const old = timers.current.get(path);
    if (old) window.clearTimeout(old);
    timers.current.set(path, window.setTimeout(() => save(path), AUTOSAVE_MS));
  }

  // Switching chapters opens that chapter's code (in VS Code through the backend, in Lite here).
  // A step that is about a file opens that file instead (the effect below), so the two never race.
  // The Lite editor opens the file asked for last: a late answer for the chapter or step before opens nothing.
  const focusWish = useRef(0);
  const focusedRef = useRef<string | null>(null);
  useEffect(() => {
    // For a moment after a switch the scenes are still the old chapter's: nothing is decided on them (24 December: whoever
    // left a chapter on a scene with a file kept that file in the editor).
    if (status !== "running" || !chapterId || !steps || stepsFor !== chapterId) return;
    const key = `${chapterId}/${useIde}`;
    if (focusedRef.current === key) return;
    focusedRef.current = key;
    if (hasOwnFile(steps[step])) return;
    const wish = ++focusWish.current;
    api.chapterFocus(labId, chapterId, useIde).then((f) => {
      setOlderIn(f.older_files ? chapterId : "");
      refreshTree(true); // opening a chapter may have brought its starter folder in (plan A)
      if (!f.path || useIde || wish !== focusWish.current) return;
      const path = f.path;
      chapterFileOpened.current = true;
      openFile(path, wish).then(() => revealLine(path, f.line));
    }).catch(() => { if (focusedRef.current === key) focusedRef.current = null; });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [status, chapterId, useIde, labId, steps, stepsFor, freshRun]);

  // Each lesson step opens the file it talks about (file= and line= in the lesson), and a task step
  // opens its own task's TODO, so the lesson and the code on the right always match.
  const stepFocusRef = useRef<string | null>(null);
  useEffect(() => {
    if (status !== "running" || !chapterId || !steps || stepsFor !== chapterId || !hasOwnFile(steps[step])) return;
    const key = `${chapterId}/${step}/${useIde}`;
    if (stepFocusRef.current === key) return;
    stepFocusRef.current = key;
    const wish = ++focusWish.current;
    api.chapterFocus(labId, chapterId, useIde, step).then((f) => {
      setOlderIn(f.older_files ? chapterId : "");
      if (step === 0 || !chapterFileOpened.current) refreshTree(true); // a newly reached chapter's folder (plan A)
      if (!f.path || useIde || wish !== focusWish.current) return;
      const path = f.path;
      chapterFileOpened.current = true;
      openFile(path, wish).then(() => revealLine(path, f.line, f.end_line ?? undefined));
    }).catch(() => { if (stepFocusRef.current === key) stepFocusRef.current = null; });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [status, chapterId, step, steps, stepsFor, useIde, labId, freshRun]);

  // The file asked for last is the one shown, whatever order the answers arrive in (the first-file
  // open and the chapter's file can both be loading; with several backend workers either may finish first).
  // wish: the page itself wants the file (a chapter, a scene). If the learner has begun to type while it was on its way, it only
  // gets its tab: their next letters must not land in another file.
  const openSeq = useRef(0);
  async function openFile(path: string, wish?: number) {
    const seq = ++openSeq.current;
    if (tabsRef.current.some((t) => t.path === path)) {
      setActivePath(path);
      return;
    }
    try {
      const { content, version } = await api.readFile(labId, path);
      // Text that could not be saved the last time (drafts.ts) is shown in place of the file's, and saved now.
      const draft = readDraft(me, labId, path);
      const back = draft && draft.content !== content ? draft : null;
      if (draft && !back) dropDraft(me, labId, path);
      const tab: Tab = { path, content: back?.content ?? content, saved: content, version, status: "idle" };
      const open = tabsRef.current.some((t) => t.path === path); // two requests for one file: the first has opened it
      if (!open) {
        tabsRef.current = [...tabsRef.current, tab];
        setTabs((ts) => (ts.some((t) => t.path === path) ? ts : [...ts, tab]));
      }
      if (seq === openSeq.current && (wish === undefined || wish === focusWish.current || !tabsRef.current.some((t) => t.path !== path))) setActivePath(path);
      if (open) return;
      if (back && (back.saved === content || back.sent === content)) {
        toast(`Your last text in ${path} was not saved the last time. It is back.`, "info");
        void save(path);
      } else if (back) setClash(path, { content, version }); // the file has changed since: they decide
    } catch (e) {
      toast(errMsg(e));
    }
  }

  async function closeTab(path: string) {
    await save(path);
    const last = tabsRef.current.find((t) => t.path === path);
    if (last && last.content !== last.saved) {
      toast(`${path} is closed, and its last text is not saved. It comes back when you open the file again in this browser.`);
      setClash(path, undefined);
    }
    const ts = tabsRef.current;
    const i = ts.findIndex((t) => t.path === path);
    const next = ts.filter((t) => t.path !== path);
    tabsRef.current = next;
    setTabs(next);
    setActivePath((a) => (a === path ? next[Math.min(i, next.length - 1)]?.path ?? null : a));
  }

  function dropTabs(match: (path: string) => boolean) {
    for (const t of tabsRef.current) {
      if (!match(t.path)) continue;
      if (t.path in clashNow.current) setClash(t.path, undefined);
      const timer = timers.current.get(t.path);
      if (timer) window.clearTimeout(timer);
      timers.current.delete(t.path);
    }
    const next = tabsRef.current.filter((t) => !match(t.path));
    tabsRef.current = next;
    setTabs(next);
    setActivePath((a) => (a && match(a) ? next[0]?.path ?? null : a));
  }

  // Ctrl+S / Cmd+S anywhere on the page saves everything (inside Monaco it saves the active tab).
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "s") {
        e.preventDefault();
        saveAll();
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [saveAll]);

  // Save pending edits when the user leaves the page.
  useEffect(() => () => void saveAll(), [saveAll]);
  // Closing or reloading the browser tab ends ordinary requests; this kind goes on after the page is gone. If it fails too,
  // the text is in the browser's storage (drafts.ts) and comes back with the file.
  useEffect(() => {
    const leave = () => {
      for (const t of tabsRef.current) {
        if (t.content === t.saved) continue;
        keepDraft(me, labId, t.path, t.content, t.saved, sent.current.get(t.path));
        if (!(t.path in clashNow.current)) void api.writeFile(labId, t.path, t.content, t.version, true).catch(() => {});
      }
    };
    const away = () => { if (document.visibilityState === "hidden") void saveAll(); };
    window.addEventListener("pagehide", leave);
    document.addEventListener("visibilitychange", away);
    return () => {
      window.removeEventListener("pagehide", leave);
      document.removeEventListener("visibilitychange", away);
    };
  }, [labId, me, saveAll]);

  // ---------- file tree actions ----------

  async function newEntry(dir: string, type: "file" | "dir") {
    const name = window.prompt(`New ${type === "dir" ? "folder" : "file"} name${dir ? ` in ${dir}/` : ""}:`);
    if (!name?.trim()) return;
    const path = dir ? `${dir}/${name.trim()}` : name.trim();
    try {
      await api.newEntry(labId, path, type);
      await refreshTree();
      if (type === "file") openFile(path);
    } catch (e) {
      toast(errMsg(e));
    }
  }

  async function renameEntry(path: string) {
    const to = window.prompt("Rename to (path inside the workspace):", path);
    if (!to?.trim() || to.trim() === path) return;
    await save(path);
    try {
      await api.rename(labId, path, to.trim());
      dropTabs((p) => p === path || p.startsWith(path + "/"));
      await refreshTree();
    } catch (e) {
      toast(errMsg(e));
    }
  }

  async function deleteEntry(path: string, type: "file" | "dir") {
    if (!window.confirm(`Delete ${type === "dir" ? "folder" : "file"} ${path}?${type === "dir" ? " Everything inside it is deleted too." : ""}`)) return;
    try {
      for (const t of tabsRef.current) if (t.path === path || t.path.startsWith(path + "/")) dropDraft(me, labId, t.path);
      dropTabs((p) => p === path || p.startsWith(path + "/"));
      await api.deleteEntry(labId, path);
      await refreshTree();
    } catch (e) {
      toast(errMsg(e));
    }
  }

  // ---------- machine actions ----------

  // A terminal connects again by itself after a break, and that starts a machine which had been stopped meanwhile. VS Code does
  // not come back with it: asked once per return of the first terminal, and loaded anew if it had to be started again.
  const connectedOnce = useRef(false);
  function terminalConnected(n: number) {
    if (machineEnded.current) return machineRuns(); // the page knew of the stop
    setStatus("running");
    if (n !== 1) return;
    if (connectedOnce.current && useIde) {
      api.openIde(labId).then((ide) => { if (ide.started) setIdeKey((k) => k + 1); }).catch(() => {});
    }
    connectedOnce.current = true;
  }

  async function stopMachine() {
    try {
      await saveAll();
      machineAct.current++;
      await api.stopWorkspace(labId);
      machineAct.current++; // a look that was asked while it stopped
      machineEnded.current = true;
      setStatus("stopped");
    } catch (e) {
      toast(errMsg(e));
    }
  }

  async function resetLab() {
    if (!window.confirm("Reset this lab? This deletes your files for this lab and restores the starter files.")) return;
    dropTabs(() => true);
    dropDrafts(me, labId);
    machineAct.current++;
    machineEnded.current = true;
    setStatus("starting");
    focusedRef.current = stepFocusRef.current = null; // the chapter's file opens again on the fresh machine
    try {
      await api.resetWorkspace(labId);
      machineRuns();
      setResult(null);
      setDrawerOpen(false);
      await refreshTree();
      toast("Lab reset to the starter files", "info");
    } catch (e) {
      setStatus("error");
      toast(errMsg(e));
    }
  }

  /** Today's files for a chapter that they began before a release changed them. Their own folder moves aside, whole. */
  async function takeNewFiles() {
    const folder = chapter?.folder ?? chapterId;
    await saveAll();
    try {
      const { moved_to } = await api.freshChapter(labId, chapterId);
      dropTabs((p) => p.startsWith(`${folder}/`));
      setOlderIn("");
      focusedRef.current = stepFocusRef.current = null; // the chapter's file opens again, the new one
      setFreshRun((n) => n + 1);
      toast(moved_to ? `The new files are in ${folder}. Yours are all in ${moved_to}.` : `The files are in ${folder}.`, "info");
    } catch (e) {
      toast(errMsg(e));
    }
  }

  /** A file of the chapter on the screen, or one outside all chapter folders. */
  const ofThisChapter = (path: string) => {
    const top = path.split("/")[0], folder = chapter?.folder ?? chapterId;
    return top === folder || !path.includes("/") || !lab?.chapters.some((c) => (c.folder ?? c.id) === top);
  };

  // A Check from before a reload, or from another window, still runs on the server, and there is one at a time: wait for it, then run
  // this one. Before, the learner read "A check is already running" and did not know what to do.
  async function checkWhenFree(): Promise<CheckResponse> {
    for (let n = 0; ; n++) {
      try {
        return await api.check(labId, chapterId);
      } catch (e) {
        if (!(e instanceof ApiError && e.status === 429 && /already running/.test(e.message)) || n >= 60) throw e;
        await new Promise((r) => window.setTimeout(r, 2000));
      }
    }
  }

  const checkRun = useRef(0);
  async function runCheck() {
    const wasDone = !!chapter && chapter.tasks.every((t) => t.passed);
    const run = ++checkRun.current, latest = () => run === checkRun.current; // pressed again: only the last one says when it is over
    setChecking(true);
    setDrawerOpen(true);
    try {
      await saveAll();
      // Only the Lite editor's text: VS Code saves its own, and shows no question about a file that waits in Lite.
      const old = useIde ? undefined : tabsRef.current.find((t) => t.content !== t.saved && (failures.current.has(t.path) || t.path in clashNow.current) && ofThisChapter(t.path));
      if (old) { // Check would judge the file as it was before
        setDrawerOpen(false);
        setActivePath(old.path); // the question stands above its text
        toast(old.path in clashNow.current ? `${old.path} was changed outside the editor. Say above its text which one to keep, then press Check again.`
          : `Your last change in ${old.path} is not saved, so Check would look at the old file. ${refused.current.get(old.path) ?? "Try again in a moment."}`);
        return;
      }
      // VS Code saves half a second after the last key (files.autoSave, backend/app/ide.py): a quick click on Check waits for it.
      if (useIde) await new Promise((r) => window.setTimeout(r, 700));
      const res = await checkWhenFree();
      // They may have opened another chapter meanwhile: its page is left alone, and a short message brings the result.
      const here = () => chapterNow.current === chapterId;
      if (here()) setResult(res);
      else toast(`Check of "${chapter?.title ?? chapterId}": ${res.passed_count} of ${res.total_count} tasks passed`, "info");
      window.dispatchEvent(new CustomEvent("labbox:check-done")); // Jarvis looks again: stuck on this task? (step 2)
      // A live note for Jarvis: what this Check said (components/jarvisScreen.ts).
      const failing = res.results.filter((r) => !r.passed && !(r.task in upcoming));
      noteToJarvis({
        kind: "check",
        failing: failing.map((r) => r.task),
        text: `They pressed Check in ${lab?.title ?? labId}, ${lab && chapter ? `chapter ${chapterNumber(lab.chapters, chapterIndex)} "${chapter.title}"` : chapterId}: `
          + `${res.passed_count} of ${res.total_count} tasks passing.`
          + failing.map((r) => ` "${r.title}" failed: ${r.message}${r.expected != null ? ` (expected ${r.expected}, got ${r.actual ?? "nothing"})` : ""}.`).join("")
          + (() => {
            const ahead = res.results.filter((r) => !r.passed && r.task in upcoming).length;
            return ahead ? ` ${ahead} more task${ahead > 1 ? "s are" : " is"} on steps they have not reached yet (coming up, not failures).` : "";
          })(),
      });
      celebrate(res.xp_awarded);
      if (res.certificate) setCertNote(res.certificate);
      if (res.xp_awarded?.length) {
        api.chapterProgress(labId, chapterId).then((p) => { if (here()) setChapterXp(p.xp_earned); }).catch(() => {});
      }
      if (latest()) setChecking(false);
      const detail = await loadLab().catch(() => null); // the marks in the chapter list; the result itself stands without them
      const now = detail?.chapters.find((c) => c.id === chapterId);
      if (!wasDone && now?.tasks.every((t) => t.passed)) {
        confettiBurst();
        const recap = steps?.findIndex((s) => s.type === "recap") ?? -1;
        if (recap >= 0 && here() && latest()) goStep(recap);
      }
    } catch (e) {
      setDrawerOpen(false);
      // "Check failed" sounded like a verdict on their code.
      toast(e instanceof ApiError && e.status === 429 ? errMsg(e)
        : `Check did not run: ${e instanceof ApiError && !e.status ? "LabBox could not be reached. Look at your internet connection, then press Check again." : errMsg(e)}`);
    } finally {
      if (latest()) setChecking(false);
    }
  }

  // ---------- render ----------

  const chapter = lab?.chapters.find((c) => c.id === chapterId);
  const chapterIndex = lab?.chapters.findIndex((c) => c.id === chapterId) ?? -1;
  const nextChapter = lab && chapterIndex >= 0 ? lab.chapters[chapterIndex + 1] : undefined;
  const current = steps?.[step];
  // Tasks on steps the learner has not reached yet: a check runs them too, but they are "coming up",
  // not failures (shown neutral in the results and the task dots).
  const upcoming: Record<string, number> = labId === "challenges" ? {} : Object.fromEntries( // a challenge is solved from its first scene on
    (steps ?? []).flatMap((st, i) => (st.type === "task" && st.task && i > Math.max(visited, step) ? [[st.task, i + 1]] : [])),
  );
  const tasks = chapter?.tasks ?? [];
  const atTask = (current?.type === "task" || current?.type === "incident") && !tasks.find((t) => t.id === current.task)?.passed;
  const activeTask = tasks.find((t) => t.id === current?.task) ?? tasks.find((t) => !t.passed);
  const activeHintsLeft = activeTask ? activeTask.hint_count - (hints[activeTask.id]?.length ?? 0) : 0;
  const [tutorOpen, setTutorOpen] = useState(false);
  // Jarvis's offer of typed help (free learners after their voice trial) opens the tutor under the task.
  useEffect(() => {
    const open = () => setTutorOpen(true);
    window.addEventListener("labbox:open-tutor", open);
    return () => window.removeEventListener("labbox:open-tutor", open);
  }, []);
  // Where things are, for Jarvis's laser: words of the lesson (found, scrolled into view), and the parts of the page.
  usePointer((t) => {
    if (t.kind === "lesson") { // words of the lesson: matched loosely (findText), scrolled into view, the whole passage
      const root = document.querySelector(".lesson") ?? document.querySelector(".step-card") ?? document.querySelector("main");
      const range = root ? findText(root, t.text) : null;
      if (!range) return null;
      range.startContainer.parentElement?.scrollIntoView({ block: "center", behavior: "instant" as ScrollBehavior });
      const rects = [...range.getClientRects()].filter((r) => r.width > 1 && r.height > 1);
      if (!rects.length) return null;
      const left = Math.min(...rects.map((r) => r.left)), top = Math.min(...rects.map((r) => r.top));
      return new DOMRect(left, top, Math.max(...rects.map((r) => r.right)) - left, Math.max(...rects.map((r) => r.bottom)) - top);
    }
    if (t.kind !== "ui") return null;
    const pick = (sel: string) => [...document.querySelectorAll<HTMLElement>(sel)].find((e) => e.offsetWidth > 0 && e.offsetHeight > 0) ?? null;
    const byText = (sel: string, text: RegExp) => [...document.querySelectorAll<HTMLElement>(sel)].find((e) => text.test(e.textContent ?? "") && e.offsetWidth > 0) ?? null;
    const parts: Record<string, () => HTMLElement | null> = {
      check: () => pick(".btn-check"),
      terminal: () => pick(".bottom-body:not([hidden]) .xterm"),
      task: () => pick(".task-card"),
      hint: () => pick(".hints") ?? byText(".footer-actions button", /hint/i),
      editor: () => pick(".editor-pane") ?? pick(".ide-holder"),
      lesson: () => pick(".step-card") ?? pick(".lesson"),
      output: () => byText(".bottom-tab", /^\s*Output\s*$/),
      tutor: () => pick(".tutor") ?? pick(".tutor-open"),
      title: () => pick("#step-title") ?? pick(".step-card h2"),
    };
    const el = parts[t.name]?.();
    if (!el) return null;
    if (["task", "hint", "tutor", "title"].includes(t.name)) el.scrollIntoView({ block: "nearest", behavior: "instant" as ScrollBehavior });
    return el.getBoundingClientRect();
  });
  // Jarvis's laser names a line of a file that is not open ("line 15 in main.py"): open it in the Lite editor.
  useEffect(() => {
    const on = (e: Event) => {
      const want = String((e as CustomEvent<string>).detail || "");
      if (!want || useIde) return;
      const find = (nodes: FileNode[]): string | null => {
        for (const n of nodes) {
          if (n.type === "file" && (n.path === want || n.path.endsWith(`/${want}`))) return n.path;
          const inner = n.children ? find(n.children) : null;
          if (inner) return inner;
        }
        return null;
      };
      const path = find(tree);
      if (path && path !== activePath) void openFile(path);
    };
    window.addEventListener("labbox:jarvis-open-file", on);
    return () => window.removeEventListener("labbox:jarvis-open-file", on);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [tree, activePath, useIde]);
  // A live note for Jarvis when they open a chapter (once per chapter per visit).
  // Sent once the chapter's steps have loaded, so what he says and what he sees on the screen agree (owner's test,
  // 29 November: he described the previous chapter, looked at a split second after the switch).
  const notedChapter = useRef("");
  useEffect(() => {
    if (!lab || !chapter || !steps || stepsFor !== chapter.id || notedChapter.current === `${labId}/${chapter.id}`) return;
    notedChapter.current = `${labId}/${chapter.id}`;
    const at = steps[step];
    noteToJarvis({ kind: "chapter", lab: labId, chapter: chapter.id, text: `They opened ${lab.title}, chapter ${chapterNumber(lab.chapters, chapterIndex)}: "${chapter.title}"`
      + `, at step ${step + 1} of ${steps.length}${at?.title ? ` ("${at.title}")` : ""}.` });
  }, [lab, chapter, chapterIndex, labId, steps, stepsFor, step]);
  // What Jarvis sees of this page when he looks (components/jarvisScreen.ts): where they are, what is open, the last
  // Check. The open file's code and cursor come from the Lite editor itself; the terminals report their own lines.
  useScreenSource("lab", () => ({
    lab: lab?.title ?? labId,
    chapter: lab && chapter ? `Chapter ${chapterNumber(lab.chapters, chapterIndex)}: ${chapter.title}` : chapterId || null,
    step: steps ? `Step ${step + 1} of ${steps.length}${current?.title ? `: ${current.title}` : ""} (${current?.type ?? "?"})` : null,
    step_points_at: current?.file ? `${current.file}${current.line ? `, line ${current.line}` : ""}` : null,
    task: activeTask ? { title: activeTask.title, passed: activeTask.passed, hints_seen: hints[activeTask.id] ?? [] } : null,
    tasks_in_chapter: tasks.map((t) => `${t.title}: ${t.passed ? "passed" : t.passed === false ? "not passing yet" : "not tried"}`),
    mode: reading ? "Read mode (the lesson only, no editor or machine)" : "Action mode (lesson, editor and terminal)",
    editor: reading ? null : useIde ? "VS Code (the full IDE inside their machine)" : "the Lite editor",
    machine: status,
    bottom_panel: reading ? null : bottomTab,
    lesson_panel: lessonOpen ? "open" : "closed",
    open_files: reading || useIde ? null : tabs.map((t) => ({ path: t.path, unsaved: t.content !== t.saved })),
    last_check: result ? {
      passed: `${result.passed_count} of ${result.total_count} tasks`,
      results: result.results.map((r) => ({ task: r.title, passed: r.passed, message: r.message, expected: r.expected ?? undefined, actual: r.actual ?? undefined })),
      output: result.output.length > 2000 ? `...${result.output.slice(-2000)}` : result.output,
    } : "no Check pressed on this page yet",
    tutor: tutorOpen ? "the tutor box is open under the task" : null,
  }));
  const brand = labBrand(lab?.cover_credit);

  const stepOfTask = (taskId: string) => steps?.findIndex((s) => s.task === taskId) ?? -1;

  function footerHint() {
    if (!activeTask) return;
    const i = stepOfTask(activeTask.id);
    if (i >= 0) goStep(i); // show the hint where the task is explained
    revealHint(activeTask.id);
  }

  if (noSuchLab) return <NotFoundPage what="lab" />;
  if (!reading && status === "starting" && tabs.length === 0 && tree.length === 0) {
    return (
      <div className="center-screen">
        <span className="spinner" /> Starting your machine...
      </div>
    );
  }

  return (
    <div className={`lab-page ${focus && !reading ? "focus-mode" : ""} ${phone ? "is-phone" : ""} ${reading ? "is-reading" : "is-action"} ${showOutline && outlineOpen ? "has-outline" : ""} ${lessonHidden ? "lesson-hidden" : ""}`} data-lab={labId}>
      {!phone && <Jarvis labId={labId} chapterId={chapterId ?? undefined} step={step} />}
      <StatusBar
        title={lab?.title ?? labId}
        chapters={lab?.chapters ?? []}
        chapterId={chapterId}
        onChapter={setChapterId}
        progress={lab?.progress ?? null}
        status={status}
        services={services}
        username={user?.username ?? ""}
        focus={focus}
        onFocus={() => setFocus((f) => !f)}
        canFocus={!useIde && !reading}
        mode={reading ? "read" : "action"}
        onMode={phone ? undefined : setMode}
        onStart={startMachine}
        onStop={stopMachine}
        onReset={resetLab}
      />
      <main className="lab-body">
        {lessonHidden && (
          <div className="lesson-rail" aria-label="Lesson (hidden)">
            <button className="panel-toggle" onClick={() => setLessonOpen(true)} aria-label="Show the lesson" title="Show the lesson">
              <PanelIcon />
            </button>
            <button className="panel-toggle lesson-rail-check" onClick={runCheck} disabled={checking || !chapterId || setupState === "running"} aria-label="Check" title="Check your work">
              {checking ? <span className="spinner" /> : "✓"}
            </button>
          </div>
        )}
        <aside
          hidden={lessonHidden}
          className="left-panel"
          style={{ width: reading ? leftW : lessonW, "--ts-lesson": sizes.lesson / 100, "--ts-tasks": sizes.tasks / 100 } as CSSProperties}
        >
          {brand && (
            <div
              className="lesson-watermark"
              aria-hidden="true"
              style={{ "--wm-logo": `url(${brand.logo})`, "--wm-color": brand.color } as CSSProperties}
            />
          )}
          {!reading && (
            <button className="panel-toggle lesson-hide" onClick={() => setLessonOpen(false)} aria-label="Hide the lesson" title="Hide the lesson: the editor and terminal get the whole page">
              <PanelIcon />
            </button>
          )}
          {showOutline && steps && steps.length > 1 && (outlineOpen
            ? <StepOutline steps={steps} current={step} visited={visited} onGo={goStep} onClose={() => setOutlineOpen(false)} />
            : <button className="panel-toggle step-outline-open" onClick={() => setOutlineOpen(true)} aria-label="Show the list of scenes" title="Show the list of scenes"><PanelIcon /></button>)}
          {busyNote && status === "error" && (
            <div className="limit-banner busy-banner" role="alert">
              <p>{busyNote}</p>
              <button className="btn btn-small" onClick={startMachine}>Try again</button>
            </div>
          )}
          {!busyNote && stopReason && status !== "running" && status !== "starting" && (
            <div className="limit-banner" role="alert">
              <p>{stopReason}</p>
              <button className="btn btn-small" onClick={startMachine}>Start machine</button>
            </div>
          )}
          {setupState === "error" && status === "running" && (
            <div className="limit-banner busy-banner" role="alert">
              <p>{setupNote}</p>
              <button className="btn btn-small" onClick={() => setSetupTry((n) => n + 1)}>Try again</button>
            </div>
          )}
          {olderIn === chapterId && !!chapterId && status === "running" && !reading && chapter?.tasks.some((t) => !t.passed) && (
            <div className="setup-banner older-files" role="note">
              <p>This chapter has newer files than yours. Your folder is as you left it; the lesson shows the new ones.</p>
              <button className="btn btn-small" onClick={takeNewFiles}>Use the new files</button>
              <button className="btn btn-small btn-ghost" onClick={() => setOlderIn("")}>Keep mine</button>
            </div>
          )}
          {setupState === "running" && (
            <div className="setup-banner" role="status">
              <span className="spinner" /> {setupLong
                ? "Still setting up: this chapter needs what the chapters before it built, so your machine is building it. This can take a few minutes; you can read the lesson meanwhile."
                : "Setting up this chapter on your machine. This can take a few seconds."}
            </div>
          )}
          {steps && current ? (
            <LessonPanel steps={steps} current={step} visited={visited} onGo={goStep}>
              {reading && !phone && (current.type === "task" || current.type === "incident") && (
                <div className="read-task-card" role="note">
                  <div>
                    <strong>Your turn: open the lab</strong>
                    <span>The editor and terminal are in Action mode{status === "running" ? ", and your machine is ready" : status === "starting" ? ", and your machine is starting" : ""}.</span>
                  </div>
                  <button className="btn btn-primary" onClick={() => setMode("action")}>Open Action mode</button>
                </div>
              )}
              {steps.length === 1 ? (
                <ChapterPanel markdown={current.markdown} onRun={phone ? undefined : reading ? runFromRead : runInTerminal} />
              ) : (
                <StepCard
                  labId={labId}
                  chapterId={chapterId}
                  stepIndex={step}
                  design={designs[step]}
                  onDesignGraded={(attempt) => {
                    if (chapterNow.current !== chapterId) return; // graded after they left: it is stored with that chapter
                    setDesigns((all) => ({ ...all, [step]: attempt }));
                    if (attempt.result.xp_awarded?.length) {
                      celebrate(attempt.result.xp_awarded);
                      setChapterXp((x) => x + attempt.result.xp_awarded!.reduce((n, a) => n + a.amount, 0));
                    }
                  }}
                  step={current}
                  task={tasks.find((t) => t.id === current.task)}
                  hints={current.task ? hints[current.task] ?? [] : []}
                  hintBusy={hintBusy}
                  predict={predicts[step] ?? NO_PREDICT}
                  predictBusy={predictBusy}
                  checking={checking}
                  chapterDone={tasks.length > 0 && tasks.every((t) => t.passed)}
                  tasksLeft={tasks.filter((t) => !t.passed).length}
                  hasNextChapter={!!nextChapter}
                  chapterXp={chapterXp}
                  startedAt={startedAt}
                  checkMode={lab?.check_mode ?? "fresh"}
                  onPredict={(o) => pickPredict(step, o)}
                  onHint={revealHint}
                  onRun={phone ? undefined : reading ? runFromRead : runInTerminal}
                  onCheck={runCheck}
                  onNextChapter={() => nextChapter && setChapterId(nextChapter.id)}
                />
              )}
              {reading && hasOwnFile(current) && <ReadCode labId={labId} chapterId={chapterId} step={step} />}
              {lockedFrom != null && step === steps.length - 1 && <ProWall onUnlocked={() => window.location.reload()} />}
            </LessonPanel>
          ) : proLocked ? (
            <ProWall title="This chapter is in LabBox Pro" onUnlocked={() => window.location.reload()}>
              The first scenes of every course are free. Pro opens this chapter and every other one, with its tasks, checks and tutor.
            </ProWall>
          ) : (
            lessonLost ? (
              <div className="limit-banner busy-banner" role="alert">
                <p>{lessonLost.note}</p>
                <button className="btn btn-small" onClick={askAgain}>Try again</button>
              </div>
            ) : <ChapterPanel markdown={markdown === null ? null : ""} />
          )}
          <div className="left-footer">
            {/* Back and Continue sit in this row, left and right of the task's own buttons (owner, 30 November). */}
            {chapter && (
              <TaskList
                ahead={upcoming}
                tasks={chapter.tasks}
                activeId={activeTask?.id}
                onSelect={(id) => {
                  const i = stepOfTask(id);
                  if (i >= 0) goStep(i);
                }}
              />
            )}
            {tutorOpen && activeTask && (
              <TutorBox key={`${chapterId}/${activeTask.id}/${activeTask.passed === true}`} labId={labId} chapterId={chapterId} task={activeTask} startOpen onClose={() => setTutorOpen(false)} />
            )}
            {phone ? (
              <p className="phone-note" role="note">
                Reading mode. Writing and checking code works on a laptop or tablet; your place is saved, so you can pick it up there.
              </p>
            ) : null}
            {phone && hasScenes && <div className="footer-actions">{stepBack}<span className="spacer" />{stepNext(true)}</div>}
            {phone ? null : reading ? (
              <div className="footer-actions">
                {stepBack}
                {activeTask && !activeTask.passed
                  ? <button className={`btn read-practice ${atTask ? "btn-primary" : ""}`} onClick={() => setMode("action")}>Practice in Action mode</button>
                  : <span className="spacer" />}
                {stepNext(!atTask)}
              </div>
            ) : (
            <div className="footer-actions">
              {stepBack}
              <button className="btn btn-primary btn-check" onClick={runCheck} disabled={checking || !chapterId || setupState === "running"}>
                {checking ? <><span className="spinner" /> Checking...</> : "Check"}
              </button>
              {activeTask && activeTask.hint_count > 0 && !activeTask.passed && (
                <button
                  className="btn btn-ghost btn-icon"
                  onClick={footerHint}
                  disabled={hintBusy || activeHintsLeft === 0}
                  aria-label={activeHintsLeft > 0 ? `Hint (${activeHintsLeft} left)` : "No hints left"}
                  title={activeHintsLeft > 0 ? `Hint (${activeHintsLeft} left)` : "No hints left"}
                >
                  <svg viewBox="0 0 24 24" width="19" height="19" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                    <path d="M9 18h6M10 21h4M12 3a6 6 0 0 0-3.5 10.9c.6.5 1 1.2 1 2V16h5v-.1c0-.8.4-1.5 1-2A6 6 0 0 0 12 3z" />
                  </svg>
                  {activeHintsLeft > 0 && <span className="btn-badge">{activeHintsLeft}</span>}
                </button>
              )}
              {activeTask && (
                <button
                  className="btn btn-ghost btn-icon btn-ask-ai"
                  onClick={() => setTutorOpen((o) => !o)}
                  aria-expanded={tutorOpen}
                  aria-label={activeTask.passed ? "Review with the tutor" : "Ask AI"}
                  title={activeTask.passed ? "Review with the tutor" : "Ask the AI tutor"}
                >
                  <span aria-hidden="true">✦</span>
                </button>
              )}
              <span className="spacer" />
              {stepNext(false)}
            </div>
            )}
          </div>
        </aside>
        {/* Read mode (and every phone): no editor, VS Code or terminal to see. */}
        {(!reading || workStays) && (
        <>
        {!reading && !lessonHidden && <Splitter direction="vertical" label="Resize lesson panel" onDrag={(d) => setLeftW((w) => clamp(Math.min(w, lessonCap) + d, 280, 900))} />}
        <section className="work-area" aria-label="Workspace" style={reading ? { display: "none" } : undefined}>
          <div className="files-and-editor">
            {useIde ? (
              <IdePane key={ideKey} labId={labId} onUnavailable={onIdeUnavailable} />
            ) : (
            <>
            {!focus && (
              <>
                <div style={{ width: fileTreeW }} className="tree-wrap">
                  <FileTree
                    tree={shownTree}
                    activePath={activePath}
                    onOpen={(path) => { focusWish.current++; void openFile(path); }}
                    onNew={newEntry}
                    onRename={renameEntry}
                    onDelete={deleteEntry}
                    onRefresh={() => void refreshTree()}
                  />
                </div>
                <Splitter direction="vertical" label="Resize file tree" onDrag={(d) => setTreeW((w) => clamp(Math.min(w, treeCap) + d, 120, 500))} />
              </>
            )}
            <EditorPane labId={labId} tabs={tabs} activePath={activePath} onClose={closeTab} onChange={onChange} onSave={save}
              onSelect={(path) => { focusWish.current++; setActivePath(path); }}
              note={activePath && activePath in clashes && (
                <div className="editor-note" role="alert">
                  <p>
                    <strong>{activePath}</strong> was {clashes[activePath] ? "changed" : "deleted"} outside this editor, by a command in the terminal or in
                    another window. Your text below is not saved.
                  </p>
                  <button className="btn btn-small" onClick={() => void settleClash(activePath, true)}>Keep my text</button>
                  <button className="btn btn-small" onClick={() => void settleClash(activePath, false)}>{clashes[activePath] ? "Show the changed file" : "Close it"}</button>
                </div>
              )} />
            </>
            )}
          </div>
          <Splitter direction="horizontal" label="Resize terminal" onDrag={(d) => setTermH((h) => clamp(h - d, 80, 800))} />
          <div style={{ height: termH }} className="terminal-wrap">
            <div className="bottom-tabs" role="tablist" aria-label="Bottom panel">
              {terms.map((n) => (
                <span key={n} className="bottom-tab-wrap">
                  <button role="tab" aria-selected={bottomTab === "terminal" && activeTerm === n} className="bottom-tab"
                    onClick={() => { setBottomTab("terminal"); setActiveTerm(n); }}>
                    {terms.length === 1 ? "Terminal" : `Terminal ${n}`}
                  </button>
                  {n !== 1 && (
                    <button className="bottom-tab-close" aria-label={`Close terminal ${n}`} title="Close this terminal"
                      onClick={() => { setTerms((ts) => ts.filter((x) => x !== n)); terminalRefs.current.delete(n); if (activeTerm === n) setActiveTerm(1); }}>
                      ×
                    </button>
                  )}
                </span>
              ))}
              {terms.length < 3 && (
                <button className="bottom-tab bottom-tab-add" aria-label="Open another terminal" title="Open another terminal (for example: one runs the server, one sends it requests)"
                  onClick={() => { const n = Math.max(...terms) + 1; setTerms((ts) => [...ts, n]); setActiveTerm(n); setBottomTab("terminal"); }}>
                  +
                </button>
              )}
              {!!lab?.preview.length && (
                <button role="tab" aria-selected={bottomTab === "preview"} className="bottom-tab" onClick={() => setBottomTab("preview")}>
                  Preview
                </button>
              )}
              <button role="tab" aria-selected={bottomTab === "output"} className="bottom-tab" onClick={() => setBottomTab("output")}>
                Output
              </button>
              <span className="spacer" />
              {labHasIde && <div className="editor-switch" role="group" aria-label="Editor">
                <button aria-pressed={useIde} disabled={narrow} onClick={() => switchEditor("vscode")} title={narrow ? "The IDE needs a bigger screen" : ideError ?? "A full IDE (OpenVSCode Server) running in your machine"}>IDE</button>
                <button aria-pressed={!useIde} onClick={() => switchEditor("classic")} title="The light built-in editor, with AI completion">Lite</button>
              </div>}
            </div>
            {terms.map((n) => (
              <div key={n} className="bottom-body" hidden={bottomTab !== "terminal" || activeTerm !== n}>
                <TerminalPane
                  ref={(h) => { if (h) terminalRefs.current.set(n, h); }}
                  labId={labId}
                  enabled={status === "running"}
                  starting={status === "starting"}
                  connectKey={terminalKey}
                  onConnected={() => terminalConnected(n)}
                />
              </div>
            ))}
            {!!lab?.preview.length && (
              <div className="bottom-body" hidden={bottomTab !== "preview"}>
                <PreviewPane labId={labId} ports={lab.preview} visible={bottomTab === "preview"} />
              </div>
            )}
            <div className="bottom-body" hidden={bottomTab !== "output"}>
              <pre className="output" tabIndex={0}>
                {result ? result.output || "(the check printed nothing)" : "Press Check to see the raw output of the hidden tests here."}
              </pre>
            </div>
          </div>
          <CheckDrawer
            upcoming={upcoming}
            result={result}
            running={checking}
            open={drawerOpen}
            onClose={() => setDrawerOpen(false)}
            onShowOutput={() => { setDrawerOpen(false); setBottomTab("output"); }}
          />
          {certNote && <CertificateNote labId={labId} note={certNote} onClose={() => setCertNote(null)} />}
        </section>
        </>
        )}
      </main>
    </div>
  );
}

/** Put the Lite editor's cursor on a line, near the top, once the file's editor exists. */
/** A step that talks about a file, or a task step (it opens its own task's TODO). */
function hasOwnFile(s: Step | undefined): boolean {
  return !!s && (!!s.file || ((s.type === "task" || s.type === "incident") && !!s.task));
}

/** Scroll to a line; with end, select those whole lines (a step's line or range) so they stand out. */
function revealLine(path: string, line: number, end?: number, tries = 0) {
  const ed = monaco.editor.getEditors().find((e) => e.getModel()?.uri.toString() === modelUri(path));
  if (!ed) {
    if (tries < 30) setTimeout(() => revealLine(path, line, end, tries + 1), 100);
    return;
  }
  const model = ed.getModel();
  if (ed.hasTextFocus()) return; // the learner is writing: a selection now would be replaced by their next key
  if (end !== undefined && model) {
    const last = Math.min(end, model.getLineCount());
    ed.setSelection({ startLineNumber: line, startColumn: 1, endLineNumber: last, endColumn: model.getLineMaxColumn(last) });
    ed.revealLinesNearTop(line, last);
  } else {
    ed.setPosition({ lineNumber: line, column: 1 });
    ed.revealLineNearTop(line);
  }
}


/** After the check that finished the lab (80% of its tasks): its certificate is ready, or one click from it. */
function CertificateNote({ labId, note, onClose }: { labId: string; note: CheckCertificate; onClose: () => void }) {
  return (
    <aside className="cert-note" role="status">
      <strong>You finished this lab.</strong>
      {note.id ? (
        <span>Your certificate is ready. <Link to={`/certificates/${note.id}`}>View and share it</Link></span>
      ) : (
        <span>Your certificate is waiting: <Link to={`/courses/${labId}`}>type your name and get it</Link></span>
      )}
      <button type="button" className="cert-note-close" onClick={onClose} aria-label="Close">×</button>
    </aside>
  );
}

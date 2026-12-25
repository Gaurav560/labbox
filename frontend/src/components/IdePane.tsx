import { useCallback, useEffect, useRef, useState } from "react";
import { api, ApiError } from "../api";
import { useTextSizes } from "../textSize";
import { usePointer, useScreenSource } from "./jarvisScreen";

/** What VS Code's bridge (backend/app/static/ide_bridge.js) last sent: VS Code may run on its own address, where the
 * page cannot look inside the frame, so the frame tells the page what Jarvis needs. */
interface Snapshot { ready: boolean; open: string | null; screen: Record<string, unknown>; lines: Record<string, [number, number, number, number]> }

// Real VS Code (openvscode-server) running inside the learner's own machine, shown through the
// signed-in /ide proxy. If the server has no VS Code, or it does not start, the lab falls back to the
// classic editor.
export default function IdePane({ labId, onUnavailable }: { labId: string; onUnavailable: (why: string) => void }) {
  const [url, setUrl] = useState<string | null>(null);
  const [login, setLogin] = useState(""); // VS Code on its own address: its one-minute sign-in link, used first
  const [state, setState] = useState<"starting" | "ready" | "slow" | "lost">("starting");
  const [why, setWhy] = useState("");
  const [attempt, setAttempt] = useState(0);
  // VS Code reads font sizes only when it starts, so a new size reloads the frame (files and tabs stay).
  const { editor, terminal } = useTextSizes();
  const [sized, setSized] = useState({ editor, terminal });
  useEffect(() => {
    const t = setTimeout(() => setSized({ editor, terminal }), 600); // wait until the slider stops
    return () => clearTimeout(t);
  }, [editor, terminal]);

  useEffect(() => {
    let cancelled = false;
    setState("starting");
    api.openIde(labId).then((info) => {
      if (cancelled) return;
      if (!info.available) return onUnavailable("VS Code is not set up on this server.");
      setUrl(info.url);
      setLogin(info.login ?? "");
      setState(info.ready ? "ready" : "slow");
    }).catch((e) => {
      if (cancelled) return;
      // No answer, or a server that is busy or starting again, says nothing about VS Code: ask again, by itself too. The Lite
      // editor takes over only when VS Code really cannot start here.
      if (e instanceof ApiError && [0, 502, 503, 504].includes(e.status)) {
        setWhy(e.status ? e.message : "LabBox could not be reached. Check your internet connection.");
        setState("lost");
      } else onUnavailable(e instanceof ApiError ? e.message : "VS Code could not start.");
    });
    return () => { cancelled = true; };
  }, [labId, attempt, onUnavailable]);
  useEffect(() => {
    if (state !== "lost") return;
    // Only while somebody looks: VS Code starts the machine, and a browser tab in the background needs none.
    const t = window.setInterval(() => document.visibilityState === "visible" && setAttempt((a) => a + 1), 8000);
    return () => window.clearInterval(t);
  }, [state, attempt]);
  // The frame shows that nothing answers there any more (the machine was started again, or its pass has run out): start VS Code
  // and load it anew, at most every ten seconds.
  const lastGone = useRef(0);
  const onGone = useCallback(() => {
    if (Date.now() - lastGone.current < 10_000) return;
    lastGone.current = Date.now();
    setAttempt((a) => a + 1);
  }, []);

  if (state === "lost") {
    return (
      <div className="ide-wait" role="alert">
        <p>VS Code did not open: {why}</p>
        <button className="btn btn-primary" onClick={() => setAttempt((a) => a + 1)}>Try again</button>
      </div>
    );
  }
  if (state === "starting" || !url) {
    return <div className="ide-wait"><span className="spinner" /> Starting your IDE...</div>;
  }
  if (state === "slow") {
    return (
      <div className="ide-wait">
        <p>The IDE is taking longer than usual to start.</p>
        <button className="btn btn-primary" onClick={() => setAttempt((a) => a + 1)}>Try again</button>
      </div>
    );
  }
  const src = `${url}${url.includes("?") ? "&" : "?"}lb_fs=${sized.editor}&lb_ts=${sized.terminal}`;
  return <IdeFrame labId={labId} key={`${src}/${attempt}`} src={src} login={login} onGone={onGone} />;
}

/** The pass for VS Code's address lasts two hours. It is asked for only when a connection opens, so somebody who worked longer
 * lost VS Code at the first blink of the network. Renewed while they type; VS Code on an address of its own takes it only
 * from a frame (backend/app/ide_origin.py), so a hidden one opens there for a moment. */
const PASS_RENEW_MS = 45 * 60_000;
async function renewPass(labId: string): Promise<void> {
  const info = await api.openIde(labId);
  if (!info.login) return; // the same address: the answer has set the cookie
  const frame = document.createElement("iframe");
  frame.hidden = true;
  frame.src = `${info.login}&next=${encodeURIComponent(`${new URL(info.url).pathname.replace(/\/$/, "")}/version`)}`;
  document.body.append(frame);
  window.setTimeout(() => frame.remove(), 15_000);
}

/** VS Code paints a white, empty window for a moment on its first start, before our dark theme and the chapter's file
 * load. Keep it behind the waiting screen until the bridge says the workbench is drawn in its theme. */
function IdeFrame({ src, login, labId, onGone }: { src: string; login: string; labId: string; onGone: () => void }) {
  const ref = useRef<HTMLIFrameElement>(null);
  const [shown, setShown] = useState(false);
  const snap = useRef<Snapshot | null>(null);
  const lastBeat = useRef(0);
  const passFrom = useRef(Date.now());
  const clicked = useRef(0); // when they last clicked inside VS Code
  const elsewhere = useRef(false); // they are typing on the page itself: VS Code's bridge keeps VS Code from taking the keyboard
  const frameOrigin = new URL(src, window.location.href).origin;
  // With an IDE address, the frame opens the sign-in link first, which goes on to VS Code (the same link again after a
  // reload is fine: that address is signed in by then).
  const first = useRef(login ? `${login}&next=${encodeURIComponent(src.replace(frameOrigin, ""))}` : src).current;

  useEffect(() => {
    const started = Date.now();
    const onMessage = (e: MessageEvent) => {
      if (e.source !== ref.current?.contentWindow || e.origin !== frameOrigin || e.data?.lb !== "vscode") return;
      if (e.data.kind === "activity") {
        // Typing and clicks inside VS Code do not reach the page; Jarvis needs to know they are working (never what).
        window.dispatchEvent(new CustomEvent("labbox:activity", { detail: e.data.detail === "typing" ? "typing" : "click" }));
        if (e.data.detail === "click") clicked.current = Date.now();
        // The web server carries VS Code's messages (DECISIONS.md, 10 December), so the backend no longer sees the
        // keys: tell it, at most once a minute, so the idle reaper never stops a machine someone is working in.
        if (Date.now() - lastBeat.current > 60_000) {
          lastBeat.current = Date.now();
          api.machineActive(labId).catch(() => {});
          if (Date.now() - passFrom.current > PASS_RENEW_MS) {
            passFrom.current = Date.now();
            renewPass(labId).catch(() => { passFrom.current = 0; }); // with the next beat again
          }
        }
      } else if (e.data.kind === "gone") {
        onGone();
      } else if (e.data.kind === "snapshot") {
        snap.current = e.data as Snapshot;
        if (snap.current.ready) setShown(true);
      }
    };
    window.addEventListener("message", onMessage);
    // Say hello until the bridge answers (VS Code's page loads the bridge a little after the frame starts).
    const hello = window.setInterval(() => {
      if (!snap.current) ref.current?.contentWindow?.postMessage({ lb: "hello", elsewhere: elsewhere.current }, frameOrigin);
      if (Date.now() - started > 15000) setShown(true); // no bridge (an old VS Code page): show it anyway
    }, 300);
    return () => {
      window.removeEventListener("message", onMessage);
      window.clearInterval(hello);
    };
  }, [frameOrigin, labId, onGone]);
  // VS Code takes the keyboard when it has loaded, and again when it opens a file, also in the middle of a word that the learner
  // types in the terminal or to the tutor: the rest of the command landed in their file. So its bridge hears when they type here,
  // and VS Code waits. Should it get the keyboard all the same, it goes back to where they were typing, unless they clicked into
  // VS Code (the bridge says so) or went there with Tab.
  useEffect(() => {
    const typing = (el: EventTarget | null) => (el instanceof HTMLElement && el.matches("textarea, input, [contenteditable=true]") ? el : null);
    let field: HTMLElement | null = null, tab = false;
    const now = (el: HTMLElement | null) => {
      field = el;
      if (elsewhere.current === !!el) return;
      elsewhere.current = !!el;
      ref.current?.contentWindow?.postMessage({ lb: "typing", elsewhere: elsewhere.current }, frameOrigin);
    };
    now(typing(document.activeElement)); // often they typed already while VS Code was starting
    const onFocus = (e: FocusEvent) => now(typing(e.target));
    const onKey = (e: KeyboardEvent) => { tab = e.key === "Tab"; };
    const onLeave = () => window.setTimeout(() => {
      const back = field, frame = ref.current;
      if (!back || document.activeElement === back) return;
      if (!frame || document.activeElement !== frame) { // they left it themselves, for a place on the page that takes no keyboard
        if (document.hasFocus()) now(null);
        return;
      }
      if (tab) return now(null);
      const giveBack = () => {
        if (document.activeElement !== frame) return;
        if (back.isConnected && Date.now() - clicked.current > 500) back.focus({ preventScroll: true });
        else now(null); // they are in VS Code now
      };
      // With the pointer over VS Code it may be a click: the bridge's word for it is on its way.
      if (frame.matches(":hover")) window.setTimeout(giveBack, 60);
      else giveBack();
    });
    document.addEventListener("focusin", onFocus);
    document.addEventListener("focusout", onLeave);
    document.addEventListener("keydown", onKey, true);
    return () => {
      document.removeEventListener("focusin", onFocus);
      document.removeEventListener("focusout", onLeave);
      document.removeEventListener("keydown", onKey, true);
    };
  }, [frameOrigin]);
  // Where a line is in VS Code, for Jarvis's laser: the line on screen with that number (VS Code scrolls itself).
  usePointer((t) => {
    const frame = ref.current, s = snap.current;
    if (t.kind !== "line" || !frame?.offsetParent || !s) return null; // not opened yet, or unseen in Read mode
    if (t.file && s.open && !s.open.includes(t.file)) return null; // another file is open in VS Code
    const a = s.lines[String(t.from)], z = s.lines[String(t.to)] ?? a;
    if (!a || !z) return null;
    const off = frame.getBoundingClientRect();
    return new DOMRect(off.left + a[0], off.top + a[1], Math.max(a[2], z[2]), z[1] + z[3] - a[1]);
  });
  useScreenSource("ide", () => snap.current?.screen ?? { editor: "VS Code", note: "still opening" });
  return (
    <div className="ide-holder">
      <iframe ref={ref} className={`ide-frame ${shown ? "" : "ide-hidden"}`} src={first} title="VS Code" allow="clipboard-read; clipboard-write" />
      {!shown && <div className="ide-wait ide-over"><span className="spinner" /> Opening VS Code...</div>}
    </div>
  );
}

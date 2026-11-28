import { useEffect, useRef, useState } from "react";
import { api, ApiError } from "../api";
import { useTextSizes } from "../textSize";
import { usePointer, useScreenSource } from "./jarvisScreen";

const top = (el: Element | null) => parseFloat((el as HTMLElement | null)?.style.top || "NaN");
const text = (el: Element | null) => (el?.textContent ?? "").replace(/\u00a0/g, " ");

/** What VS Code shows (same address as the app, so the page can read it): the active file, the lines on screen with
 * their numbers, the cursor line, problems, notifications, and the terminal's text when VS Code draws it as text. */
function readVsCode(doc: Document): Record<string, unknown> {
  const group = doc.querySelector(".editor-group-container.active") ?? doc;
  const tab = group.querySelector(".tab.active");
  const editor = group.querySelector(".monaco-editor:not(.minimap)");
  const numbers = new Map<number, string>();
  editor?.querySelectorAll(".margin-view-overlays > div").forEach((d) => {
    const n = d.querySelector(".line-numbers");
    if (n) numbers.set(top(d), text(n).trim());
  });
  const lines = [...(editor?.querySelectorAll(".view-lines > .view-line") ?? [])]
    .map((l) => ({ at: top(l), code: text(l) }))
    .sort((a, b) => a.at - b.at)
    .map(({ at, code }) => `${numbers.get(at) ?? "?"}: ${code}`);
  const rows = [...doc.querySelectorAll(".terminal-wrapper.active .xterm-rows > div, .terminal.xterm .xterm-rows > div")].map(text);
  return {
    editor: "VS Code (the full IDE inside their machine)",
    open_file: tab ? (tab.getAttribute("title") || tab.getAttribute("aria-label") || text(tab)).trim() : null,
    where: [...group.querySelectorAll(".breadcrumbs-control .monaco-breadcrumb-item")].map((c) => text(c).trim()).filter(Boolean).join(" > ") || null,
    unsaved: !!tab?.classList.contains("dirty"),
    cursor_line: text(editor?.querySelector(".line-numbers.active-line-number") ?? null).trim() || null,
    lines_on_screen: lines.length ? lines : null,
    problems: doc.querySelector('.statusbar-item[id*="problems"]')?.getAttribute("aria-label") ?? null,
    notifications: [...doc.querySelectorAll(".notifications-toasts .notification-list-item-message")].map(text).slice(0, 3),
    vscode_terminal: rows.some((r) => r.trim()) ? rows.filter((r, i, all) => i < all.length - 1 || r.trim()).slice(-60)
      : "VS Code's own terminal is not readable from the page (it is drawn as a picture); the LabBox terminal is.",
  };
}

// Real VS Code (openvscode-server) running inside the learner's own machine, shown through the
// signed-in /ide proxy. If the server has no VS Code, or it does not start, the lab falls back to the
// classic editor.
export default function IdePane({ labId, onUnavailable }: { labId: string; onUnavailable: (why: string) => void }) {
  const [url, setUrl] = useState<string | null>(null);
  const [state, setState] = useState<"starting" | "ready" | "slow">("starting");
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
      setState(info.ready ? "ready" : "slow");
    }).catch((e) => {
      if (!cancelled) onUnavailable(e instanceof ApiError ? e.message : "VS Code could not start.");
    });
    return () => { cancelled = true; };
  }, [labId, attempt, onUnavailable]);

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
  return <IdeFrame key={src} src={src} />;
}

/** VS Code paints a white, empty window for a moment on its first start, before our dark theme and the
 * chapter's file load. Keep it behind the waiting screen until the workbench is drawn in its theme. */
function IdeFrame({ src }: { src: string }) {
  const ref = useRef<HTMLIFrameElement>(null);
  const [shown, setShown] = useState(false);
  // Typing and clicks inside VS Code do not reach the page; Jarvis needs to know they are working (never what), so they
  // are passed on as "labbox:activity" (same address, so the page can listen inside the frame).
  useEffect(() => {
    let doc: Document | null = null;
    const key = () => window.dispatchEvent(new CustomEvent("labbox:activity", { detail: "typing" }));
    const click = () => window.dispatchEvent(new CustomEvent("labbox:activity", { detail: "click" }));
    const timer = window.setInterval(() => {
      try {
        const d = ref.current?.contentDocument;
        if (!d || d === doc || !d.querySelector(".monaco-workbench")) return;
        doc?.removeEventListener("keydown", key, true);
        doc?.removeEventListener("pointerdown", click, true);
        doc = d;
        d.addEventListener("keydown", key, true);
        d.addEventListener("pointerdown", click, true);
      } catch { /* another address: nothing to listen to */ }
    }, 1000);
    return () => {
      window.clearInterval(timer);
      doc?.removeEventListener("keydown", key, true);
      doc?.removeEventListener("pointerdown", click, true);
    };
  }, []);
  // Where a line is in VS Code, for Jarvis's laser: the line on screen with that number (VS Code scrolls itself).
  usePointer((t) => {
    if (t.kind !== "line") return null;
    const frame = ref.current, doc = frame?.contentDocument;
    if (!frame || !doc) return null;
    const group = doc.querySelector(".editor-group-container.active") ?? doc;
    const editor = group.querySelector(".monaco-editor:not(.minimap)");
    if (!editor) return null;
    const open = (group.querySelector(".tab.active")?.getAttribute("title") ?? group.querySelector(".tab.active")?.textContent ?? "").trim();
    if (t.file && open && !open.includes(t.file)) return null; // another file is open in VS Code
    const rowAt = (n: number) => {
      const num = [...editor.querySelectorAll(".margin-view-overlays .line-numbers")].find((e) => e.textContent?.trim() === String(n));
      const at = num ? top(num.parentElement) : NaN;
      return [...editor.querySelectorAll(".view-lines > .view-line")].find((l) => top(l) === at) as HTMLElement | undefined;
    };
    const a = rowAt(t.from), z = rowAt(t.to) ?? a;
    if (!a || !z) return null;
    const off = frame.getBoundingClientRect(), ra = a.getBoundingClientRect(), rz = z.getBoundingClientRect();
    const span = a.querySelector("span")?.getBoundingClientRect();
    const width = Math.max(24, ...[a, z].map((l) => (l.lastElementChild?.getBoundingClientRect().right ?? ra.right) - ra.left));
    return new DOMRect(off.left + (span?.left ?? ra.left), off.top + ra.top, width, rz.bottom - ra.top);
  });
  useScreenSource("ide", () => {
    try {
      const doc = ref.current?.contentDocument;
      return doc ? readVsCode(doc) : { editor: "VS Code", note: "still opening" };
    } catch {
      return { editor: "VS Code", note: "VS Code runs at another address here, so the page cannot read it; saved files can be read." };
    }
  });
  useEffect(() => {
    const started = Date.now();
    const timer = setInterval(() => {
      let ready = false;
      try {
        // Same address as the app, so the page can look inside; a separate origin throws here.
        const bench = ref.current?.contentDocument?.querySelector(".monaco-workbench");
        // LabBox Dark is a dark theme; the white flash is VS Code's light default, before ours loads.
        ready = !!bench && bench.classList.contains("vs-dark") && !!bench.querySelector(".part.editor");
      } catch {
        ready = Date.now() - started > 1500; // cannot look inside: show it shortly after it loads
      }
      if (ready || Date.now() - started > 15000) {
        setShown(true);
        clearInterval(timer);
      }
    }, 150);
    return () => clearInterval(timer);
  }, []);
  return (
    <div className="ide-holder">
      <iframe ref={ref} className={`ide-frame ${shown ? "" : "ide-hidden"}`} src={src} title="VS Code" allow="clipboard-read; clipboard-write" />
      {!shown && <div className="ide-wait ide-over"><span className="spinner" /> Opening VS Code...</div>}
    </div>
  );
}

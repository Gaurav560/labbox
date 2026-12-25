/* LabBox: VS Code's bridge to the lab page (owner, 5 December; served at /api/ide/bridge.js, see app/ide.py).
 *
 * VS Code may run on its own address, where the lab page cannot look inside the frame. Once the page says hello (from
 * one of the main site's addresses, or this frame's own), this script sends it, by message:
 *   { lb: "vscode", kind: "activity", detail: "typing" | "click" }    the learner is working (never what they type)
 *   { lb: "vscode", kind: "snapshot", ready, open, screen, lines }     every second, and soon after typing or scrolling
 * screen: what VS Code shows (for Jarvis); lines: each line number on screen with its box [x, y, width, height] inside
 * the frame (for Jarvis's laser); ready: the workbench is drawn in its dark theme (the page shows the frame then).
 *
 * The page sends { lb: "hello", elsewhere } and { lb: "typing", elsewhere }: the learner is typing on the page itself, in the
 * terminal or to the tutor. VS Code calls focus() on its editor when it has loaded and when it opens a file, and that took the
 * keyboard out of their hands: the end of a command landed in their file. So focus() waits while they type elsewhere. A click
 * into VS Code, or Tab, ends that at once. */
(() => {
  const me = document.currentScript;
  let allowed = [];
  try { allowed = JSON.parse((me && me.dataset.parents) || "[]"); } catch (e) { allowed = []; }
  allowed.push(location.origin);
  let parent = null;
  let timer = 0;
  let elsewhere = false;

  const focusElement = HTMLElement.prototype.focus;
  HTMLElement.prototype.focus = function (...how) { if (!elsewhere) focusElement.apply(this, how); };
  const focusWindow = window.focus.bind(window);
  window.focus = () => { if (!elsewhere) focusWindow(); };

  const top = (el) => parseFloat((el && el.style.top) || "NaN");
  const text = (el) => ((el && el.textContent) || "").replace(/ /g, " ");

  function group() { return document.querySelector(".editor-group-container.active") || document; }
  function editorOf(g) { return g.querySelector(".monaco-editor:not(.minimap)"); }

  function openFile(g) {
    const tab = g.querySelector(".tab.active");
    return tab ? (tab.getAttribute("title") || tab.getAttribute("aria-label") || text(tab)).trim() : null;
  }

  function screen() {
    const g = group();
    const tab = g.querySelector(".tab.active");
    const editor = editorOf(g);
    const numbers = new Map();
    if (editor) editor.querySelectorAll(".margin-view-overlays > div").forEach((d) => {
      const n = d.querySelector(".line-numbers");
      if (n) numbers.set(top(d), text(n).trim());
    });
    const lines = [...(editor ? editor.querySelectorAll(".view-lines > .view-line") : [])]
      .map((l) => ({ at: top(l), code: text(l) }))
      .sort((a, b) => a.at - b.at)
      .map(({ at, code }) => `${numbers.get(at) || "?"}: ${code}`);
    const rows = [...document.querySelectorAll(".terminal-wrapper.active .xterm-rows > div, .terminal.xterm .xterm-rows > div")].map(text);
    return {
      editor: "VS Code (the full IDE inside their machine)",
      open_file: openFile(g),
      where: [...g.querySelectorAll(".breadcrumbs-control .monaco-breadcrumb-item")].map((c) => text(c).trim()).filter(Boolean).join(" > ") || null,
      unsaved: !!(tab && tab.classList.contains("dirty")),
      cursor_line: text(editor && editor.querySelector(".line-numbers.active-line-number")).trim() || null,
      lines_on_screen: lines.length ? lines : null,
      problems: (document.querySelector('.statusbar-item[id*="problems"]') || { getAttribute: () => null }).getAttribute("aria-label"),
      notifications: [...document.querySelectorAll(".notifications-toasts .notification-list-item-message")].map(text).slice(0, 3),
      vscode_terminal: rows.some((r) => r.trim()) ? rows.filter((r, i, all) => i < all.length - 1 || r.trim()).slice(-60)
        : "VS Code's own terminal is not readable from the page (it is drawn as a picture); the LabBox terminal is.",
    };
  }

  /** Line number -> [x, y, width, height] of its code inside this frame, for the lines on screen. */
  function lineBoxes() {
    const editor = editorOf(group());
    const out = {};
    if (!editor) return out;
    const rows = [...editor.querySelectorAll(".view-lines > .view-line")];
    editor.querySelectorAll(".margin-view-overlays .line-numbers").forEach((num) => {
      const n = text(num).trim();
      const at = top(num.parentElement);
      const row = rows.find((l) => top(l) === at);
      if (!n || !row) return;
      const r = row.getBoundingClientRect();
      const span = row.querySelector("span");
      const left = span ? span.getBoundingClientRect().left : r.left;
      const right = row.lastElementChild ? row.lastElementChild.getBoundingClientRect().right : r.right;
      out[n] = [Math.round(left), Math.round(r.top), Math.round(Math.max(24, right - r.left)), Math.round(r.height)];
    });
    return out;
  }

  function ready() {
    const bench = document.querySelector(".monaco-workbench");
    return !!bench && bench.classList.contains("vs-dark") && !!bench.querySelector(".part.editor");
  }

  function send(msg) {
    if (parent) window.parent.postMessage(Object.assign({ lb: "vscode" }, msg), parent);
  }

  function snapshot() {
    if (!parent) return;
    try {
      send({ kind: "snapshot", ready: ready(), open: openFile(group()), screen: screen(), lines: lineBoxes() });
    } catch (e) { /* VS Code is between two states: the next one comes in a second */ }
  }

  function soon() {
    clearTimeout(timer);
    timer = setTimeout(snapshot, 150);
  }

  window.addEventListener("message", (e) => {
    if (e.source !== window.parent || allowed.indexOf(e.origin) < 0 || !e.data) return;
    if (e.data.lb !== "hello" && e.data.lb !== "typing") return;
    elsewhere = !!e.data.elsewhere;
    if (e.data.lb === "typing") return;
    parent = e.origin;
    snapshot();
  });
  window.addEventListener("focus", (e) => { if (e.target === window) elsewhere = false; }, true); // they came in with Tab
  window.addEventListener("keydown", () => { send({ kind: "activity", detail: "typing" }); soon(); }, true);
  window.addEventListener("pointerdown", () => { elsewhere = false; send({ kind: "activity", detail: "click" }); soon(); }, true);
  window.addEventListener("wheel", soon, { capture: true, passive: true });
  setInterval(snapshot, 1000);
})();

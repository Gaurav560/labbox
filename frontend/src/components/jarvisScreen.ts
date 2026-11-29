/*
 * What Jarvis can see of the LabBox screen (owner, 29 November: "let him see my screen and terminal ... Jarvis should
 * feel like a personal assistant who knows everything happening in LabBox").
 *
 * Not a picture: each part of the page registers a small function that says what it shows right now (the lab page:
 * where they are and the last Check; the Lite editor: the open file, unsaved code, cursor, selection; each terminal:
 * its last lines; the tutor: its last answer). When Jarvis wants to look, the server asks the page ("screen_request")
 * and JarvisLive answers with snapshot(). Only this page, only when asked, never stored. Secrets are hidden here,
 * before anything leaves the browser, and again on the server (backend app/jarvis_live/screen.py).
 */
import { useEffect, useRef } from "react";

export type ScreenReport = Record<string, unknown> | null;
type Source = { kind: "screen" | "terminal"; read: () => ScreenReport };

const sources = new Map<string, Source>();
let nextId = 0;

/** Registers what one part of the page shows; returns the function that removes it. */
export function addScreenSource(name: string, read: () => ScreenReport, kind: "screen" | "terminal" = "screen"): () => void {
  const key = `${name}#${++nextId}`;
  sources.set(key, { kind, read });
  return () => { sources.delete(key); };
}

/** The same, for a React component: `read` may use the latest props and state (it is read through a ref). */
export function useScreenSource(name: string, read: () => ScreenReport, kind: "screen" | "terminal" = "screen"): void {
  const ref = useRef(read);
  ref.current = read;
  useEffect(() => addScreenSource(name, () => ref.current(), kind), [name, kind]);
}

// ------------------------------------------------------------------ secrets

const HIDDEN = "[hidden]";
const SECRET_FILE = /(^|\/)(\.env(\..*)?|.*\.pem|id_rsa.*|.*secret.*|.*credential.*)$/i;
const PATTERNS: [RegExp, string][] = [
  [/((?:[A-Za-z0-9_]*?)(?:api[_-]?key|secret|token|passw(?:or)?d|pwd|private[_-]?key|access[_-]?key|auth[_-]?key|client[_-]?secret)[A-Za-z0-9_]*["']?\s*[:=]\s*)(["']?)[^\s"',;]{4,}/gi, `$1$2${HIDDEN}`],
  [/\bsk-[A-Za-z0-9_-]{16,}/g, HIDDEN],
  [/\bgh[pousr]_[A-Za-z0-9]{20,}/g, HIDDEN],
  [/\bAKIA[0-9A-Z]{16}\b/g, HIDDEN],
  [/\bxox[abprs]-[A-Za-z0-9-]{10,}/g, HIDDEN],
  [/\bBearer\s+[A-Za-z0-9._~+/-]{16,}=*/gi, `Bearer ${HIDDEN}`],
  [/\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}/g, HIDDEN],
  [/-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\S]*?(-----END [A-Z ]*PRIVATE KEY-----|$)/g, HIDDEN],
];

export function redact(text: string): string {
  return PATTERNS.reduce((t, [re, to]) => t.replace(re, to), text);
}

export function isSecretFile(path: string | null | undefined): boolean {
  return SECRET_FILE.test(path ?? "");
}

/** Every string redacted; the contents of files that usually hold secrets, hidden whole. */
function clean(value: unknown): unknown {
  if (typeof value === "string") return redact(value);
  if (Array.isArray(value)) return value.map(clean);
  if (value && typeof value === "object") {
    const o = value as Record<string, unknown>;
    const path = String(o.path ?? o.file ?? "");
    return Object.fromEntries(Object.entries(o).map(([k, v]) =>
      [k, (k === "content" || k === "code") && isSecretFile(path) ? "(hidden: this file usually holds secrets)" : clean(v)]));
  }
  return value;
}

// ------------------------------------------------------------------ the snapshot

/** The part of a long text around a line, so a big file still shows where they are working. */
export function around(text: string, line: number, before = 60, after = 60): { text: string; from: number; to: number; lines: number } {
  const all = text.split("\n");
  const from = Math.max(1, line - before), to = Math.min(all.length, line + after);
  return { text: all.slice(from - 1, to).map((l, i) => `${from + i}: ${l}`).join("\n"), from, to, lines: all.length };
}

/** The last lines of a text block, at most n. */
export function lastLines(lines: string[], n: number): string[] {
  const kept = [...lines];
  while (kept.length && !kept[kept.length - 1].trim()) kept.pop();
  return kept.slice(-n);
}

function pageView(): string {
  const p = location.pathname;
  if (p.startsWith("/labs/") && p.split("/").length > 2 && p.split("/")[2]) return "a lab (lesson, editor and terminal)";
  if (p === "/labs" || p === "/labs/") return "the dashboard (their labs, the daily drill)";
  if (p.startsWith("/courses/")) return "a course page (the lab's skill map)";
  if (p.startsWith("/profile")) return "their profile";
  if (p.startsWith("/pricing")) return "the pricing page";
  if (p === "/" || p === "") return "the home page";
  return p;
}

function visible(el: Element): boolean {
  const r = (el as HTMLElement).getBoundingClientRect?.();
  return !!r && r.width > 0 && r.height > 0;
}

/** What the page shows right now: "screen" (everything) or "terminal" (the terminals only). */
export function snapshot(what: "screen" | "terminal"): Record<string, unknown> {
  const out: Record<string, unknown> = {};
  if (what === "screen") {
    out.page = {
      view: pageView(),
      path: location.pathname,
      headings: [...document.querySelectorAll("main h1, main h2")].filter(visible).map((h) => h.textContent?.trim()).filter(Boolean).slice(0, 6),
      messages: [...document.querySelectorAll('[role="alert"], .toast')].filter(visible).map((m) => m.textContent?.trim()).filter(Boolean).slice(0, 5),
    };
  }
  const terminals: unknown[] = [];
  for (const [key, s] of sources) {
    if (what === "terminal" && s.kind !== "terminal") continue;
    let report: ScreenReport = null;
    try { report = s.read(); } catch { report = null; }
    if (!report) continue;
    if (s.kind === "terminal") terminals.push(report);
    else out[key.split("#")[0]] = report;
  }
  if (terminals.length) {
    // the one they are looking at first; on a "screen" look, only its last 40 lines (get_terminal has them all)
    terminals.sort((a, b) => Number((b as { active?: boolean }).active) - Number((a as { active?: boolean }).active));
    out.terminals = what === "screen"
      ? terminals.slice(0, 1).map((t) => ({ ...(t as object), lines: lastLines(((t as { lines?: string[] }).lines ?? []), 40) }))
      : terminals;
  } else if (what === "terminal") {
    out.terminals = "No LabBox terminal is open on this page.";
  }
  return clean(out) as Record<string, unknown>;
}

// Browser tests read the snapshot directly (development builds only).
if (import.meta.env.DEV) (window as unknown as { labboxScreen?: typeof snapshot }).labboxScreen = snapshot;

// ------------------------------------------------------------------ live notes (step 3)

/* Live notes (owner, 29 November: step 3 of "Jarvis knows LabBox"): when something happens on the page (a Check, a new
 * chapter, a command that failed, a tutor answer), the page tells Jarvis, so he knows without being told. JarvisLive
 * passes them on only while a conversation is live; the server adds them to the conversation quietly. */
export const NOTE_EVENT = "labbox:jarvis-note";
export type JarvisNote = { kind: "check" | "chapter" | "command" | "tutor"; text: string; failing?: string[]; lab?: string; chapter?: string };

export function noteToJarvis(note: JarvisNote): void {
  window.dispatchEvent(new CustomEvent<JarvisNote>(NOTE_EVENT, { detail: { ...note, text: redact(note.text).slice(0, 1500) } }));
}

/** Lines that mean a command failed: tracebacks, compiler and runtime errors, missing commands or files. */
export const FAILURE = /Traceback \(most recent call last\)|^\s*\w*(Error|Exception)\b.*:|\berror(\[E\d+\])?:|\bError:|command not found|No such file or directory|\bpanic:|npm ERR!|^fatal:|Segmentation fault|BUILD FAILURE|cannot find symbol|is not defined|Permission denied|FAILED/;

// ------------------------------------------------------------------ Jarvis opens a place (owner, 29 November)

/* Jarvis opens a lab, chapter or step for them ("open chapter one", "next step"). The server works out the place and
 * sends "navigate"; JarvisLive keeps it here and moves to the lab if needed; the lab page takes it when it is showing that
 * lab (at once, or as soon as the lab has loaded). */
export const OPEN_EVENT = "labbox:jarvis-open";
export type OpenTarget = { lab: string; chapter: string | null; step: number | null; mode?: "read" | "action"; path?: string };
let pendingOpen: OpenTarget | null = null;

export function setPendingOpen(t: OpenTarget): void {
  pendingOpen = t;
}

/** The place Jarvis asked to open in this lab, if any. Read, not taken: the lab page may load twice (React's
 * development mode mounts it twice), and both loads must see it; it is cleared once its chapter has loaded. */
export function peekPendingOpen(labId: string): OpenTarget | null {
  return pendingOpen && pendingOpen.lab === labId ? pendingOpen : null;
}

/** The place Jarvis asked for has been opened (or replaced): forget it. */
export function takePendingOpen(labId: string): OpenTarget | null {
  const t = peekPendingOpen(labId);
  if (t) pendingOpen = null;
  return t;
}

// ------------------------------------------------------------------ where things are, for the laser (owner, 29 November)

/* Jarvis's laser (components/jarvisLaser.ts): a mark in his reply ([[line 12]], [[lesson: words]], [[check]]) becomes
 * a target here; each part of the page that can show it says where it is on screen (scrolling it into view first). */
export type PointTarget =
  | { kind: "line"; from: number; to: number; file?: string }
  | { kind: "lesson"; text: string }
  | { kind: "ui"; name: string }
  | { kind: "page"; text: string } // any visible words on any page (owner, 30 November: "laser anywhere, everywhere")
  | { kind: "label"; text: string }; // a button, link, tab or heading by the words on it
type Pointer = (t: PointTarget) => DOMRect | null;
const pointers = new Set<Pointer>();

export function usePointer(find: Pointer): void {
  const ref = useRef(find);
  ref.current = find;
  useEffect(() => {
    const p: Pointer = (t) => ref.current(t);
    pointers.add(p);
    return () => { pointers.delete(p); };
  }, []);
}

/** Where the target is on screen now, or null when nothing on the page shows it. The parts of the lab page answer
 * first (the editor knows its lines); then the page as a whole, on every page of LabBox. */
export function findTarget(t: PointTarget): DOMRect | null {
  for (const p of pointers) {
    let r: DOMRect | null = null;
    try { r = p(t); } catch { r = null; }
    if (r && r.width > 0 && r.height > 0) return r;
  }
  try { return findOnPage(t); } catch { return null; }
}

// ------------------------------------------------------------------ the laser on any page (owner, 30 November)

/* Jarvis's own panel, his bubble and the laser's canvas are never pointed at: his captions repeat his words. */
const NOT_PAGE = ".jl-card, .jl-bubble, .jl-orb, canvas.jarvis-laser, script, style, noscript, [aria-hidden='true']";
const CLICKABLE = "button, a[href], [role='button'], [role='tab'], [role='link'], summary, label, h1, h2, h3, h4, th, .btn, a strong, button strong, a h3, a h4";

function shown(el: Element): boolean {
  const r = el.getBoundingClientRect();
  if (r.width < 2 || r.height < 2) return false;
  const cs = getComputedStyle(el);
  return cs.visibility !== "hidden" && cs.display !== "none" && Number(cs.opacity || "1") > 0.05;
}

const norm = (s: string) => s.toLowerCase().replace(/[^\p{L}\p{N}]+/gu, " ").trim();

function labelOf(el: Element): string {
  return ((el.getAttribute("aria-label") || (el as HTMLElement).innerText || el.textContent || "").replace(/\s+/g, " ")).trim();
}

/** The page's buttons, links, tabs and headings with the words on them (visible, outside Jarvis's panel). */
function labels(): { el: Element; text: string }[] {
  const out: { el: Element; text: string }[] = [];
  document.querySelectorAll(CLICKABLE).forEach((el) => {
    if (el.closest(NOT_PAGE) || !shown(el)) return;
    const text = labelOf(el);
    if (text.length >= 2 && text.length <= 60 && text.split(" ").length <= 8) out.push({ el, text });
  });
  return out;
}

function pageRoot(): Element {
  return document.querySelector("main") || document.body;
}

/** Any target on the page as a whole: words anywhere (outside his panel), or an element by its label. */
function findOnPage(t: PointTarget): DOMRect | null {
  if (t.kind === "label" || t.kind === "ui") {
    const want = norm(t.kind === "label" ? t.text : t.name);
    if (!want) return null;
    const all = labels();
    const hit = all.find((l) => norm(l.text) === want) || all.find((l) => norm(l.text).startsWith(want + " "))
      || (want.split(" ").length >= 2 ? all.find((l) => norm(l.text).includes(want)) : undefined);
    if (!hit) return null;
    hit.el.scrollIntoView({ block: "nearest", inline: "nearest" });
    return hit.el.getBoundingClientRect();
  }
  if (t.kind === "page" || t.kind === "lesson") {
    const range = findText(pageRoot(), t.text, (n) => !!n.parentElement?.closest(NOT_PAGE));
    if (!range) return null;
    (range.startContainer.parentElement as Element | null)?.scrollIntoView({ block: "nearest" });
    const r = range.getBoundingClientRect();
    return r.width > 0 ? r : null;
  }
  return null;
}

/** What a sentence of his names on the page (owner, 30 November: "he should be able to use laser anywhere"): a button,
 * link, tab or heading by its label (two or more words anywhere in the sentence; one word only as written, capital and
 * all, and not as the sentence's first word), words he quotes, and a run of six or more words read from the page. */
export function autoTargets(sentence: string): PointTarget[] {
  const out: PointTarget[] = [];
  const said = ` ${norm(sentence)} `;
  const firstWord = (sentence.trim().match(/^[\p{L}\p{N}]+/u) || [""])[0];
  const seen = new Set<string>();
  for (const { text } of labels()) {
    const n = norm(text);
    if (!n || seen.has(n)) continue;
    const words = n.split(" ");
    // one word ("Continue →" is the word Continue): only as written on the button, capital and all, not opening the sentence
    const word = (text.match(/[\p{L}\p{N}]+/u) || [""])[0];
    const named = words.length >= 2 ? said.includes(` ${n} `)
      : word.length >= 3 && /^\p{Lu}/u.test(word) && word !== firstWord
        && new RegExp(`(^|[^\\p{L}])${word}([^\\p{L}]|$)`, "u").test(sentence);
    if (named) { seen.add(n); out.push({ kind: "label", text }); }
    if (out.length >= 2) break;
  }
  for (const m of sentence.matchAll(/[\u201c"]([^\u201d"]{3,160})[\u201d"]/g)) {
    const q = m[1].trim();
    if (q.split(/\s+/).length >= 2 && !seen.has(norm(q))) { seen.add(norm(q)); out.push({ kind: "page", text: q }); }
  }
  if (!out.some((t) => t.kind === "page")) {
    const words = norm(sentence).split(" ").filter(Boolean);
    if (words.length >= 6) {
      const range = findText(pageRoot(), words.join(" "), (n) => !!n.parentElement?.closest(NOT_PAGE), 6);
      if (range) out.push({ kind: "page", text: range.toString().slice(0, 160) });
    }
  }
  return out;
}

/** Finds words on the page the way a person reads them (owner, 29 November: "texts in the lesson, Jarvis found hard to
 * laser"): letters and numbers only, any case, any quotes or punctuation ("Harsh’s" matches "Harsh's"), across bold
 * and code. If the whole passage is not there, the longest run of four or more of its words that is. */
export function findText(root: Element, text: string, skip?: (n: Text) => boolean, least = 4): Range | null {
  const map: { node: Text; at: number }[] = [];
  let flat = "";
  const walk = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
  for (let n = walk.nextNode() as Text | null; n; n = walk.nextNode() as Text | null) {
    if (skip && skip(n)) continue;
    const s = n.textContent ?? "";
    for (let i = 0; i < s.length; i++) {
      const ch = /[\p{L}\p{N}]/u.test(s[i]) ? s[i].toLowerCase() : " ";
      if (ch === " " && (flat.endsWith(" ") || flat === "")) continue;
      flat += ch;
      map.push({ node: n, at: i });
    }
    if (!flat.endsWith(" ") && flat) { flat += " "; map.push({ node: n, at: Math.max(0, s.length - 1) }); }
  }
  const words = text.toLowerCase().replace(/[^\p{L}\p{N}]+/gu, " ").trim().split(" ").filter(Boolean);
  if (!words.length) return null;
  let at = -1, len = 0;
  for (let size = words.length; size >= Math.min(least, words.length) && at < 0; size--) {
    for (let from = 0; from + size <= words.length && at < 0; from++) {
      const want = words.slice(from, from + size).join(" ");
      const i = flat.indexOf(want);
      if (i >= 0) { at = i; len = want.length; }
    }
  }
  if (at < 0) return null;
  const a = map[at], z = map[at + len - 1];
  const range = document.createRange();
  range.setStart(a.node, a.at);
  range.setEnd(z.node, Math.min(z.node.length, z.at + 1));
  return range;
}

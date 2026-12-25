/* What Jarvis sees of the LabBox screen (owner, 29 November: "let him see my screen and terminal"). The page answers
 * his look with a snapshot (components/jarvisScreen.ts); development builds expose it as window.labboxScreen, so the
 * test reads exactly what the page would send: the lab and step, the open file with unsaved code and cursor, the
 * terminal's lines, what VS Code shows, and never a secret. */
import { loginToken, skipAddressQuestion } from "./signin";
import { expect, test, type Page } from "@playwright/test";

type Snap = Record<string, unknown>;
const look = (page: Page, what: "screen" | "terminal") =>
  page.evaluate((w) => (window as unknown as { labboxScreen: (w: string) => Snap }).labboxScreen(w), what);

async function signIn(page: Page, prefix: string) {
  const r = await page.request.post("/api/auth/signup", { data: { username: `${prefix}${Date.now() % 1_000_000_000}`, password: "secret123" } });
  const { token } = await r.json();
  await skipAddressQuestion(page.request, token);
  await page.goto("/");
  await page.evaluate((t) => localStorage.setItem("labbox.token", t), token);
}

test("Jarvis sees the lab, the unsaved code and cursor, and the terminal, but never a secret", async ({ page }) => {
  await page.addInitScript(() => localStorage.setItem("labbox.editor", JSON.stringify("classic")));
  await signIn(page, "jscr");
  await page.goto("/labs/python-basics");
  await expect(page.locator(".tab.active")).toContainText("hello.py", { timeout: 60_000 });

  // The text is still on its way to the server when he looks, however slow this computer is.
  await page.route("**/files/content", async (route) => {
    if (route.request().method() === "PUT") await new Promise((ok) => setTimeout(ok, 15_000));
    await route.continue().catch(() => {});
  });
  const editor = page.locator(".monaco-editor").first();
  await editor.click();
  await page.keyboard.press("Control+End");
  await page.keyboard.press("Enter");
  await page.keyboard.type('print("seen by jarvis")', { delay: 10 });
  await page.keyboard.press("Enter");
  await page.keyboard.type('API_KEY = "sk-abcdefghijklmnopqrstuvwx"', { delay: 5 });

  const term = page.locator(".bottom-body:not([hidden]) .xterm-rows");
  await expect(term).toContainText("learner@python-basics", { timeout: 90_000 });
  await page.locator(".bottom-body:not([hidden]) .xterm-helper-textarea").focus();
  await page.keyboard.type("echo jarvis-sees-this && export GITHUB_TOKEN=ghp_abcdefghijklmnopqrstuvwxyz0123");
  await page.keyboard.press("Enter");
  await expect(term).toContainText("jarvis-sees-this");

  const snap = await look(page, "screen");
  const text = JSON.stringify(snap);
  const lab = snap.lab as Record<string, unknown>;
  const ed = snap.editor as Record<string, unknown>;
  expect(lab.lab).toMatch(/Python/);
  expect(String(lab.chapter)).toMatch(/^Chapter 1: /);
  expect(String(lab.step)).toMatch(/^Step \d+ of \d+/);
  expect(lab.editor).toBe("the Lite editor");
  expect(String(ed.path)).toMatch(/hello\.py$/);
  expect(ed.unsaved).toBe(true);
  expect(String(ed.content)).toContain('print("seen by jarvis")');
  expect((ed.cursor as { line: number }).line).toBeGreaterThan(1);
  expect(text).toContain("jarvis-sees-this"); // the active terminal's last lines come with a screen look
  for (const secret of ["sk-abcdefghijklmnopqrstuvwx", "ghp_abcdefghijklmnopqrstuvwxyz0123"]) expect(text).not.toContain(secret);
  expect(text).toContain("[hidden]");
  expect((snap.page as { view: string }).view).toMatch(/lab/);

  const terminals = (await look(page, "terminal")).terminals as { active: boolean; lines: string[] }[];
  expect(terminals[0].active).toBe(true);
  expect(terminals[0].lines.join("\n")).toContain("jarvis-sees-this");
  expect(JSON.stringify(terminals)).not.toContain("ghp_abcdefghijklmnopqrstuvwxyz0123");

  await page.unrouteAll({ behavior: "ignoreErrors" });
  // Leave the file as it was.
  await editor.click();
  for (let i = 0; i < 12; i++) await page.keyboard.press("Control+z");
});

test("Jarvis sees what VS Code shows: the open file and the lines on screen", async ({ page }) => {
  await signIn(page, "jscv");
  await page.goto("/labs/fastapi-first-api");
  const vscode = page.frameLocator("iframe.ide-frame");
  await expect(vscode.locator(".monaco-workbench")).toBeVisible({ timeout: 90_000 });
  await expect(vscode.locator(".tab.active")).toBeVisible({ timeout: 60_000 });
  await expect(vscode.locator(".view-lines .view-line").first()).toBeVisible({ timeout: 30_000 });
  await expect.poll(async () => ((await look(page, "screen")).ide as { lines_on_screen?: string[] } | undefined)?.lines_on_screen?.length ?? 0,
    { timeout: 20_000 }).toBeGreaterThan(0);
  const ide = (await look(page, "screen")).ide as Record<string, unknown>;
  expect(ide.editor).toMatch(/VS Code/);
  expect(String(ide.open_file)).toMatch(/\.py/);
  expect((ide.lines_on_screen as string[])[0]).toMatch(/^\d+: /);
  expect(((await look(page, "screen")).lab as { editor: string }).editor).toMatch(/VS Code/);
});

test("the page tells Jarvis what happens: a chapter opened, a failed command, a Check", async ({ page }) => {
  // Live notes (step 3): the page announces them; JarvisLive passes them on while a conversation is open.
  await page.addInitScript(() => {
    localStorage.setItem("labbox.editor", JSON.stringify("classic"));
    const w = window as unknown as { notes: unknown[] };
    w.notes = [];
    window.addEventListener("labbox:jarvis-note", (e) => w.notes.push((e as CustomEvent).detail));
  });
  await signIn(page, "jnote");
  await page.goto("/labs/python-basics");
  await expect(page.locator(".tab.active")).toContainText("hello.py", { timeout: 60_000 });
  type Note = { kind: string; text: string; failing?: string[] };
  const notes = () => page.evaluate(() => (window as unknown as { notes: Note[] }).notes);
  await expect.poll(async () => (await notes()).map((n) => n.kind)).toContain("chapter");
  expect((await notes()).find((n) => n.kind === "chapter")!.text).toMatch(/^They opened Python from zero, chapter 1: "/);

  const term = page.locator(".bottom-body:not([hidden]) .xterm-rows");
  await expect(term).toContainText("learner@python-basics", { timeout: 90_000 });
  await page.locator(".bottom-body:not([hidden]) .xterm-helper-textarea").focus();
  await page.keyboard.type('OPENAI_API_KEY=sk-abcdefghijklmnopqrstuvwx python3 -c "prnt(1)"');
  await page.keyboard.press("Enter");
  await expect.poll(async () => (await notes()).filter((n) => n.kind === "command").length, { timeout: 10_000 }).toBe(1);
  const failed = (await notes()).find((n) => n.kind === "command")!.text;
  expect(failed).toContain("prnt(1)");
  expect(failed).toContain("NameError: name 'prnt' is not defined");
  expect(failed).not.toContain("sk-abcdefghijklmnopqrstuvwx");
  await page.keyboard.type("echo all fine");
  await page.keyboard.press("Enter");
  await expect(term).toContainText("all fine");
  await page.waitForTimeout(1000);
  expect((await notes()).filter((n) => n.kind === "command")).toHaveLength(1); // a command that worked says nothing

  await page.getByRole("button", { name: "Check" }).last().click(); // on step 1 every task is still coming up
  await expect.poll(async () => (await notes()).filter((n) => n.kind === "check").length, { timeout: 60_000 }).toBe(1);
  const check = (await notes()).find((n) => n.kind === "check")!;
  expect(check.text).toMatch(/^They pressed Check in Python from zero, chapter 1 "[^"]+": \d+ of \d+ tasks passing\./);
  expect(check.failing).toEqual([]); // tasks on steps not reached yet are not failures, for Jarvis either
  expect(check.text).toMatch(/\d+ more tasks? (are|is) on steps they have not reached yet \(coming up, not failures\)\.$/);
});

test("Jarvis opens the chapter and step they ask for, in this lab or another, without a reload", async ({ page }) => {
  await signIn(page, `jopen${Date.now() % 1_000_000_000}`, { first: true }); // it has opened no other lab yet
  const token = await loginToken(page);
  const headers = { Authorization: `Bearer ${token}` };
  const py = await (await page.request.get("/api/labs/python-basics", { headers })).json();
  const js = await (await page.request.get("/api/labs/javascript-basics", { headers })).json();
  await page.goto("/labs/python-basics");
  await expect.poll(async () => String(((await look(page, "screen")).lab as { chapter?: string } | undefined)?.chapter ?? ""), { timeout: 60_000 })
    .toMatch(/^Chapter 1: /);
  await page.evaluate(() => { (window as unknown as { marker: number }).marker = 42; }); // gone if the page reloads
  type Open = (t: { lab: string; chapter: string | null; step: number | null }) => void;
  const open = (t: Parameters<Open>[0]) => page.evaluate((t) => (window as unknown as { labboxOpen: Open }).labboxOpen(t), t);
  const where = async () => ((await look(page, "screen")).lab ?? {}) as { lab?: string; chapter?: string; step?: string }; // empty while a lab loads

  await open({ lab: "python-basics", chapter: py.chapters[1].id, step: 2 }); // "open chapter two, step three"
  await expect.poll(async () => (await where()).chapter, { timeout: 30_000 }).toBe(`Chapter 2: ${py.chapters[1].title}`);
  await expect.poll(async () => (await where()).step).toMatch(/^Step 3 of /);
  await open({ lab: "python-basics", chapter: null, step: 0 }); // "back to the first step"
  await expect.poll(async () => (await where()).step).toMatch(/^Step 1 of /);

  await open({ lab: "javascript-basics", chapter: js.chapters[2].id, step: 1 }); // another lab
  await expect(page).toHaveURL(/\/labs\/javascript-basics(\?|$)/);
  await expect.poll(async () => (await where()).chapter, { timeout: 60_000 }).toBe(`Chapter 3: ${js.chapters[2].title}`);
  await expect.poll(async () => (await where()).step).toMatch(/^Step 2 of /);

  // "Open the Java lab", which they have never opened: at its beginning, not at the chapter of the same name as the one open here.
  await open({ lab: "javascript-basics", chapter: "04-loops", step: 3 });
  await expect.poll(async () => (await where()).chapter, { timeout: 60_000 }).toMatch(/Loops$/);
  await open({ lab: "java-basics", chapter: null, step: null });
  await expect.poll(async () => (await where()).lab, { timeout: 60_000 }).toMatch(/Java from zero/);
  await expect.poll(async () => (await where()).chapter, { timeout: 60_000 }).toMatch(/^Chapter 1: /);
  await expect.poll(async () => (await where()).step).toMatch(/^Step 1 of /);
  expect(await page.evaluate(() => (window as unknown as { marker?: number }).marker)).toBe(42); // no reload: Jarvis stays connected
});

test("Jarvis's laser lands on the line, the lesson words and the buttons he talks about", async ({ page }) => {
  await page.addInitScript(() => localStorage.setItem("labbox.editor", JSON.stringify("classic")));
  await signIn(page, "jlaser");
  await page.goto("/labs/python-basics");
  await expect(page.locator(".tab.active")).toContainText("hello.py", { timeout: 60_000 });
  type T = { kind: string; [k: string]: unknown };
  const point = (t: T) => page.evaluate((t) => (window as unknown as { labboxPoint: (t: T) => boolean }).labboxPoint(t), t);
  const rect = async () => (await page.locator("canvas.jarvis-laser").getAttribute("data-rect"))!.split(",").map(Number);

  expect(await point({ kind: "line", from: 2, to: 2 })).toBe(true); // a line of the open file
  const [lx, ly, lw, lh] = await rect();
  const box = (await page.locator(".monaco-editor").first().boundingBox())!;
  expect(lx).toBeGreaterThanOrEqual(box.x); expect(ly).toBeGreaterThan(box.y); expect(ly + lh).toBeLessThan(box.y + box.height);
  expect(lw).toBeGreaterThan(20); expect(lh).toBeGreaterThan(10); expect(lh).toBeLessThan(40); // one line

  const words = (await page.locator(".step-card p").first().innerText()).split(/\s+/).slice(0, 5).join(" ");
  expect(await point({ kind: "lesson", text: words })).toBe(true); // words of the lesson
  const [, wy] = await rect();
  const card = (await page.locator(".step-card").boundingBox())!;
  expect(wy).toBeGreaterThan(card.y); expect(wy).toBeLessThan(card.y + card.height);

  expect(await point({ kind: "ui", name: "check" })).toBe(true); // a button
  const [cx, cy] = await rect();
  const btn = (await page.locator(".btn-check").boundingBox())!;
  expect(Math.abs(cx - btn.x)).toBeLessThan(2); expect(Math.abs(cy - btn.y)).toBeLessThan(2);
  expect(await point({ kind: "ui", name: "terminal" })).toBe(true);
  expect(await point({ kind: "lesson", text: "words that are nowhere in this lesson" })).toBe(false); // not found: no laser
  await expect(page.locator("canvas.jarvis-laser")).toHaveAttribute("data-found", "no");
});

test("the laser finds a line in VS Code too", async ({ page }) => {
  await signIn(page, "jlaservs");
  await page.goto("/labs/fastapi-first-api");
  const vscode = page.frameLocator("iframe.ide-frame");
  await expect(vscode.locator(".view-lines .view-line").first()).toBeVisible({ timeout: 90_000 });
  await page.waitForTimeout(1500);
  // The lesson scrolls VS Code to the chapter's task, so point at a line that is on screen (the second one shown).
  await expect.poll(async () => ((await look(page, "screen")).ide as { lines_on_screen?: string[] } | undefined)?.lines_on_screen?.length ?? 0,
    { timeout: 20_000 }).toBeGreaterThan(2);
  const shownLines = ((await look(page, "screen")).ide as { lines_on_screen: string[] }).lines_on_screen;
  const n = Number(shownLines.find((l, i) => i > 0 && /^\d+: \S/.test(l))!.split(":")[0]);
  const ok = await page.evaluate((line) => (window as unknown as { labboxPoint: (t: unknown) => boolean }).labboxPoint({ kind: "line", from: line, to: line }), n);
  expect(ok).toBe(true);
  const [, y, w, h] = (await page.locator("canvas.jarvis-laser").getAttribute("data-rect"))!.split(",").map(Number);
  const frame = (await page.locator("iframe.ide-frame").boundingBox())!;
  expect(y).toBeGreaterThan(frame.y); expect(y).toBeLessThan(frame.y + frame.height); expect(w).toBeGreaterThan(20); expect(h).toBeLessThan(40);
});

test("the learner's laser pen draws a fading red line and gets out of the way", async ({ page }) => {
  await page.addInitScript(() => localStorage.setItem("labbox.editor", JSON.stringify("classic")));
  await signIn(page, "jpen");
  await page.goto("/labs/python-basics");
  await expect(page.locator(".tab.active")).toContainText("hello.py", { timeout: 60_000 });
  const red = () => page.evaluate(() => {
    const c = document.querySelector("canvas.jarvis-laser") as HTMLCanvasElement | null;
    if (!c) return 0;
    const d = c.getContext("2d")!.getImageData(0, 0, c.width, c.height).data;
    let n = 0;
    for (let i = 0; i < d.length; i += 4) if (d[i] > 180 && d[i + 1] < 120 && d[i + 3] > 60) n++;
    return n;
  });
  await page.getByRole("button", { name: /Laser/ }).click();
  await expect(page.locator(".laser-pen-layer")).toBeVisible();
  await page.mouse.move(300, 300);
  await page.mouse.down();
  for (let i = 1; i <= 12; i++) await page.mouse.move(300 + i * 25, 300 + i * 6);
  expect(await red()).toBeGreaterThan(200); // a glowing red stroke
  await page.mouse.up();
  await expect.poll(red, { timeout: 5000 }).toBe(0); // gone a moment later
  await page.keyboard.press("Escape");
  await expect(page.locator(".laser-pen-layer")).toHaveCount(0);
  await page.keyboard.press("Alt+l");
  await expect(page.locator(".laser-pen-layer")).toBeVisible(); // Alt+L too
  await page.keyboard.press("Alt+l");
  await expect(page.locator(".laser-pen-layer")).toHaveCount(0);
  await page.locator(".tab", { hasText: "first.py" }).click(); // the page works again
  await expect(page.locator(".tab.active")).toContainText("first.py");
});

test("the laser opens the file he names before pointing at its line", async ({ page }) => {
  await page.addInitScript(() => localStorage.setItem("labbox.editor", JSON.stringify("classic")));
  await signIn(page, "jlfile");
  await page.goto("/labs/python-basics");
  await expect(page.locator(".tab.active")).toContainText("hello.py", { timeout: 60_000 });
  const before = await page.evaluate(() => (window as unknown as { labboxPoint: (t: unknown) => boolean }).labboxPoint({ kind: "line", from: 1, to: 1, file: "first.py" }));
  expect(before).toBe(false); // hello.py is open: not there yet
  await expect(page.locator(".tab.active")).toContainText("first.py", { timeout: 5000 }); // so the page opens first.py
  await expect(page.locator("canvas.jarvis-laser")).toHaveAttribute("data-found", "yes", { timeout: 5000 }); // and points
});

test("the laser finds lesson words however they are quoted, the title, and he can leave the lab", async ({ page }) => {
  await signIn(page, "jlwords");
  const token = await loginToken(page);
  await page.request.post("/api/onboarding/skip", { headers: { Authorization: `Bearer ${token}` } }); // the dashboard, not onboarding
  await page.goto("/labs/python-basics");
  await expect(page.locator(".step-card h2")).toBeVisible({ timeout: 60_000 });
  type T = { kind: string; [k: string]: unknown };
  const point = (t: T) => page.evaluate((t) => (window as unknown as { labboxPoint: (t: T) => boolean }).labboxPoint(t), t);
  const title = await page.locator(".step-card h2").innerText();
  // curly quotes and other punctuation, different case: still found
  const mangled = title.replace(/'/g, "’").replace(/\?/g, "").toUpperCase();
  expect(await point({ kind: "lesson", text: mangled })).toBe(true);
  const para = (await page.locator(".step-card p").first().innerText()).split(/\s+/).slice(2, 12).join(" ");
  expect(await point({ kind: "lesson", text: `“${para}”` })).toBe(true); // a passage, in curly quotes
  expect(await point({ kind: "lesson", text: `${para} and then some words he made up` })).toBe(true); // the part that is there
  expect(await point({ kind: "ui", name: "title" })).toBe(true);
  const [, ty] = (await page.locator("canvas.jarvis-laser").getAttribute("data-rect"))!.split(",").map(Number);
  const h2 = (await page.locator(".step-card h2").boundingBox())!;
  expect(Math.abs(ty - h2.y)).toBeLessThan(3);
  await page.evaluate(() => (window as unknown as { marker: number }).marker = 7);
  await page.evaluate(() => (window as unknown as { labboxOpen: (t: unknown) => void }).labboxOpen({ lab: "", chapter: null, step: null, path: "/labs" }));
  await expect(page).toHaveURL(/\/labs$/);
  expect(await page.evaluate(() => (window as unknown as { marker?: number }).marker)).toBe(7); // no reload
});

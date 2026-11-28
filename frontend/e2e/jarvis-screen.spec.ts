/* What Jarvis sees of the LabBox screen (owner, 29 November: "let him see my screen and terminal"). The page answers
 * his look with a snapshot (components/jarvisScreen.ts); development builds expose it as window.labboxScreen, so the
 * test reads exactly what the page would send: the lab and step, the open file with unsaved code and cursor, the
 * terminal's lines, what VS Code shows, and never a secret. */
import { expect, test, type Page } from "@playwright/test";

type Snap = Record<string, unknown>;
const look = (page: Page, what: "screen" | "terminal") =>
  page.evaluate((w) => (window as unknown as { labboxScreen: (w: string) => Snap }).labboxScreen(w), what);

async function signIn(page: Page, prefix: string) {
  const r = await page.request.post("/api/auth/signup", { data: { username: `${prefix}${Date.now() % 1_000_000_000}`, password: "secret123" } });
  const { token } = await r.json();
  await page.goto("/");
  await page.evaluate((t) => localStorage.setItem("labbox.token", t), token);
}

test("Jarvis sees the lab, the unsaved code and cursor, and the terminal, but never a secret", async ({ page }) => {
  await page.addInitScript(() => localStorage.setItem("labbox.editor", JSON.stringify("classic")));
  await signIn(page, "jscr");
  await page.goto("/labs/python-basics");
  await expect(page.locator(".tab.active")).toContainText("hello.py", { timeout: 60_000 });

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
  expect(String(lab.chapter)).toMatch(/^Chapter 1 of \d+/);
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

  // Leave the file as it was.
  await editor.click();
  for (let i = 0; i < 12; i++) await page.keyboard.press("Control+z");
});

test("Jarvis sees what VS Code shows: the open file and the lines on screen", async ({ page }) => {
  await signIn(page, "jscv");
  await page.goto("/labs/python-basics");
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
  expect((await notes()).find((n) => n.kind === "chapter")!.text).toMatch(/^They opened Python from zero, chapter 1 of \d+: "/);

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

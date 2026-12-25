/* Small things on the lab page that an independent reviewer found on 25 December: a click too many, an answer that comes
 * late, results that lie over what the page points to. */
import { expect, test, type Page } from "@playwright/test";
import { signIn, skipAddressQuestion } from "./signin";

const LAB = "python-basics";

/** Until the chapter's own file is in the editor: for a moment the lab's first file stands there (on a busy computer, seconds). */
async function chapterFileOpen(page: Page, go: () => Promise<unknown>) {
  const asked = page.waitForResponse("**/chapters/*/focus", { timeout: 150_000 });
  await go();
  await expect(page.locator(".status-label")).toHaveText("Running", { timeout: 90_000 });
  const { path } = (await (await asked).json()) as { path: string };
  await expect(page.locator(".tab.active")).toHaveAttribute("title", path, { timeout: 60_000 });
}

async function open(page: Page, chapter = "") {
  await page.addInitScript(() => localStorage.setItem("labbox.editor", JSON.stringify("classic")));
  const token = await signIn(page, `page${Date.now() % 1_000_000_000}`, { first: true });
  const headers = { Authorization: `Bearer ${token}` };
  await skipAddressQuestion(page.request, token);
  await chapterFileOpen(page, () => page.goto(`/labs/${LAB}${chapter ? `?chapter=${chapter}` : ""}`));
  const lines = page.locator(".monaco-editor .view-lines").first();
  const screen = () => page.locator(".xterm-rows").first().innerText();
  return {
    headers, lines, screen,
    onDisk: async (path: string) => (await (await page.request.get(`/api/labs/${LAB}/files/content?path=${encodeURIComponent(path)}`, { headers })).json()).content as string,
    inTerminal: async (text: string) => {
      await expect.poll(screen, { timeout: 30_000 }).toMatch(/[$#]\s*$/m);
      await page.locator(".bottom-body:not([hidden]) .xterm-helper-textarea").focus();
      await page.keyboard.type(text);
      await page.keyboard.press("Enter");
    },
  };
}

test("a file for a scene that arrives late never touches what the learner types", async ({ page }) => {
  const { headers, lines, onDisk } = await open(page, "02-numbers-and-text");
  const steps = (await (await page.request.get(`/api/labs/${LAB}/chapters/02-numbers-and-text`, { headers })).json()).steps as { file?: string | null }[];
  const scene = steps.findIndex((s, i) => i > 0 && !!s.file && !steps[i - 1].file);
  await page.goto(`/labs/${LAB}?chapter=02-numbers-and-text&step=${scene - 1}`);
  await expect(page.locator(".tab.active")).toBeVisible({ timeout: 60_000 });
  await expect(page.locator(".status-label")).toHaveText("Running", { timeout: 60_000 });
  await page.waitForTimeout(1500); // the chapter's own file has opened
  const path = (await page.locator(".tab.active").getAttribute("title"))!;
  const before = await onDisk(path);
  await page.route("**/chapters/*/focus", async (route) => { await new Promise((r) => setTimeout(r, 2500)); await route.continue(); });
  const arrived = page.waitForResponse("**/chapters/*/focus");
  await page.locator(".footer-actions").getByRole("button", { name: /Continue/ }).click();
  await lines.click();
  await page.keyboard.press("Control+End");
  await page.keyboard.type("# mi");
  await arrived;
  await page.waitForTimeout(600);
  await page.keyboard.type("ne");
  await expect.poll(() => onDisk(path)).toBe(`${before}# mine`);
});

test("the results of a Check make room for the command that the learner runs, and for the output", async ({ page }) => {
  const { headers } = await open(page);
  const steps = (await (await page.request.get(`/api/labs/${LAB}/chapters/first-program`, { headers })).json()).steps as { markdown: string }[];
  const withRun = steps.findIndex((s) => /```bash run/.test(s.markdown));
  await page.locator(".footer-actions").getByRole("button", { name: "Check", exact: true }).click();
  const close = page.getByRole("button", { name: "Close results" });
  await expect(close).toBeVisible({ timeout: 60_000 });
  await expect(page.locator(".btn-check")).toHaveText("Check", { timeout: 90_000 });
  await page.getByRole("button", { name: "Show output" }).click();
  await expect(close).toHaveCount(0);
  await expect(page.locator(".bottom-tab[aria-selected=true]")).toHaveText("Output");
  test.skip(withRun < 0, "no command in this chapter");
  await page.locator(".footer-actions").getByRole("button", { name: "Check", exact: true }).click();
  await expect(close).toBeVisible({ timeout: 60_000 });
  await expect(page.locator(".btn-check")).toHaveText("Check", { timeout: 90_000 });
  for (let i = 0; i < 40 && !(await page.getByRole("button", { name: /Run in terminal/ }).first().isVisible()); i++) {
    await page.locator(".footer-actions").getByRole("button", { name: /Continue|Back/ }).last().click();
  }
  await page.getByRole("button", { name: /Run in terminal/ }).first().click();
  await expect(close).toHaveCount(0);
});

test("Check never judges the old file when the last change could not be saved", async ({ page }) => {
  const { lines } = await open(page);
  let checks = 0;
  await page.route("**/files/content", (route) => (route.request().method() === "PUT" ? route.abort("internetdisconnected") : route.continue()));
  await page.route(`**/api/labs/${LAB}/check`, (route) => { checks++; return route.continue(); });
  await lines.click();
  await page.keyboard.press("Control+End");
  await page.keyboard.type("# right at last");
  await page.locator(".footer-actions").getByRole("button", { name: "Check", exact: true }).click();
  await expect(page.locator(".toast", { hasText: "is not saved, so Check would look at the old file" })).toBeVisible({ timeout: 20_000 });
  expect(checks).toBe(0);
});

test("the address names the chapter and the scene on the screen, and a reload opens them", async ({ page }) => {
  await open(page, "01-functions");
  await page.locator("#chapter-select").selectOption("04-loops");
  await expect(page).toHaveURL(/chapter=04-loops&step=0$/);
  await page.locator(".footer-actions").getByRole("button", { name: /Continue/ }).click();
  await expect(page.locator(".step-count")).toHaveText(/Scene 2 of/);
  await expect(page).toHaveURL(/chapter=04-loops&step=1$/);
  await page.reload();
  await expect(page.locator("#chapter-select")).toHaveValue("04-loops", { timeout: 60_000 });
  await expect(page.locator(".step-count")).toHaveText(/Scene 2 of/);
});

test("the terminal goes on while the learner looks something up in Read mode", async ({ page }) => {
  const { inTerminal, screen } = await open(page);
  await inTerminal("export KEEP=still-here");
  const mode = page.getByRole("group", { name: "Mode" });
  await mode.getByRole("button", { name: "Read" }).click();
  await expect(page.locator(".work-area")).toBeHidden();
  await page.waitForTimeout(1500);
  await mode.getByRole("button", { name: "Action" }).click();
  await inTerminal("echo now-$KEEP");
  await expect.poll(screen).toContain("now-still-here");
});

test("a machine that was started somewhere else shows as running", async ({ page }) => {
  const { headers } = await open(page);
  await page.getByRole("button", { name: /Machine/ }).click();
  await page.getByRole("menuitem", { name: /Stop/ }).click();
  await expect(page.locator(".status-label")).toHaveText("Stopped", { timeout: 60_000 });
  await page.request.post(`/api/labs/${LAB}/workspace/start`, { headers });
  await expect(page.locator(".status-label")).toHaveText("Running", { timeout: 25_000 });
  await expect(page.locator(".terminal-overlay")).toHaveCount(0, { timeout: 15_000 });
});

test("a second click on Lite changes nothing", async ({ page }) => {
  await page.addInitScript(() => localStorage.setItem("labbox.editor", JSON.stringify("classic")));
  const token = await signIn(page, `lite${Date.now() % 1_000_000_000}`, { first: true });
  await skipAddressQuestion(page.request, token);
  await chapterFileOpen(page, () => page.goto("/labs/rag-vector-databases"));
  const path = await page.locator(".tab.active").getAttribute("title");
  await page.getByRole("button", { name: "Lite", exact: true }).click();
  await page.waitForTimeout(500);
  await expect(page.locator(".tab.active")).toHaveAttribute("title", path!);
});

test("a hint from the bottom bar comes into view, and the last scene leads to the next chapter", async ({ page }) => {
  await open(page, "01-functions");
  await page.locator(".footer-actions").getByRole("button", { name: /^Hint/ }).click();
  await expect(page.locator(".hint-list li").last()).toBeInViewport({ timeout: 15_000 });

  await page.locator(".step-dots button, .dot").last().click({ force: true }).catch(() => {});
  const count = Number((await page.locator(".step-count").innerText()).match(/of (\d+)/)![1]);
  await page.goto(`/labs/${LAB}?chapter=01-functions&step=${count - 1}`);
  const next = page.locator(".footer-actions").getByRole("button", { name: "Next chapter →" });
  await expect(next).toBeVisible({ timeout: 60_000 });
  await next.click();
  await expect(page.locator("#chapter-select")).not.toHaveValue("01-functions");
});

test("in Read mode the main button is Continue, until the scene of the task", async ({ page }) => {
  await page.addInitScript(() => localStorage.setItem("labbox.mode", JSON.stringify("read")));
  const token = await signIn(page, `page${Date.now() % 1_000_000_000}`, { first: true });
  await skipAddressQuestion(page.request, token);
  const steps = (await (await page.request.get(`/api/labs/${LAB}/chapters/01-functions`, { headers: { Authorization: `Bearer ${token}` } })).json()).steps as { type: string }[];
  await page.goto(`/labs/${LAB}?chapter=01-functions&step=0`);
  const bar = page.locator(".footer-actions");
  await expect(bar.getByRole("button", { name: /Continue/ })).toHaveClass(/btn-primary/);
  await expect(bar.getByRole("button", { name: "Practice in Action mode" })).not.toHaveClass(/btn-primary/);
  await page.goto(`/labs/${LAB}?chapter=01-functions&step=${steps.findIndex((s) => s.type === "task")}`);
  await expect(bar.getByRole("button", { name: "Practice in Action mode" })).toHaveClass(/btn-primary/);
});

test("a lab that does not exist says so, in Read mode and in Action mode", async ({ page }) => {
  await page.addInitScript(() => localStorage.setItem("labbox.editor", JSON.stringify("classic")));
  await skipAddressQuestion(page.request, await signIn(page, `page${Date.now() % 1_000_000_000}`, { first: true }));
  for (const mode of ["read", "action"]) {
    await page.goto("/labs");
    await page.evaluate((m) => localStorage.setItem("labbox.mode", JSON.stringify(m)), mode);
    await page.goto("/labs/python-basic?chapter=01-functions");
    await expect(page.getByRole("heading", { name: "This lab does not exist" })).toBeVisible();
    await expect(page.getByText(/Could not start|Loading chapter/)).toHaveCount(0);
    await expect(page.getByRole("link", { name: "Your labs" }).first()).toBeVisible();
  }
});

test("a file that a chapter asks for never opens in the middle of a word", async ({ page }) => {
  const { lines, onDisk } = await open(page, "02-numbers-and-text");
  const old = (await page.locator(".tab.active").getAttribute("title"))!, before = await onDisk(old);
  await page.route("**/files/content?*", async (route) => { // the next chapter's file is slow to arrive
    if (route.request().method() === "GET" && !decodeURIComponent(route.request().url()).includes(old)) await new Promise((r) => setTimeout(r, 2500));
    await route.continue();
  });
  const asked = page.waitForResponse("**/chapters/*/focus");
  await page.locator("#chapter-select").selectOption("04-loops");
  const next = ((await (await asked).json()) as { path: string }).path;
  const arrived = page.waitForResponse((r) => r.request().method() === "GET" && decodeURIComponent(r.url()).includes(next));
  await lines.click();
  await page.keyboard.press("Control+End");
  await page.keyboard.type("# fir");
  await arrived;
  await page.waitForTimeout(600);
  await page.keyboard.type("st");
  await expect.poll(() => onDisk(old)).toBe(`${before}# first`);
  await expect(page.locator(`.tab[title="${next}"]`)).toBeVisible(); // it is there, one click away
  await page.unrouteAll({ behavior: "ignoreErrors" });
  expect((await onDisk(next)).startsWith("# first") || (await onDisk(next)).includes("st#")).toBe(false);
  await page.locator(`.tab[title="${next}"]`).click();
  await expect(page.locator(".tab.active")).toHaveAttribute("title", next);
});

/* A release changed the chapter's files while the learner was in the middle of it. Their folder stays as it is, and the lesson
 * shows other code than they have (25 December: a Java project of before could not even be compiled with today's Check). */
test("a chapter that was begun before a release can begin again with today's files, and the learner's own are kept", async ({ page }) => {
  let older = true;
  await page.route("**/chapters/*/focus", async (route) => {
    const answer = await route.fetch();
    await route.fulfill({ response: answer, json: { ...(await answer.json()), ...(older ? { older_files: true } : {}) } });
  });
  const { lines, onDisk } = await open(page);
  const path = (await page.locator(".tab.active").getAttribute("title"))!, folder = path.split("/")[0];
  const starter = await onDisk(path);
  await lines.click();
  await page.keyboard.press("Control+End");
  await page.keyboard.type("# my own work");
  await expect.poll(() => onDisk(path)).toBe(`${starter}# my own work`);
  const note = page.getByRole("note").filter({ hasText: "This chapter has newer files than yours" });
  await expect(note).toBeVisible();
  older = false;
  await note.getByRole("button", { name: "Use the new files" }).click();
  await expect(page.locator(".toast", { hasText: `Yours are all in before/${folder}` })).toBeVisible({ timeout: 20_000 });
  await expect(note).toHaveCount(0);
  expect(await onDisk(path)).toBe(starter);
  expect(await onDisk(`before/${path}`)).toBe(`${starter}# my own work`);
  await expect(page.locator(".tab.active")).toHaveAttribute("title", path, { timeout: 20_000 });
  await expect(lines).not.toContainText("my own work");
});

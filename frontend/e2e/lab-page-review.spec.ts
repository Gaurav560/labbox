/* What a second independent reviewer found on the lab page on 25 December, after a day of repairs by three hands. */
import { expect, test, type Page } from "@playwright/test";
import { signIn, skipAddressQuestion } from "./signin";

const LAB = "python-basics";

/** Jarvis is Pro only: his button is needed here, so the page is told that this learner may use him. No talk is opened. */
async function jarvisOn(page: Page) {
  await page.route("**/api/jarvis/status", (r) => r.fulfill({ json: { enabled: true, plan: "pro", kind: "pro", reason: "", seconds_left: 600, trial_used: false, mode: "tap", note_seen: true, memories: 0, voice_fx: "", engine: "fish" } }));
  await page.route("**/api/jarvis/live/status", async (r) => {
    const real = await (await r.fetch()).json();
    await r.fulfill({ json: { ...real, availability: { available: false, reason: "Not in this test", voice: false } } });
  });
}

async function learner(page: Page, editor: "classic" | "vscode" = "classic") {
  await page.addInitScript((e) => localStorage.setItem("labbox.editor", JSON.stringify(e)), editor);
  const token = await signIn(page, `rev${Date.now() % 1_000_000_000}`, { first: true });
  await skipAddressQuestion(page.request, token);
  return { Authorization: `Bearer ${token}` };
}

async function openLab(page: Page, chapter = "first-program", step = 0, lab = LAB) {
  const asked = page.waitForResponse("**/chapters/*/focus", { timeout: 150_000 });
  await page.goto(`/labs/${lab}?chapter=${chapter}&step=${step}`);
  await expect(page.locator(".status-label")).toHaveText("Running", { timeout: 120_000 });
  const { path } = (await (await asked).json()) as { path: string };
  await expect(page.locator(".tab.active")).toHaveAttribute("title", path, { timeout: 60_000 });
  return path;
}

const typeAtEnd = async (page: Page, text: string) => {
  await page.locator(".monaco-editor .view-lines").first().click();
  await page.keyboard.press("Control+End");
  await page.keyboard.type(text);
};

const oneResult = (page: Page) => page.route("**/check", (r) => r.fulfill({ json: { passed_count: 1, total_count: 1, output: "ok", duration_ms: 900,
  results: [{ task: "hello_pocket", title: "hello.py: Pocket says hello", passed: true, message: "ok" }] } }));

test("where the free scenes end, the main button leads to the card that opens the rest", async ({ page }) => {
  await learner(page);
  await page.evaluate(() => localStorage.setItem("labbox.mode", JSON.stringify("read")));
  await page.setViewportSize({ width: 1024, height: 600 });
  await page.route(`**/api/labs/${LAB}/chapters/first-program`, async (r) => {
    const res = await r.fetch(), c = await res.json();
    await r.fulfill({ response: res, json: { ...c, steps: c.steps.slice(0, 5), locked_from: 5 } });
  });
  await page.goto(`/labs/${LAB}?chapter=first-program&step=4`);
  await expect(page.locator(".prowall")).toBeVisible({ timeout: 60_000 });
  const main = page.locator(".footer-actions .btn-primary");
  await expect(main).toHaveText(/How it goes on/);
  await main.click();
  await expect(page.locator(".prowall h3")).toBeInViewport();
  await expect(page.locator("#chapter-select")).toHaveValue("first-program"); // not into the next chapter, which is closed too
});

test("a question about a file in Lite never stops Check in VS Code", async ({ page }) => {
  const headers = await learner(page), lab = "fastapi-first-api";
  const path = await openLab(page, "01-menu-api", 0, lab);
  await page.route(new RegExp(`/api/labs/${lab}/files$`), (r) => r.abort()); // the page does not see the change by itself
  await page.request.put(`/api/labs/${lab}/files/content`, { headers, data: { path, content: "# changed by a command\n" } });
  await typeAtEnd(page, "\n# mine");
  await expect(page.locator(".editor-note")).toBeVisible({ timeout: 30_000 });
  await page.locator(".footer-actions").getByRole("button", { name: "Check", exact: true }).click(); // in Lite it is asked first
  await expect(page.getByText("Say above its text which one to keep")).toBeVisible();
  await page.getByRole("button", { name: "IDE", exact: true }).click();
  const sent = page.waitForRequest("**/check", { timeout: 90_000 });
  await page.locator(".footer-actions").getByRole("button", { name: "Check", exact: true }).click();
  await sent;
});

test("with one result the close button of the results is free, also beside Jarvis", async ({ page }) => {
  await learner(page);
  await jarvisOn(page);
  await page.setViewportSize({ width: 1366, height: 768 });
  await openLab(page);
  await expect(page.locator(".jl-orb")).toBeVisible({ timeout: 30_000 });
  await oneResult(page);
  await page.locator(".btn-check").click();
  const close = page.getByRole("button", { name: "Close results" });
  await expect(close).toBeVisible({ timeout: 30_000 });
  await page.waitForTimeout(600); // the drawer has come up
  const box = (await close.boundingBox())!;
  await page.mouse.click(box.x + box.width / 2, box.y + box.height / 2);
  await expect(close).toHaveCount(0);
});

test("a command that is run from Read mode does not end under old results", async ({ page }) => {
  await learner(page);
  await openLab(page);
  const steps = (await (await page.request.get(`/api/labs/${LAB}/chapters/first-program`)).json()).steps as { markdown: string }[];
  await oneResult(page);
  await page.locator(".btn-check").click();
  await expect(page.getByRole("button", { name: "Close results" })).toBeVisible({ timeout: 30_000 });
  await page.locator("[aria-label='Mode'] button", { hasText: "Read" }).click();
  const run = steps.findIndex((s) => /```bash run/.test(s.markdown));
  for (let i = 0; i < run; i++) await page.locator(".footer-actions .step-btn").last().click();
  await page.getByRole("button", { name: /Run in terminal/ }).first().click();
  await expect(page.locator(".is-action")).toBeVisible();
  await expect(page.getByRole("button", { name: "Close results" })).toHaveCount(0);
});

test("a full disk is named at every save and at Check, not as a lost connection", async ({ page }) => {
  await learner(page);
  await openLab(page);
  const why = "Your files use 1050 MB of the 1000 MB. Delete something, then save again.";
  await page.route("**/files/content", (r) => (r.request().method() === "PUT" ? r.fulfill({ status: 507, json: { detail: why } }) : r.continue()));
  await typeAtEnd(page, "\n# more");
  await expect(page.getByText(why).first()).toBeVisible({ timeout: 15_000 });
  await expect(page.getByText("saved as soon as LabBox answers")).toHaveCount(0);
  await expect(page.locator(".toast")).toHaveCount(0, { timeout: 15_000 });
  await page.locator(".btn-check").click();
  await expect(page.getByText(/is not saved, so Check would look at the old file\. Your files use/)).toBeVisible({ timeout: 15_000 });
});

test("on a tablet both buttons of the question about a changed file are on the page", async ({ page }) => {
  const headers = await learner(page);
  await page.setViewportSize({ width: 820, height: 1000 });
  const path = await openLab(page);
  await page.route(new RegExp(`/api/labs/${LAB}/files$`), (r) => r.abort());
  await page.request.put(`/api/labs/${LAB}/files/content`, { headers, data: { path, content: "# changed by a command\n" } });
  await typeAtEnd(page, "\n# mine");
  const show = page.getByRole("button", { name: "Show the changed file" });
  await expect(show).toBeVisible({ timeout: 30_000 });
  const box = (await show.boundingBox())!;
  expect(box.x + box.width).toBeLessThanOrEqual(820);
});

test("Check pressed again at once: the page waits for the second answer", async ({ page }) => {
  await learner(page);
  const steps = (await (await page.request.get(`/api/labs/${LAB}/chapters/first-program`)).json()).steps as { task: string | null }[];
  await openLab(page, "first-program", steps.findIndex((s) => s.task === "hello_pocket")); // before its scene a task is only "coming up"
  let n = 0;
  await page.route("**/check", async (r) => {
    const run = ++n;
    await new Promise((ok) => setTimeout(ok, run === 1 ? 200 : 5000));
    await r.fulfill({ json: { passed_count: run - 1, total_count: 1, output: "", duration_ms: 1, results: [{ task: "hello_pocket", title: "hello.py", passed: run > 1, message: `answer ${run}` }] } });
  });
  await page.route(new RegExp(`/api/labs/${LAB}$`), async (r) => { await new Promise((ok) => setTimeout(ok, 2000)); await r.continue(); });
  const check = page.locator(".btn-check");
  await check.click();
  await expect(page.locator(".drawer-title")).toHaveText(/0 of 1/, { timeout: 30_000 });
  await check.click();
  await page.waitForTimeout(3000); // the marks of the first run have come by now
  await expect(check).toHaveText(/Checking/);
  await expect(page.locator(".drawer-title")).toHaveText(/1 of 1/, { timeout: 30_000 });
});

test("typing on during a slow save, then a reload: nobody else is blamed for the change", async ({ page }) => {
  const headers = await learner(page);
  const path = await openLab(page);
  const disk = async () => (await (await page.request.get(`/api/labs/${LAB}/files/content?path=${encodeURIComponent(path)}`, { headers })).json()).content as string;
  let saves = 0;
  await page.route("**/files/content", async (r) => { // the server has the text; its answer is slow
    if (r.request().method() !== "PUT") return r.continue();
    const res = await r.fetch();
    saves++;
    await new Promise((ok) => setTimeout(ok, 4000));
    await r.fulfill({ response: res }).catch(() => {});
  });
  await typeAtEnd(page, "\n# one");
  await expect.poll(() => saves, { timeout: 15_000 }).toBe(1);
  await page.keyboard.type(" two");
  await page.unrouteAll({ behavior: "ignoreErrors" });
  await page.route("**/files/content", (r) => (r.request().method() === "PUT" ? r.abort() : r.continue())); // the last words do not get through while the page closes
  await page.reload();
  await page.unrouteAll({ behavior: "ignoreErrors" });
  await expect.poll(disk, { timeout: 60_000 }).toMatch(/# one two$/);
  await expect(page.locator(".editor-note")).toHaveCount(0);
});

test("a slow answer from the time of a reset does not say that the running machine has stopped", async ({ page }) => {
  await learner(page);
  await openLab(page);
  page.on("dialog", (d) => void d.accept());
  let resetting = false, held = false;
  let release = () => {};
  const done = new Promise<void>((ok) => { release = ok; });
  await page.route("**/workspace/reset", async (r) => {
    resetting = true;
    while (!held) await new Promise((ok) => setTimeout(ok, 100)); // the regular look falls into the reset
    const res = await r.fetch({ timeout: 200_000 });
    await r.fulfill({ response: res });
    setTimeout(release, 1500);
  });
  await page.route("**/workspace/status", async (r) => {
    if (!resetting || held) return r.continue();
    held = true;
    await done;
    await r.fulfill({ json: { status: "stopped", stopped_reason: null, services: [] } });
  });
  await page.getByRole("button", { name: /Machine/ }).click();
  await page.getByRole("menuitem", { name: /Reset/ }).click();
  await done;
  await expect(page.locator(".status-label")).toHaveText("Running", { timeout: 60_000 });
  await page.waitForTimeout(1500);
  await expect(page.locator(".status-label")).toHaveText("Running");
});

test("the page notices when VS Code has started the machine that it could not start itself", async ({ page }) => {
  test.setTimeout(300_000);
  await learner(page, "vscode");
  let away = true;
  await page.route("**/api/labs/*/workspace/start", (r) => (away ? r.abort("internetdisconnected") : r.continue()));
  await page.route("**/api/labs/*/ide", (r) => (away ? r.abort("internetdisconnected") : r.continue()));
  await page.goto("/labs/fastapi-first-api");
  await expect(page.locator(".busy-banner")).toBeVisible({ timeout: 60_000 });
  away = false;
  await expect(page.locator("iframe.ide-frame")).toBeVisible({ timeout: 180_000 });
  await expect(page.locator(".status-label")).toHaveText("Running", { timeout: 60_000 });
  await expect(page.locator(".busy-banner")).toHaveCount(0);
});

test("a Check that never reached LabBox does not sound like a verdict on the code", async ({ page }) => {
  await learner(page);
  await openLab(page);
  let lost = true;
  await page.route("**/check", (r) => (lost ? r.abort("internetdisconnected") : r.continue()));
  await page.locator(".btn-check").click();
  await expect(page.getByText("Check did not run: LabBox could not be reached.")).toBeVisible({ timeout: 30_000 });
  await expect(page.locator(".check-drawer")).toHaveCount(0);
  lost = false;
  await page.locator(".btn-check").click();
  await expect(page.locator(".drawer-title")).toHaveText(/\d+ of \d+ passed|coming up/, { timeout: 60_000 });
});

test("Check, a reload, Check again: the page waits for the one that still runs, and then shows a result", async ({ page }) => {
  await learner(page);
  await openLab(page);
  let busy = 2;
  await page.route("**/check", (r) => (busy-- > 0 ? r.fulfill({ status: 429, json: { detail: "A check is already running" } }) : r.continue()));
  await page.locator(".btn-check").click();
  await page.waitForTimeout(1000);
  await expect(page.locator(".btn-check")).toHaveText(/Checking/);
  await expect(page.locator(".drawer-title")).toHaveText(/\d+ of \d+ passed|coming up/, { timeout: 60_000 });
  await expect(page.getByText("already running")).toHaveCount(0);

  // Another limit has its own words, and they are the server's.
  await page.unrouteAll({ behavior: "ignoreErrors" });
  await page.route("**/check", (r) => r.fulfill({ status: 429, json: { detail: "Too many checks from your network. Wait a minute and try again." } }));
  await page.locator(".btn-check").click();
  await expect(page.getByText("Too many checks from your network. Wait a minute and try again.")).toBeVisible({ timeout: 15_000 });
});

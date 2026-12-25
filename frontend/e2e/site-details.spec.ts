/* What a strict new learner found on the website on 25 December, page by page: a wrong address that said nothing, a
 * certificate with two dates, chapters whose number in the menu was not the one in the lesson, Jarvis's button on top of
 * Continue, a laser pen without a way back, hints with bare backticks. Same file on both designs; no lab machine starts. */
import { expect, test, type Page } from "@playwright/test";
import { skipAddressQuestion } from "./signin";

// One account for the whole file: a run makes no more accounts than it needs.
let token = "";
test.beforeAll(async ({ playwright }) => {
  const api = await playwright.request.newContext({ baseURL: process.env.LABBOX_URL ?? "http://localhost:5173" });
  const r = await api.post("/api/auth/signup", { data: { username: `site${Date.now() % 1_000_000_000}`, password: "secret123" } });
  token = (await r.json()).token;
  await skipAddressQuestion(api, token);
  await api.dispose();
});

async function enter(page: Page) {
  // A task's scene would start the lab machine ahead of time.
  await page.route("**/api/labs/*/workspace/start", (route) => route.fulfill({ status: 503, json: { detail: "Not in this test" } }));
  await page.addInitScript(([t]) => {
    localStorage.setItem("labbox.mode", JSON.stringify("read")); // the lesson only: nothing here needs a machine
    if (!sessionStorage.getItem("seeded")) { localStorage.setItem("labbox.token", t); sessionStorage.setItem("seeded", "1"); }
  }, [token]);
}

/** Jarvis is on for this page, but not to be talked with: a test never opens a real conversation. */
async function jarvisOn(page: Page) {
  await page.route("**/api/jarvis/status", (route) => route.fulfill({ json: { enabled: true, plan: "pro", kind: "pro", reason: "", seconds_left: 600,
    trial_used: false, mode: "tap", note_seen: true, memories: 0, voice_fx: "", engine: "fish" } }));
  await page.route("**/api/jarvis/live/status", async (route) => {
    const real = await (await route.fetch()).json();
    await route.fulfill({ json: { ...real, availability: { available: false, reason: "Not in this test", voice: false } } });
  });
}

const box = async (page: Page, part: string) => (await page.locator(part).first().boundingBox())!;
const overlap = (a: { x: number; y: number; width: number; height: number }, b: typeof a) =>
  a.x < b.x + b.width && b.x < a.x + a.width && a.y < b.y + b.height && b.y < a.y + a.height;

test("a wrong address says so and offers ways on, to a visitor and to a learner", async ({ page }) => {
  await page.goto("/coures/langchain");
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("This page does not exist");
  await expect(page.locator(".info-intro")).toContainText("/coures/langchain");
  await expect(page).toHaveTitle("This page does not exist · LabBox by Telusko");
  await expect(page.getByRole("link", { name: "Home page, with every lab" })).toHaveAttribute("href", "/");
  await page.goto("/contact"); // people type it
  await expect(page).toHaveURL(/\/(support|faq)$/);
  await enter(page);
  await page.goto("/labz");
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("This page does not exist");
  await page.getByRole("main").getByRole("link", { name: "Your labs" }).click();
  await expect(page).toHaveURL(/\/labs$/);
  await expect(page).toHaveTitle("Your labs | LabBox by Telusko"); // and every page has a name in the browser's tab
});

for (const [zone, issued, day, form] of [
  ["America/New_York", "2026-12-24T19:17:00", "25 December 2026", "issueYear=2026&issueMonth=12"], // 00:47 in India, the 24th in New York
  ["Asia/Kolkata", "2026-12-31T20:00:00", "1 January 2027", "issueYear=2027&issueMonth=1"],
]) {
  test(`a certificate has one date, the day in India, for a reader in ${zone}`, async ({ browser, baseURL }) => {
    const context = await browser.newContext({ baseURL, timezoneId: zone });
    const page = await context.newPage();
    const cert = { id: "ABCDEFGH", lab_id: "langchain", lab_title: "LangChain", lab_subtitle: "", track: "ai", name: "Meera Iyer", tasks_passed: 44,
      tasks_total: 54, chapters_total: 27, skills: [], issued_at: issued, issuer: "LabBox by Telusko", hidden: false, name_corrected: false, mine: false };
    await page.route("**/api/certificates/ABCDEFGH", (route) => route.fulfill({ json: cert }));
    await page.route("**/api/verify/ABCDEFGH", (route) => route.fulfill({ json: { ...cert, status: "verified", checked_at: issued } }));
    await page.goto("/certificates/ABCDEFGH");
    await expect(page.locator(".cert-foot strong")).toHaveText(day);
    await expect(page.locator(".cert-stamp")).toContainText(day.slice(-4));
    await expect(page.getByRole("link", { name: "Add to LinkedIn profile" })).toHaveAttribute("href", new RegExp(form));
    await page.goto("/verify/ABCDEFGH");
    await expect(page.locator(".verify-facts")).toContainText(day);
    await context.close();
  });
}

test("a chapter has one number: in the menu, on the map, on the dashboard and in the lesson", async ({ page }) => {
  await enter(page);
  await page.goto("/courses/docker-start-to-ship");
  await expect(page.getByRole("link", { name: /^Start: Chapter 0 →$/ })).toBeVisible();
  await expect(page).toHaveTitle("Docker from zero to ship | LabBox by Telusko"); // two courses in two tabs can be told apart
  await expect(page.locator(".course-facts")).toContainText(/about \d+ h/);
  await expect(page.getByRole("link", { name: "00 Why containers exist, and a first run" })).toBeVisible();
  const last = (await (await page.request.get("/api/labs/docker-start-to-ship/chapters/why-containers", { headers: { Authorization: `Bearer ${token}` } })).json()).steps.length - 1;
  await page.goto(`/labs/docker-start-to-ship?chapter=why-containers&step=${last}`);
  await expect(page.locator(".step-card")).toContainText("Next, chapter 1");
  const menu = page.getByLabel("Chapter", { exact: true });
  await expect(menu.locator("option").first()).toHaveText(/^Ch 0 · /);
  await expect(menu.locator("option").nth(1)).toHaveText(/^Ch 1 · /);
  await page.waitForTimeout(700); // the place is saved a moment after the scene opens
  await page.goto("/labs");
  await expect(page.getByRole("region", { name: "Continue where you left off" })).toContainText("Chapter 0 of 23");
  // Every other course counts from 1.
  await page.goto("/labs/python-basics");
  await expect(menu.locator("option").first()).toHaveText(/^Ch 1 · /);
});

test("the laser pen ends with its own button, and with Stop on a screen without an Esc key", async ({ page }) => {
  await enter(page);
  await page.goto("/labs/python-basics");
  const pen = page.locator(".laser-pen-btn");
  const layer = page.locator(".laser-pen-layer");
  await pen.click();
  await expect(layer).toBeVisible();
  await page.mouse.move(600, 400); // a stroke leaves it on
  await page.mouse.down();
  await page.mouse.move(700, 450, { steps: 4 });
  await page.mouse.up();
  await expect(layer).toBeVisible();
  const at = (await pen.boundingBox())!;
  await page.mouse.click(at.x + at.width / 2, at.y + at.height / 2); // the layer lies over the button
  await expect(layer).toHaveCount(0);
  await expect(pen).toHaveAttribute("aria-pressed", "false");
  await pen.click();
  await page.getByRole("button", { name: /Laser pen on/ }).click();
  await expect(layer).toHaveCount(0);
});

test("a hint shows its code as code, not as backticks", async ({ page }) => {
  await enter(page);
  const steps = (await (await page.request.get("/api/labs/docker-start-to-ship/chapters/why-containers", { headers: { Authorization: `Bearer ${token}` } })).json()).steps as { task: string | null }[];
  await page.route("**/tasks/*/hint", (route) => route.fulfill({ json: { task: "run_board_proto", hints: ["`docker ps` shows <b>what</b> runs; a lone ` stays."], hints_left: 2, xp: 16 } }));
  await page.goto(`/labs/docker-start-to-ship?chapter=why-containers&step=${steps.findIndex((s) => s.task === "run_board_proto")}`);
  await page.locator(".step-card").getByRole("button", { name: /Hint \(/ }).click();
  const hint = page.locator(".hint-list li").first();
  await expect(hint.locator("code")).toHaveText("docker ps");
  await expect(hint).toContainText("shows <b>what</b> runs; a lone ` stays."); // and nothing else is read as markup
});

test("the profile panel fits the window, with Exit in sight, and asks to start a streak", async ({ page }) => {
  await page.setViewportSize({ width: 1366, height: 620 });
  await enter(page);
  await page.goto("/labs/python-basics");
  await page.getByRole("button", { name: /^Profile/ }).click();
  const panel = page.getByRole("dialog", { name: "Profile" });
  await expect(panel.getByRole("button", { name: /^Exit/ })).toBeInViewport({ ratio: 1 });
  await expect(panel).toContainText("to start a streak");
  expect(await page.evaluate(() => document.documentElement.scrollHeight - window.innerHeight)).toBeLessThanOrEqual(0);
  await panel.getByRole("link", { name: "Purchases and invoices" }).scrollIntoViewIfNeeded();
  await expect(panel.getByRole("button", { name: /^Exit/ })).toBeInViewport({ ratio: 1 });
});

test("messages, the certificate note, Jarvis's button and Continue never lie on each other", async ({ page }) => {
  await jarvisOn(page);
  await enter(page);
  for (const [width, height] of [[1440, 900], [1024, 768], [820, 1180]]) {
    await page.setViewportSize({ width, height });
    await page.goto("/labs/python-basics");
    await expect(page.locator(".jl-orb")).toBeVisible({ timeout: 30_000 });
    await expect(page.locator(".footer-actions").getByRole("button", { name: /Continue/ })).toBeVisible();
    // The end of a course brings all of them at once. Drawn into the page: only the places are looked at.
    await page.evaluate(() => {
      document.querySelector(".toasts")!.innerHTML = '<div class="toast toast-info">+220 XP hello.py: Pocket says hello · Lab complete: Python from zero</div>'.repeat(2);
    });
    const places = async () => ({ message: await box(page, ".toasts"), button: await box(page, ".jl-orb") });
    await expect.poll(async () => overlap((await places()).message, await box(page, ".left-footer"))).toBe(false);
    expect(overlap(await box(page, ".jl-orb"), await box(page, ".footer-actions .step-btn >> nth=-1"))).toBe(false);
    let at = await places();
    expect(overlap(at.message, at.button)).toBe(false);
    await page.evaluate(() => {
      document.body.insertAdjacentHTML("beforeend", '<aside class="cert-note"><strong>You finished this lab.</strong><span>Your certificate is waiting: <a href="#">type your name and get it</a></span></aside>');
    });
    at = await places();
    const note = await box(page, ".cert-note");
    for (const [a, b] of [[note, at.message], [note, at.button], [at.message, at.button]]) expect(overlap(a, b)).toBe(false);
  }
});

test("Jarvis's button stays off Continue with the list of scenes open and large text", async ({ page }) => {
  await jarvisOn(page);
  await enter(page);
  await page.addInitScript(() => {
    localStorage.setItem("labbox.mode", JSON.stringify("read"));
    localStorage.setItem("labbox.steps-list", "true");
    localStorage.setItem("labbox.textSize", JSON.stringify({ lesson: 150, tasks: 150, editor: 100, terminal: 100 }));
  });
  for (const [width, height] of [[1024, 768], [1366, 768]]) {
    await page.setViewportSize({ width, height });
    await page.goto("/labs/python-basics?chapter=first-program&step=3");
    await expect(page.locator(".jl-orb")).toBeVisible({ timeout: 30_000 });
    await expect(page.locator(".footer-actions .step-btn").last()).toBeVisible();
    await expect.poll(async () => overlap(await box(page, ".jl-orb"), await box(page, ".footer-actions .step-btn >> nth=-1"))).toBe(false);
  }
});

test.describe("on a phone", () => {
  test.use({ viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true });

  test("Jarvis's button stands above the lesson's bottom bar, and a message covers neither", async ({ page }) => {
    await jarvisOn(page);
    await enter(page);
    const headers = { Authorization: `Bearer ${token}` };
    const steps = (await (await page.request.get("/api/labs/go-basics/chapters/hello-go", { headers })).json()).steps as { type: string; file?: string | null }[];
    await page.goto(`/labs/go-basics?chapter=hello-go&step=${steps.findIndex((s) => s.type === "predict")}`);
    const next = page.locator(".footer-actions").getByRole("button", { name: /Continue/ });
    await expect(next).toBeVisible();
    await expect(page.locator(".jl-orb")).toBeVisible({ timeout: 30_000 });
    await expect.poll(async () => overlap(await box(page, ".jl-orb"), await box(page, ".left-footer"))).toBe(false);
    // Answered right at the first try: the message lay on Continue for five seconds.
    await page.route("**/predict", (route) => route.fulfill({ json: { wrong: [], solved: true, answer: 0, explain: "", xp_awarded: [{ kind: "predict", amount: 10, label: "Right first time" }] } }));
    await page.locator(".predict-option").first().tap();
    await expect(page.locator(".toast")).toContainText("+10 XP");
    expect(overlap(await box(page, ".toast"), await box(page, ".left-footer"))).toBe(false);
    expect(overlap(await box(page, ".toast"), await box(page, ".jl-orb"))).toBe(false);
    const at = (await next.boundingBox())!;
    await page.touchscreen.tap(at.x + at.width - 8, at.y + at.height / 2); // the right end, where the button lay
    await expect(page.locator(".jl-card")).toHaveCount(0);
    await expect(page.locator(".step-count")).toContainText(`Scene ${steps.findIndex((s) => s.type === "predict") + 2} of`);
    // Under a file: read only, and no word of an Action mode that a phone does not have.
    await page.goto(`/labs/go-basics?chapter=hello-go&step=${steps.findIndex((s) => s.file)}`);
    await expect(page.locator(".read-code-note")).toHaveText("read only");
  });
});

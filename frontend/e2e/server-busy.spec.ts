/* Server busy (owner, 2 December): when the server is short of memory, a new machine does not start; the lab page
 * says so calmly, with Try again, instead of an error toast. The 503 is faked here: the check itself is tested in the
 * backend (tests/test_limits.py), and this laptop's real memory must not decide a browser test.
 * And no answer at all (a lost connection, a server that starts again after a release): on the lab page and on the others. */
import { expect, test } from "@playwright/test";

test("a busy server: the lab page says so and Try again starts the machine", async ({ page }) => {
  await page.addInitScript(() => localStorage.setItem("labbox.editor", JSON.stringify("classic")));
  let busy = true;
  await page.route("**/api/labs/python-basics/workspace/start", (route) => busy
    ? route.fulfill({ status: 503, contentType: "application/json", headers: { "Retry-After": "60" },
        body: JSON.stringify({ detail: "All lab machines are busy right now. Try again in a minute; your files are safe." }) })
    : route.continue());
  const r = await page.request.post("/api/auth/signup", { data: { username: `busy${Date.now() % 1_000_000_000}`, password: "secret123" } });
  const { token } = await r.json();
  await page.goto("/");
  await page.evaluate((t) => localStorage.setItem("labbox.token", t), token);
  await page.goto("/labs/python-basics");
  const banner = page.locator(".busy-banner");
  await expect(banner).toContainText("All lab machines are busy right now", { timeout: 30_000 });
  await expect(page.getByText("Could not start your machine")).toHaveCount(0);
  busy = false;
  await banner.getByRole("button", { name: "Try again" }).click();
  await expect(banner).toHaveCount(0);
  await expect(page.locator(".tab.active")).toContainText("hello.py", { timeout: 60_000 });
});

test("no network when the machine starts: asked again by itself, and after that the page says so with Try again", async ({ page }) => {
  await page.addInitScript(() => localStorage.setItem("labbox.editor", JSON.stringify("classic")));
  let lost = 2; // so many requests find no network
  await page.route("**/api/labs/python-basics/workspace/start", (route) => (lost-- > 0 ? route.abort("internetdisconnected") : route.continue()));
  const r = await page.request.post("/api/auth/signup", { data: { username: `lost${Date.now() % 1_000_000_000}`, password: "secret123" } });
  const { token } = await r.json();
  await page.goto("/");
  await page.evaluate((t) => localStorage.setItem("labbox.token", t), token);
  await page.goto("/labs/python-basics"); // a blink of the connection: the learner notices nothing
  await expect(page.locator(".tab.active")).toContainText("hello.py", { timeout: 60_000 });
  await expect(page.locator(".busy-banner")).toHaveCount(0);

  lost = 1000; // a longer loss
  await page.reload();
  const banner = page.locator(".busy-banner");
  await expect(banner).toContainText("LabBox could not be reached", { timeout: 30_000 });
  lost = 0;
  await banner.getByRole("button", { name: "Try again" }).click();
  await expect(banner).toHaveCount(0);
  await expect(page.locator(".tab.active")).toContainText("hello.py", { timeout: 60_000 });
});

test("no network when a chapter prepares itself: asked again by itself, and after that the page says so with Try again", async ({ page }) => {
  await page.addInitScript(() => localStorage.setItem("labbox.editor", JSON.stringify("classic")));
  let lost = 2;
  await page.route("**/api/labs/git-without-fear/chapters/*/setup", (route) => (lost-- > 0 ? route.abort("internetdisconnected") : route.continue()));
  const r = await page.request.post("/api/auth/signup", { data: { username: `prep${Date.now() % 1_000_000_000}`, password: "secret123" } });
  const { token } = await r.json();
  await page.goto("/");
  await page.evaluate((t) => localStorage.setItem("labbox.token", t), token);
  const ready = page.locator(".toast").filter({ hasText: "This chapter's machine is ready" });
  await page.goto("/labs/git-without-fear"); // a blink of the connection: the practice repository is built all the same
  await expect(ready.first()).toBeVisible({ timeout: 90_000 });
  await expect(page.locator(".busy-banner")).toHaveCount(0);

  lost = 1000; // a longer loss
  await page.locator("#chapter-select").selectOption("history");
  const banner = page.locator(".busy-banner");
  await expect(banner).toContainText("This chapter is not ready on your machine: LabBox could not be reached", { timeout: 30_000 });
  await expect(ready).toHaveCount(0, { timeout: 15_000 });
  lost = 0;
  await banner.getByRole("button", { name: "Try again" }).click();
  await expect(ready.first()).toBeVisible({ timeout: 90_000 });
  await expect(banner).toHaveCount(0);
});

test("no network when a lesson loads: asked again by itself, and after that the page says so and goes on asking", async ({ page }) => {
  let lost = 0; // so many requests find no network
  const cut = (url: string) => page.route(url, (route) => (route.request().method() === "GET" && lost-- > 0 ? route.abort("internetdisconnected") : route.continue()));
  await cut("**/api/labs/python-basics");
  await cut("**/api/labs/python-basics/chapters/*");
  const r = await page.request.post("/api/auth/signup", { data: { username: `less${Date.now() % 1_000_000_000}`, password: "secret123" } });
  const { token } = await r.json();
  await page.goto("/");
  await page.evaluate((t) => { localStorage.setItem("labbox.token", t); localStorage.setItem("labbox.mode", JSON.stringify("read")); }, token);
  const title = page.locator("#step-title"), banner = page.locator(".busy-banner");
  lost = 2;
  await page.goto("/labs/python-basics"); // a blink of the connection: the learner notices nothing
  await expect(title).not.toBeEmpty({ timeout: 30_000 });
  await expect(banner).toHaveCount(0);

  lost = 1000; // a longer loss, in the middle of the lab
  await page.locator("#chapter-select").selectOption("04-loops");
  await expect(banner).toContainText("The lesson did not arrive: LabBox could not be reached", { timeout: 30_000 });
  lost = 0; // the network is back: the lesson comes without a click
  await expect(title).not.toBeEmpty({ timeout: 15_000 });
  await expect(banner).toHaveCount(0);

  lost = 1000; // and only the lab's own details, while the page opens
  await page.reload();
  await expect(banner).toContainText("The lesson did not arrive: LabBox could not be reached", { timeout: 30_000 });
  lost = 0;
  await banner.getByRole("button", { name: "Try again" }).click();
  await expect(title).not.toBeEmpty({ timeout: 15_000 });
  await expect(banner).toHaveCount(0);

  // The server starts again after a release while the page opens: every answer is a 502, "who am I" too. Nobody is signed out by
  // that: the page waits, and the lesson comes without a click.
  let away = true;
  await page.route("**/api/**", (route) => (away ? route.fulfill({ status: 502, contentType: "text/html", body: "<h1>502 Bad Gateway</h1>" }) : route.fallback()));
  await page.reload();
  await expect(page.getByText("LabBox cannot be reached right now. This page tries again every few seconds.")).toBeVisible({ timeout: 15_000 });
  await expect(page).toHaveURL(/\/labs\/python-basics/);
  away = false;
  await expect(title).not.toBeEmpty({ timeout: 20_000 });
  await expect(page).toHaveURL(/\/labs\/python-basics/);
});

test("the other pages without an answer: they say so, come by themselves, and never call it 'none yet'", async ({ page }) => {
  test.setTimeout(120_000);
  const r = await page.request.post("/api/auth/signup", { data: { username: `away${Date.now() % 1_000_000_000}`, password: "secret123" } });
  const { token } = await r.json();
  await page.goto("/");
  await page.evaluate((t) => localStorage.setItem("labbox.token", t), token);
  let away = false;
  await page.route("**/api/**", (route) => (away && !route.request().url().endsWith("/api/me") ? route.abort("internetdisconnected") : route.continue()));
  const notes = page.locator(".lost-note"), main = page.locator("body");
  const PAGES: { path: string; lost: string[]; never: string; then: string }[] = [
    { path: "/labs", lost: ["Your labs did not arrive: LabBox could not be reached."], never: "Loading...", then: "Python from zero" },
    { path: "/courses/python-basics", lost: ["This course did not arrive: LabBox could not be reached."], never: "Chapter 1", then: "Skill map" },
    { path: "/certificates", lost: ["Your certificates did not arrive: LabBox could not be reached."], never: "None yet", then: "None yet" },
    { path: "/certificates/ABCDEFGH", lost: ["This certificate did not arrive: LabBox could not be reached."], never: "is not available", then: "This certificate is not available" },
    { path: "/leaderboard?tab=teams", lost: ["Your team did not arrive: LabBox could not be reached.", "This board did not arrive: LabBox could not be reached."], never: "not in a team", then: "You are not in a team" },
    { path: "/leaderboard?tab=league", lost: ["Your league did not arrive: LabBox could not be reached."], never: "Loading your league", then: "Hello World league" },
  ];
  for (const [i, p] of PAGES.entries()) {
    away = true;
    await page.goto(p.path);
    await expect(notes, p.path).toContainText(p.lost, { timeout: 15_000 });
    await expect(main, p.path).not.toContainText(p.never);
    if (!i) { // a message of the page (the daily drill did not come either): red, and read out by a screen reader
      const message = page.locator(".toasts[aria-live=polite] .toast-error[role=alert]");
      await expect(message.first()).toContainText("Cannot reach the server");
      const danger = await page.evaluate(() => { const e = document.createElement("i"); e.style.color = "var(--danger)"; document.body.append(e); const c = getComputedStyle(e).color; e.remove(); return c; });
      await expect(message.first()).toHaveCSS("border-top-color", danger);
    }
    away = false;
    if (i % 2) await notes.first().getByRole("button", { name: "Try again" }).click(); // the others come without a click
    await expect(main, p.path).toContainText(p.then, { timeout: 15_000 });
    await expect(notes, p.path).toHaveCount(0, { timeout: 15_000 });
  }
});

test("chapters that are only skipped past do not prepare themselves", async ({ page }) => {
  const asked: string[] = [];
  await page.route("**/api/labs/git-without-fear/chapters/*/setup", (route) => { asked.push(route.request().url().split("/").at(-2)!); return route.continue(); });
  const r = await page.request.post("/api/auth/signup", { data: { username: `skip${Date.now() % 1_000_000_000}`, password: "secret123" } });
  const { token } = await r.json();
  await page.goto("/");
  await page.evaluate((t) => localStorage.setItem("labbox.token", t), token);
  await page.goto("/labs/git-without-fear");
  await expect(page.locator(".status-label")).toHaveText("Running", { timeout: 90_000 });
  await expect.poll(() => asked.length, { timeout: 30_000 }).toBe(1);
  const ids = await page.locator("#chapter-select option").evaluateAll((os) => os.map((o) => (o as HTMLOptionElement).value));
  for (const id of ids.slice(1, 6)) await page.locator("#chapter-select").selectOption(id);
  await expect.poll(() => asked.length, { timeout: 10_000 }).toBeGreaterThan(1);
  await page.waitForTimeout(1500);
  expect(asked).toEqual([ids[0], ids[5]]);
});

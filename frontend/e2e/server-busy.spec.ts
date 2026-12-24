/* Server busy (owner, 2 December): when the server is short of memory, a new machine does not start; the lab page
 * says so calmly, with Try again, instead of an error toast. The 503 is faked here: the check itself is tested in the
 * backend (tests/test_limits.py), and this laptop's real memory must not decide a browser test. */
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

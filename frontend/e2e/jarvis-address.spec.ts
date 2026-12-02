/* Jarvis asks "Sir or Ma'am?" once (owner, 2 December: "only once"). The card sits beside his orb; any answer, or
 * Not now, and it never shows again. Jarvis is switched on for the page and his availability is turned off, so the test
 * never opens a real (paid) conversation; the answers go to the real backend. */
import { expect, test, type Page } from "@playwright/test";

async function jarvisOnButUnavailable(page: Page) {
  await page.route("**/api/jarvis/status", (route) => route.fulfill({ json: {
    enabled: true, plan: "pro", kind: "pro", reason: "", seconds_left: 600, trial_used: false, mode: "tap", note_seen: true,
    memories: 0, voice_fx: "", engine: "fish" } }));
  await page.route("**/api/jarvis/live/status", async (route) => {
    const real = await (await route.fetch()).json();
    await route.fulfill({ json: { ...real, availability: { available: false, reason: "Not in this test", voice: false } } });
  });
}

async function signIn(page: Page, prefix: string): Promise<string> {
  const r = await page.request.post("/api/auth/signup", { data: { username: `${prefix}${Date.now() % 1_000_000_000}`, password: "secret123" } });
  const { token } = await r.json();
  await page.goto("/");
  await page.evaluate((t) => localStorage.setItem("labbox.token", t), token);
  return token;
}

test.beforeEach(async ({ page }) => jarvisOnButUnavailable(page));
test.afterEach(async ({ page }) => page.unrouteAll({ behavior: "ignoreErrors" }));

const prefs = async (page: Page, token: string) =>
  (await page.request.get("/api/jarvis/live/preferences", { headers: { Authorization: `Bearer ${token}` } })).json();

test("Jarvis asks how to address a new learner once, and keeps the answer", async ({ page }) => {
  const token = await signIn(page, "jaddr");
  await page.goto("/labs");
  const card = page.getByRole("dialog", { name: "How should Jarvis address you?" });
  await expect(card).toBeVisible({ timeout: 30_000 });
  await card.getByRole("button", { name: "Ma'am", exact: true }).click();
  await expect(card).toHaveCount(0);
  expect(await prefs(page, token)).toMatchObject({ address: "Ma'am", address_asked: true });
  await page.reload();
  await expect(page.locator(".jl-orb")).toBeVisible({ timeout: 30_000 });
  await expect(card).toHaveCount(0);
});

test("Not now keeps Sir and is never asked again; a first name can be typed", async ({ page }) => {
  let token = await signIn(page, "jaddn");
  await page.goto("/labs");
  const card = page.getByRole("dialog", { name: "How should Jarvis address you?" });
  await card.getByRole("button", { name: "Not now" }).click({ timeout: 30_000 });
  await expect(card).toHaveCount(0);
  expect(await prefs(page, token)).toMatchObject({ address: null, address_asked: true });
  await page.reload();
  await expect(page.locator(".jl-orb")).toBeVisible({ timeout: 30_000 });
  await expect(card).toHaveCount(0);

  await page.evaluate(() => localStorage.removeItem("labbox.token"));
  token = await signIn(page, "jaddm");
  await page.goto("/labs");
  await card.getByRole("button", { name: "My first name" }).click({ timeout: 30_000 });
  await card.getByLabel("Your first name").fill("Meera");
  await card.getByRole("button", { name: "Save" }).click();
  await expect(card).toHaveCount(0);
  expect(await prefs(page, token)).toMatchObject({ address: "Meera", address_asked: true });
});

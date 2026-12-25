/* Leaderboard release 2 (owner, 6 December): the My league tab, the dashboard's league card and the activity ticker. */
import { expect, test } from "@playwright/test";
import { loginToken, signIn, skipAddressQuestion } from "./signin";

test("a learner with XP this week sees their league, their place and the card on the dashboard", async ({ page, request }) => {
  const username = `lg_${Date.now() % 1e9}`; // not shaped like a test account: leagues leave those out
  await signIn(page, username, { first: true });
  const token = await loginToken(page);
  await skipAddressQuestion(request, token);
  const auth = { Authorization: `Bearer ${token}` };
  await request.post("/api/onboarding/skip", { headers: auth });
  await request.put("/api/jarvis/settings", { headers: auth, data: { mode: "off" } });

  // Before any XP: in Hello World, not in a group yet.
  await page.goto("/leaderboard?tab=league");
  await expect(page.getByRole("tab", { name: "My league" })).toHaveAttribute("aria-selected", "true");
  await expect(page.locator(".lg-ladder li.on")).toHaveText("Hello World");
  await expect(page.locator(".lb-empty")).toContainText("join a group of up to 30");

  // 10 XP from a "Guess first" question: now in a group.
  const outline = await (await request.get("/api/labs/python-basics/chapters/01-functions/outline", { headers: auth })).json();
  const step = outline.steps.findIndex((s: { type: string }) => s.type === "predict");
  expect((await (await request.post("/api/labs/python-basics/chapters/01-functions/predict", { headers: auth, data: { step, choice: 2 } })).json()).solved).toBe(true);
  await page.reload();
  await expect(page.locator(".lg-table tr.lb-me")).toContainText("You (name hidden)");
  await expect(page.locator(".lg-head")).toContainText("Hello World league");
  await expect(page.locator(".lg-head")).toContainText("ends in");

  await page.goto("/labs");
  const card = page.locator(".lg-card");
  await expect(card).toContainText("Hello World");
  await expect(card).toContainText("this week");
  await card.click();
  await expect(page).toHaveURL(/\/leaderboard\?tab=league$/);
});

test("one refresh that finds no server leaves the league on the page", async ({ page, request }) => {
  await page.clock.install(); // the page refreshes the league every 30 seconds: the test turns the clock forward
  await signIn(page, `lgr${Date.now() % 1e9}`, { first: true });
  await skipAddressQuestion(request, await loginToken(page));
  let away = false, lost = 0, good = 0;
  await page.route("**/api/league/me", (r) => { if (away) { lost += 1; return r.abort("internetdisconnected"); } good += 1; return r.continue(); });
  await page.goto("/leaderboard?tab=league");
  await expect(page.locator(".lg-view")).toBeVisible();
  away = true;
  await page.clock.fastForward(31_000);
  await expect.poll(() => lost).toBe(3); // asked three times, and then given up until the next refresh
  await page.waitForTimeout(500);
  await expect(page.locator(".lg-view")).toBeVisible();
  await expect(page.locator(".lost-note")).toHaveCount(0);
  away = false;
  good = 0;
  await page.clock.fastForward(31_000);
  await expect.poll(() => good).toBeGreaterThan(0);
  await expect(page.locator(".lg-view")).toBeVisible();
});

test("the ticker shows recent milestones and stays out of the way when there are none", async ({ page }) => {
  await signIn(page, `lgt_${Date.now() % 1e9}`, { first: true });
  await page.route("**/api/activity/feed", (r) => r.fulfill({ json: [
    { kind: "lab", text: "Priya finished RAG and vector databases", at: "2026-12-06T10:00:00" },
    { kind: "league", text: "Arjun moved up to Compiler", at: "2026-12-06T09:00:00" },
  ] }));
  await page.goto("/labs");
  await expect(page.locator(".tk")).toContainText("Priya finished RAG and vector databases");
  await expect(page.locator(".tk")).toContainText("Arjun moved up to Compiler");

  await page.unroute("**/api/activity/feed");
  await page.route("**/api/activity/feed", (r) => r.fulfill({ json: [] }));
  await page.reload();
  await expect(page.locator(".lg-card")).toBeVisible();
  await expect(page.locator(".tk")).toHaveCount(0);
});

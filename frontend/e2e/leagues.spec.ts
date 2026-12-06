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

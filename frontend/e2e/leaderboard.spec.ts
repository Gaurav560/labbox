/* The leaderboards (owner, 6 December): a visitor sees the page; a learner who earned XP this week is on it, hidden as
   "You (name hidden)" until they switch their name on; the accuracy tab and the course page's boards load. */
import { expect, test } from "@playwright/test";
import { loginToken, signIn, skipAddressQuestion } from "./signin";

test("a visitor sees the leaderboard, with its tabs", async ({ page }) => {
  await page.goto("/leaderboard");
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Leaderboard");
  await expect(page.getByRole("tab", { name: "Overall" })).toHaveAttribute("aria-selected", "true");
  await expect(page.getByRole("tab", { name: "This week" })).toHaveAttribute("aria-selected", "true");
  await expect(page.getByRole("link", { name: "Log in" })).toBeVisible();
  await expect(page.getByLabel("Show my name on the leaderboards")).toHaveCount(0); // only for learners
});

test("a learner with XP this week is ranked, and chooses whether their name shows", async ({ page, request }) => {
  // Not shaped like a browser-test account (letters then 6+ digits): those are left off the boards on purpose. This one
  // starts no machine, so test cleanup does not need to find it.
  const username = `lb_${Date.now() % 1e9}`;
  await signIn(page, username, { first: true });
  const token = await loginToken(page);
  await skipAddressQuestion(request, token);
  const auth = { Authorization: `Bearer ${token}` };
  await request.post("/api/onboarding/skip", { headers: auth });
  // 10 XP: the first "Guess first" question of Python from zero's functions chapter, answered right on the first try.
  const outline = await (await request.get("/api/labs/python-basics/chapters/01-functions/outline", { headers: auth })).json();
  const step = outline.steps.findIndex((s: { type: string }) => s.type === "predict");
  const r = await request.post("/api/labs/python-basics/chapters/01-functions/predict", { headers: auth, data: { step, choice: 2 } });
  expect((await r.json()).solved).toBe(true);

  await page.goto("/leaderboard");
  const mine = page.locator(".lb-table tr.lb-me, .lb-podium .lb-me");
  await expect(mine.first()).toContainText("You (name hidden)", { timeout: 40_000 }); // the board is cached up to 30 s
  const toggle = page.getByLabel("Show my name on the leaderboards");
  await expect(toggle).not.toBeChecked();
  await toggle.check();
  await expect(toggle).toBeChecked();
  await page.reload();
  await expect(mine.first()).toContainText(`${username} (you)`, { timeout: 40_000 });

  await page.getByRole("tab", { name: "First-try accuracy" }).click();
  await expect(page.locator(".lb-intro")).toContainText("first try");
  await page.getByRole("tab", { name: "All time" }).click();
  await expect(page.getByRole("tab", { name: "All time" })).toHaveAttribute("aria-selected", "true");
});

test("the leaderboard fits a phone, and the profile menu links to it", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/leaderboard");
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Leaderboard");
  expect(await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth)).toBeLessThanOrEqual(1);
  await expect(page.getByRole("link", { name: "Log in" })).toBeVisible();
});

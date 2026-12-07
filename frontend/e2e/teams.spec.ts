/* Leaderboard release 3 (owner, 6 December): teams by invite code, the tracks board, the season line. */
import { expect, test } from "@playwright/test";
import { loginToken, signIn, skipAddressQuestion } from "./signin";

test("a learner makes a team, a friend joins with its code, and both see it", async ({ page, request }) => {
  await signIn(page, `tm_${Date.now() % 1e9}`, { first: true });
  await skipAddressQuestion(request, await loginToken(page));
  await page.goto("/leaderboard?tab=teams");
  await expect(page.getByRole("tab", { name: "Teams" })).toHaveAttribute("aria-selected", "true");
  await page.getByPlaceholder("Team name, e.g. Infosys Pune batch").fill("Pune night batch");
  await page.getByRole("button", { name: "Make a team" }).click();
  const code = (await page.locator(".tm-code").textContent())?.trim() ?? "";
  expect(code).toMatch(/^[A-Z2-9]{8}$/);

  // A friend joins with the code (through the API, as a second account).
  const friend = await request.post("/api/auth/signup", { data: { username: `tmf_${Date.now() % 1e9}`, password: "secret123" } });
  const ft = (await friend.json()).token as string;
  expect((await request.post("/api/teams/join", { headers: { Authorization: `Bearer ${ft}` }, data: { code } })).ok()).toBeTruthy();
  await page.reload();
  await expect(page.locator(".tm-members li")).toHaveCount(2);
  await page.getByRole("button", { name: "Leave the team" }).click();
  await expect(page.getByRole("button", { name: "Make a team" })).toBeVisible();

  await page.getByRole("tab", { name: "Tracks" }).click();
  await expect(page.locator(".lb-intro")).toContainText("track they learned most in");
  await page.getByRole("tab", { name: "My league" }).click();
  await expect(page.locator(".lg-season")).toContainText("Season 1 (Dec 2026 to Feb 2027)");
});

test("visitors see the teams and tracks boards but no team panel", async ({ page }) => {
  await page.goto("/leaderboard?tab=teams");
  await expect(page.getByRole("tab", { name: "Teams" })).toHaveAttribute("aria-selected", "true");
  await expect(page.locator(".tm-panel")).toHaveCount(0);
  await expect(page.getByRole("tab", { name: "My league" })).toHaveCount(0);
});

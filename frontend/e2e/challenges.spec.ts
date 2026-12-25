/* Challenges (owner, 6 December): the page shows today's and this week's challenge; one opens on a real machine, a
   correct solution passes Check, and the page then shows it solved, with the solver on its board. */
import { expect, test } from "@playwright/test";
import { loginToken, signIn, skipAddressQuestion } from "./signin";

const SOLUTION = `def squeeze(text: str) -> str:
    out, i = [], 0
    while i < len(text):
        j = i
        while j < len(text) and text[j] == text[i]:
            j += 1
        out.append(f"{text[i]}{j - i}")
        i = j
    return "".join(out)
`;

test("a challenge: open it, solve it on a real machine, see it on the board", async ({ page, request }) => {
  test.setTimeout(180_000);
  const name = `ch_${Date.now() % 1e9}`; // not shaped like a test account: boards leave those out
  await signIn(page, name, { first: true });
  const token = await loginToken(page);
  await skipAddressQuestion(request, token);
  const auth = { Authorization: `Bearer ${token}` };
  await request.post("/api/onboarding/skip", { headers: auth });
  await request.put("/api/jarvis/settings", { headers: auth, data: { mode: "off" } });

  await page.goto("/challenges");
  await expect(page.getByRole("region", { name: "Today's challenge" })).toBeVisible();
  await expect(page.getByRole("region", { name: "This week's challenge" })).toBeVisible();
  await expect(page.locator(".ch-archive li")).toHaveCount(26); // 20 daily and 6 weekly since 9 December

  await page.goto("/labs/challenges?chapter=d01-run-length");
  await expect(page.locator(".status-label")).toHaveText("Running", { timeout: 90_000 });
  // Not solved yet: the message shows the call as code, not with its backticks (25 December).
  await page.locator(".step-dots button").last().click();
  await page.locator(".footer-actions").getByRole("button", { name: "Check" }).click();
  await expect(page.locator(".drawer-title")).toContainText("0 of 1 passed", { timeout: 60_000 });
  await expect(page.locator(".check-drawer .res-message").first()).not.toContainText("`");
  await expect(page.locator(".check-drawer .res-message code").first()).toContainText("squeeze(");
  const w = await request.put("/api/labs/challenges/files/content", { headers: auth, data: { path: "d01-run-length/squeeze.py", content: SOLUTION } });
  expect(w.ok()).toBeTruthy();
  await page.locator(".footer-actions").getByRole("button", { name: "Check" }).click();
  await expect(page.locator(".drawer-title")).toContainText("1 of 1 passed", { timeout: 60_000 });

  // From the results back to the challenges and their board; the lesson's own "Next chapter" is another day's challenge.
  await page.locator(".check-drawer").getByRole("link", { name: /^(See the board|All challenges)$/ }).click();
  await expect(page).toHaveURL(/\/challenges$/);
  const done = page.locator(".ch-archive li", { hasText: "Squeeze a telemetry line" });
  await expect(done.locator(".ch-done")).toBeVisible();
  // The clock ran from the first opening, so the solve is timed (today's daily is this one until 8 December).
  const today = await (await request.get("/api/challenges", { headers: auth })).json();
  if (today.daily.chapter_id === "d01-run-length") expect(today.daily.my_solve?.seconds).toBeGreaterThanOrEqual(0);
});

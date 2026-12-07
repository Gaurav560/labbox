/* Live quiz battles (owner, 6 December): a host makes a room, a friend joins with the code, both see the same question,
   the answer is revealed with the scores. One question is played (each lasts 15 seconds). */
import { expect, test } from "@playwright/test";
import { loginToken, signIn, skipAddressQuestion } from "./signin";

test("a private battle: the code, a friend joins, the same question for both, the reveal", async ({ page, request }) => {
  test.setTimeout(120_000);
  await signIn(page, `qz${Date.now() % 1e9}`, { first: true });
  await skipAddressQuestion(request, await loginToken(page));
  await page.goto("/quiz");
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Quiz battles");
  await page.getByLabel("Your name in the battle").fill("Host Asha");
  await page.getByRole("button", { name: "Make a room for friends" }).click();
  await expect(page).toHaveURL(/\/quiz\/[A-Z2-9]{6}$/);
  const code = page.url().split("/").pop() as string;
  await expect(page.locator(".qz-wait")).toContainText("Share the code");

  const friend = await request.post("/api/auth/signup", { data: { username: `qzf${Date.now() % 1e9}`, password: "secret123" } });
  const auth = { Authorization: `Bearer ${(await friend.json()).token}` };
  expect((await request.post(`/api/quiz/rooms/${code}/join`, { headers: auth, data: { nickname: "Friend Ravi" } })).ok()).toBeTruthy();
  await expect(page.locator(".qz-scores li")).toHaveCount(2);

  await page.getByRole("button", { name: "Start the battle" }).click();
  await expect(page.locator(".qz-play")).toContainText("Question 1 of 10", { timeout: 10_000 });
  const mine = await (await request.get(`/api/quiz/rooms/${code}`, { headers: auth })).json();
  expect(mine.phase).toBe("question"); // the friend sees the same question at the same moment
  expect(mine.question.text).toBeTruthy();
  await page.locator(".qz-options .predict-option").first().click();
  await expect(page.locator(".qz-reveal")).toBeVisible({ timeout: 20_000 });
  await expect(page.locator(".qz-options .is-right")).toHaveCount(1);
  await expect(page.locator(".qz-scores")).toContainText("Friend Ravi");
});

test("quick match waits for a second player", async ({ page, request }) => {
  await signIn(page, `qq${Date.now() % 1e9}`, { first: true });
  await skipAddressQuestion(request, await loginToken(page));
  await page.goto("/quiz");
  await page.getByLabel("Topic").selectOption("ai");
  await page.getByRole("button", { name: "Quick match" }).click();
  await expect(page).toHaveURL(/\/quiz\/[A-Z2-9]{6}$/);
  await expect(page.locator(".qz-wait")).toContainText(/Waiting for a second player|Starting in/);
});

test("a visitor sees the quiz lobby and the challenges, and logs in to play", async ({ page }) => {
  await page.goto("/quiz");
  await expect(page.getByRole("heading", { name: "Quiz battles" })).toBeVisible();
  await expect(page.getByLabel("Topic").locator("option").first()).toBeAttached(); // the topics load without a login
  await expect(page.getByRole("button", { name: "Quick match" })).toHaveCount(0);
  await expect(page.getByRole("link", { name: "Log in to play" })).toHaveAttribute("href", "/login?next=%2Fquiz");
  await page.goto("/quiz/ABC123"); // a room still needs a login, and the login comes back to it
  await expect(page).toHaveURL(/\/login\?next=%2Fquiz%2FABC123$/);
  await page.goto("/challenges");
  await expect(page.getByRole("region", { name: "Today's challenge" })).toBeVisible();
  await expect(page.getByRole("region", { name: "Today's challenge" }).getByRole("link", { name: "Start the challenge" }))
    .toHaveAttribute("href", /^\/login\?next=/);
});

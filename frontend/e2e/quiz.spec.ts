/* Live quiz battles (owner, 6 December): a host makes a room, a friend comes in by the invite link, both see the same question,
   the answer is revealed with the scores; a lost answer and a short loss of the connection do not end the battle. One question
   is played to its end (each lasts 20 seconds, and its answer is shown for 8). */
import { expect, test } from "@playwright/test";
import { loginToken, signIn, skipAddressQuestion } from "./signin";

test("a private battle: the invite link lets a friend in, the same question for both, a lost answer, a short loss, the reveal", async ({ page, request, browser }) => {
  test.setTimeout(120_000);
  await signIn(page, `qz${Date.now() % 1e9}`, { first: true });
  await skipAddressQuestion(request, await loginToken(page));
  await page.goto("/quiz");
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Quiz battles");
  await page.getByLabel("Your name in the battle").fill("Host Asha");
  await page.getByRole("button", { name: "Make a room for friends" }).click();
  await expect(page).toHaveURL(/\/quiz\/[A-Z2-9]{6}$/);
  const link = page.url();
  await expect(page.locator(".qz-wait")).toContainText("Share the code");
  await expect(page.getByRole("button", { name: "Copy the invite link" })).toBeVisible();

  const theirs = await browser.newContext({ baseURL: new URL(link).origin });
  const friend = await theirs.newPage();
  try {
    await signIn(friend, `qzf${Date.now() % 1e9}`, { first: true });
    await skipAddressQuestion(theirs.request, await loginToken(friend));
    await friend.goto(link); // all that a friend does
    await expect(friend.locator(".qz-wait")).toContainText("The host starts the battle");
    await expect(page.locator(".qz-scores li")).toHaveCount(2);

    // Every answer of the friend gets lost on its way.
    let lost = true;
    await friend.route("**/answer", (r) => (lost ? r.abort("internetdisconnected") : r.continue()));
    await page.getByRole("button", { name: "Start the battle" }).click();
    await expect(page.locator(".qz-play")).toContainText("Question 1 of 10", { timeout: 10_000 });
    await expect(friend.locator(".qz-play")).toContainText("Question 1 of 10");
    expect(await friend.locator(".qz-question").innerText()).toBe(await page.locator(".qz-question").innerText()); // the same question at the same moment
    await page.locator(".qz-options .predict-option").first().click();
    await friend.locator(".qz-options .predict-option").first().click();
    await expect(friend.locator(".qz-play")).toContainText("Your answer did not reach LabBox. Choose again.");
    await expect(friend.locator(".qz-options .predict-option").first()).toBeEnabled();
    await friend.locator(".qz-options .predict-option").last().click(); // and this one gets lost too

    await expect(page.locator(".qz-reveal")).toContainText(/Right!|Not this time\./, { timeout: 30_000 });
    await expect(page.locator(".qz-options .is-right")).toHaveCount(1);
    await expect(friend.locator(".qz-reveal")).toContainText("Your answer did not arrive in time."); // and never "Right!"

    // Four seconds without a connection: the battle stays on the friend's page, and goes on by itself.
    let away = true;
    await friend.route("**/api/quiz/**", (r) => (away ? r.abort("internetdisconnected") : r.fallback()));
    await expect(friend.locator(".qz-away")).toContainText("LabBox cannot be reached right now");
    await expect(friend.locator(".qz-scores li")).toHaveCount(2);
    lost = away = false;
    await expect(friend.locator(".qz-play")).toContainText("Question 2 of 10", { timeout: 20_000 });
    await expect(friend.locator(".qz-away")).toHaveCount(0);
    await friend.locator(".qz-options .predict-option").first().click();
    const state = `/api/quiz/rooms/${link.split("/").pop()}`;
    await expect.poll(async () => (await (await theirs.request.get(state)).json()).my_choice).toBe(0); // this one arrived
  } finally {
    await theirs.close();
  }
});

test("quick match with nobody there: after 20 seconds it says so, and the learner plays alone", async ({ page, request }) => {
  await signIn(page, `qq${Date.now() % 1e9}`, { first: true });
  await skipAddressQuestion(request, await loginToken(page));
  await page.goto("/quiz");
  // Any course, so that nobody else waits in it (an open quick match is joined for ten minutes).
  await expect(page.getByLabel("Topic").locator("optgroup option").first()).toBeAttached(); // the list comes a moment after the page
  const courses = await page.getByLabel("Topic").locator("optgroup option").evaluateAll((os) => os.map((o) => (o as HTMLOptionElement).value));
  await page.getByLabel("Topic").selectOption(courses[Math.floor(Math.random() * courses.length)]);
  await page.getByRole("button", { name: "Quick match" }).click();
  await expect(page).toHaveURL(/\/quiz\/[A-Z2-9]{6}$/);
  await expect(page.locator(".qz-wait")).toContainText("Waiting for a second player");
  await expect(page.locator(".qz-alone")).toHaveCount(0);
  await expect(page.locator(".qz-alone")).toContainText("Nobody else is looking for a battle right now", { timeout: 30_000 });
  await expect(page.getByRole("button", { name: /Invite a friend/ })).toBeVisible();
  await expect(page.locator(".qz-alone").getByRole("link", { name: "Back to quiz battles" })).toHaveAttribute("href", "/quiz");
  await page.getByRole("button", { name: "Play alone now" }).click();
  await expect(page.locator(".qz-play")).toContainText("Question 1 of 10", { timeout: 10_000 });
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

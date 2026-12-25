/* The tutor's box under a task: its advice and a half-written question stay through a Check that fails and a look at another
   scene; it starts afresh only when the task passes (then it is a code review). "Review with the tutor" in the bar below asks
   for that review by itself, once; a box that was open when the task passed offers it. No model is asked here. */
import { readFileSync } from "node:fs";
import { expect, test } from "@playwright/test";

const LAB = "python-basics";

test("the tutor's advice stays until the task passes, and the review below asks by itself", async ({ page }) => {
  await page.addInitScript(() => localStorage.setItem("labbox.editor", JSON.stringify("classic")));
  const { token } = await (await page.request.post("/api/auth/signup", { data: { username: `tutor${Date.now() % 1_000_000_000}`, password: "secret123" } })).json();
  const headers = { Authorization: `Bearer ${token}` };
  await page.request.put("/api/jarvis/live/preferences", { headers, data: { address_asked: true } });
  await page.goto("/");
  await page.evaluate((t) => localStorage.setItem("labbox.token", t), token);
  const reviews: string[] = []; // the tasks that a review was asked for
  await page.route("**/tasks/*/tutor", (r) => r.fulfill({ json: { reply: "Look at the word print, and at what stands in its brackets.", blocked: false, tokens_used_today: 120 } }));
  await page.route("**/tasks/*/review", (r) => { reviews.push(r.request().url().split("/").at(-2)!); return r.fulfill({ json: { reply: `Review ${reviews.length}: clear names, and nothing that is not needed.`, blocked: false, tokens_used_today: 240 } }); });
  const solve = async (file: string) => {
    const content = readFileSync(new URL(`../../labs/${LAB}/solution/01-first-program/${file}`, import.meta.url), "utf8");
    await page.request.put(`/api/labs/${LAB}/files/content`, { headers, data: { path: `01-first-program/${file}`, content } });
    await page.waitForTimeout(6000); // the page looks for new files every five seconds
    await page.locator(".btn-check").click();
  };
  try {
    await page.goto(`/labs/${LAB}?chapter=first-program&step=7`); // the first task
    await expect(page.locator(".tab.active")).toContainText("hello.py", { timeout: 90_000 });
    const box = page.locator(".task-box .tutor"), ask = box.getByLabel("Your question for the tutor");
    await page.locator(".task-box").getByRole("button", { name: "✦ Ask the tutor" }).click();
    await ask.fill("Why is nothing on the screen?");
    await box.getByRole("button", { name: "Ask" }).click();
    await expect(box.locator(".tutor-reply")).toContainText("Look at the word print");
    await ask.fill("And what are the quotes for?");

    // The first Check of this task: from "not tried" to "not passing yet".
    const results = page.locator(".check-drawer .drawer-title");
    await page.locator(".btn-check").click();
    await expect(results).toHaveText(/^0 of \d passed/, { timeout: 60_000 });
    await expect(box.locator(".tutor-reply")).toContainText("Look at the word print");
    await expect(ask).toHaveValue("And what are the quotes for?");
    await page.getByRole("button", { name: "Close results" }).click();
    await page.getByRole("button", { name: "← Back" }).click(); // a look at the example before the task
    await expect(page.locator(".task-box")).toHaveCount(0);
    await page.getByRole("button", { name: "Continue →" }).click();
    await expect(box.locator(".tutor-reply")).toContainText("Look at the word print");
    await expect(ask).toHaveValue("And what are the quotes for?");

    // The task passes: the tutor's box is closed and offers a review. The other box, in the bar below, was open: it offers one too.
    const below = page.locator(".left-footer .tutor"), star = page.getByRole("button", { name: "Review with the tutor" });
    await page.getByRole("button", { name: "Ask AI" }).click();
    await expect(below).toBeVisible();
    await solve("hello.py");
    await expect(page.locator(".task-box")).toHaveClass(/task-done/, { timeout: 60_000 });
    await expect(page.locator(".task-box").getByRole("button", { name: "✦ Review my code" })).toBeVisible();
    await expect(box).toHaveCount(0);
    const offered = below.getByRole("button", { name: "✦ Review my code" });
    await expect(offered).toBeVisible();
    expect(reviews).toEqual([]); // nobody asked yet
    await offered.click();
    await expect(below.locator(".tutor-reply")).toContainText("Review 1: clear names");
    await below.getByRole("button", { name: "Close the tutor" }).click();
    await page.getByRole("button", { name: "Close results" }).click();

    // The star beside Check, on a task that has passed, opens the box and asks by itself. Opened again, the review is still there.
    await page.getByRole("button", { name: /^Scene 12:/ }).click(); // the second task
    await solve("fix_me.py");
    await expect(page.locator(".step-kind")).toHaveText("Recap", { timeout: 60_000 }); // the chapter is complete
    await page.getByRole("button", { name: /^Scene 12:/ }).click();
    await star.click();
    await expect(below.locator(".tutor-reply")).toContainText("Review 2: clear names");
    await below.getByRole("button", { name: "Close the tutor" }).click();
    await expect(below).toHaveCount(0);
    await star.click();
    await expect(below.locator(".tutor-reply")).toContainText("Review 2: clear names");
    expect(reviews).toEqual(["hello_pocket", "fix_first_errors"]);
    await below.getByRole("button", { name: "Review again" }).click(); // after a change in the code
    await expect(below.locator(".tutor-reply")).toContainText("Review 3: clear names");
  } finally {
    await page.request.post(`/api/labs/${LAB}/workspace/stop`, { headers });
  }
});

import { execFileSync } from "node:child_process";
import { expect, test } from "@playwright/test";

// Step 4 of the owner's UX review: on a phone the lab page is a reading mode. It fits the screen, shows
// no editor or terminal, offers no Check or Run buttons, and never starts a machine. A phone is narrow and worked with a
// finger; a laptop at 200% browser zoom is as narrow, and keeps its editor.
test.use({ viewport: { width: 390, height: 844 }, hasTouch: true });

test("phones get a reading mode that fits and starts no machine", async ({ page, request }) => {
  const signup = await request.post("/api/auth/signup", { data: { username: `phone${Date.now()}`, password: "secret123" } });
  const { token, user } = await signup.json();
  await request.post("/api/onboarding/skip", { headers: { Authorization: `Bearer ${token}` } });
  await page.addInitScript((t: string) => localStorage.setItem("labbox.token", t), token);

  await page.goto("/labs/javascript-basics");
  await expect(page.locator(".step-count")).toHaveText(/Scene 1 of \d+/);
  await expect(page.locator(".work-area")).toHaveCount(0);
  await expect(page.locator("iframe")).toHaveCount(0);
  await expect(page.locator(".phone-note")).toContainText("laptop or tablet");
  await expect(page.getByRole("button", { name: "Check", exact: true })).toHaveCount(0);
  // Nothing runs off the right edge.
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390);
  // The chapter picker and theme still work; a try step offers no Run button (there is no terminal).
  await page.getByLabel("Chapter", { exact: true }).selectOption("04-loops");
  await page.getByRole("button", { name: /^Scene 2:/ }).click();
  await expect(page.locator(".step-kind")).toHaveText("Try it");
  await expect(page.locator(".code-btn", { hasText: /Run/ })).toHaveCount(0);
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390);

  // No machine was started for this learner.
  await page.waitForTimeout(3000);
  const machines = execFileSync("docker", ["ps", "-aq", "--filter", `label=labbox.user=${user.id}`]).toString().trim();
  expect(machines).toBe("");
});

test.describe("a laptop at 200% zoom", () => {
  test.use({ viewport: { width: 683, height: 340 }, deviceScaleFactor: 2, hasTouch: false }); // 1366 x 768 less the browser's own bars

  test("keeps the lesson, the editor, the terminal and Check, below each other", async ({ page }) => {
    await page.addInitScript(() => localStorage.setItem("labbox.editor", JSON.stringify("classic")));
    const { token } = await (await page.request.post("/api/auth/signup", { data: { username: `zoom${Date.now() % 1_000_000_000}`, password: "secret123" } })).json();
    const headers = { Authorization: `Bearer ${token}` };
    await page.goto("/");
    await page.evaluate((t) => localStorage.setItem("labbox.token", t), token);
    try {
      await page.goto("/labs/python-basics?chapter=first-program");
      await expect(page.locator(".tab.active")).toContainText("hello.py", { timeout: 90_000 });
      await expect(page.locator(".phone-note")).toHaveCount(0);
      await expect(page.getByRole("group", { name: "Mode" }).getByRole("button", { name: "Action" })).toHaveAttribute("aria-pressed", "true");
      expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(683);
      // Each part has a height to work in, and the page scrolls to it.
      const height = async (part: string) => (await page.locator(part).first().boundingBox())!.height;
      expect(await height(".lesson-scroll")).toBeGreaterThan(150);
      expect(await height(".editor-body")).toBeGreaterThan(150);
      expect(await height(".terminal-wrap")).toBeGreaterThan(150);
      await page.locator(".monaco-editor .view-lines").click();
      await expect(page.locator(".editor-body")).toBeInViewport({ ratio: 0.8 });
      await page.locator(".btn-check").click(); // its results come into sight, wherever the page is scrolled to
      await expect(page.locator(".check-drawer .drawer-title")).toBeInViewport({ timeout: 60_000 });
      await expect(page.locator(".check-drawer .drawer-title")).toHaveText("Your tasks are coming up", { timeout: 60_000 });
      await page.getByRole("button", { name: "Close results" }).click();
      await page.getByRole("button", { name: "Continue →" }).click(); // the next scene starts at its top
      await expect(page.locator(".step-dots")).toBeInViewport();
    } finally {
      await page.request.post("/api/labs/python-basics/workspace/stop", { headers });
    }
  });
});

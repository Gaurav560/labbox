import { expect, test } from "@playwright/test";

// Action mode can hide the whole lesson panel (owner, 25 November): the editor and terminal take the page, a slim
// rail keeps "Show the lesson" and Check, and the choice survives a reload.
test("action mode hides and shows the lesson panel", async ({ page, request }) => {
  const r = await request.post("/api/auth/signup", { data: { username: `panel${Date.now() % 1_000_000_000}`, password: "secret123" } });
  const { token } = await r.json();
  await request.post("/api/onboarding/skip", { headers: { Authorization: `Bearer ${token}` } });
  await page.addInitScript((t) => { localStorage.setItem("labbox.token", t); localStorage.setItem("labbox.editor", JSON.stringify("classic")); }, token);
  await page.goto("/labs/javascript-basics");
  await expect(page.locator(".work-area")).toBeVisible({ timeout: 120_000 });
  const before = (await page.locator(".work-area").boundingBox())!.width;
  await page.getByRole("button", { name: "Hide the lesson" }).click();
  await expect(page.locator(".left-panel")).toBeHidden();
  await expect(page.getByRole("button", { name: "Check" })).toBeVisible(); // Check stays one click away
  expect((await page.locator(".work-area").boundingBox())!.width).toBeGreaterThan(before + 200);
  await page.reload();
  await expect(page.locator(".lesson-rail")).toBeVisible({ timeout: 120_000 });
  await page.getByRole("button", { name: "Show the lesson" }).click();
  await expect(page.locator(".left-panel")).toBeVisible();
  await expect(page.getByRole("button", { name: "Hide the lesson" })).toBeVisible();
});

// A scene that is nothing but a "Go deeper" box: the learner need not open it first (25 December).
test("a Go deeper scene shows its text at once, and can still be folded", async ({ page, request }) => {
  const { token } = await (await request.post("/api/auth/signup", { data: { username: `deep${Date.now() % 1_000_000_000}`, password: "secret123" } })).json();
  await page.addInitScript((t) => { localStorage.setItem("labbox.token", t); localStorage.setItem("labbox.mode", JSON.stringify("read")); }, token);
  const { steps } = await (await request.get("/api/labs/python-basics/chapters/first-program", { headers: { Authorization: `Bearer ${token}` } })).json();
  await page.goto(`/labs/python-basics?chapter=first-program&step=${steps.findIndex((s: { type: string }) => s.type === "deep-dive")}`);
  const text = page.locator(".deep-dive p").first();
  await expect(text).toBeVisible({ timeout: 30_000 });
  await page.locator(".deep-dive summary").click();
  await expect(text).toBeHidden();
});

import { expect, test } from "@playwright/test";

// Owner, 23 November: the dashboard shows labs by category, AI first, then languages, frameworks, system design,
// databases, DevOps. Cloud and AWS come back when a lab of theirs is being written (25 December).
test("the dashboard groups labs by category, AI first", async ({ page, request }) => {
  const signup = await request.post("/api/auth/signup", { data: { username: `cats${Date.now()}`, password: "secret123" } });
  const { token } = await signup.json();
  await request.post("/api/onboarding/skip", { headers: { Authorization: `Bearer ${token}` } });
  await page.addInitScript((t: string) => localStorage.setItem("labbox.token", t), token);

  await page.goto("/labs");
  const titles = page.locator(".lab-group-title");
  await expect(titles.first()).toContainText("AI", { timeout: 30_000 });
  const order = (await titles.allTextContents()).map((t) => t.replace(/\d+ labs?|coming soon/, "").trim());
  expect(order).toEqual(["AI", "Languages", "Frameworks", "System design", "Databases", "DevOps"]);
  // From the easiest course on, so a beginner reads Docker before Kubernetes and Python before Rust (25 December).
  const names = (id: string) => page.locator(`#category-${id} .h-lab-text strong`).allTextContents();
  const devops = await names("devops"), languages = await names("languages");
  expect(devops.indexOf("Docker from zero to ship")).toBeLessThan(devops.indexOf("Kubernetes from zero"));
  expect(languages.indexOf("Python from zero")).toBeLessThan(languages.indexOf("Rust from zero"));
  await expect(page.locator("#category-languages .h-lab", { hasText: "Python from zero" })).toContainText(/Beginner · about \d+ h/);
  // The first card says how hard its course is.
  await expect(page.getByRole("region", { name: "Start here" }).locator(".next-kicker")).toHaveText("Start here · intermediate");

  // Each lab sits in its own category.
  await expect(page.locator('#category-ai .h-lab[href="/courses/spring-ai"]')).toBeVisible();
  await expect(page.locator("#category-languages .h-lab", { hasText: "Python from zero" })).toBeVisible();
  await expect(page.locator("#category-frameworks .h-lab", { hasText: "Spring Boot" })).toBeVisible();
  await expect(page.locator("#category-databases .h-lab", { hasText: "Redis in practice" })).toBeVisible();
  await expect(page.locator("#category-devops .h-lab", { hasText: "Linux on call" })).toBeVisible();
  await expect(page.locator("#category-cloud")).toHaveCount(0);

  // The chips jump to a category.
  await page.getByRole("navigation", { name: "Categories" }).getByRole("link", { name: /Databases/ }).click();
  await expect(page).toHaveURL(/#category-databases$/);
  await page.screenshot({ path: "test-results/categories.png", fullPage: true });
});

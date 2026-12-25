import { expect, test } from "@playwright/test";

// Owner, 23 November: the dashboard shows labs by category, AI first, then languages, frameworks, system design,
// databases, DevOps. Cloud and AWS come back when a lab of theirs is being written (25 December).
test("the dashboard groups labs by category, AI first", async ({ page, request }) => {
  const signup = await request.post("/api/auth/signup", { data: { username: `cats${Date.now()}`, password: "secret123" } });
  const { token } = await signup.json();
  await request.post("/api/onboarding/skip", { headers: { Authorization: `Bearer ${token}` } });
  await page.addInitScript((t: string) => localStorage.setItem("labbox.token", t), token);

  await page.goto("/labs");
  const titles = page.locator(".u-group-name");
  await expect(titles.first()).toContainText("AI", { timeout: 30_000 });
  const order = (await titles.allTextContents()).map((t) => t.replace(/\d+ labs?|coming soon/, "").trim());
  expect(order).toEqual(["AI", "Languages", "Frameworks", "System design", "Databases", "DevOps"]);
  // From the easiest course on, so a beginner reads Docker before Kubernetes and Python before Rust (25 December).
  const rows = (id: string) => page.locator(`#category-${id} .u-row-title`).allTextContents();
  const devops = await rows("devops"), languages = await rows("languages");
  expect(devops.indexOf("Docker from zero to ship")).toBeLessThan(devops.indexOf("Kubernetes from zero"));
  expect(languages.indexOf("Python from zero")).toBeLessThan(languages.indexOf("Rust from zero"));
  await expect(page.locator("#category-languages .u-row", { hasText: "Python from zero" }).locator(".u-row-size")).toContainText(/about \d+ h/);

  // The first card says how hard its course is, and a new account is not welcomed "back".
  await expect(page.getByRole("region", { name: "Start here" }).locator(".u-kicker")).toHaveText("Start here · AI · intermediate");
  await expect(page.locator(".u-dash-title")).toHaveText(/^Welcome, /);
  await expect(page.locator(".u-dash-sub")).toHaveText(/^\d+ labs in 6 categories/);

  // Each lab sits in its own category.
  await expect(page.locator("#category-ai .u-row", { hasText: /^Spring AI/ })).toBeVisible(); // not "Build MCP servers with Spring AI"
  // AI labs in the home page's order, the Forward Deployed Engineer first; the AI labs being written say Coming soon (owner, 2 December).
  await expect(page.locator("#category-ai .u-row").first()).toContainText("Forward Deployed Engineer");
  await expect(page.locator("#category-ai .u-row.is-soon", { hasText: "Coding agents" })).toContainText("Coming soon");
  await expect(page.locator("#category-ai .u-row.is-soon a")).toHaveCount(0);
  await expect(page.locator("#category-languages .u-row", { hasText: "Python from zero" })).toBeVisible();
  await expect(page.locator("#category-frameworks .u-row", { hasText: "Spring Boot" })).toBeVisible();
  await expect(page.locator("#category-databases .u-row", { hasText: "Redis in practice" })).toBeVisible();
  await expect(page.locator("#category-devops .u-row", { hasText: "Linux on call" })).toBeVisible();
  await expect(page.locator("#category-cloud")).toHaveCount(0);

  // Ukiyo: a category tile narrows the directory to that category; pressing it again shows every lab.
  const cats = page.getByRole("navigation", { name: "Categories" });
  await cats.getByRole("button", { name: /Databases/ }).click();
  await expect(page.locator(".u-group")).toHaveCount(1);
  await expect(page.locator("#category-databases .u-row", { hasText: "Redis in practice" })).toBeVisible();
  await cats.getByRole("button", { name: /Databases/ }).click();
  await expect(page.locator("#category-ai")).toBeVisible();
  await page.screenshot({ path: "test-results/categories.png", fullPage: true });
});

/* The Preview tab shows the learner's app with a pass (a cookie, good for two hours). A request for it that gets lost, or a
   pass that ran out, must not leave the tab broken for the rest of the visit. No app is started here: the preview then says
   that nothing answers yet, which only somebody with a pass gets to see. */
import { expect, test } from "@playwright/test";

test("a lost request and a pass that ran out: opening the tab, Reload and Go bring the preview back", async ({ page }) => {
  await page.addInitScript(() => localStorage.setItem("labbox.editor", JSON.stringify("classic")));
  const { token } = await (await page.request.post("/api/auth/signup", { data: { username: `prev${Date.now() % 1_000_000_000}`, password: "secret123" } })).json();
  const headers = { Authorization: `Bearer ${token}` };
  await page.goto("/");
  await page.evaluate((t) => localStorage.setItem("labbox.token", t), token);
  let away = true;
  await page.route("**/preview/ticket", (r) => (away ? r.abort("internetdisconnected") : r.continue()));
  try {
    await page.goto("/labs/fastapi-first-api");
    await expect(page.locator(".status-label")).toHaveText("Running", { timeout: 90_000 });
    const pane = page.locator(".preview-pane"), tab = page.getByRole("tab", { name: "Preview" });
    const app = page.frameLocator("iframe.preview-frame").locator("body");
    await tab.click();
    await expect(pane).toContainText(/reach/); // it says that LabBox could not be reached
    away = false;
    await page.getByRole("tab", { name: "Output" }).click();
    await tab.click(); // shown again: asked again
    await expect(app).toContainText("Nothing is answering on port 8000 yet", { timeout: 20_000 });

    away = true; // Reload with no connection says so, and once more when there is one brings it back
    await page.getByRole("button", { name: "Reload preview" }).click();
    await expect(pane).toContainText("The preview did not open: LabBox could not be reached.");
    away = false;
    await pane.getByRole("button", { name: "Try again" }).click();
    await expect(app).toContainText("Nothing is answering on port 8000 yet");

    const runOut = () => page.context().clearCookies({ name: "labbox_preview" }); // what the browser does after two hours
    await runOut();
    await page.getByRole("button", { name: "Reload preview" }).click();
    await expect(app).toContainText("Nothing is answering on port 8000 yet");
    await runOut();
    await page.getByLabel("Path", { exact: true }).fill("docs");
    await page.locator(".preview-bar").getByRole("button", { name: "Go" }).click();
    await expect(page.locator("iframe.preview-frame")).toHaveAttribute("src", /\/8000\/docs/);
    await expect(app).toContainText("Nothing is answering on port 8000 yet");
  } finally {
    await page.request.post("/api/labs/fastapi-first-api/workspace/stop", { headers });
  }
});

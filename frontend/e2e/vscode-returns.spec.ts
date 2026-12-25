/* VS Code runs inside the learner's machine, so it ends with it (25 December). After Stop and Start, and after Reset lab, it went
 * on taking text and saved none of it; "Reload Window" ended on a page about "your app on port 3333"; one lost request opened
 * the other editor without a word. */
import { expect, test, type Page } from "@playwright/test";
import { signIn, skipAddressQuestion } from "./signin";

const LAB = "fastapi-first-api";

async function open(page: Page) {
  await page.addInitScript(() => localStorage.setItem("labbox.editor", JSON.stringify("vscode")));
  const token = await signIn(page, `ide${Date.now() % 1_000_000_000}`, { first: true });
  const headers = { Authorization: `Bearer ${token}` };
  await skipAddressQuestion(page.request, token);
  await page.goto(`/labs/${LAB}`);
  const code = page.frameLocator("iframe.ide-frame");
  const drawn = () => expect(code.locator(".monaco-workbench")).toBeVisible({ timeout: 120_000 });
  const { chapters } = await (await page.request.get(`/api/labs/${LAB}`, { headers })).json() as { chapters: { id: string }[] };
  const { path } = await (await page.request.post(`/api/labs/${LAB}/chapters/${chapters[0].id}/focus`, { headers, data: { ide: false } })).json() as { path: string };
  expect(path).toBeTruthy();
  const onDisk = async () => (await (await page.request.get(`/api/labs/${LAB}/files/content?path=${encodeURIComponent(path)}`, { headers })).json()).content as string;
  return {
    code, drawn, onDisk,
    writes: async (text: string) => {
      await drawn();
      const lines = code.locator(".editor-group-container .monaco-editor .view-lines").first();
      await expect(lines).toBeVisible({ timeout: 60_000 });
      await expect(async () => { // VS Code may still be opening the file
        await lines.click({ timeout: 5000 });
        await page.keyboard.press("Control+End");
        await page.keyboard.type(text);
        await expect.poll(onDisk, { timeout: 6000 }).toContain(text);
      }).toPass({ timeout: 60_000 });
    },
    machine: async (item: RegExp) => {
      await page.getByRole("button", { name: /Machine/ }).click();
      await page.getByRole("menuitem", { name: item }).click();
    },
  };
}

test("VS Code saves again after the machine was stopped and started, and after Reset lab", async ({ page }) => {
  test.setTimeout(8 * 60_000);
  const { writes, machine } = await open(page);
  page.on("dialog", (d) => void d.accept());
  await writes("# first");
  await machine(/Stop/);
  await expect(page.locator(".status-label")).toHaveText("Stopped", { timeout: 60_000 });
  await machine(/Start/);
  await expect(page.locator(".status-label")).toHaveText("Running", { timeout: 90_000 });
  await writes("# after a stop");
  await machine(/Reset/);
  await expect(page.locator(".toast", { hasText: "Lab reset" })).toBeVisible({ timeout: 120_000 });
  await writes("# after a reset");
});

test("a lost request for VS Code is asked for again, and the learner is told", async ({ page }) => {
  let away = true;
  await page.route("**/api/labs/*/ide", (route) => (away ? route.abort("internetdisconnected") : route.continue()));
  const { drawn } = await open(page);
  await expect(page.locator(".ide-wait")).toContainText("VS Code did not open: LabBox could not be reached", { timeout: 60_000 });
  await expect(page.getByRole("button", { name: "Lite", exact: true })).toHaveAttribute("aria-pressed", "false"); // no other editor in its place
  away = false; // comes back without a click
  await drawn();
});

test("a VS Code window whose pass has run out opens again by itself", async ({ page }) => {
  const { drawn, writes } = await open(page);
  await drawn();
  await page.waitForTimeout(11_000); // the page asks at most every ten seconds
  await page.context().clearCookies({ name: "labbox_preview" });
  await page.evaluate(() => { const f = document.querySelector<HTMLIFrameElement>("iframe.ide-frame")!; f.src = f.src; }); // Reload Window
  await expect(page.frameLocator("iframe.ide-frame").locator(".monaco-workbench")).toHaveCount(0, { timeout: 20_000 }).catch(() => {});
  await writes("# with a new pass");
});

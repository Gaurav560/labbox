/* What a learner typed in the Lite editor is never lost (25 December): not when a command or another window changes the file,
 * not when the connection breaks in the middle of a save, not when the page is closed or loaded again too early. */
import { expect, test, type Page } from "@playwright/test";
import { signIn, skipAddressQuestion } from "./signin";

const LAB = "python-basics";
const FILES = `/api/labs/${LAB}/files`;

async function open(page: Page) {
  await page.addInitScript(() => localStorage.setItem("labbox.editor", JSON.stringify("classic")));
  const token = await signIn(page, `text${Date.now() % 1_000_000_000}`, { first: true });
  const headers = { Authorization: `Bearer ${token}` };
  await skipAddressQuestion(page.request, token);
  page.on("dialog", (d) => { throw new Error(`the browser asked: ${d.message()}`); });
  await page.goto(`/labs/${LAB}`);
  await expect(page.locator(".status-label")).toHaveText("Running", { timeout: 90_000 });
  await expect(page.locator(".tab.active")).toContainText("hello.py", { timeout: 60_000 });
  const path = (await page.locator(".tab.active").getAttribute("title"))!;
  const lines = page.locator(".monaco-editor .view-lines").first();
  return {
    path, lines,
    note: page.locator(".editor-note"),
    label: page.locator(".editor-status .status-item").first(),
    onDisk: async () => (await (await page.request.get(`${FILES}/content?path=${encodeURIComponent(path)}`, { headers })).json()).content as string,
    byCommand: (content: string) => page.request.put(`${FILES}/content`, { headers, data: { path, content } }),
    type: async (text: string) => {
      await lines.click();
      await page.keyboard.press("Control+End");
      await page.keyboard.type(text);
    },
  };
}
const saves = "**/files/content";
const isSave = (method: string) => method === "PUT";

test("a file changed outside the editor: the typed text stays, and the learner decides", async ({ page }) => {
  const { lines, note, onDisk, byCommand, type } = await open(page);
  await page.route(/\/api\/labs\/python-basics\/files$/, (route) => route.abort()); // the page has not noticed the change yet
  await byCommand("# merged by git\n");
  await type("# typed");
  await expect(note).toContainText("was changed outside this editor");
  await expect(lines).toContainText("# typed");
  expect(await onDisk()).toBe("# merged by git\n"); // neither text has replaced the other

  await note.getByRole("button", { name: "Show the changed file" }).click();
  await expect(lines).toContainText("# merged by git");
  await expect(note).toHaveCount(0);
  await lines.click();
  await page.keyboard.press("Control+z"); // the wrong button: their text comes back
  await expect(lines).toContainText("# typed");
  await expect.poll(onDisk).toContain("# typed");

  await byCommand("# merged again\n");
  await type("# mine");
  await note.getByRole("button", { name: "Keep my text" }).click();
  await expect.poll(onDisk).toContain("# mine");
  expect(await onDisk()).not.toContain("merged again");
  await expect(note).toHaveCount(0);
});

test("a save that arrived while its answer got lost is nobody else's change", async ({ page }) => {
  const { note, label, onDisk, type } = await open(page);
  let lost = 3;
  await page.route(saves, async (route) => {
    if (!isSave(route.request().method()) || lost <= 0) return route.continue();
    if (lost-- === 3) await route.fetch(); // the first one reached the server, its answer did not come back; then nothing gets through
    await route.abort("connectionreset");
  });
  await type("# one");
  await expect(label).toHaveText("Save failed", { timeout: 15_000 });
  await type(" and two");
  await expect.poll(onDisk, { timeout: 20_000 }).toContain("# one and two");
  await expect(label).toHaveText("Saved ✓");
  await expect(note).toHaveCount(0);
});

test("a failed save is tried again until it works, without another key", async ({ page }) => {
  const { label, onDisk, type } = await open(page);
  let away = true;
  await page.route(saves, (route) => (away && isSave(route.request().method()) ? route.abort("internetdisconnected") : route.continue()));
  await type("# on the train");
  await expect(label).toHaveText("Save failed", { timeout: 15_000 });
  expect(await onDisk()).not.toContain("# on the train");
  away = false;
  await expect.poll(onDisk, { timeout: 15_000 }).toContain("# on the train");
  await expect(label).toHaveText("Saved ✓");
});

test("text that could not be saved comes back after the page is loaded again, and after its file was closed", async ({ page }) => {
  const { path, lines, label, onDisk, type } = await open(page);
  let away = true;
  await page.route(saves, (route) => (away && isSave(route.request().method()) ? route.abort("internetdisconnected") : route.continue()));
  await type("# written offline");
  await expect(label).toHaveText("Save failed", { timeout: 15_000 });
  await page.getByRole("button", { name: `Close ${path}` }).click();
  await expect(page.locator(`.tab[title="${path}"]`)).toHaveCount(0);
  const file = page.locator(".tree-row", { hasText: "hello.py" }).first();
  if (!(await file.isVisible())) await page.locator(".tree-row", { hasText: path.split("/")[0] }).first().click();
  await file.click();
  await expect(lines).toContainText("# written offline");

  await page.reload();
  await expect(page.locator(".tab.active")).toContainText("hello.py", { timeout: 60_000 });
  await expect(lines).toContainText("# written offline", { timeout: 15_000 });
  away = false;
  await expect.poll(onDisk, { timeout: 20_000 }).toContain("# written offline");
});

test("the last word before a reload is saved", async ({ page }) => {
  const { onDisk, type } = await open(page);
  await type("# at the last moment");
  await page.reload();
  await expect.poll(onDisk, { timeout: 15_000 }).toContain("# at the last moment");
});

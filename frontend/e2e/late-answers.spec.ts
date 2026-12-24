/* A slow answer for the chapter before must not land in the chapter on the screen (24 December): not its lesson, not its
 * file in the Lite editor, not the result of its Check. Each test holds one answer back and opens another chapter
 * meanwhile, as an impatient learner on a slow connection does. */
import { expect, test, type Page } from "@playwright/test";
import { signIn, skipAddressQuestion } from "./signin";

const LAB = "python-basics";
const LATE = 1500;
const later = () => new Promise((r) => setTimeout(r, LATE));

type Scene = { title: string; file?: string | null; task?: string | null };
type Chapter = { id: string; title: string; folder: string; tasks: { id: string; title: string; passed: boolean }[] };

async function start(page: Page, local: Record<string, string>) {
  await page.addInitScript((kv) => { for (const [k, v] of Object.entries(kv)) localStorage.setItem(k, JSON.stringify(v)); }, local);
  const token = await signIn(page, `late${Date.now() % 1_000_000_000}`, { first: true });
  await skipAddressQuestion(page.request, token);
  const headers = { Authorization: `Bearer ${token}` };
  const { chapters } = (await (await page.request.get(`/api/labs/${LAB}`, { headers })).json()) as { chapters: Chapter[] };
  const steps = async (c: Chapter) =>
    ((await (await page.request.get(`/api/labs/${LAB}/chapters/${c.id}`, { headers })).json()) as { steps: Scene[] }).steps;
  const firstTitle = async (c: Chapter) => (await steps(c))[0].title;
  return { chapters, steps, firstTitle };
}
const title = (page: Page) => page.locator("#step-title");
const choose = (page: Page, c: Chapter) => page.locator("#chapter-select").selectOption(c.id);

test("a lesson that arrives late never replaces the chapter opened after it", async ({ page }) => {
  const { chapters: [one, two, three], firstTitle } = await start(page, { "labbox.mode": "read" }); // no machine needed
  await page.goto(`/labs/${LAB}?chapter=${one.id}`);
  await expect(title(page)).toHaveText(await firstTitle(one));
  await page.route(`**/api/labs/${LAB}/chapters/${two.id}`, async (route) => {
    const answer = await route.fetch();
    await later();
    await route.fulfill({ response: answer });
  });
  const late = page.waitForResponse((r) => r.url().endsWith(`/chapters/${two.id}`));
  await choose(page, two);
  await choose(page, three);
  await expect(title(page)).toHaveText(await firstTitle(three));
  await late;
  await page.waitForTimeout(400);
  await expect(title(page)).toHaveText(await firstTitle(three));
});

test("a file asked for in the chapter before is not opened over the new chapter's file", async ({ page }) => {
  const { chapters: [one, two, three], firstTitle } = await start(page, { "labbox.editor": "classic" });
  await page.goto(`/labs/${LAB}?chapter=${three.id}`);
  await expect(page.locator(".status-label")).toHaveText("Running", { timeout: 60_000 });
  await expect(title(page)).toHaveText(await firstTitle(three));
  await page.route(`**/api/labs/${LAB}/chapters/${one.id}/focus`, async (route) => {
    const answer = await route.fetch();
    await later();
    await route.fulfill({ response: answer });
  });
  const late = page.waitForResponse((r) => r.url().endsWith(`/chapters/${one.id}/focus`));
  await choose(page, one);
  await expect(title(page)).toHaveText(await firstTitle(one)); // its file is asked for now, and comes late
  await choose(page, two);
  await expect(page.locator(".tab.active")).toContainText("greet.py", { timeout: 15_000 });
  await late;
  await page.waitForTimeout(600);
  await expect(page.locator(".tab.active")).toContainText("greet.py");
});

test("a chapter opened from a scene about a file shows its own file, not that one", async ({ page }) => {
  const { chapters: [, two, three], firstTitle, steps } = await start(page, { "labbox.editor": "classic" });
  // A scene about a file, or a task, where the next chapter's scene of the same number is about neither (else its file
  // would open by luck); and the next chapter begins with a story, which has no file.
  const [now, next] = [await steps(two), await steps(three)];
  const own = (s?: Scene) => !!s && (!!s.file || !!s.task);
  const about = now.findIndex((s, i) => own(s) && !own(next[i]));
  expect(about).toBeGreaterThan(0);
  expect(own(next[0])).toBe(false);
  await page.goto(`/labs/${LAB}?chapter=${two.id}&step=${about}`);
  await expect(page.locator(".status-label")).toHaveText("Running", { timeout: 60_000 });
  await expect(page.locator(".tab.active")).toHaveAttribute("title", new RegExp(`^${two.folder}/`), { timeout: 20_000 });
  await choose(page, three);
  await expect(title(page)).toHaveText(await firstTitle(three));
  await expect(page.locator(".tab.active")).toHaveAttribute("title", new RegExp(`^${three.folder}/`), { timeout: 10_000 });
});

test("a Check that ends after another chapter was opened leaves that chapter alone", async ({ page }) => {
  const { chapters: [one, two], firstTitle } = await start(page, { "labbox.editor": "classic" });
  let checked = false;
  await page.route(`**/api/labs/${LAB}/check`, async (route) => { // chapter 1 passes, a moment after the click
    await later();
    checked = true;
    await route.fulfill({ json: { passed_count: one.tasks.length, total_count: one.tasks.length, output: "", duration_ms: 1,
      results: one.tasks.map((t) => ({ task: t.id, title: t.title, passed: true, message: "Passed" })) } });
  });
  await page.route(`**/api/labs/${LAB}`, async (route) => { // and the lab knows it from then on
    const answer = await route.fetch();
    const body = (await answer.json()) as { chapters: Chapter[] };
    if (checked) body.chapters[0].tasks.forEach((t) => { t.passed = true; });
    await route.fulfill({ response: answer, json: body });
  });
  await page.goto(`/labs/${LAB}?chapter=${one.id}`);
  await expect(page.locator(".status-label")).toHaveText("Running", { timeout: 60_000 });
  await page.getByRole("button", { name: "Check", exact: true }).click();
  await choose(page, two);
  await expect(title(page)).toHaveText(await firstTitle(two));
  await expect(page.locator(".toast").first()).toContainText(`Check of "${one.title}": ${one.tasks.length} of ${one.tasks.length} tasks passed`);
  await page.waitForTimeout(600); // the old page jumped to this chapter's last scenes now
  await expect(title(page)).toHaveText(await firstTitle(two));
  await expect(page.locator(".step-count")).toHaveText(/^Scene 1 of /);
});

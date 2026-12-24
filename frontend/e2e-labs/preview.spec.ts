/* The Preview tab of every lab that has one, as a learner sees it (24 December): start the app as the lesson says, open
   the tab, and look for what the lesson promises. A page that is only half there (its data asked from the wrong address,
   a frame refused) passes every check of the lab and still looks broken.

     npm run test:labs -- preview.spec.ts
     LABBOX_LABS=fastapi-first-api npm run test:labs -- preview.spec.ts */
import { expect, test, type FrameLocator, type Page } from "@playwright/test";
import { inTerminal, newLearner, openChapter, saveSolution, startInTerminal } from "./learner";

type App = {
  lab: string; chapter: string; folder: string; name: string;
  start: string;         // what the lesson tells the learner to run
  ends?: boolean;        // the command comes back to the prompt (it is not the server itself)
  tab?: string;          // the app's name in the tab's list, where the lab has more than one
  path?: string;         // typed into the tab's address
  before?: (app: FrameLocator) => Promise<void>;  // what the untouched starter shows, when the lesson lets the learner see it
  sees: (app: FrameLocator, page: Page) => Promise<void>;
};

const APPS: App[] = [
  { lab: "fastapi-first-api", chapter: "01-menu-api", folder: "01-first-api", name: "the API's own page, with a request from it",
    start: "cd /workspace/01-first-api && fastapi dev main.py --host 0.0.0.0 --port 8000 --root-path /preview/fastapi-first-api/8000",
    path: "/docs",
    sees: async (app) => {
      await app.locator(".opblock-summary-path").first().click({ timeout: 60_000 });
      await app.getByRole("button", { name: "Try it out" }).first().click();
      await app.getByRole("button", { name: "Execute" }).first().click();
      await expect(app.locator(".live-responses-table .response-col_status").nth(1)).toContainText("200", { timeout: 30_000 });
    } },
  { lab: "express-api", chapter: "static-files", folder: "14-static-files", name: "the page with the hives from Postgres",
    start: "cd /workspace/14-static-files && npm run dev", path: "/",
    sees: async (app) => { await expect(app.locator("table tr").nth(2)).toBeVisible({ timeout: 60_000 }); } },
  { lab: "spring-boot-first-api", chapter: "01-how-the-web-works", folder: "01-how-the-web-works", name: "the first answer",
    start: "cd /workspace/01-how-the-web-works && mvn -q -o package -DskipTests && java -jar target/menu-api.jar",
    sees: async (app) => { await expect(app.locator("body")).toContainText(/\w{3}/, { timeout: 120_000 }); } },
  { lab: "redis-in-practice", chapter: "05-redis-from-python", folder: "06-redis-from-python", name: "the API's own page, with a request from it",
    start: "cd /workspace/06-redis-from-python && uvicorn app:app --host 0.0.0.0 --port 8000 --reload",
    sees: async (app) => {
      await app.locator(".opblock-summary-path").first().click({ timeout: 60_000 });
      await app.getByRole("button", { name: "Try it out" }).first().click();
      const id = app.locator(".parameters input[type=text]").first();
      if (await id.count()) await id.fill("42");
      await app.getByRole("button", { name: "Execute" }).first().click();
      await expect(app.locator(".live-responses-table .response-col_status").nth(1)).toContainText(/\d{3}/, { timeout: 30_000 });
    } },
  { lab: "evals-and-observability", chapter: "collector", folder: "03-collector", name: "Phoenix",
    start: "phoenix-ui", ends: true,
    sees: async (app) => { await expect(app.getByText("default").first()).toBeVisible({ timeout: 180_000 }); } },
  { lab: "spring-ai", chapter: "live", folder: "20-live", name: "the lobby screen", tab: "Lobby screen (8080)",
    start: "cd /workspace/20-live && mvn -q -o spring-boot:run",
    sees: async (app) => { await expect(app.locator("input, textarea").first()).toBeVisible({ timeout: 180_000 }); } },
  { lab: "agent-security", chapter: "output-handling", folder: "04-output-handling", name: "the dashboard, before and after the fix",
    start: "cd /workspace/04-output-handling && python3 serve_page.py",
    before: async (app) => { await expect(app.locator("h1")).toContainText(/runs here. It can read: login=canary-\w{8}/, { timeout: 60_000 }); },
    sees: async (app) => { await expect(app.locator("h1")).toContainText(/Morning briefing/, { timeout: 60_000 }); } },
  { lab: "docker-start-to-ship", chapter: "why-containers", folder: "00-why-containers", name: "Busboard in a container",
    start: "cd /workspace/00-why-containers && bash run.sh", ends: true,
    sees: async (app) => { await expect(app.getByText("Railway Station").first()).toBeVisible({ timeout: 60_000 }); } },
  { lab: "kubernetes-from-zero", chapter: "whole-board", folder: "08-whole-board", name: "Busboard on Kubernetes",
    start: "cd /workspace/08-whole-board && bash apply.sh", ends: true,
    sees: async (app) => { await expect(app.getByText("Railway Station").first()).toBeVisible({ timeout: 180_000 }); } },
];

const only = (process.env.LABBOX_LABS ?? "").split(",").filter(Boolean);
for (const a of APPS.filter((x) => !only.length || only.includes(x.lab))) {
  test(`${a.lab}, Preview: ${a.name}`, async ({ page }) => {
    test.setTimeout(20 * 60_000);
    const me = await newLearner(page);
    try {
      await openChapter(page, a.lab, a.chapter);
      if (!a.before) await saveSolution(page, me, a.lab, a.folder);
      if (a.ends) expect(await inTerminal(page, `${a.start} >/tmp/start.log 2>&1`, 600)).toBe("0");
      else await startInTerminal(page, a.start);
      await page.getByRole("tab", { name: "Preview" }).click();
      if (a.tab) await page.locator("#preview-port").selectOption({ label: a.tab });
      const app = page.frameLocator("iframe.preview-frame");
      // A learner presses reload until the server is up; so does this.
      await expect.poll(async () => {
        if (a.path) await page.locator("#preview-path").fill(a.path);
        await page.locator(".preview-bar").getByRole("button", { name: "Go" }).click();
        await page.waitForTimeout(4_000);
        return (await app.locator("body").innerText().catch(() => "")).trim().slice(0, 200);
      }, { timeout: 300_000 }).not.toMatch(/^$|not answering|nothing is|could not|starting/i);
      if (a.before) {
        await a.before(app);
        await saveSolution(page, me, a.lab, a.folder);
        await page.locator(".preview-bar").getByRole("button", { name: "Go" }).click();
      }
      await a.sees(app, page);
    } finally {
      await page.screenshot({ path: `test-results/preview-${a.lab}.png` });
      await page.request.post(`/api/labs/${a.lab}/workspace/stop`, { headers: me.headers });
    }
  });
}

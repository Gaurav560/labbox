/* Real VS Code in every lab that has it (24 December). It runs inside the lab's own machine, so each new lab image can
   break it on its own, and it is what a learner sees first: the other browser tests of whole labs use the Lite editor.
   Opens the first chapter, one from the middle and the last: VS Code is drawn, asks nothing, lists the chapter's folder, has
   a file of that folder open (not of another chapter), and the terminal below it answers.

     npm run test:labs -- ide.spec.ts
     LABBOX_LABS=express-api npm run test:labs -- ide.spec.ts */
import { expect, test } from "@playwright/test";
import { existsSync, readFileSync, readdirSync } from "node:fs";
import { join } from "node:path";
import { LABS, inTerminal, newLearner, openChapter } from "./learner";

const only = (process.env.LABBOX_LABS ?? "").split(",").filter(Boolean);
const labs = readdirSync(LABS).filter((l) => existsSync(join(LABS, l, "lab.yaml")) && (!only.length || only.includes(l))
  && !/^ide: false/m.test(readFileSync(join(LABS, l, "lab.yaml"), "utf8")));

for (const lab of labs) {
  test(`${lab}: VS Code`, async ({ page }) => {
    test.setTimeout(15 * 60_000);
    const me = await newLearner(page);
    await page.evaluate(() => localStorage.setItem("labbox.editor", JSON.stringify("vscode")));
    const chapters = ((await (await page.request.get(`/api/labs/${lab}`, { headers: me.headers })).json()) as { chapters: { id: string; folder: string | null; tasks: unknown[] }[] }).chapters;
    const middle = chapters.slice(Math.floor(chapters.length / 2)).find((c) => c.tasks.length) ?? chapters[0];
    try {
      for (const ch of [...new Set([chapters[0], middle, chapters.at(-1)!])]) {
        await openChapter(page, lab, ch.id);
        const code = page.frameLocator("iframe.ide-frame");
        await expect(code.locator(".monaco-workbench")).toBeVisible({ timeout: 180_000 });
        const folder = ch.folder ?? ch.id;
        if (existsSync(join(LABS, lab, "starter", folder))) {
          await expect(code.locator(".explorer-folders-view")).toContainText(folder, { timeout: 60_000 });
          await expect(code.locator(".tabs-container .tab").first()).toBeVisible({ timeout: 60_000 });
          await expect(code.locator(".breadcrumbs-control").first()).toContainText(folder, { timeout: 60_000 });
        }
        await expect(code.locator(".monaco-dialog-box")).toHaveCount(0);
        await expect(code.locator(".notification-toast .codicon-error")).toHaveCount(0);
        expect(await inTerminal(page, "cd /workspace", 60)).toBe("0");
      }
    } finally {
      await page.screenshot({ path: `test-results/ide-${lab}.png` });
      await page.request.post(`/api/labs/${lab}/workspace/stop`, { headers: me.headers });
    }
  });
}

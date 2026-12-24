/* "Reset lab", in every lab, as a learner uses it (24 December): do a chapter's tasks, reset, and do them again. After a
   reset the files are the starter's, the lab's databases are new, and the chapter must prepare itself once more; one lab
   was left without its tables until this was tried.

     npm run test:labs -- reset.spec.ts
     LABBOX_LABS=sql-from-zero npm run test:labs -- reset.spec.ts

   The chapter is the lab's last one with tasks: it needs the most to be there. */
import { existsSync, readdirSync } from "node:fs";
import { join } from "node:path";
import { expect, test } from "@playwright/test";
import { LABS, checkSays, doTasks, newLearner, openChapter, pressCheck } from "./learner";

const only = (process.env.LABBOX_LABS ?? "").split(",").filter(Boolean);
const wanted = (process.env.LABBOX_CHAPTERS ?? "").split(",").filter(Boolean);
const labs = readdirSync(LABS).filter((l) => existsSync(join(LABS, l, "lab.yaml")) && (!only.length || only.includes(l)));

for (const lab of labs) {
  test(`${lab}: Reset lab, and the same chapter again`, async ({ page }) => {
    test.setTimeout(40 * 60_000);
    const me = await newLearner(page);
    const all = ((await (await page.request.get(`/api/labs/${lab}`, { headers: me.headers })).json()) as { chapters: { id: string; folder: string | null; tasks: unknown[] }[] }).chapters;
    const ch = all.filter((c) => c.tasks.length && (!wanted.length || wanted.includes(c.id))).at(-1)!;
    const every = `${ch.tasks.length} of ${ch.tasks.length}`;
    page.on("dialog", (d) => d.accept());
    try {
      await openChapter(page, lab, ch.id);
      expect(await doTasks(page, me, lab, ch.folder ?? ch.id), "the first time").toEqual([]);
      expect(await pressCheck(page), `the first time: ${await checkSays(page)}`).toBe(every);

      await page.getByRole("button", { name: /^Machine/ }).click();
      await page.getByRole("menuitem", { name: /Reset lab/ }).click();
      await expect(page.locator(".toast").filter({ hasText: "Lab reset to the starter files" }).first()).toBeVisible({ timeout: 300_000 });
      await expect(page.locator(".status-label")).toHaveText("Running", { timeout: 240_000 });
      await page.waitForTimeout(1000);
      await expect(page.locator(".setup-banner")).toHaveCount(0, { timeout: 420_000 });

      expect(await pressCheck(page), "the starter files are back, so not every task passes").not.toBe(every);
      expect(await doTasks(page, me, lab, ch.folder ?? ch.id), "after the reset").toEqual([]);
      expect(await pressCheck(page), `after the reset: ${await checkSays(page)}`).toBe(every);
    } finally {
      await page.request.post(`/api/labs/${lab}/workspace/stop`, { headers: me.headers });
    }
  });
}

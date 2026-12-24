/* Every chapter of every lab, the way a learner does it, in a real browser (24 December, after the owner asked "how can
   I be so sure that every lab works?"): open the chapter, wait for the machine and its preparation, walk through every
   scene, save the solution, run what must be run in the terminal, press Check, and see every task pass. One fresh
   account per lab, its chapters in order on one machine.

     npm run test:labs                                      every lab (hours: run it in the night)
     LABBOX_LABS=redis-in-practice,sql-from-zero npm run test:labs
     LABBOX_CHAPTERS=1 npm run test:labs                    only the first chapter of each lab
     LABBOX_CHAPTERS=gateway,helm LABBOX_LABS=kubernetes-from-zero npm run test:labs
     LABBOX_LABS_WORKERS=4 npm run test:labs                four labs at a time (each needs up to 5 GB of memory)

   The solutions come from labs/<lab>/solution, as in `labbox test-lab`. No AI is called: checks use fake models. */
import { existsSync, mkdirSync, readFileSync, readdirSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { expect, test } from "@playwright/test";
import { LABS, checkSays, doTasks, newLearner, openChapter, pressCheck } from "./learner";

const REPORT = process.env.LABBOX_LABS_REPORT ?? join("test-results", "labs");
const only = (process.env.LABBOX_LABS ?? "").split(",").filter(Boolean);
const wanted = (process.env.LABBOX_CHAPTERS ?? "").split(",").filter(Boolean);
const labs = readdirSync(LABS).filter((l) => existsSync(join(LABS, l, "lab.yaml")) && (!only.length || only.includes(l)));

type Chapter = { id: string; title: string; folder: string | null; tasks: { id: string }[] };
type Result = { chapter: string; seconds: number; scenes: number; passed: string; problems: string[] };

for (const lab of labs) {
  test(lab, async ({ page }) => {
    test.setTimeout(3 * 3600_000);
    const results: Result[] = [];
    let problems: string[] = [];
    page.on("pageerror", (e) => problems.push(`page error: ${String(e).slice(0, 300)}`));
    const me = await newLearner(page);
    const { headers } = me;
    const answer = await page.request.get(`/api/labs/${lab}`, { headers });
    expect(answer.ok(), `${lab} does not open: ${answer.status()}`).toBeTruthy();
    const all = ((await answer.json()) as { chapters: Chapter[] }).chapters;
    const chapters = wanted.length === 1 && /^\d+$/.test(wanted[0]) ? all.slice(0, Number(wanted[0])) : wanted.length ? all.filter((c) => wanted.includes(c.id)) : all;
    try {
      for (const ch of chapters) {
        const started = Date.now();
        problems = [];
        let scenes = 0, passed = "";
        await test.step(ch.id, async () => {
          try {
            await openChapter(page, lab, ch.id);
            for (const t of await page.locator(".toast").allInnerTexts()) if (/could not/i.test(t)) problems.push(`message: ${t}`);

            // Walk through every scene.
            const counter = page.locator(".step-count");
            const count = (await counter.count()) ? Number((await counter.innerText()).match(/of (\d+)/)?.[1] ?? 1) : 1;
            const first = page.locator(".step-dots button").first();
            if (await first.count()) await first.click();
            for (scenes = 1; ; scenes++) {
              if (count > 1) await expect(counter).toHaveText(`Scene ${scenes} of ${count}`);
              const broken = await page.locator(".step-card img, .lesson img").evaluateAll((all) =>
                (all as HTMLImageElement[]).filter((i) => i.complete && i.naturalWidth === 0).map((i) => i.getAttribute("src")));
              if (broken.length) problems.push(`scene ${scenes}: pictures do not load: ${broken.join(", ")}`);
              if (scenes >= count) break;
              await page.locator(".step-card").first().press("ArrowRight");
            }

            // Do the tasks: the chapter's files, saved as the editor saves them, then its commands.
            if (ch.tasks.length) {
              problems.push(...await doTasks(page, me, lab, ch.folder ?? ch.id));
              passed = await pressCheck(page);
              if (passed !== `${ch.tasks.length} of ${ch.tasks.length}`) problems.push(`Check: ${passed} passed. ${await checkSays(page)}`);
            }

            // The lab's databases and other services still run: one that ended by itself shows only as an empty tab.
            const now = (await (await page.request.get(`/api/labs/${lab}/workspace/status`, { headers })).json()) as { services?: { name: string; status: string }[] };
            for (const s of now.services ?? []) if (s.status !== "running") problems.push(`the service ${s.name}: ${s.status}`);
          } catch (e) {
            problems.push(String(e).replace(/\u001b\[[0-9;]*m/g, "").slice(0, 700));
          }
        });
        results.push({ chapter: ch.id, seconds: Math.round((Date.now() - started) / 1000), scenes, passed, problems });
        console.log(`${problems.length ? "✗" : "✓"} ${lab} ${ch.id}: ${scenes} scenes, ${passed || "no task"}, ${results.at(-1)!.seconds} s${problems.length ? `\n    ${problems.join("\n    ")}` : ""}`);
        mkdirSync(REPORT, { recursive: true });
        writeFileSync(join(REPORT, `${lab}.json`), JSON.stringify(results, null, 1));
      }
    } finally {
      await page.request.post(`/api/labs/${lab}/workspace/stop`, { headers });
    }
    expect(results.filter((r) => r.problems.length).map((r) => `${r.chapter}: ${r.problems.join(" | ")}`)).toEqual([]);
  });
}

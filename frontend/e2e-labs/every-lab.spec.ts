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
import { execFileSync } from "node:child_process";
import { existsSync, mkdirSync, readFileSync, readdirSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { expect, test } from "@playwright/test";
import { LABS, inTerminal, newLearner, openChapter, saveSolution } from "./learner";

const REPORT = process.env.LABBOX_LABS_REPORT ?? join("test-results", "labs");
const only = (process.env.LABBOX_LABS ?? "").split(",").filter(Boolean);
const wanted = (process.env.LABBOX_CHAPTERS ?? "").split(",").filter(Boolean);
const labs = readdirSync(LABS).filter((l) => existsSync(join(LABS, l, "lab.yaml")) && (!only.length || only.includes(l)));

type Chapter = { id: string; title: string; folder: string | null; tasks: { id: string }[] };
type Result = { chapter: string; seconds: number; scenes: number; passed: string; problems: string[] };

/** What a chapter needs done on the machine besides its files: its own apply.sh, or its part of the lab's one script. */
function commandsFor(lab: string, folder: string): string {
  if (existsSync(join(LABS, lab, "solution", folder, "apply.sh"))) return `cd /workspace/${folder} && bash apply.sh`;
  const shared = join(LABS, lab, "solution", "apply.sh");
  if (!existsSync(shared)) return "";
  const text = readFileSync(shared, "utf8");
  const sql = [...new Set(text.match(new RegExp(`${folder}/[\\w-]+\\.sql`, "g")) ?? [])];
  if (/for f in "\$\{files/.test(text)) return sql.map((f) => `psql -q -v ON_ERROR_STOP=1 -f /workspace/${f}`).join(" && ");
  const head = text.split("\n").filter((l) => /^(export |W=|q\(\))/.test(l));
  const blocks = /^# \d+\./m.test(text) ? text.split(/\n(?=# \d+\.)/) : text.split("\n");
  const mine = blocks.filter((b) => new RegExp(`/${folder}(/|\\s|$)`, "m").test(b) && !b.startsWith("#!"));
  return mine.length ? [...head, ...mine].join("\n") : readFileSync(shared, "utf8");
}

for (const lab of labs) {
  test(lab, async ({ page }) => {
    test.setTimeout(3 * 3600_000);
    const results: Result[] = [];
    let problems: string[] = [];
    page.on("pageerror", (e) => problems.push(`page error: ${String(e).slice(0, 300)}`));
    const me = await newLearner(page);
    const { headers, machine } = me;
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
              const folder = ch.folder ?? ch.id;
              await saveSolution(page, me, lab, folder);
              const commands = commandsFor(lab, folder);
              if (commands) {
                const script = await page.request.put(`/api/labs/${lab}/files/content`, { headers, data: { path: ".solve.sh", content: `set -e\n${commands}\n` } });
                if (!script.ok()) problems.push(`a file cannot be saved: ${script.status()} ${(await script.text()).slice(0, 200)}`);
                const code = await inTerminal(page, "bash /workspace/.solve.sh >/tmp/solve.log 2>&1", 420);
                if (code !== "0") problems.push(`the solution's commands ended with ${code}: ${execFileSync("docker", ["exec", machine(), "tail", "-c", "300", "/tmp/solve.log"]).toString()}`);
                await page.request.delete(`/api/labs/${lab}/files?path=.solve.sh`, { headers });
              }
              await page.locator(".footer-actions").getByRole("button", { name: "Check" }).click();
              const title = page.locator(".drawer-title");
              await expect(title).toHaveText(/\d+ of \d+ passed/, { timeout: 420_000 });
              passed = (await title.innerText()).match(/\d+ of \d+/)![0];
              if (passed !== `${ch.tasks.length} of ${ch.tasks.length}`) problems.push(`Check: ${passed} passed. ${(await page.locator(".check-drawer, .drawer").first().innerText().catch(() => "")).replace(/\s+/g, " ").slice(0, 700)}`);
            }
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

/* Takes the pictures for the home page's "Inside a lab" window: real labs, exactly as a learner sees them. One scene per
   lab, its command run in the lab's own terminal. Take them again when a course changes, so that the home page never
   shows a lab that no longer exists (24 December: the old ones still showed the labs of November).

     LABBOX_SHOTS=/some/new/folder npm run test:labs -- home-shots.spec.ts
     LABBOX_LABS=git-without-fear LABBOX_SHOTS=... npm run test:labs -- home-shots.spec.ts
     backend/.venv/bin/python frontend/tools/home-shots.py /some/new/folder      (writes the .webp files and homeShots.json)

   Without LABBOX_SHOTS nothing is taken. */
import { expect, test } from "@playwright/test";
import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { LABS, newLearner, openChapter, startInTerminal, terminalText } from "./learner";

// [lab, chapter, the scene's title, a command of our own in place of the scene's first Run button]. Only scenes that call
// no AI model: a test site answers with its fake one, and a picture must show what a learner gets.
const SCENES: [string, string, string, string?][] = [
  ["agent-from-scratch", "many-tools", "Worked example: a decorator, and a look inside a function"],
  ["langgraph", "durable", "See the double order first"],
  ["rag-vector-databases", "chunking", "Six ways to cut the manual, measured"],
  ["agent-security", "meet-berthdesk", "Run Berthdesk against a model that obeys everything"],
  ["evals-and-observability", "tool-calls", "Worked example: c001's path"],
  ["forward-deployed-engineer", "messy-data", "Look before you clean"],
  ["python-basics", "sorting-and-comprehensions", "zip and enumerate: two lists side by side, and a number in front"],
  ["java-basics", "03-decisions", "Change the facts, change the path"],
  ["javascript-basics", "06-arrays", "The sort mystery, solved"],
  ["go-basics", "13-goroutines", "Three workers, and a channel that ends"],
  ["rust-basics", "why-rust", "Worked example: a program in Rust"],
  ["fastapi-first-api", "databases", "Worked example: saving a report, with its SQL"],
  ["express-api", "validation", "What zod says, field by field"],
  ["redis-in-practice", "why-redis", "Ask the same question two ways"],
  ["postgres-transactions-and-locks", "capstone", "What the database says at 02:05"],
  ["rate-limiter", "01-shared-limit", "Will one Redis be enough? Do the sum first"],
];
const shots = process.env.LABBOX_SHOTS ?? "";
const only = (process.env.LABBOX_LABS ?? "").split(",").filter(Boolean);

/** Which scene of the chapter has this title, counted from 1. */
function sceneNumber(file: string, title: string): number {
  const steps = readFileSync(file, "utf8").split("\n").filter((l) => /^:::step\{/.test(l));
  const at = steps.findIndex((l) => l.includes(`title="${title}"`));
  if (at < 0) throw new Error(`${file} has no scene "${title}"`);
  return at + 1;
}

test.use({ viewport: { width: 1600, height: 960 }, deviceScaleFactor: 2 });
test.skip(!shots, "LABBOX_SHOTS names no folder for the pictures");

for (const [lab, chapter, title, command] of SCENES.filter(([l]) => !only.length || only.includes(l))) {
  test(`${lab}: ${title}`, async ({ page }) => {
    test.setTimeout(10 * 60_000);
    const me = await newLearner(page);
    const info = (await (await page.request.get(`/api/labs/${lab}`, { headers: me.headers })).json()) as { title: string; ide: boolean; chapters: { id: string; title: string }[] };
    const at = info.chapters.findIndex((c) => c.id === chapter);
    const file = readFileSync(join(LABS, lab, "lab.yaml"), "utf8").split(`- id: ${chapter}\n`)[1].match(/file: (\S+)/)![1];
    await page.evaluate(() => {
      localStorage.setItem("labbox.editor", JSON.stringify("vscode"));
      localStorage.setItem("labbox.enterHints", "3"); // no "Press Enter" message over the picture
    });
    try {
      await openChapter(page, lab, chapter);
      await page.locator(".step-dots button").nth(sceneNumber(join(LABS, lab, file), title) - 1).click();
      if (info.ide !== false) { // VS Code, once it shows the scene's own file (or the chapter's, when the scene names none)
        const code = page.frameLocator("iframe.ide-frame");
        await expect(code.locator(".tabs-container .tab").first()).toBeVisible({ timeout: 180_000 });
        await page.waitForTimeout(4000); // the file's colours
      }
      if (command) await startInTerminal(page, command);
      else {
        await expect.poll(() => terminalText(page), { timeout: 120_000 }).toMatch(/[$#]\s*$/m);
        await page.locator(".step-card").getByRole("button", { name: "Run in terminal" }).first().click();
        await page.waitForTimeout(500);
        await page.keyboard.press("Enter"); // the button only types the command
      }
      // The program has ended when its text stands still in front of a prompt.
      let last = "";
      for (let quiet = 0, n = 0; quiet < 3 && n < 90; n++) {
        await page.waitForTimeout(1000);
        const now = await terminalText(page);
        quiet = now === last && /[$#]\s*$/.test(now.trimEnd()) ? quiet + 1 : 0;
        last = now;
      }
      await page.mouse.move(5, 5);
      await page.locator(".step-card").first().evaluate((card) => {
        for (let e: HTMLElement | null = card as HTMLElement; e; e = e.parentElement) e.scrollTop = 0; // the title again
      });
      await page.evaluate(() => (document.activeElement as HTMLElement | null)?.blur());
      const name = `${lab}-${String(at + 1).padStart(2, "0")}-${chapter.replace(/^\d+-/, "")}`;
      mkdirSync(shots, { recursive: true });
      await page.screenshot({ path: join(shots, `${name}.png`) });
      const what = `${info.title} · Ch ${at + 1}, ${info.chapters[at].title}`;
      writeFileSync(join(shots, `${name}.json`), JSON.stringify({ file: `${name}.png`, caption: `labbox · ${what}`,
        alt: `A LabBox lab, ${info.title} (chapter ${at + 1}, ${info.chapters[at].title}): the lesson, the editor and a live terminal` }));
    } finally {
      await page.request.post(`/api/labs/${lab}/workspace/stop`, { headers: me.headers });
    }
  });
}

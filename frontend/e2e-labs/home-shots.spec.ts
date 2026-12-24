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
import { LABS, newLearner, openChapter, saveSolution, startInTerminal, terminalText } from "./learner";

// Only scenes that call no AI model: a test site answers with its fake one, and a picture must show what a learner gets.
// `run` stands in for the scene's first Run button; `solved` saves the chapter's finished files first.
type Scene = { lab: string; chapter: string; title: string; run?: string; solved?: boolean };
const SCENES: Scene[] = [
  { lab: "agent-from-scratch", chapter: "many-tools", title: "Worked example: a decorator, and a look inside a function" },
  { lab: "langgraph", chapter: "durable", title: "See the double order first" },
  { lab: "langchain", chapter: "tokens", title: "Which way of writing is cheapest?", run: "cd /workspace/02-tokens && python main.py", solved: true },
  { lab: "langchain4j", chapter: "embeddings", title: "Suitcase finds baggage", run: "cd /workspace/05-embeddings && mvn -q compile exec:java", solved: true },
  { lab: "rag-vector-databases", chapter: "embeddings", title: "A text as a point in space" },
  { lab: "mcp-servers", chapter: "stdio", title: "Your turn: mcp.json", solved: true },
  { lab: "agent-security", chapter: "meet-berthdesk", title: "Run Berthdesk against a model that obeys everything" },
  { lab: "evals-and-observability", chapter: "tool-calls", title: "Worked example: c001's path" },
  { lab: "forward-deployed-engineer", chapter: "messy-data", title: "Look before you clean" },
  { lab: "python-basics", chapter: "sorting-and-comprehensions", title: "zip and enumerate: two lists side by side, and a number in front" },
  { lab: "java-basics", chapter: "03-decisions", title: "Change the facts, change the path" },
  { lab: "javascript-basics", chapter: "06-arrays", title: "The sort mystery, solved" },
  { lab: "go-basics", chapter: "13-goroutines", title: "Three workers, and a channel that ends" },
  { lab: "rust-basics", chapter: "why-rust", title: "Worked example: a program in Rust" },
  { lab: "spring-boot-first-api", chapter: "02-maven-and-the-project", title: "Look inside the jar" },
  { lab: "fastapi-first-api", chapter: "databases", title: "Worked example: saving a report, with its SQL" },
  { lab: "express-api", chapter: "validation", title: "What zod says, field by field" },
  { lab: "redis-in-practice", chapter: "why-redis", title: "Ask the same question two ways" },
  { lab: "sql-from-zero", chapter: "window-functions", title: "Your turn: the operators' league table", solved: true },
  { lab: "postgres-transactions-and-locks", chapter: "capstone", title: "What the database says at 02:05" },
  { lab: "rate-limiter", chapter: "01-shared-limit", title: "Will one Redis be enough? Do the sum first" },
  { lab: "linux-on-call", chapter: "01-reading-logs", title: "awk: a tool that understands columns" },
  { lab: "git-without-fear", chapter: "history", title: "Worked example: looking inside one commit" },
  { lab: "docker-start-to-ship", chapter: "images-are-layers", title: "The history of an image" },
  { lab: "kubernetes-from-zero", chapter: "api-objects", title: "Every kind of object" },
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

for (const { lab, chapter, title, run, solved } of SCENES.filter((s) => !only.length || only.includes(s.lab))) {
  test(`${lab}: ${title}`, async ({ page }) => {
    test.setTimeout(10 * 60_000);
    const me = await newLearner(page);
    const info = (await (await page.request.get(`/api/labs/${lab}`, { headers: me.headers })).json()) as { title: string; ide: boolean; chapters: { id: string; title: string; folder: string | null }[] };
    const at = info.chapters.findIndex((c) => c.id === chapter);
    const file = readFileSync(join(LABS, lab, "lab.yaml"), "utf8").split(`- id: ${chapter}\n`)[1].match(/file: (\S+)/)![1];
    await page.evaluate(() => {
      localStorage.setItem("labbox.editor", JSON.stringify("vscode"));
      localStorage.setItem("labbox.enterHints", "3"); // no "Press Enter" message over the picture
    });
    try {
      await openChapter(page, lab, chapter);
      if (solved) await saveSolution(page, me, lab, info.chapters[at].folder ?? chapter);
      await page.locator(".step-dots button").nth(sceneNumber(join(LABS, lab, file), title) - 1).click();
      if (info.ide !== false) { // VS Code, once it shows the scene's own file (or the chapter's, when the scene names none)
        const code = page.frameLocator("iframe.ide-frame");
        await expect(code.locator(".tabs-container .tab").first()).toBeVisible({ timeout: 180_000 });
        await page.waitForTimeout(4000); // the file's colours
      }
      if (run) await startInTerminal(page, run);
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

/* An impatient learner (24 December): clicks at random and quickly through chapters, scenes, Read and Action mode, Check, hints,
   questions, terminals, reloads, now and then Stop or Reset, and types a word into the open file in between. The page must never
   break, the server never answer with an error of its own, and when the dust settles the lesson on the screen must be the chosen
   chapter's, the open file one of its folder, the terminal alive, and every word typed since the last Reset in exactly one file
   on the machine. The clicks come from a seed, so a failure can be played again.

     LABBOX_LABS=python-basics,express-api npm run test:labs -- impatient.spec.ts
     IMPATIENT_SEED=7 IMPATIENT_CLICKS=120 LABBOX_LABS=express-api npm run test:labs -- impatient.spec.ts
     IMPATIENT_EDITOR=vscode LABBOX_LABS=express-api npm run test:labs -- impatient.spec.ts */
import { expect, test, type Page } from "@playwright/test";
import { execFileSync } from "node:child_process";
import { existsSync, readdirSync } from "node:fs";
import { join } from "node:path";
import { LABS, inTerminal, newLearner } from "./learner";

const only = (process.env.LABBOX_LABS ?? "").split(",").filter(Boolean);
const labs = readdirSync(LABS).filter((l) => existsSync(join(LABS, l, "lab.yaml")) && l !== "challenges" && (!only.length || only.includes(l)));
const CLICKS = Number(process.env.IMPATIENT_CLICKS ?? 60);
const vscode = process.env.IMPATIENT_EDITOR === "vscode"; // else the Lite editor
const SEEDS = (process.env.IMPATIENT_SEED ?? "1").split(",").map(Number);

type Chapter = { id: string; title: string; folder: string | null };

/** The same numbers for the same seed (mulberry32). */
function dice(seed: number): () => number {
  let a = seed * 0x9e3779b1;
  return () => {
    a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

for (const lab of labs) {
  for (const seed of SEEDS) {
    test(`${lab}: an impatient learner (seed ${seed})`, async ({ page }) => {
      test.setTimeout(12 * 60_000);
      const me = await newLearner(page);
      if (vscode) await page.evaluate(() => localStorage.setItem("labbox.editor", JSON.stringify("vscode")));
      const get = async (path: string) => (await page.request.get(path, { headers: me.headers })).json();
      const chapters = ((await get(`/api/labs/${lab}`)) as { chapters: Chapter[] }).chapters;
      const roll = dice(seed), pick = <T,>(xs: T[]): T => xs[Math.floor(roll() * xs.length)];
      const did: string[] = [], wrong: string[] = [], seen = new Set<string>();
      const say = (w: string) => { if (!seen.has(w)) { seen.add(w); wrong.push(`${w}   [after: ${did.slice(-6).join(" > ")}]`); } };
      // This computer's own hiccup, not the page's: when Docker adds a network, Chrome drops what it was loading (an editor's part too).
      let hiccup = 0;
      page.on("requestfailed", (r) => { if (/ERR_NETWORK_CHANGED/.test(r.failure()?.errorText ?? "")) hiccup = Date.now(); });
      page.on("pageerror", (e) => {
        const at = Date.now(), text = String(e.stack ?? e).slice(0, 1200);
        setTimeout(() => { if (Math.abs(hiccup - at) > 5000 || !/dynamically imported module|^Event$/.test(String(e))) say(`the page broke: ${text}`); }, 1000);
      });
      page.on("dialog", (d) => { // the only question of the browser that a click here may bring
        if (!/^Reset this lab\?/.test(d.message()) && d.type() !== "beforeunload") say(`the page asks: ${d.message().slice(0, 160)}`);
        void d.accept();
      });
      page.on("response", (r) => { if (r.url().includes("/api/") && r.status() >= 500 && r.status() !== 503) say(`${r.status()} from ${new URL(r.url()).pathname}`); });

      await page.goto(`/labs/${lab}`);
      await expect(page.locator(".status-label")).toHaveText("Running", { timeout: 240_000 });

      const click = async (p: Page, sel: string, nth = 0) => {
        const el = p.locator(sel).nth(nth);
        if (!(await el.isVisible().catch(() => false)) || !(await el.isEnabled().catch(() => false))) return false;
        return el.click({ timeout: 1500 }).then(() => true, () => false);
      };
      const footer = (name: RegExp) => page.locator(".footer-actions").getByRole("button", { name });
      const press = async (name: RegExp) => { const b = footer(name).first(); if (await b.isVisible().catch(() => false) && await b.isEnabled().catch(() => false)) await b.click({ timeout: 1500 }).catch(() => {}); };
      // Words typed into the open file. A reload, another chapter, Stop or a Check right afterwards must not lose one.
      const editor = vscode ? page.frameLocator("iframe.ide-frame").locator(".editor-instance .view-lines").first() : page.locator(".editor-pane .monaco-editor .view-lines").first();
      let words: string[] = [], n = 0;
      const typeAWord = async () => {
        if (!(await editor.isVisible().catch(() => false)) || !(await editor.click({ timeout: 1500 }).then(() => true, () => false))) return;
        const word = `zq${seed}x${++n}${Array.from({ length: 6 }, () => String.fromCharCode(97 + Math.floor(roll() * 26))).join("")}q`;
        await page.keyboard.press("Control+End");
        await page.keyboard.press("Enter");
        await page.keyboard.type(word);
        did.push(word);
        words.push(word);
      };
      const moves: [number, string, () => Promise<unknown>][] = [
        [5, "typing", typeAWord],
        [6, "another chapter", async () => { const c = pick(chapters); did.push(c.id); await page.locator("#chapter-select").selectOption(c.id, { timeout: 1500 }).catch(() => {}); }],
        [9, "Continue", () => press(/Continue/)],
        [3, "Back", () => press(/Back/)],
        [3, "a scene", async () => { const n = await page.locator(".dot").count(); if (n) await click(page, ".dot", Math.floor(roll() * n)); }],
        [4, "an answer", async () => { const n = await page.locator(".predict-option").count(); if (n) await click(page, ".predict-option", Math.floor(roll() * n)); }],
        [3, "Check", () => press(/^Check$/)],
        [2, "a hint", () => press(/hint/i)],
        [2, "Read or Action", async () => { await click(page, "[aria-label='Mode'] button", Math.floor(roll() * 2)); }],
        [1, "hide or show the lesson", async () => { await click(page, ".lesson-hide") || await click(page, ".lesson-rail .panel-toggle"); }],
        [1, "another terminal", async () => { await page.getByRole("button", { name: "Open another terminal" }).click({ timeout: 800 }).catch(() => {}); }],
        [1, "close the results", async () => { await page.getByRole("button", { name: "Close results" }).click({ timeout: 500 }).catch(() => {}); }],
        [0.7, "reload", () => page.reload()],
        [0.4, "Stop machine", async () => { if (await click(page, "button:has-text('Machine')")) await page.getByRole("menuitem", { name: /Stop/ }).or(page.getByRole("button", { name: /^Stop/ })).first().click({ timeout: 800 }).catch(() => {}); }],
        [0.3, "Reset lab", async () => { words = []; if (await click(page, "button:has-text('Machine')")) await page.getByRole("menuitem", { name: /Reset/ }).or(page.getByRole("button", { name: /^Reset/ })).first().click({ timeout: 800 }).catch(() => {}); }],
      ];
      const total = moves.reduce((n, [w]) => n + w, 0);
      for (let i = 0; i < CLICKS; i++) {
        let r = roll() * total;
        const move = moves.find(([w]) => (r -= w) < 0) ?? moves[0];
        did.push(move[1]);
        await move[2]();
        await page.waitForTimeout(Math.floor(roll() ** 2 * 900)); // mostly quick, sometimes a moment of reading
        for (const t of await page.locator(".toast.toast-error").allInnerTexts().catch(() => [])) {
          // Right after a Stop or a Reset, a chapter's preparation or a Check ends with this calm message; that is as it should be.
          if (/was stopped or reset while/.test(t) && did.slice(-30).some((d) => d === "Stop machine" || d === "Reset lab")) continue;
          say(`message: ${t.replace(/\s+/g, " ").slice(0, 200)}`);
        }
        if (!(await page.locator(".lab-page, .center-screen, .lab-loading").first().isVisible().catch(() => false))) {
          await page.waitForTimeout(3000); // a reload takes a moment
          if (!(await page.locator(".lab-page, .center-screen").first().isVisible().catch(() => false))) say(`no lab on the page: ${(await page.locator("body").innerText()).slice(0, 160)}`);
        }
      }

      // The dust settles: Action mode, the machine running, no Check and no setup under way.
      await page.locator("[aria-label='Mode'] button", { hasText: "Action" }).click().catch(() => {});
      if (await page.locator(".lesson-rail .panel-toggle").first().isVisible().catch(() => false)) await page.locator(".lesson-rail .panel-toggle").first().click();
      if (!/Running|Starting/.test(await page.locator(".status-label").innerText())) {
        await page.locator("button", { hasText: "Machine" }).first().click();
        await page.getByRole("menuitem", { name: /Start/ }).or(page.getByRole("button", { name: /^Start/ })).first().click();
      }
      await expect(page.locator(".status-label")).toHaveText("Running", { timeout: 240_000 });
      await expect(footer(/^Check$/).first()).toBeEnabled({ timeout: 420_000 });
      await expect(page.locator(".setup-banner")).toHaveCount(0, { timeout: 420_000 });
      await page.waitForTimeout(1500);

      const id = await page.locator("#chapter-select").inputValue();
      const chapter = chapters.find((c) => c.id === id)!;
      const steps = ((await get(`/api/labs/${lab}/chapters/${id}`)) as { steps: { title: string }[] }).steps;
      const count = (await page.locator(".step-count").innerText()).match(/Scene (\d+) of (\d+)/)!;
      if (Number(count[2]) !== steps.length) say(`chapter ${id} has ${steps.length} scenes, the page says ${count[2]}`);
      const shown = (await page.locator("#step-title").innerText().catch(() => "")).trim();
      const wanted = steps[Number(count[1]) - 1].title;
      if (wanted && shown && shown !== wanted) say(`scene ${count[1]} of ${id} is "${wanted}", the page shows "${shown}"`);
      // The Lite editor: a chapter's own folder, or a file outside all chapter folders.
      const folders = new Set(chapters.map((c) => c.folder ?? c.id));
      const own = (await (await page.request.post(`/api/labs/${lab}/chapters/${id}/focus`, { headers: me.headers, data: { ide: false } })).json()) as { path: string | null };
      const folder = chapter.folder ?? chapter.id;
      const fits = (path: string) => !path.includes("/") || !folders.has(path.split("/")[0]) || path.split("/")[0] === folder;
      const openFile = async () => (vscode
        ? (await page.frameLocator("iframe.ide-frame").locator(".breadcrumbs-control").first().innerText({ timeout: 1000 }).catch(() => "")).trim().replace(/\s*\n\s*/g, "/")
        : (await page.locator(".tab.active").count()) ? await page.locator(".tab.active").first().getAttribute("title") : "") ?? "";
      if (own.path) {
        let open = await openFile();
        for (let i = 0; i < (vscode ? 120 : 30) && (!open || !fits(open)); i++) { await page.waitForTimeout(500); open = await openFile(); }
        if (!open) say(`chapter ${id}: no file is open`);
        else if (!fits(open)) say(`chapter ${id} shows ${open}`);
      }
      if (await page.locator(".editor-note").count()) say(`a note over the editor: ${(await page.locator(".editor-note").first().innerText()).replace(/\s+/g, " ")}`);
      console.log(`${lab}, seed ${seed}: ${n} words typed, ${words.length} of them since the last Reset`);
      for (const word of words) {
        const where = () => { try { return execFileSync("docker", ["exec", me.machine(), "grep", "-rl", "--", word, "/workspace"]).toString().trim().split("\n").filter(Boolean); } catch { return []; } };
        let found = where();
        for (let i = 0; i < 20 && found.length !== 1; i++) { await page.waitForTimeout(500); found = where(); }
        if (found.length !== 1) say(`the typed word ${word} is in ${found.length ? found.join(" and ") : "no file"}`);
      }
      if ((await inTerminal(page, "true", 90)) !== "0") say("the terminal does not answer");
      await page.request.post(`/api/labs/${lab}/workspace/stop`, { headers: me.headers });
      expect(wrong, `clicks: ${did.join(" > ")}`).toEqual([]);
    });
  }
}

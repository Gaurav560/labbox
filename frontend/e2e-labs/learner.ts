/* What a learner does on the lab page, for the browser tests of whole labs: sign in, open a chapter, save files as the
   editor saves them, type in the terminal. */
import { expect, type Page } from "@playwright/test";
import { execFileSync } from "node:child_process";
import { existsSync, readFileSync, readdirSync, statSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import { quietJarvis, signIn, skipAddressQuestion } from "../e2e/signin";

// The labs that the tested site serves: another copy of the repository can be named with LABBOX_LABS_DIR.
export const LABS = process.env.LABBOX_LABS_DIR || fileURLToPath(new URL("../../labs", import.meta.url));

export type Learner = { headers: Record<string, string>; machine: () => string };

/** Every file below a folder, as paths relative to it. */
export function filesIn(folder: string, below = ""): string[] {
  if (!existsSync(join(folder, below))) return [];
  return readdirSync(join(folder, below)).flatMap((name) => {
    const rel = below ? `${below}/${name}` : name;
    return statSync(join(folder, rel)).isDirectory() ? filesIn(folder, rel) : [rel];
  });
}

/** A fresh account in the Lite editor, without Jarvis and without his question over the page's corner. */
export async function newLearner(page: Page): Promise<Learner> {
  const token = await signIn(page, `el${Date.now() % 1_000_000_000}${Math.floor(Math.random() * 90 + 10)}`, { first: true });
  const headers = { Authorization: `Bearer ${token}` };
  await quietJarvis(page, token);
  await skipAddressQuestion(page.request, token);
  await page.evaluate(() => localStorage.setItem("labbox.editor", JSON.stringify("classic")));
  const user = (await (await page.request.get("/api/me", { headers })).json()).id as number;
  const machine = () => execFileSync("docker", ["ps", "-q", "--filter", `label=labbox.user=${user}`, "--filter", "label=labbox.kind=workspace"]).toString().trim();
  return { headers, machine };
}

/** Open the chapter: the machine starts, then the chapter prepares itself on it. */
export async function openChapter(page: Page, lab: string, chapter: string): Promise<void> {
  await page.goto(`/labs/${lab}?chapter=${chapter}`);
  await expect(page.locator(".status-label")).toHaveText("Running", { timeout: 240_000 });
  await expect(page.locator(".step-card, .lesson").first()).toBeVisible({ timeout: 60_000 });
  await page.waitForTimeout(400);
  await expect(page.locator(".setup-banner")).toHaveCount(0, { timeout: 420_000 });
  await expect(page.locator(".busy-banner")).toHaveCount(0); // a chapter that could not prepare itself says so there, for as long as it stays
}

/** The chapter's solution files, saved as the editor saves them. */
export async function saveSolution(page: Page, me: Learner, lab: string, folder: string): Promise<void> {
  // A few small labs have one file for the whole lab instead of a folder for each chapter.
  const own = existsSync(join(LABS, lab, "solution", folder)) ? `${folder}/` : "";
  const files = own || !filesIn(join(LABS, lab, "solution")).some((f) => f.includes("/")) ? filesIn(join(LABS, lab, "solution", own)) : [];
  for (const rel of files.filter((f) => own || !/^(apply\.sh|README\.md)$/.test(f))) {
    const bytes = readFileSync(join(LABS, lab, "solution", own, rel));
    const text = bytes.toString("utf8");
    const saved = Buffer.from(text, "utf8").equals(bytes)
      ? await page.request.put(`/api/labs/${lab}/files/content`, { headers: me.headers, data: { path: own + rel, content: text } })
      : null;
    if (!saved?.ok()) {
      execFileSync("docker", ["exec", "-u", "1000", me.machine(), "mkdir", "-p", `/workspace/${own}${rel}`.replace(/\/[^/]*$/, "")]);
      execFileSync("docker", ["cp", "-q", join(LABS, lab, "solution", own, rel), `${me.machine()}:/workspace/${own}${rel}`]);
    }
  }
  // "Delete RollbackConfirmation.java", "Delete ApiKeyFilter": a file that the task tells the learner to remove.
  const told = readFileSync(join(LABS, lab, "lab.yaml"), "utf8").match(/^.*\b[Dd]elete\b.*$/gm)?.join("\n") ?? "";
  const named = (file: string) => told.includes(file) || (file.split(".")[0].length > 8 && new RegExp(`\\b${file.split(".")[0]}\\b`).test(told));
  for (const rel of own ? filesIn(join(LABS, lab, "starter", own)).filter((f) => !files.includes(f) && named(f.split("/").at(-1)!)) : []) {
    await page.request.delete(`/api/labs/${lab}/files?path=${encodeURIComponent(own + rel)}`, { headers: me.headers });
  }
}

export const terminalText = (page: Page) => page.locator(".xterm-rows").first().innerText();

async function atPrompt(page: Page): Promise<void> {
  // The results of a check lie over the terminal until the learner closes them.
  const close = page.getByRole("button", { name: "Close results" });
  if (await close.isVisible()) await close.click();
  await page.locator(".bottom-tab", { hasText: /^\s*Terminal/ }).first().click().catch(() => {});
  await page.locator(".xterm").first().click();
  // A Kubernetes machine says "Starting this machine's Docker and Kubernetes..." first: on a busy computer, minutes.
  await expect.poll(() => terminalText(page), { timeout: 300_000 }).toMatch(/[$#]\s*$/m);
}

/** Type one command in the lab's terminal and leave it running (a server). */
export async function startInTerminal(page: Page, command: string): Promise<void> {
  await atPrompt(page);
  await page.keyboard.type(command);
  await page.keyboard.press("Enter");
}

/** Type one command in the lab's terminal and wait until it ends. Returns its exit code. */
export async function inTerminal(page: Page, command: string, seconds: number): Promise<string> {
  await atPrompt(page);
  const mark = Math.random().toString(36).slice(2, 8); // the typed line itself must not look like the answer
  await page.keyboard.type(`${command}; echo "end-""${mark}-$?"`);
  await page.keyboard.press("Enter");
  const done = new RegExp(`end-${mark}-(\\d+)`);
  await expect.poll(async () => done.test((await terminalText(page)).replace(/\n/g, "")), { timeout: seconds * 1000 }).toBeTruthy();
  return (await terminalText(page)).replace(/\n/g, "").match(done)![1];
}

/** What a chapter needs done on the machine besides its files: its own apply.sh, or its part of the lab's one script. */
export function commandsFor(lab: string, folder: string): string {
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

/** The chapter's tasks, done: its files, then what must be run in the terminal. Returns what went wrong. */
export async function doTasks(page: Page, me: Learner, lab: string, folder: string): Promise<string[]> {
  const problems: string[] = [];
  await saveSolution(page, me, lab, folder);
  const commands = commandsFor(lab, folder);
  if (!commands) return problems;
  const script = await page.request.put(`/api/labs/${lab}/files/content`, { headers: me.headers, data: { path: ".solve.sh", content: `set -e\n${commands}\n` } });
  if (!script.ok()) problems.push(`a file cannot be saved: ${script.status()} ${(await script.text()).slice(0, 200)}`);
  const code = await inTerminal(page, "bash /workspace/.solve.sh >/tmp/solve.log 2>&1", 420);
  if (code !== "0") problems.push(`the solution's commands ended with ${code}: ${execFileSync("docker", ["exec", me.machine(), "tail", "-c", "300", "/tmp/solve.log"]).toString()}`);
  await page.request.delete(`/api/labs/${lab}/files?path=.solve.sh`, { headers: me.headers });
  return problems;
}

/** Press Check and read its answer, like "2 of 2". */
export async function pressCheck(page: Page): Promise<string> {
  const title = page.locator(".drawer-title").filter({ hasText: /\d+ of \d+ passed|coming up/ });
  // This computer's own hiccup: when Docker adds a network, Chrome drops what is on its way. The page says so, and a learner presses again.
  const lost = page.locator(".toast").filter({ hasText: /Check did not run: LabBox could not be reached/ });
  for (let n = 0; n < 4; n++) {
    await page.locator(".footer-actions").getByRole("button", { name: "Check" }).click();
    await expect(title.or(lost).first()).toBeVisible({ timeout: 420_000 });
    if (await title.count()) break;
    await expect(lost).toHaveCount(0, { timeout: 30_000 });
  }
  await expect(title).toBeVisible();
  return (await title.innerText()).match(/\d+ of \d+/)?.[0] ?? "0 of 0";
}

export const checkSays = async (page: Page) =>
  (await page.locator(".check-drawer, .drawer").first().innerText().catch(() => "")).replace(/\s+/g, " ").slice(0, 700);

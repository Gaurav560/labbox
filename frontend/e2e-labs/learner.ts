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
}

export const terminalText = (page: Page) => page.locator(".xterm-rows").first().innerText();

async function atPrompt(page: Page): Promise<void> {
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

// The design check hook (owner, 9 December: "figma and playwright hooks"). Claude Code runs this after every Edit or
// Write (PostToolUse). It acts only on files of the design/next frontend (localhost:5176): it opens the pages that file
// affects at 1440 and 390 px in the system Chrome, signed in as one fixed check account, and looks for what breaks a
// page: sideways scrolling, script errors, and failed loads. Screenshots go to SHOTS for a look. On a problem it exits 2
// with the findings on stderr (Claude Code shows them to Claude); otherwise it exits 0 silently. It runs at most once
// every 20 seconds (a burst of edits is checked once) and gives up quietly when 5176 is not running.
import { chromium } from "@playwright/test";
import { existsSync, mkdirSync, readFileSync, statSync, writeFileSync } from "node:fs";

const ROOT = "/home/gaurav/labs_poc_next/frontend/src/";
const BASE = process.env.DESIGN_CHECK_URL ?? "http://localhost:5176";
const STATE = "/tmp/claude-1000/design-check";
const SHOTS = `${STATE}/shots`;
const USER = "designcheck_hook";

const input = JSON.parse(readFileSync(0, "utf8") || "{}");
const file = input.tool_input?.file_path ?? input.tool_response?.filePath ?? "";
if (!file.startsWith(ROOT)) process.exit(0);

mkdirSync(SHOTS, { recursive: true });
const stamp = `${STATE}/last-run`;
if (existsSync(stamp) && Date.now() - statSync(stamp).mtimeMs < 20_000) process.exit(0);
writeFileSync(stamp, file);

// Which pages a file affects (a shared file: the main ones).
const name = file.slice(ROOT.length);
const MAP = [
  [/HomePage/, ["/"]],
  [/InfoPages|Pricing/, ["/pricing", "/faq"]],
  [/Leaderboard/, ["/leaderboard"]],
  [/Challenges/, ["/challenges"]],
  [/Quiz/, ["/quiz"]],
  [/CoursePage|SkillMap|Metro/, ["/courses/python-basics"]],
  [/LabPage|lesson\/|StatusBar|Terminal|Editor/, ["/labs/python-basics"]],
  [/LabsPage|Dashboard|Continue/, ["/labs"]],
  [/Login|Onboarding/, ["/login"]],
  [/Admin/, ["/admin"]],
];
const routes = MAP.find(([re]) => re.test(name))?.[1] ?? ["/", "/labs", "/courses/python-basics"];

let browser;
try {
  browser = await chromium.launch({ channel: "chrome" });
} catch {
  process.exit(0); // no browser here: nothing to check
}
const problems = [];
try {
  const ctx = await browser.newContext({ baseURL: BASE });
  try {
    const probe = await ctx.request.get("/", { timeout: 4000 });
    if (!probe.ok()) throw new Error("down");
  } catch {
    process.exit(0); // 5176 is not running
  }
  let r = await ctx.request.post("/api/auth/login", { data: { username: USER, password: "designcheck123" } });
  if (!r.ok()) r = await ctx.request.post("/api/auth/signup", { data: { username: USER, password: "designcheck123" } });
  for (const width of [1440, 390]) {
    const page = await ctx.newPage();
    await page.setViewportSize({ width, height: width > 500 ? 900 : 844 });
    const errors = [];
    page.on("pageerror", (e) => errors.push(`script error: ${String(e).slice(0, 160)}`));
    page.on("console", (m) => { if (m.type() === "error" && !/favicon|ERR_NETWORK_CHANGED|401/.test(m.text())) errors.push(`console: ${m.text().slice(0, 160)}`); });
    page.on("requestfailed", (q) => { if (!/ws|websocket|hmr/i.test(q.url())) errors.push(`load failed: ${q.url().replace(BASE, "")}`); });
    for (const route of routes) {
      errors.length = 0;
      await page.goto(route, { waitUntil: "domcontentloaded", timeout: 20_000 }).catch((e) => errors.push(`open: ${e.message.slice(0, 120)}`));
      await page.waitForLoadState("networkidle", { timeout: 8000 }).catch(() => {});
      const m = await page.evaluate(() => {
        const vw = document.documentElement.clientWidth;
        const wide = [...document.querySelectorAll("body *")].filter((el) => {
          const b = el.getBoundingClientRect();
          return b.width > 0 && b.right > vw + 1 && getComputedStyle(el).position !== "fixed";
        }).slice(0, 3).map((el) => `${el.tagName.toLowerCase()}.${[...el.classList].slice(0, 2).join(".")}`);
        const small = window.innerWidth < 500 ? [...document.querySelectorAll("a, button, [role=button], input, select")].filter((el) => {
          const b = el.getBoundingClientRect();
          return b.width > 0 && b.height > 0 && (b.height < 32 || b.width < 32) && !el.closest("p, li, td");
        }).length : 0;
        return { sw: document.documentElement.scrollWidth, vw, wide, small, empty: document.body.innerText.trim().length < 20 };
      });
      const shot = `${SHOTS}/${route === "/" ? "home" : route.replace(/\W+/g, "_").replace(/^_/, "")}-${width}.png`;
      await page.screenshot({ path: shot }).catch(() => {});
      const at = `${route} at ${width}px`;
      if (m.sw > m.vw + 1) problems.push(`${at}: scrolls sideways (${m.sw}px wide); widest: ${m.wide.join(", ")}`);
      if (m.empty) problems.push(`${at}: the page is blank`);
      if (m.small > 0) problems.push(`${at}: ${m.small} controls smaller than 32px (taps need 44px)`);
      for (const e of [...new Set(errors)].slice(0, 3)) problems.push(`${at}: ${e}`);
    }
    await page.close();
  }
} finally {
  await browser.close();
}
if (problems.length) {
  process.stderr.write(`Design check after editing ${name} (screenshots in ${SHOTS}):\n- ${problems.join("\n- ")}\n`);
  process.exit(2);
}
process.exit(0);

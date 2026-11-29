// Hidden checks for "Express, a real API" (Hivelog). One @@RESULT line per task; never prints a solution.
// Each chapter loads only its own folder, so a mistake in one chapter never breaks another chapter's check.
const path = require("node:path");
const fs = require("node:fs");
const request = require("supertest");

const W = process.env.LABBOX_WORKSPACE || "/check/workspace";
const CHAPTER = process.env.LABBOX_CHAPTER || "";
const TASKS = new Set((process.env.LABBOX_TASKS || "").split(",").filter(Boolean));

function report(task, passed, message, expected, actual) {
  const r = { task, passed, message: passed ? message : "Not yet: " + message };
  const cut = (v) => (String(v).length > 300 ? String(v).slice(0, 300) + " ..." : String(v));
  if (expected !== undefined) Object.assign(r, { expected: cut(expected), actual: cut(actual) });
  console.log("@@RESULT " + JSON.stringify(r));
}

class Fail extends Error {
  constructor(message, expected, actual) {
    super(message);
    this.expected = expected;
    this.actual = actual;
  }
}
const fail = (message, expected, actual) => { throw new Fail(message, expected, actual); };
const show = (v) => (typeof v === "string" ? v : JSON.stringify(v));

/** Loads a chapter's app.js fresh (every file of the chapter folder is reloaded). */
function loadApp(folder, file = "app.js") {
  const dir = path.join(W, folder);
  for (const key of Object.keys(require.cache)) if (key.startsWith(dir + path.sep)) delete require.cache[key];
  const full = path.join(dir, file);
  if (!fs.existsSync(full)) fail(`${folder}/${file} is missing. Press Reset lab to get the chapter's files back.`);
  let app;
  try {
    app = require(full);
  } catch (e) {
    const where = (e.stack || "").split("\n").find((l) => l.includes(dir)) || "";
    fail(`${folder}/${file} does not load: ${e.message.split("\n")[0]}${where ? " (" + where.trim() + ")" : ""}. Run node server.js and read the error.`);
  }
  if (typeof app !== "function") fail(`${folder}/${file} must end with module.exports = app.`);
  return app;
}

/** Sends one request to the app, without opening a port. */
async function call(app, method, url, body, headers = {}) {
  let r = request(app)[method.toLowerCase()](url);
  for (const [k, v] of Object.entries(headers)) r = r.set(k, v);
  if (body !== undefined) r = r.send(body);
  return r;
}

function expectStatus(res, want, what) {
  if (res.status !== want) {
    const hint = res.status === 404 && want !== 404 ? " (404 usually means the route is missing, or its path is spelt differently)" : "";
    fail(`${what} should answer ${want}, but it answered ${res.status}${hint}.`, want, res.status);
  }
}

function expectJson(res, what) {
  if (!/application\/json/.test(res.headers["content-type"] || "")) {
    fail(`${what} should answer with JSON (use res.json(...)).`, "application/json", res.headers["content-type"] || "no Content-Type");
  }
}

const CHECKS = {};
const PASS = {};
function chapter(id, folder, tasks) {
  CHECKS[id] = { folder, tasks };
}

// ---------- chapter 1: welcome ----------
const APIARIES = [
  { id: 1, name: "Manghar Ridge", village: "Manghar" },
  { id: 2, name: "Bhilar Orchard", village: "Bhilar" },
  { id: 3, name: "Tapola Lakeside", village: "Tapola" },
];

PASS.first_run = "GET /health answers JSON: a route is a method, a path and a function, and res.json sends any object.";
PASS.hello_route = "GET /apiaries sends the whole array as JSON. Any client, a phone or a browser, can read it now.";
chapter("welcome", "01-welcome", {
  async first_run(f) {
    const res = await call(loadApp(f), "GET", "/health");
    expectStatus(res, 200, "GET /health");
    expectJson(res, "GET /health");
    if (res.body.status !== "ok") fail('The JSON needs status: "ok".', '{"status":"ok","hives":7}', res.text);
    if (res.body.hives !== 7) {
      fail("hives should be the number of hives: hives.length counts them (7).", '{"status":"ok","hives":7}', res.text);
    }
  },
  async hello_route(f) {
    const res = await call(loadApp(f), "GET", "/apiaries");
    expectStatus(res, 200, "GET /apiaries");
    expectJson(res, "GET /apiaries");
    if (show(res.body) !== show(APIARIES)) fail("GET /apiaries should send the whole apiaries array, as it is.", show(APIARIES), res.text);
  },
});

// ---------- run ----------
(async () => {
  const chapters = CHAPTER ? [CHAPTER] : Object.keys(CHECKS);
  for (const id of chapters) {
    const ch = CHECKS[id];
    if (!ch) continue;
    for (const [task, fn] of Object.entries(ch.tasks)) {
      if (TASKS.size && !TASKS.has(task)) continue;
      try {
        await fn(ch.folder);
        report(task, true, PASS[task] || "ok");
      } catch (e) {
        if (e instanceof Fail) report(task, false, e.message, e.expected, e.actual);
        else report(task, false, `the check stopped with an error: ${String(e.message || e).split("\n")[0]}`);
      }
    }
  }
  process.exit(0);
})();

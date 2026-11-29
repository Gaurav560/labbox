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
  let r = request(app)[method.toLowerCase()](url).timeout({ response: 3000, deadline: 5000 });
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

// ---------- chapter 2: how the web works (Node's http module, no Express) ----------
function loadHandler(folder) {
  return loadApp(folder, "raw-server.js");
}
const HIVES = require("/check/tests/hives.json");

PASS.raw_server = "GET /hives answered by hand: a status line, a Content-Type header and JSON text in the body. Express does exactly this for you.";
PASS.status_codes = "405 with an Allow header and 404 with a JSON body: every request gets an honest answer, even the wrong ones.";
chapter("how-the-web-works", "02-how-the-web-works", {
  async raw_server(f) {
    const res = await call(loadHandler(f), "GET", "/hives");
    expectStatus(res, 200, "GET /hives");
    expectJson(res, "GET /hives");
    if (show(res.body) !== show(HIVES)) fail("The body should be the hives array, as JSON text: JSON.stringify(hives).", "the 7 hives", res.text);
  },
  async status_codes(f) {
    const h = loadHandler(f);
    const post = await call(h, "POST", "/hives");
    expectStatus(post, 405, "POST /hives");
    if ((post.headers.allow || "") !== "GET") fail("A 405 must say which methods are allowed, in the Allow header.", "Allow: GET", post.headers.allow || "no Allow header");
    if (post.body?.error !== "method not allowed") fail('The 405 body should be {"error":"method not allowed"}.', '{"error":"method not allowed"}', post.text);
    const missing = await call(h, "GET", "/queens");
    expectStatus(missing, 404, "GET /queens (a path Hivelog does not have)");
    expectJson(missing, "The 404");
    if (missing.body?.error !== "not found") fail('The 404 body should be {"error":"not found"}.', '{"error":"not found"}', missing.text);
    const home = await call(h, "GET", "/");
    expectStatus(home, 200, "GET / (keep the home route)");
  },
});

// ---------- chapter 3: npm and package.json ----------
function readJson(folder, file) {
  const full = path.join(W, folder, file);
  if (!fs.existsSync(full)) return null;
  try {
    return JSON.parse(fs.readFileSync(full, "utf8"));
  } catch (e) {
    fail(`${folder}/${file} is not valid JSON: ${e.message}. A missing comma or an extra one after the last item is the usual cause.`);
  }
}

PASS.npm_script = "npm start and npm run dev now start Hivelog: scripts give every project the same, short commands.";
PASS.read_semver = "express ^5.3.0 in dependencies, and the exact 5.3.0 written in package-lock.json: any 5.x for the range, one version for the lock.";
chapter("npm-and-packages", "03-npm-and-packages", {
  async npm_script(f) {
    const pkg = readJson(f, "package.json");
    if (!pkg) fail(`${f}/package.json is missing.`);
    const scripts = pkg.scripts || {};
    if (scripts.start !== "node server.js") fail('package.json needs a script "start": "node server.js".', "node server.js", scripts.start ?? "no start script");
    if (!/^node --watch server\.js$/.test(scripts.dev || "")) fail('package.json needs a script "dev": "node --watch server.js".', "node --watch server.js", scripts.dev ?? "no dev script");
  },
  async read_semver(f) {
    const pkg = readJson(f, "package.json");
    if (!pkg) fail(`${f}/package.json is missing.`);
    const want = (pkg.dependencies || {}).express;
    if (!want) fail("express is not in dependencies yet. Run npm install express@5 in the chapter's folder.", "^5.3.0", "missing");
    if (!/^\^5\./.test(want)) fail("The range for express should allow any 5.x release from 5.3.0 on: ^5.3.0.", "^5.3.0", want);
    const lock = readJson(f, "package-lock.json");
    if (!lock) fail("There is no package-lock.json. npm install writes it: run it in the chapter's folder (not in /workspace).");
    const got = lock.packages?.["node_modules/express"]?.version;
    if (!got || !got.startsWith("5.")) fail("package-lock.json does not record Express 5. Run npm install express@5 again.", "5.3.0", got ?? "missing");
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
        if (e && (e.timeout || e.code === "ECONNABORTED")) {
          report(task, false, "the request never got an answer (it waited 3 seconds). Every path through the code must end the " +
            "response: res.end(...), res.send(...) or res.json(...).");
        } else if (e instanceof Fail) report(task, false, e.message, e.expected, e.actual);
        else report(task, false, `the check stopped with an error: ${String(e.message || e).split("\n")[0]}`);
      }
    }
  }
  process.exit(0);
})();

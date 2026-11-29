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
function loadApp(folder, file = "app.js", wantFunction = true) {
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
  if (wantFunction && typeof app !== "function") fail(`${folder}/${file} must end with module.exports = app.`);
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

// ---------- chapter 4: routes (kept ids from the old one-chapter lab: 01-orders-api, get_order, create_order) ----------
PASS.get_order = "GET /hives/:id: a route parameter, turned from text into a number, and an honest 404 when the hive is not there.";
PASS.create_order = "POST /hives: 201 Created, a Location header pointing at the new hive, and 400 for a body that makes no sense.";
chapter("01-orders-api", "04-routes", {
  async get_order(f) {
    const app = loadApp(f);
    const res = await call(app, "GET", "/hives/3");
    if (res.status === 404 && /Cannot GET/.test(res.text)) fail("There is no route for GET /hives/:id yet: Express answered with its own 404 page.", 200, 404);
    if (res.status === 404) {
      fail("GET /hives/3 answered 404, but hive 3 exists. req.params.id is the text \"3\", and the ids are numbers: " +
        "\"3\" === 3 is false. Turn it into a number with Number(req.params.id) first.", 200, 404);
    }
    expectStatus(res, 200, "GET /hives/3");
    expectJson(res, "GET /hives/3");
    if (res.body?.name !== "MR-03") fail("GET /hives/3 should send hive 3 (MR-03).", '{"id":3,"name":"MR-03",...}', res.text);
    for (const missing of ["/hives/99", "/hives/abc"]) {
      const r = await call(app, "GET", missing);
      expectStatus(r, 404, `GET ${missing}`);
      if (r.body?.error !== "hive not found") fail(`GET ${missing} should send {"error":"hive not found"}.`, '{"error":"hive not found"}', r.text);
    }
  },
  async create_order(f) {
    const app = loadApp(f);
    const res = await call(app, "POST", "/hives", { name: "MR-04", apiaryId: 1 });
    if (res.status === 404) fail("POST /hives answered 404: there is no app.post route for /hives yet.", 201, 404);
    if (res.status === 500) fail("POST /hives answered 500: the route crashed. Run the server and read the error in its terminal.", 201, 500);
    expectStatus(res, 201, "POST /hives with a good body");
    expectJson(res, "POST /hives");
    const h = res.body || {};
    if (h.id !== 8 || h.name !== "MR-04" || h.apiaryId !== 1) fail("The new hive should have id 8 (one more than 7), the name and the apiaryId sent.", '{"id":8,"apiaryId":1,"name":"MR-04",...}', res.text);
    if (h.species !== "Apis cerana" || h.frames !== 0 || h.status !== "new") fail('Defaults: species "Apis cerana", frames 0, status "new".', '{..."species":"Apis cerana","frames":0,"status":"new"}', res.text);
    if (res.headers.location !== "/hives/8") fail("A 201 should say where the new hive lives, in the Location header.", "/hives/8", res.headers.location ?? "no Location header");
    const again = await call(app, "GET", "/hives/8");
    expectStatus(again, 200, "GET /hives/8 right after creating it");
    for (const [body, what] of [[{}, "an empty body"], [{ name: "X", apiaryId: 9 }, "apiaryId 9, which does not exist"], [{ apiaryId: 1 }, "no name"]]) {
      const bad = await call(app, "POST", "/hives", body);
      if (bad.status === 500) fail(`POST /hives with ${what} crashed with 500. Check the body before using it.`, 400, 500);
      expectStatus(bad, 400, `POST /hives with ${what}`);
      if (typeof bad.body?.error !== "string") fail("A 400 should explain itself in an error field.", '{"error":"..."}', bad.text);
    }
    const noBody = await request(app).post("/hives").timeout(3000).type("form").send("name=MR-05");
    if (noBody.status === 500) fail("A POST with no JSON body crashed (500). In Express 5 req.body is undefined then: use req.body ?? {}.", 400, 500);
  },
});

// ---------- chapter 5: request and response ----------
const names = (res) => (Array.isArray(res.body) ? res.body.map((h) => h.name).join(",") : res.text);

PASS.read_query = "req.query read, texts turned into numbers where needed, and filters that combine: one route, many questions.";
PASS.set_status = "DELETE answers 204 with no body at all, and 404 for a hive that is not there: the status code says everything.";
chapter("request-and-response", "05-request-and-response", {
  async read_query(f) {
    const app = loadApp(f);
    const cases = [
      ["/hives?status=weak", "MR-03,TL-02"],
      ["/hives?species=Apis%20mellifera", "MR-03,BO-01"],
      ["/hives?apiaryId=1", "MR-01,MR-02,MR-03"],
      ["/hives?apiaryId=3&status=strong", "TL-01"],
      ["/hives", "MR-01,MR-02,MR-03,BO-01,BO-02,TL-01,TL-02"],
    ];
    for (const [url, want] of cases) {
      const res = await call(app, "GET", url);
      expectStatus(res, 200, `GET ${url}`);
      const got = names(res);
      if (got !== want) {
        const hint = url.includes("apiaryId") && got === "" ? " req.query values are text: compare with Number(apiaryId)." : "";
        fail(`GET ${url} should give the hives ${want}.${hint}`, want, got || "[]");
      }
    }
  },
  async set_status(f) {
    const app = loadApp(f);
    const res = await call(app, "DELETE", "/hives/5");
    if (res.status === 404 && /Cannot DELETE/.test(res.text)) fail("There is no app.delete route for /hives/:id yet.", 204, 404);
    expectStatus(res, 204, "DELETE /hives/5");
    if (res.text) fail("A 204 has no body at all: end it with res.status(204).end().", "no body", res.text);
    const gone = await call(app, "GET", "/hives/5");
    expectStatus(gone, 404, "GET /hives/5 after deleting it");
    const again = await call(app, "DELETE", "/hives/5");
    expectStatus(again, 404, "Deleting hive 5 a second time");
    if (again.body?.error !== "hive not found") fail('The 404 should say {"error":"hive not found"}.', '{"error":"hive not found"}', again.text);
    const health = await call(app, "GET", "/health");
    if (health.body?.hives !== 6) fail("After one delete Hivelog should count 6 hives: remove it from the array (splice).", 6, health.body?.hives);
  },
});

// ---------- chapter 6: middleware ----------
/** Runs fn while collecting everything the app prints with console.log. */
async function captureLogs(fn) {
  const lines = [];
  const original = console.log;
  console.log = (...args) => lines.push(args.map(String).join(" "));
  try {
    await fn();
    await new Promise((r) => setTimeout(r, 50)); // "finish" fires just after the response
  } finally {
    console.log = original;
  }
  return lines;
}

PASS.log_middleware = "One line per request, written when the response has finished: method, path, status and time. Every request passes through it.";
PASS.middleware_order = "requireJson stops a non-JSON POST with 415 before any route runs, and lets everything else through with next().";
chapter("middleware", "06-middleware", {
  async log_middleware(f) {
    const app = loadApp(f);
    let ok, missing;
    const lines = await captureLogs(async () => {
      ok = await call(app, "GET", "/apiaries");
      missing = await call(app, "GET", "/hives/99");
    });
    expectStatus(ok, 200, "GET /apiaries (with your middleware in front)");
    const want = /^GET \/apiaries 200 \d+\.\dms$/;
    if (!lines.some((l) => want.test(l))) {
      const hint = lines.length ? "" : " Nothing was logged: is it registered with app.use, and does it log inside res.on(\"finish\", ...)?";
      fail("Each request should log one line like: GET /apiaries 200 1.3ms." + hint, "GET /apiaries 200 1.3ms", lines.join(" | ") || "no log lines");
    }
    if (!lines.some((l) => /^GET \/hives\/99 404 \d+\.\dms$/.test(l))) {
      fail("The 404 should be logged too, with its real status: log in res.on(\"finish\"), after the route has answered.", "GET /hives/99 404 0.6ms", lines.join(" | "));
    }
  },
  async middleware_order(f) {
    const app = loadApp(f);
    const form = await request(app).post("/hives").timeout(3000).type("form").send("name=MR-05");
    if (form.status !== 415) {
      const hint = form.status === 400 ? " It reached the POST route (which answered 400), so requireJson is missing or registered after the routes." : "";
      fail("A POST that is not JSON should be stopped with 415." + hint, 415, form.status);
    }
    if (typeof form.body?.error !== "string") fail("The 415 should explain itself in an error field.", '{"error":"..."}', form.text);
    const good = await call(app, "POST", "/hives", { name: "MR-04", apiaryId: 1 });
    expectStatus(good, 201, "A JSON POST /hives (it must still get through)");
    const get = await call(app, "GET", "/hives");
    expectStatus(get, 200, "GET /hives (requireJson must let GETs through)");
  },
});

// ---------- chapter 7: routers ----------
PASS.hives_router = "routes/hives.js is a Router with all four hive routes, written without the /hives prefix: it works wherever it is mounted.";
PASS.mount_router = "app.js mounts one router per resource, and GET /apiaries/:id/hives lives with the apiary routes. app.js just puts the pieces together.";
chapter("routers", "07-routers", {
  async hives_router(f) {
    const router = loadApp(f, "routes/hives.js");
    if (!Array.isArray(router.stack) || router.stack.length === 0) {
      fail("routes/hives.js exports a router with no routes yet. Move the hive routes into it (router.get, router.post, router.delete).");
    }
    const express = require("express");
    const test = express();
    test.use(express.json());
    test.use("/somewhere", router);
    const one = await call(test, "GET", "/somewhere/3");
    if (one.status === 404 && /Cannot GET/.test(one.text)) {
      fail("Mounted at /somewhere, GET /somewhere/3 found no route. Inside a router, write the paths without /hives: \"/:id\", not \"/hives/:id\".", 200, 404);
    }
    expectStatus(one, 200, "The router's GET /:id");
    if (one.body?.name !== "MR-03") fail("GET /:id on the router should send hive 3.", "MR-03", one.text);
    const weak = await call(test, "GET", "/somewhere?status=weak");
    if (names(weak) !== "MR-03,TL-02") fail("The router's GET / should keep the query filters from chapter 5.", "MR-03,TL-02", names(weak));
    const made = await call(test, "POST", "/somewhere", { name: "MR-04", apiaryId: 1 });
    expectStatus(made, 201, "The router's POST /");
    const del = await call(test, "DELETE", "/somewhere/5");
    expectStatus(del, 204, "The router's DELETE /:id");
  },
  async mount_router(f) {
    const app = loadApp(f);
    const src = fs.readFileSync(path.join(W, f, "app.js"), "utf8");
    if (/app\.(get|post|delete)\(\s*["'`]\/hives/.test(src)) {
      fail("app.js still has its own /hives routes. Delete them there: they live in routes/hives.js now.");
    }
    const hive = await call(app, "GET", "/hives/3");
    expectStatus(hive, 200, "GET /hives/3 (through the mounted router)");
    const list = await call(app, "GET", "/apiaries/1/hives");
    if (list.status === 404 && /Cannot GET/.test(list.text)) fail("There is no route for GET /apiaries/:id/hives yet: add it to routes/apiaries.js.", 200, 404);
    expectStatus(list, 200, "GET /apiaries/1/hives");
    if (names(list) !== "MR-01,MR-02,MR-03") fail("GET /apiaries/1/hives should send the three hives of apiary 1.", "MR-01,MR-02,MR-03", names(list));
    const none = await call(app, "GET", "/apiaries/9/hives");
    expectStatus(none, 404, "GET /apiaries/9/hives (there is no apiary 9)");
    if (none.body?.error !== "apiary not found") fail('It should say {"error":"apiary not found"}.', '{"error":"apiary not found"}', none.text);
  },
});

// ---------- chapter 8: validation ----------
const paths = (res) => (Array.isArray(res.body?.details) ? res.body.details.map((d) => d.path).sort().join(",") : "no details list");

PASS.validate_hive = "Every field checked by one schema: types, sizes, allowed values and defaults, and a 400 that lists every problem at once.";
PASS.validate_query = "Query texts checked and turned into the right types before use: a wrong status is a clear 400, not a silent empty list.";
chapter("validation", "08-validation", {
  async validate_hive(f) {
    const app = loadApp(f);
    const bad = await call(app, "POST", "/hives", { name: " M ", apiaryId: "1", frames: 12 });
    expectStatus(bad, 400, "POST /hives with a one-letter name, apiaryId as text and 12 frames");
    if (bad.body?.error !== "invalid hive") fail('A failed check should answer {"error":"invalid hive","details":[...]}.', "invalid hive", bad.text);
    if (paths(bad) !== "apiaryId,frames,name") {
      fail("details should list every problem, one entry per field, with its path: name (too short once trimmed), apiaryId (text, not a number), frames (above 10).", "apiaryId,frames,name", paths(bad));
    }
    const species = await call(app, "POST", "/hives", { name: "MR-04", apiaryId: 1, species: "Apis dorsata" });
    expectStatus(species, 400, 'POST /hives with species "Apis dorsata" (a wild bee nobody keeps in a box)');
    const good = await call(app, "POST", "/hives", { name: "  MR-04  ", apiaryId: 1, queen: "yes" });
    expectStatus(good, 201, "POST /hives with a good body");
    if (good.body?.name !== "MR-04") fail("The schema should trim the name: use the parsed data, not req.body.", "MR-04", good.body?.name);
    if (good.body?.species !== "Apis cerana" || good.body?.frames !== 0) fail("The defaults (species Apis cerana, frames 0) should come from the schema.", "Apis cerana, 0", `${good.body?.species}, ${good.body?.frames}`);
    if ("queen" in (good.body || {})) fail("An unknown field (queen) should not be stored: build the hive from the parsed data only.", "no queen field", good.text);
    const noApiary = await call(app, "POST", "/hives", { name: "MR-05", apiaryId: 9 });
    expectStatus(noApiary, 400, "POST /hives for apiary 9, which does not exist");
  },
  async validate_query(f) {
    const app = loadApp(f);
    const wrong = await call(app, "GET", "/hives?status=Weak");
    expectStatus(wrong, 400, "GET /hives?status=Weak (with a capital W)");
    if (wrong.body?.error !== "invalid query" || paths(wrong) !== "status") fail('It should answer {"error":"invalid query","details":[{"path":"status",...}]}.', "invalid query, path status", wrong.text);
    const nan = await call(app, "GET", "/hives?apiaryId=abc");
    expectStatus(nan, 400, "GET /hives?apiaryId=abc");
    const good = await call(app, "GET", "/hives?apiaryId=3&status=strong");
    expectStatus(good, 200, "GET /hives?apiaryId=3&status=strong");
    if (names(good) !== "TL-01") fail("Filtering should still work with the parsed values.", "TL-01", names(good));
    const all = await call(app, "GET", "/hives");
    if (names(all) !== "MR-01,MR-02,MR-03,BO-01,BO-02,TL-01,TL-02") fail("GET /hives with no query should still give every hive.", "all seven", names(all));
  },
});

// ---------- chapter 9: errors ----------
async function captureErrors(fn) {
  const lines = [];
  const original = console.error;
  console.error = (...args) => lines.push(args.map((a) => (a instanceof Error ? a.stack : String(a))).join(" "));
  try {
    await fn();
  } finally {
    console.error = original;
  }
  return lines;
}

PASS.not_found = "A JSON 404 for any path Hivelog does not have, placed after every router: the last stop for requests nobody answered.";
PASS.error_handler = "One error handler for everything: bad JSON is a 400, 4xx errors keep their status, and a 500 tells the client nothing secret while the log keeps the whole story.";
chapter("errors", "09-errors", {
  async not_found(f) {
    const app = loadApp(f);
    const res = await call(app, "GET", "/queens");
    expectStatus(res, 404, "GET /queens");
    expectJson(res, "The 404 for an unknown path");
    if (res.body?.error !== "no route for GET /queens") fail('It should say {"error":"no route for GET /queens"} (the method and req.path).', '{"error":"no route for GET /queens"}', res.text);
    const del = await call(app, "DELETE", "/nowhere");
    if (del.body?.error !== "no route for DELETE /nowhere") fail("Use the request's own method and path in the message.", '{"error":"no route for DELETE /nowhere"}', del.text);
    const hive = await call(app, "GET", "/hives/3");
    expectStatus(hive, 200, "GET /hives/3 (the 404 handler must come after the routers)");
  },
  async error_handler(f) {
    const app = loadApp(f);
    let crash;
    const logged = await captureErrors(async () => {
      crash = await call(app, "GET", "/apiaries/2/inspections");
    });
    expectStatus(crash, 500, "GET /apiaries/2/inspections (its notebook cannot be read)");
    expectJson(crash, "The 500");
    if (crash.body?.error !== "something went wrong on our side") {
      fail('A 500 should answer {"error":"something went wrong on our side"}, never the error\'s own message or stack.', "something went wrong on our side", crash.text);
    }
    if (!logged.some((l) => l.includes("inspection notebook"))) fail("The 500 should be logged with console.error(err), so the team can see what happened.", "the error in the log", "nothing logged");
    const bad = await request(app).post("/hives").timeout(3000).set("Content-Type", "application/json").send("{name:MR}");
    expectStatus(bad, 400, "POST /hives with broken JSON");
    if (bad.body?.error !== "the body is not valid JSON") fail('Broken JSON should answer {"error":"the body is not valid JSON"}.', "the body is not valid JSON", bad.text);
    const big = await request(app).post("/hives").timeout(3000).set("Content-Type", "application/json").send(JSON.stringify({ name: "x".repeat(200000) }));
    expectStatus(big, 413, "A body over 100 KB (express.json sends a 413 error)");
    if (!/too large/i.test(big.body?.error || "")) fail("An error with a 4xx status should keep it, with its own message in JSON.", '{"error":"request entity too large"}', big.text);
  },
});

// ---------- chapter 10: designing the API ----------
PASS.paginate = "One page at a time, newest first, with the numbers a client needs to draw page buttons: page, perPage, total and pages.";
PASS.conflict_409 = "201 for a new apiary, 400 for a bad body, 409 for a name that is taken: three different answers a client can act on.";
chapter("rest-design", "10-rest-design", {
  async paginate(f) {
    const app = loadApp(f);
    const res = await call(app, "GET", "/inspections?page=2&perPage=5");
    expectStatus(res, 200, "GET /inspections?page=2&perPage=5");
    const b = res.body || {};
    if (!Array.isArray(b.items)) fail('The answer should be an object with the page in "items": {"items":[...],"page":2,...}.', '{"items":[...],"page":2,"perPage":5,"total":24,"pages":5}', res.text);
    const ids = b.items.map((i) => i.id).join(",");
    if (ids !== "19,18,17,16,15") {
      const hint = ids === "6,7,8,9,10" ? " These are the oldest first: sort newest first (by date, then by id), before slicing." : "";
      fail("Page 2 of 5 a page, newest first (by date, then by id), should hold inspections 19, 18, 17, 16 and 15." + hint, "19,18,17,16,15", ids);
    }
    if (b.page !== 2 || b.perPage !== 5 || b.total !== 24 || b.pages !== 5) fail("Send page, perPage, total and pages as numbers.", '"page":2,"perPage":5,"total":24,"pages":5', JSON.stringify({ page: b.page, perPage: b.perPage, total: b.total, pages: b.pages }));
    const def = await call(app, "GET", "/inspections");
    if (def.body?.items?.length !== 10 || def.body?.page !== 1) fail("With no query: page 1, ten inspections.", "page 1, 10 items", `page ${def.body?.page}, ${def.body?.items?.length} items`);
    const past = await call(app, "GET", "/inspections?page=9&perPage=5");
    expectStatus(past, 200, "A page after the last one (page 9)");
    if (!Array.isArray(past.body?.items) || past.body.items.length !== 0) fail("A page after the last one has an empty items list.", "[]", JSON.stringify(past.body?.items));
    for (const q of ["perPage=500", "page=0", "page=abc"]) {
      const bad = await call(app, "GET", `/inspections?${q}`);
      expectStatus(bad, 400, `GET /inspections?${q}`);
    }
  },
  async conflict_409(f) {
    const app = loadApp(f);
    const made = await call(app, "POST", "/apiaries", { name: "Wai Riverbank", village: "Wai" });
    if (made.status === 404) fail("There is no POST route on the apiaries router yet.", 201, 404);
    expectStatus(made, 201, "POST /apiaries for a new apiary");
    if (made.body?.id !== 4 || made.headers.location !== "/apiaries/4") fail("The new apiary gets id 4 and Location: /apiaries/4.", "id 4, /apiaries/4", `${made.body?.id}, ${made.headers.location}`);
    const dup = await call(app, "POST", "/apiaries", { name: "manghar ridge", village: "Manghar" });
    expectStatus(dup, 409, 'POST /apiaries for "manghar ridge" (Manghar Ridge already exists, capital letters aside)');
    if (!/already exists/.test(dup.body?.error || "")) fail('The 409 should say {"error":"an apiary called ... already exists"}.', "an apiary called manghar ridge already exists", dup.text);
    const bad = await call(app, "POST", "/apiaries", { name: "W" });
    expectStatus(bad, 400, "POST /apiaries with a one-letter name and no village");
  },
});

// ---------- Part 3: a database of the checks' own ----------
// The checks never touch the learner's hivelog database: they use hivelog_check, rebuilt before every task.
const PG = { host: process.env.PGHOST || "db", user: "postgres", password: "labpass" };
async function sql(text, values, database = "hivelog_check") {
  const { Client } = require("pg");
  const c = new Client({ ...PG, database });
  await c.connect();
  try {
    return await c.query(text, values);
  } finally {
    await c.end();
  }
}
async function freshDb() {
  try {
    const exists = await sql("SELECT 1 FROM pg_database WHERE datname = 'hivelog_check'", [], "postgres");
    if (exists.rowCount === 0) await sql("CREATE DATABASE hivelog_check", [], "postgres");
  } catch (e) {
    fail(`the check could not reach the database (${e.message}). Wait a few seconds for it to start, then press Check again.`);
  }
  await sql(fs.readFileSync(path.join(__dirname, "hivelog.sql"), "utf8"));
  Object.assign(process.env, { PGHOST: PG.host, PGUSER: PG.user, PGPASSWORD: PG.password, PGDATABASE: "hivelog_check" });
}
// A pool error from a connection the check closed must not stop the check itself.
process.on("uncaughtException", (e) => console.error("ignored:", e.message));

// ---------- chapter 11: Postgres from Node ----------
PASS.pool_query = "GET /hives/:id reads Postgres through the pool, with the id as a parameter, and an honest 404 for a hive that is not there.";
PASS.no_injection = "The name travels as a parameter, never inside the SQL text: ' OR 1=1 -- is just a strange name that matches nothing.";
chapter("postgres", "11-postgres", {
  async pool_query(f) {
    await freshDb();
    await sql("UPDATE hives SET frames = 2 WHERE id = 3");
    const app = loadApp(f);
    const res = await call(app, "GET", "/hives/3");
    if (res.status === 404 && /no route/.test(res.text)) fail("There is no route for GET /hives/:id in routes/hives.js yet.", 200, 404);
    expectStatus(res, 200, "GET /hives/3");
    if (res.body?.name !== "MR-03") fail("GET /hives/3 should send hive 3 from Postgres.", "MR-03", res.text);
    if (res.body?.frames !== 2) fail("The hive should come from the database (the check changed hive 3's frames to 2 there).", 2, res.body?.frames);
    if (res.body?.apiaryId !== 1) fail('Send apiary_id as "apiaryId", like the HIVE query at the top of the file does.', '"apiaryId":1', res.text);
    const missing = await call(app, "GET", "/hives/99");
    expectStatus(missing, 404, "GET /hives/99");
    const text = await call(app, "GET", "/hives/abc");
    if (text.status === 500) fail("GET /hives/abc crashed with 500: Postgres refuses NaN as an integer. Use idFrom and answer 404 when it gives null.", 404, 500);
    expectStatus(text, 404, "GET /hives/abc");
  },
  async no_injection(f) {
    await freshDb();
    const app = loadApp(f);
    const mr = await call(app, "GET", "/hives?name=MR");
    expectStatus(mr, 200, "GET /hives?name=MR");
    if (names(mr) !== "MR-01,MR-02,MR-03") fail("?name=MR should find the hives whose name starts with MR.", "MR-01,MR-02,MR-03", names(mr));
    const attack = await call(app, "GET", "/hives?name=" + encodeURIComponent("' OR 1=1 --"));
    if (Array.isArray(attack.body) && attack.body.length > 0) {
      fail("?name=' OR 1=1 -- returned every hive: the name is still glued into the SQL text, so it changed the query. Send it as a parameter ($n) in values.", "[]", names(attack));
    }
    expectStatus(attack, 200, "GET /hives?name=' OR 1=1 --");
    const quote = await call(app, "GET", "/hives?name=" + encodeURIComponent("O'Brien"));
    if (quote.status === 500) fail("?name=O'Brien crashed the query (500): a quote in the name broke the SQL text.", 200, 500);
    expectStatus(quote, 200, "GET /hives?name=O'Brien");
    const both = await call(app, "GET", "/hives?name=mr&status=weak");
    if (names(both) !== "MR-03") fail("The name filter should combine with the others (ILIKE ignores capital letters).", "MR-03", names(both));
  },
});

// ---------- chapter 12: a data layer and transactions ----------
PASS.repository = "All the hive SQL lives in repos/hives.js; the routes only check input and choose status codes.";
PASS.harvest_tx = "Both changes in one transaction: a failed insert rolls the honey back too, so the totals always match the harvests.";
chapter("data-layer", "12-data-layer", {
  async repository(f) {
    await freshDb();
    const repo = loadApp(f, "repos/hives.js", false);
    for (const fn of ["list", "findById", "create", "remove"]) {
      if (typeof repo[fn] !== "function") fail(`repos/hives.js should export ${fn}.`, "list, findById, create, remove", Object.keys(repo).join(", ") || "nothing");
    }
    const weak = await repo.list({ status: "weak" });
    if (weak.map((h) => h.name).join(",") !== "MR-03,TL-02") fail("list({ status: \"weak\" }) should give MR-03 and TL-02.", "MR-03,TL-02", weak.map((h) => h.name).join(","));
    const all = await repo.list();
    if (all.length !== 7) fail("list() with no filters should give all seven hives.", 7, all.length);
    const made = await repo.create({ apiaryId: 1, name: "MR-04", species: "Apis cerana", frames: 3 });
    if (made?.name !== "MR-04" || typeof made?.id !== "number") fail("create should give back the new hive, with its id (RETURNING).", '{"id":8,"name":"MR-04",...}', JSON.stringify(made));
    if ((await repo.remove(made.id)) !== true) fail("remove(id) should give true when it deleted a hive.", true, "something else");
    if ((await repo.remove(made.id)) !== false) fail("remove(id) should give false when there was no such hive (rowCount 0).", false, "something else");
    const src = fs.readFileSync(path.join(W, f, "routes/hives.js"), "utf8");
    if (/pool\.query/.test(src)) fail("routes/hives.js still runs SQL itself (pool.query). Let it call the functions in repos/hives.js.");
    const app = loadApp(f);
    const res = await call(app, "GET", "/hives?name=mr&status=weak");
    if (names(res) !== "MR-03") fail("GET /hives should still filter, through the repository.", "MR-03", names(res));
  },
  async harvest_tx(f) {
    await freshDb();
    const app = loadApp(f);
    const good = await call(app, "POST", "/harvests", { hiveId: 4, date: "2026-11-28", kg: 6.5 });
    expectStatus(good, 201, "POST /harvests for hive 4, 6.5 kg");
    const bad = await call(app, "POST", "/harvests", { hiveId: 4, date: "2026-02-30", kg: 6.5 });
    const honey = Number((await sql("SELECT honey_kg FROM hives WHERE id = 4")).rows[0].honey_kg);
    const count = Number((await sql("SELECT count(*) FROM harvests")).rows[0].count);
    if (honey !== 6.5 || count !== 1) {
      fail("After one good harvest and one with an impossible date (30 February), hive 4 should have 6.5 kg and one harvest. The failed request still changed the hive: put both statements in one transaction.", "6.5 kg, 1 harvest", `${honey} kg, ${count} harvest(s)`);
    }
    expectStatus(bad, 400, "POST /harvests with the date 2026-02-30 (Postgres says 22008)");
    const missing = await call(app, "POST", "/harvests", { hiveId: 99, date: "2026-11-28", kg: 2 });
    expectStatus(missing, 404, "POST /harvests for hive 99");
    const src = fs.readFileSync(path.join(W, f, "routes/harvests.js"), "utf8");
    if (/pool\.query\(\s*["'`]BEGIN/.test(src)) {
      fail("BEGIN goes through pool.query, so each statement may run on a different connection and the transaction does not hold them together. Borrow one connection with pool.connect() and run every statement on it.");
    }
    // Many requests at once: a transaction that is not on one connection shows up here.
    await sql("UPDATE hives SET honey_kg = 0 WHERE id = 6");
    const batch = [];
    for (let i = 0; i < 6; i++) batch.push(call(app, "POST", "/harvests", { hiveId: 6, date: i % 2 ? "2026-02-30" : "2026-11-27", kg: 1 }));
    try {
      await Promise.all(batch);
      for (let i = 0; i < 6; i++) await call(app, "POST", "/harvests", { hiveId: 6, date: "2026-02-30", kg: 1 });
    } catch (e) {
      if (e && (e.timeout || e.code === "ECONNABORTED")) {
        fail("After a few harvests Hivelog stopped answering: the pool ran out of connections. Give each one back with client.release() in finally, whatever happened.");
      }
      throw e;
    }
    const totals = (await sql("SELECT (SELECT honey_kg FROM hives WHERE id = 6)::float AS honey, (SELECT coalesce(sum(kg), 0) FROM harvests WHERE hive_id = 6)::float AS harvested")).rows[0];
    if (totals.honey !== totals.harvested) {
      fail("With several harvests at the same moment, hive 6's honey and its harvests disagree: the statements are not all on one connection inside BEGIN ... COMMIT.", `${totals.harvested} kg`, `${totals.honey} kg`);
    }
  },
});

// ---------- chapter 13: migrations ----------
async function emptyDb() {
  await freshDb();
  await sql("SET client_min_messages TO warning; DROP SCHEMA public CASCADE; CREATE SCHEMA public;");
}
async function runMigrate(f) {
  const migrate = loadApp(f, "migrate.js");
  try {
    return await migrate();
  } catch (e) {
    fail(`migrate() stopped with an error: ${e.message}`);
  }
}
const columnsOf = async (table) =>
  (await sql("SELECT column_name, data_type, is_nullable, column_default FROM information_schema.columns WHERE table_name = $1", [table])).rows;

PASS.first_migration = "Pending files applied in order, each in its own transaction and recorded in schema_migrations; a second run applies nothing.";
PASS.add_column = "A new numbered migration changed the schema, and every database that runs migrate gets the same change, exactly once.";
chapter("migrations", "13-migrations", {
  async first_migration(f) {
    await emptyDb();
    const first = await runMigrate(f);
    if (!Array.isArray(first) || !first.includes("001_create_tables.sql")) {
      fail("On an empty database, migrate() should apply 001_create_tables.sql and give back the names it applied.", '["001_create_tables.sql", ...]', JSON.stringify(first));
    }
    const tables = (await sql("SELECT table_name FROM information_schema.tables WHERE table_schema = 'public' ORDER BY 1")).rows.map((r) => r.table_name).join(",");
    if (!tables.includes("hives") || !tables.includes("schema_migrations")) fail("After migrate(), the hives and schema_migrations tables should exist.", "apiaries,harvests,hives,inspections,schema_migrations", tables);
    const recorded = (await sql("SELECT name FROM schema_migrations ORDER BY name")).rows.map((r) => r.name);
    if (!recorded.includes("001_create_tables.sql")) fail("Each applied file's name should be recorded in schema_migrations.", "001_create_tables.sql", recorded.join(",") || "nothing");
    const second = await runMigrate(f);
    if (!Array.isArray(second) || second.length !== 0) fail("A second run should apply nothing: skip every name already in schema_migrations.", "[]", JSON.stringify(second));
  },
  async add_column(f) {
    const original = fs.readFileSync(path.join(__dirname, "001_create_tables.sql"), "utf8").replace(/\s+/g, " ").trim();
    const mine = fs.existsSync(path.join(W, f, "migrations/001_create_tables.sql"))
      ? fs.readFileSync(path.join(W, f, "migrations/001_create_tables.sql"), "utf8").replace(/\s+/g, " ").trim() : "";
    if (mine !== original) fail("migrations/001_create_tables.sql was changed. Never edit a migration that has run: databases that already applied it would never see the change. Put it in a new file, 002_...sql (Reset lab restores 001).");
    const files = fs.readdirSync(path.join(W, f, "migrations")).filter((n) => /^002_.*\.sql$/.test(n));
    if (files.length !== 1) fail("Add one new migration file whose name starts with 002_ and ends with .sql.", "002_add_queen_marked.sql", files.join(", ") || "none");
    await emptyDb();
    const applied = await runMigrate(f);
    if (!applied.includes(files[0])) fail(`migrate() should apply ${files[0]} after 001.`, files[0], JSON.stringify(applied));
    const col = (await columnsOf("hives")).find((c) => c.column_name === "queen_marked");
    if (!col) fail("After the migrations, hives should have a column queen_marked.", "queen_marked", "missing");
    if (col.data_type !== "boolean" || col.is_nullable !== "NO" || col.column_default !== "false") {
      fail("queen_marked should be boolean NOT NULL DEFAULT false, so every existing hive gets false.", "boolean, not null, default false", `${col.data_type}, nullable ${col.is_nullable}, default ${col.column_default}`);
    }
  },
});

// ---------- chapter 14: static files and downloads ----------
PASS.serve_static = "public/ is served as it is: the dashboard at /, its style sheet at /style.css, each with the right Content-Type and caching headers.";
PASS.csv_export = "A real CSV download: the right type, an attachment name, a header line, and quoting that keeps a comma inside a name from splitting the row.";
chapter("static-files", "14-static-files", {
  async serve_static(f) {
    await freshDb();
    const app = loadApp(f); // the check runs from /check/workspace, not from the chapter's folder
    const home = await call(app, "GET", "/");
    if (home.status === 404) {
      fail("GET / answered 404. If the page shows when you run node server.js inside the chapter's folder, the folder name is relative: express.static(\"public\") looks in the folder node was started from. Use path.join(__dirname, \"public\").", 200, 404);
    }
    expectStatus(home, 200, "GET /");
    if (!/text\/html/.test(home.headers["content-type"] || "") || !home.text.includes("<h1>Hivelog</h1>")) {
      const hint = /Hivelog is running/.test(home.text) ? " The old GET / route still answers first: remove it, or put express.static above it." : "";
      fail("GET / should send public/index.html, the dashboard." + hint, "the HTML page with <h1>Hivelog</h1>", (home.text || "").slice(0, 80));
    }
    const css = await call(app, "GET", "/style.css");
    if (css.status === 404) fail("GET /style.css answered 404. If it works when you run node server.js in the folder, the folder is relative: express.static(\"public\") looks in the folder you started node from. Use path.join(__dirname, \"public\").", 200, 404);
    expectStatus(css, 200, "GET /style.css");
    if (!/text\/css/.test(css.headers["content-type"] || "")) fail("The style sheet should arrive as text/css.", "text/css", css.headers["content-type"]);
    const api = await call(app, "GET", "/hives/3");
    expectStatus(api, 200, "GET /hives/3 (the API must still answer)");
  },
  async csv_export(f) {
    await freshDb();
    await sql("UPDATE hives SET name = 'MR-01, east' WHERE id = 1");
    await sql(`INSERT INTO harvests (hive_id, harvested_on, kg) VALUES (4, '2026-11-28', 6.5), (1, '2026-11-20', 4.25), (6, '2026-11-20', 3)`);
    const app = loadApp(f);
    const res = await call(app, "GET", "/harvests/export.csv");
    if (res.status === 404) fail("There is no GET /export.csv route on the harvests router yet.", 200, 404);
    expectStatus(res, 200, "GET /harvests/export.csv");
    if (!/^text\/csv/.test(res.headers["content-type"] || "")) fail("A CSV should arrive as text/csv: res.type(\"text/csv\").", "text/csv; charset=utf-8", res.headers["content-type"]);
    if (!/attachment/.test(res.headers["content-disposition"] || "")) fail("Ask the browser to save it as a file: res.attachment(\"harvests.csv\").", "attachment; filename=harvests.csv", res.headers["content-disposition"] ?? "no Content-Disposition");
    const want = ["id,hive,apiary,date,kg", '2,"MR-01, east",Manghar Ridge,2026-11-20,4.25', "3,TL-01,Tapola Lakeside,2026-11-20,3", "1,BO-01,Bhilar Orchard,2026-11-28,6.5"];
    const got = res.text.split(/\r?\n/).filter(Boolean);
    for (let i = 0; i < want.length; i++) {
      if (got[i] !== want[i]) {
        const hint = got[i] && got[i].includes("MR-01, east") && !got[i].includes('"MR-01, east"') ? " A name with a comma must be in double quotes, or the comma splits it into two columns." : "";
        fail(`Line ${i + 1} of the CSV is not what a spreadsheet expects (oldest first, then by id).${hint}`, want[i], got[i] ?? "missing");
      }
    }
  },
});

// ---------- chapter 15: who is calling? ----------
function tokenFor(claims, secret = process.env.HIVELOG_SECRET || "dev-only-secret-change-me") {
  const crypto = require("node:crypto");
  const payload = Buffer.from(JSON.stringify(claims)).toString("base64url");
  return `${payload}.${crypto.createHmac("sha256", secret).update(payload).digest("base64url")}`;
}
const later = () => Math.floor(Date.now() / 1000) + 3600;

PASS.login_token = "POST /login checks the password against its scrypt hash and hands out a signed token; a wrong email and a wrong password get the same answer.";
PASS.require_role = "401 when we do not know who you are, 403 when we do and you may not: anyone reads, keepers add, only admins delete.";
chapter("auth", "15-auth", {
  async login_token(f) {
    await freshDb();
    const app = loadApp(f);
    const wrong = await call(app, "POST", "/login", { email: "ravi@hivelog.example", password: "wrong" });
    if (wrong.status === 404) fail("There is no POST route on the login router yet.", 401, 404);
    expectStatus(wrong, 401, "POST /login with a wrong password");
    const nobody = await call(app, "POST", "/login", { email: "nobody@hivelog.example", password: "wrong" });
    expectStatus(nobody, 401, "POST /login with an email nobody has");
    if (wrong.body?.error !== nobody.body?.error) fail("A wrong email and a wrong password must get the same answer, or attackers can find out which emails exist.", wrong.body?.error, nobody.body?.error);
    const ok = await call(app, "POST", "/login", { email: "Ravi@hivelog.example", password: "waggle-dance-7" });
    expectStatus(ok, 200, "POST /login for Ravi with his password (email with a capital R)");
    const { verify } = loadApp(f, "auth/tokens.js", false);
    const claims = verify(ok.body?.token);
    if (!claims || claims.sub !== 2 || claims.role !== "keeper") fail('The token should be sign({ sub: keeper.id, role: keeper.role }): Ravi is keeper 2.', '{"sub":2,"role":"keeper",...}', JSON.stringify(claims));
    const bad = await call(app, "POST", "/login", { email: 42 });
    expectStatus(bad, 400, "POST /login with no password");
  },
  async require_role(f) {
    await freshDb();
    const app = loadApp(f);
    const hive = { name: "MR-04", apiaryId: 1 };
    const anon = await call(app, "POST", "/hives", hive);
    if (anon.status === 201) fail("POST /hives worked without signing in. requireAuth must answer 401 when there is no valid token.", 401, 201);
    expectStatus(anon, 401, "POST /hives with no token");
    if (anon.headers["www-authenticate"] !== "Bearer") fail("A 401 should say how to sign in: the header WWW-Authenticate: Bearer.", "Bearer", anon.headers["www-authenticate"] ?? "missing");
    const keeper = { Authorization: `Bearer ${tokenFor({ sub: 2, role: "keeper", exp: later() })}` };
    const admin = { Authorization: `Bearer ${tokenFor({ sub: 1, role: "admin", exp: later() })}` };
    const made = await call(app, "POST", "/hives", hive, keeper);
    expectStatus(made, 201, "POST /hives as Ravi, a keeper");
    const forged = { Authorization: `Bearer ${tokenFor({ sub: 2, role: "admin", exp: later() }, "not-the-secret")}` };
    const f1 = await call(app, "DELETE", `/hives/${made.body?.id}`, undefined, forged);
    expectStatus(f1, 401, "DELETE with a token signed with the wrong secret");
    const expired = { Authorization: `Bearer ${tokenFor({ sub: 1, role: "admin", exp: 1000 })}` };
    const e1 = await call(app, "DELETE", `/hives/${made.body?.id}`, undefined, expired);
    expectStatus(e1, 401, "DELETE with an admin token that expired long ago");
    const asKeeper = await call(app, "DELETE", `/hives/${made.body?.id}`, undefined, keeper);
    expectStatus(asKeeper, 403, "DELETE /hives/:id as a keeper (only admins may delete)");
    const asAdmin = await call(app, "DELETE", `/hives/${made.body?.id}`, undefined, admin);
    expectStatus(asAdmin, 204, "DELETE /hives/:id as Asha, an admin");
    const open = await call(app, "GET", "/hives/3");
    expectStatus(open, 200, "GET /hives/3 without a token (reading stays open)");
  },
});

// ---------- chapter 16: security headers, CORS and rate limits ----------
PASS.helmet_cors = "helmet's safety headers on every response, no X-Powered-By, CORS for the office site only, and a dashboard whose script lives in its own file.";
PASS.rate_limit = "Five tries, then 429 for fifteen minutes, with RateLimit headers that say so: guessing a password is now hopeless.";
chapter("security", "16-security", {
  async helmet_cors(f) {
    await freshDb();
    const app = loadApp(f);
    const res = await call(app, "GET", "/hives/3");
    expectStatus(res, 200, "GET /hives/3");
    if (res.headers["x-powered-by"]) fail("Responses still say X-Powered-By: Express. helmet() removes it.", "no X-Powered-By", res.headers["x-powered-by"]);
    if (!res.headers["content-security-policy"] || res.headers["x-content-type-options"] !== "nosniff") fail("The safety headers are missing: add app.use(helmet()) before the routes.", "Content-Security-Policy, X-Content-Type-Options: nosniff, ...", "missing");
    const office = await call(app, "GET", "/hives/3", undefined, { Origin: "https://office.hivelog.example" });
    if (office.headers["access-control-allow-origin"] === "*") fail("Every site is allowed (Access-Control-Allow-Origin: *): cors() with no options does that. Give it the one origin.", "https://office.hivelog.example", "*");
    if (office.headers["access-control-allow-origin"] !== "https://office.hivelog.example") {
      fail("A request from the office site should be allowed: cors({ origin: \"https://office.hivelog.example\" }).", "Access-Control-Allow-Origin: https://office.hivelog.example", office.headers["access-control-allow-origin"] ?? "missing");
    }
    const evil = await call(app, "GET", "/hives/3", undefined, { Origin: "https://evil.example" });
    const allow = evil.headers["access-control-allow-origin"];
    if (allow === "*" || allow === "https://evil.example") fail("Another site must not be allowed. cors() with no options allows every site (*): give it the one origin.", "only https://office.hivelog.example", allow);
    const home = await call(app, "GET", "/");
    if (/<script>\s*[^<\s]/.test(home.text)) {
      fail("public/index.html still has its code inside <script>...</script>. helmet's Content-Security-Policy makes browsers refuse that, so the dashboard stays empty: move it to public/dashboard.js.", '<script src="dashboard.js"></script>', "an inline script");
    }
    const js = await call(app, "GET", "/dashboard.js");
    expectStatus(js, 200, "GET /dashboard.js");
    if (!/fetch\(/.test(js.text)) fail("public/dashboard.js should hold the dashboard's code (the fetch of hives).", "the fetch(...) code", js.text.slice(0, 60));
  },
  async rate_limit(f) {
    await freshDb();
    const app = loadApp(f);
    const codes = [];
    for (let i = 0; i < 6; i++) {
      const r = await call(app, "POST", "/login", { email: "ravi@hivelog.example", password: `guess${i}` });
      codes.push(r.status);
      if (i === 5) {
        if (r.status !== 429) fail("The sixth login attempt in 15 minutes should be refused with 429.", "401 401 401 401 401 429", codes.join(" "));
        if (!/too many/.test(r.body?.error || "")) fail('The 429 should explain itself: {"error":"too many login attempts, try again in 15 minutes"}.', "too many login attempts...", r.text);
        if (!r.headers["ratelimit-policy"] && !r.headers.ratelimit) fail('Send the standard RateLimit headers: standardHeaders: "draft-8".', "RateLimit, RateLimit-Policy", "missing");
      }
    }
    if (codes.slice(0, 5).some((c) => c !== 401)) fail("The first five attempts (wrong passwords) should still reach the login route and get 401.", "401 401 401 401 401", codes.slice(0, 5).join(" "));
    const other = await call(app, "GET", "/hives/3");
    expectStatus(other, 200, "GET /hives/3 (the limit is for /login only)");
  },
});

// ---------- chapter 17: the learner writes the tests ----------
// Each test file runs against a correct Hivelog (tests/ref17), where it must pass, and against copies with one bug
// planted, where it must fail. A test that never fails catches nothing.
const BUGS = {
  test_routes: {
    file: "hives.test.js",
    bugs: [
      ["a missing hive answers 200 with null instead of 404", "routes/hives.js",
        '  if (!hive) {\n    return res.status(404).json({ error: "hive not found" });\n  }', "  if (!hive) {\n    return res.json(null);\n  }"],
      ["?status=weak is ignored and every hive comes back", "repos/hives.js", '  if (status) add("status = ?", status);\n', ""],
    ],
  },
  test_errors: {
    file: "auth.test.js",
    bugs: [
      ["a keeper may delete hives (requireRole lets everyone through)", "auth/middleware.js", "if (req.keeper?.role !== role) {", "if (false) {"],
      ["frames above 10 are accepted", "schemas.js", "frames: z.number().int().min(0).max(10).default(0),", "frames: z.number().int().min(0).default(0),"],
    ],
  },
};

function runTests(dir, file) {
  const { spawnSync } = require("node:child_process");
  const env = { ...process.env, PGHOST: PG.host, PGUSER: PG.user, PGPASSWORD: PG.password, PGDATABASE_TEST: "hivelog_check" };
  const p = spawnSync(process.execPath, ["--test", "--test-concurrency=1", `test/${file}`], { cwd: dir, env, encoding: "utf8", timeout: 60000 });
  return { ok: p.status === 0, out: (p.stdout || "") + (p.stderr || "") };
}

function testerTask(task) {
  return async (f) => {
    const { file, bugs } = BUGS[task];
    const mine = path.join(W, f, "test", file);
    if (!fs.existsSync(mine)) fail(`${f}/test/${file} is missing. Press Reset lab to get it back.`);
    const src = fs.readFileSync(mine, "utf8");
    const count = (src.match(/\btest\(/g) || []).length;
    await freshDb();
    const os = require("node:os");
    const base = fs.mkdtempSync(path.join(os.tmpdir(), "t17-"));
    const prepare = (bug) => {
      const dir = fs.mkdtempSync(path.join(base, "run-"));
      fs.cpSync(path.join(__dirname, BUGS[task].ref || "ref17"), dir, { recursive: true });
      fs.copyFileSync(mine, path.join(dir, "test", file));
      if (bug) {
        const target = path.join(dir, bug[1]);
        const text = fs.readFileSync(target, "utf8");
        if (!text.includes(bug[2])) throw new Error(`the planted bug did not apply to ${bug[1]}`);
        fs.writeFileSync(target, text.replace(bug[2], bug[3]));
      }
      return dir;
    };
    const good = runTests(prepare(null), file);
    if (!good.ok) {
      const line = good.out.split("\n").find((l) => /not ok|Error|AssertionError|expected|actual/.test(l)) || "";
      fail(`Your tests in test/${file} fail on a correct Hivelog. Run npm test and read the first failure.${line ? " (" + line.trim().slice(0, 160) + ")" : ""}`);
    }
    for (const bug of bugs) {
      const run = runTests(prepare(bug), file);
      if (run.ok) fail(`Your ${count} test(s) in test/${file} still pass when ${bug[0]}. Add a test that this bug would break.`, "a failing test", "all passed");
    }
  };
}

PASS.test_routes = "Your tests pass on a correct Hivelog and fail when a missing hive gets 200 or the status filter is ignored: tests that guard real behaviour.";
PASS.test_errors = "Your tests catch a keeper who may delete and a hive with 12 frames: the rules are now guarded, run after run.";
chapter("testing", "17-testing", {
  test_routes: testerTask("test_routes"),
  test_errors: testerTask("test_errors"),
});

// ---------- chapter 18: configuration and logging ----------
function loadConfig(f, extra) {
  const { spawnSync } = require("node:child_process");
  const env = { PATH: process.env.PATH, NODE_PATH: process.env.NODE_PATH, ...extra };
  const p = spawnSync(process.execPath, ["-e", "process.stdout.write(JSON.stringify(require('./config')))"], { cwd: path.join(W, f), env, encoding: "utf8", timeout: 15000 });
  let value = null;
  try {
    value = JSON.parse(p.stdout);
  } catch {}
  return { ok: p.status === 0, value, err: p.stderr || "" };
}
const SECRET32 = "a-long-random-secret-for-the-check-0123456789";

PASS.config_env = "Settings read once, checked, typed and defaulted: a wrong PORT or a missing production secret stops Hivelog at start-up with a clear message.";
PASS.request_id = "Every request has an id, in the response, in every log line and in the 500 body: a keeper can quote it and you can find the exact log line.";
chapter("config-logging", "18-config-logging", {
  async config_env(f) {
    const plain = loadConfig(f, {});
    if (!plain.ok) fail(`config.js fails with no settings at all; every setting has a default. ${plain.err.split("\n").find((l) => /Error/.test(l)) || ""}`);
    if (plain.value?.port !== 3000 || plain.value?.logLevel !== "info" || plain.value?.env !== "development") {
      fail("With nothing set: port 3000 (a number), logLevel info, env development.", '{"env":"development","port":3000,"logLevel":"info",...}', JSON.stringify(plain.value));
    }
    const port = loadConfig(f, { PORT: "8080" });
    if (port.value?.port !== 8080) fail("PORT=8080 should give the number 8080 (environment variables are text: coerce it).", 8080, JSON.stringify(port.value?.port));
    const bad = loadConfig(f, { PORT: "abc" });
    if (bad.ok) fail("PORT=abc should stop Hivelog with an error, not start on port NaN.", "an error naming PORT", JSON.stringify(bad.value));
    if (!/PORT/.test(bad.err)) fail("The error should name the setting that is wrong (PORT).", "...PORT: ...", bad.err.split("\n").find((l) => /Error/.test(l)) || bad.err.slice(0, 120));
    const level = loadConfig(f, { LOG_LEVEL: "loud" });
    if (level.ok) fail("LOG_LEVEL=loud should be refused: only debug, info, warn and error.", "an error", JSON.stringify(level.value));
    const prod = loadConfig(f, { NODE_ENV: "production" });
    if (prod.ok) fail("In production, a missing HIVELOG_SECRET must stop Hivelog: tokens signed with the development secret could be forged by anyone who read the code.", "an error naming HIVELOG_SECRET", "it started");
    if (!/HIVELOG_SECRET/.test(prod.err)) fail("The production error should name HIVELOG_SECRET.", "HIVELOG_SECRET ...", prod.err.split("\n").find((l) => /Error/.test(l)) || "");
    const good = loadConfig(f, { NODE_ENV: "production", HIVELOG_SECRET: SECRET32 });
    if (!good.ok || good.value?.secret !== SECRET32) fail("NODE_ENV=production with a long HIVELOG_SECRET should start, using that secret.", SECRET32, good.value?.secret ?? good.err.slice(0, 120));
  },
  async request_id(f) {
    await freshDb();
    const app = loadApp(f);
    const uuid = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/;
    const a = await call(app, "GET", "/hives/3");
    if (!uuid.test(a.headers["x-request-id"] || "")) fail("Every response should carry X-Request-Id, a new id from crypto.randomUUID().", "X-Request-Id: 3a0725a0-b86b-...", a.headers["x-request-id"] ?? "missing");
    const b = await call(app, "GET", "/hives/3");
    if (b.headers["x-request-id"] === a.headers["x-request-id"]) fail("Each request needs its own id: make it inside the middleware, per request.", "two different ids", "the same id twice");
    const kept = await call(app, "GET", "/hives/3", undefined, { "X-Request-Id": "phone-7f3a-2026" });
    if (kept.headers["x-request-id"] !== "phone-7f3a-2026") fail("An id the caller sent (8 to 64 letters, digits and dashes) should be kept and sent back.", "phone-7f3a-2026", kept.headers["x-request-id"]);
    const odd = await call(app, "GET", "/hives/3", undefined, { "X-Request-Id": "drop table; <script>" });
    if (!uuid.test(odd.headers["x-request-id"] || "")) fail("An id that does not look sane must be replaced by a new one, never copied into logs and headers.", "a new uuid", odd.headers["x-request-id"]);
    await sql("ALTER TABLE inspections RENAME TO inspections_gone");
    const crash = await call(app, "GET", "/inspections");
    await sql("ALTER TABLE inspections_gone RENAME TO inspections");
    expectStatus(crash, 500, "GET /inspections with its table missing");
    if (!crash.body?.requestId || crash.body.requestId !== crash.headers["x-request-id"]) {
      fail("The 500 body should include requestId, the same id as the X-Request-Id header, so a keeper can quote it.", `"requestId":"${crash.headers["x-request-id"]}"`, crash.text);
    }
  },
});

// ---------- chapter 19: performance ----------
PASS.unblock_loop = "Password checks run outside the event loop again: five logins at once no longer freeze /health.";
PASS.etag = "Cache-Control lets clients keep the apiaries for a minute, and Express's ETag turns a repeat question into a tiny 304.";
chapter("performance", "19-performance", {
  async unblock_loop(f) {
    await freshDb();
    const src = fs.readFileSync(path.join(W, f, "auth/passwords.js"), "utf8");
    if (/scryptSync\s*\(/.test(src)) fail("auth/passwords.js still calls crypto.scryptSync: while it runs, no other request is answered. Use the asynchronous scrypt (await scrypt(...)).");
    const app = loadApp(f);
    const logins = [];
    for (let i = 0; i < 5; i++) logins.push(call(app, "POST", "/login", { email: "ravi@hivelog.example", password: "waggle-dance-7" }));
    await new Promise((r) => setTimeout(r, 2));
    const t = performance.now();
    const health = await call(app, "GET", "/health");
    const ms = performance.now() - t;
    const statuses = (await Promise.all(logins)).map((r) => r.status);
    if (statuses.some((s) => s !== 200)) fail("The five logins for Ravi should still succeed.", "200 200 200 200 200", statuses.join(" "));
    expectStatus(health, 200, "GET /health");
    if (ms > 120) fail(`/health took ${Math.round(ms)} ms while five logins ran: something still blocks the event loop.`, "under 120 ms", `${Math.round(ms)} ms`);
  },
  async etag(f) {
    await freshDb();
    const app = loadApp(f);
    const first = await call(app, "GET", "/apiaries");
    expectStatus(first, 200, "GET /apiaries");
    const cc = first.headers["cache-control"] || "";
    if (!/public/.test(cc) || !/max-age=60\b/.test(cc)) fail("GET /apiaries should say Cache-Control: public, max-age=60.", "public, max-age=60", cc || "no Cache-Control");
    const etag = first.headers.etag;
    if (!etag) fail("GET /apiaries has no ETag. Send it with res.json, which lets Express compute one.", "an ETag", "none");
    const again = await call(app, "GET", "/apiaries", undefined, { "If-None-Match": etag });
    expectStatus(again, 304, "GET /apiaries with If-None-Match set to its ETag");
    const other = await call(app, "GET", "/hives/3");
    if (/max-age=60/.test(other.headers["cache-control"] || "")) fail("Only the apiaries list should be cached for a minute; hives change all day.", "no max-age on /hives/3", other.headers["cache-control"]);
  },
});

// ---------- chapter 20: ready for production ----------
function stopMidRequest(dir) {
  // Starts the learner's server.js, begins a login, sends SIGTERM half way through it, then finishes the request.
  const { spawn } = require("node:child_process");
  const net = require("node:net");
  const port = 3100 + Math.floor(Math.random() * 800);
  return new Promise((resolve) => {
    const child = spawn(process.execPath, ["server.js"], { cwd: dir, env: { ...process.env, PORT: String(port), LOG_LEVEL: "info" } });
    let out = "";
    let reply = "";
    let exit = null;
    child.stdout.on("data", (d) => (out += d));
    child.stderr.on("data", (d) => (out += d));
    child.on("exit", (code, signal) => (exit = { code, signal }));
    const finish = () => resolve({ reply: reply.split("\r\n")[0], exit, out });
    setTimeout(() => {
      const body = JSON.stringify({ email: "ravi@hivelog.example", password: "waggle-dance-7" });
      const sock = net.connect(port, "127.0.0.1", () => {
        sock.write(`POST /login HTTP/1.1\r\nHost: x\r\nContent-Type: application/json\r\nContent-Length: ${body.length}\r\nConnection: close\r\n\r\n${body.slice(0, 10)}`);
        setTimeout(() => child.kill("SIGTERM"), 150);
        setTimeout(() => sock.write(body.slice(10)), 450);
      });
      sock.on("data", (d) => (reply += d));
      sock.on("error", () => {});
      sock.on("close", () => setTimeout(finish, 1500));
      setTimeout(() => { if (exit === null) child.kill("SIGKILL"); finish(); }, 12000);
    }, 1800);
  });
}

PASS.health_check = "/healthz says the process is alive, /readyz says it can do real work: 200 with the database, 503 without it.";
PASS.graceful_shutdown = "On SIGTERM Hivelog stops taking new connections, finishes the request in progress, closes the pool and exits with 0.";
chapter("deploy", "20-deploy", {
  async health_check(f) {
    await freshDb();
    const app = loadApp(f);
    const live = await call(app, "GET", "/healthz");
    if (live.status === 404) fail("There is no GET /healthz yet.", 200, 404);
    expectStatus(live, 200, "GET /healthz");
    if (live.body?.status !== "alive") fail('GET /healthz should answer {"status":"alive"}.', '{"status":"alive"}', live.text);
    const ready = await call(app, "GET", "/readyz");
    expectStatus(ready, 200, "GET /readyz with the database up");
    if (ready.body?.ready !== true) fail('GET /readyz should answer {"ready":true}.', '{"ready":true}', ready.text);
    process.env.PGDATABASE = "no_such_database";
    const broken = loadApp(f); // a fresh copy, whose pool points at a database that does not exist
    const down = await call(broken, "GET", "/readyz");
    const liveDown = await call(broken, "GET", "/healthz");
    process.env.PGDATABASE = "hivelog_check";
    if (down.status === 500) fail("With the database unreachable, /readyz crashed into the error handler (500). Catch the failed query and answer 503 yourself.", 503, 500);
    expectStatus(down, 503, "GET /readyz with the database unreachable");
    if (down.body?.ready !== false) fail('It should answer {"ready":false}.', '{"ready":false}', down.text);
    expectStatus(liveDown, 200, "GET /healthz with the database unreachable (liveness must not depend on it)");
  },
  async graceful_shutdown(f) {
    await freshDb();
    const r = await stopMidRequest(path.join(W, f));
    if (!/^HTTP\/1\.1 200/.test(r.reply || "")) {
      const how = r.exit?.signal === "SIGTERM" ? " The process was killed by the signal at once: nothing handles SIGTERM yet." : "";
      fail("A login in progress when SIGTERM arrived never got its answer." + how, "HTTP/1.1 200 OK", r.reply || "nothing, the connection was cut");
    }
    if (!r.exit || r.exit.code !== 0) fail("After the last request, Hivelog should close the pool and exit with code 0.", "exit code 0", r.exit ? `code ${r.exit.code}, signal ${r.exit.signal}` : "still running after 12 s");
  },
});

// ---------- chapter 21: the capstone, a season report ----------
async function seasonDb() {
  await freshDb();
  await sql(fs.readFileSync(path.join(__dirname, "season.sql"), "utf8"));
}
const SEASON = {
  2026: [
    { apiary: "Bhilar Orchard", village: "Bhilar", hives: 2, harvests: 3, kg: 29.75 },
    { apiary: "Manghar Ridge", village: "Manghar", hives: 3, harvests: 4, kg: 23.75 },
    { apiary: "Tapola Lakeside", village: "Tapola", hives: 2, harvests: 0, kg: 0 },
  ],
  2025: [
    { apiary: "Manghar Ridge", village: "Manghar", hives: 3, harvests: 3, kg: 18.5 },
    { apiary: "Tapola Lakeside", village: "Tapola", hives: 2, harvests: 2, kg: 17 },
    { apiary: "Bhilar Orchard", village: "Bhilar", hives: 2, harvests: 1, kg: 10 },
  ],
};
const short = (v) => JSON.stringify(v);

BUGS.report_tests = {
  file: "reports.test.js",
  ref: "ref21",
  bugs: [
    ["the report is open to anyone, without signing in", "routes/reports.js",
      'router.get("/season", requireAuth, async', 'router.get("/season", async'],
    ["Tapola Lakeside, with no harvest in 2026, disappears from the report (the year filter moved into a WHERE)", "routes/reports.js",
      "  LEFT JOIN harvests hv ON hv.hive_id = h.id\n                       AND hv.harvested_on >= make_date($1, 1, 1)\n                       AND hv.harvested_on <  make_date($1 + 1, 1, 1)\n",
      "  LEFT JOIN harvests hv ON hv.hive_id = h.id\n  WHERE hv.harvested_on >= make_date($1, 1, 1)\n    AND hv.harvested_on <  make_date($1 + 1, 1, 1)\n"],
    ["a hive is counted once per harvest (Manghar Ridge shows 5 hives, not 3)", "routes/reports.js",
      "count(DISTINCT h.id)::int", "count(h.id)::int"],
    ["kg comes back as text, \"29.75\" instead of 29.75", "routes/reports.js",
      "coalesce(sum(hv.kg), 0)::float8", "coalesce(sum(hv.kg), 0)"],
  ],
};

PASS.season_report = "GET /reports/season checks the year, needs a token, and gives every apiary with the right counts and totals, as numbers, the best first.";
PASS.report_tests = "Your tests pass on a correct report and fail for each planted bug: an open report, a vanished apiary, hives counted twice and text instead of numbers.";
chapter("capstone", "21-capstone", {
  async season_report(f) {
    await seasonDb();
    const app = loadApp(f);
    const anon = await call(app, "GET", "/reports/season?year=2026");
    if (anon.status === 404) fail("There is no GET /reports/season yet. Write it in routes/reports.js (app.js already mounts the router at /reports).", 401, 404);
    if (anon.status !== 401) fail("Without a token the report should answer 401: put requireAuth before the handler.", 401, anon.status);
    // Since chapter 18 the development secret comes from config.js.
    const secret = loadApp(f, "config.js", false).secret;
    const keeper = { Authorization: `Bearer ${tokenFor({ sub: 2, role: "keeper", exp: later() }, secret)}` };
    for (const q of ["year=abc", "", "year=1850"]) {
      const bad = await call(app, "GET", `/reports/season?${q}`, undefined, keeper);
      if (bad.status === 500) fail(`?${q || "(no year)"} crashed with 500. Check req.query with a zod schema first and answer 400.`, 400, 500);
      expectStatus(bad, 400, `GET /reports/season?${q || "(no year)"}`);
    }
    for (const year of [2026, 2025]) {
      const res = await call(app, "GET", `/reports/season?year=${year}`, undefined, keeper);
      if (res.status === 400) fail(`?year=${year} was refused with 400. Everything in req.query is text ("${year}"), so the schema needs z.coerce.number(), which turns it into a number first.`, 200, 400);
      expectStatus(res, 200, `GET /reports/season?year=${year}`);
      const got = res.body?.apiaries;
      if (!Array.isArray(got)) fail('The answer should look like {"year":2026,"apiaries":[...],"totalKg":53.5}.', '{"year":...,"apiaries":[...],"totalKg":...}', res.text);
      if (res.body.year !== year) fail(`"year" should be the number ${year} (after zod's coerce), not text.`, year, short(res.body.year));
      const want = SEASON[year];
      const byName = Object.fromEntries(got.map((a) => [a?.apiary, a]));
      const WHERE_HINT = " A WHERE on the harvest date throws away the rows where the LEFT JOIN found no harvest (a hive, or a whole apiary, with nothing that year); put the date condition in the LEFT JOIN's ON instead.";
      for (const w of want) {
        const a = byName[w.apiary];
        if (!a) {
          const hint = w.harvests === 0 ? " It had no harvest that year." + WHERE_HINT : "";
          fail(`${w.apiary} is missing from the ${year} report.${hint}`, w.apiary, got.map((x) => x?.apiary).join(", "));
        }
        if (typeof a.kg === "string" || typeof a.hives === "string" || typeof a.harvests === "string") {
          fail(`Numbers arrive as text: Postgres sums and counts are numeric and bigint, which pg sends as strings. Cast them in SQL (::float8, ::int).`, "29.75", short(a.kg));
        }
        if (a.hives !== w.hives) {
          const hint = a.hives > w.hives ? " Joining the harvests repeats a hive once per harvest; count each hive once with count(DISTINCT h.id)." : WHERE_HINT;
          fail(`${w.apiary} has ${w.hives} hives in ${year}.${hint}`, w.hives, a.hives);
        }
        if (a.harvests !== w.harvests) fail(`${w.apiary} had ${w.harvests} harvests in ${year}. Count only that year's (from 1 January up to, not including, 1 January of the next year).`, w.harvests, a.harvests);
        if (a.kg !== w.kg) fail(`${w.apiary} gave ${w.kg} kg in ${year}.`, w.kg, a.kg);
        if (a.village !== w.village) fail(`Each line should also carry the apiary's village.`, w.village, short(a.village));
      }
      if (got.length !== want.length) fail(`The ${year} report should have one line per apiary, ${want.length} in all.`, want.length, got.length);
      const order = got.map((a) => a.apiary).join(", ");
      if (order !== want.map((a) => a.apiary).join(", ")) fail(`Order the apiaries by kg, the most first (then by name).`, want.map((a) => a.apiary).join(", "), order);
      const total = Math.round(want.reduce((t, a) => t + a.kg, 0) * 100) / 100;
      if (res.body.totalKg !== total) fail(`totalKg should be the sum of the apiaries' kg for ${year}.`, total, short(res.body.totalKg));
    }
    const empty = await call(app, "GET", "/reports/season?year=2030", undefined, keeper);
    expectStatus(empty, 200, "GET /reports/season?year=2030");
    if (empty.body?.apiaries?.length !== 3) fail("A year with no harvests still lists all three apiaries, each with 0 kg.", 3, empty.body?.apiaries?.length);
  },
  report_tests: testerTask("report_tests"),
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

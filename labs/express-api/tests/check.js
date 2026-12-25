// Hidden checks for "Express, a real API" (Hivelog). One @@RESULT line per task; never prints a solution.
// Each chapter loads only its own folder, so a mistake in one chapter never breaks another chapter's check.
const path = require("node:path");
const fs = require("node:fs");
const net = require("node:net");
const request = require("supertest");

const W = process.env.LABBOX_WORKSPACE || "/check/workspace";
const CHAPTER = process.env.LABBOX_CHAPTER || "";
const TASKS = new Set((process.env.LABBOX_TASKS || "").split(",").filter(Boolean));

function report(task, passed, message, expected, actual) {
  const r = { task, passed, message: passed ? message : "Not yet: " + message };
  const cut = (v) => (String(v).length > 300 ? String(v).slice(0, 300) + " ..." : String(v));
  if (expected !== undefined) Object.assign(r, { expected: cut(expected), actual: cut(actual) });
  console.log("\n@@RESULT " + JSON.stringify(r)); // the learner's code may have printed something without a line end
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

// ---------- a line of the learner's own that stops the program ----------
// Learners try things at the bottom of a file, also with a case that must fail. Such a line can stop everything. The
// check then names that line and its error, and blames nothing else.
Error.stackTraceLimit = 30; // the learner's line may lie below many lines of a library
const REPAIR = "Repair that line, or remove it if it was only there to try something.";
const oneLine = (text, n) => {
  const t = String(text).replace(/\s+/g, " ").trim();
  return t.length > n ? t.slice(0, n) + " ..." : t;
};
const dot = (text) => (/[.!?]$/.test(text) ? text : text + "."); // one full stop, not two
/** An error in its own words (e: an error, or a printed stack). When the first line says nothing yet, the next ones do. */
function wordsOf(e) {
  const text = String(e).split(/\n\s+at /)[0];
  let issues = e?.issues; // zod's error is a list of problems, and its text is that list as JSON
  if (!issues && /"path":/.test(text)) {
    try { issues = JSON.parse(text.slice(text.indexOf("["), text.lastIndexOf("]") + 1)); } catch {}
  }
  if (Array.isArray(issues)) return oneLine("ZodError: " + issues.map((i) => `${i.path?.join(".") || "the value"}: ${i.message}`).join("; "), 170);
  const first = text.split("\n")[0].trim();
  return oneLine(/[[{:]$/.test(first) ? text : first, 170);
}
/** The learner's line behind an error: { file, line, code, inner }, or null. text: a stack, or all that node printed.
 *  rejected: the error of a promise that nobody awaited. Its stack goes from the failing line out to the first caller. */
function placeOf(text, dir, rejected = false) {
  const found = [];
  for (const l of String(text ?? "").split("\n")) {
    const from = l.indexOf(dir + path.sep);
    const m = from < 0 ? null : l.slice(from + dir.length + 1).match(/^([^:]+):(\d+)/);
    if (!m || m[1].includes("node_modules/")) continue;
    let code = "";
    try {
      code = oneLine(fs.readFileSync(path.join(dir, m[1]), "utf8").split("\n")[m[2] - 1], 80);
    } catch {}
    const name = l.match(/^\s*at (?:async )?([\w$.<>]+) \(/)?.[1];
    found.push({ file: m[1], line: Number(m[2]), code, name, inStack: /^\s*at /.test(l), top: name === "Object.<anonymous>" });
  }
  const stack = found.filter((x) => x.inStack);
  // A file that node cannot read stands above the stack, and not in it. (JSON.parse gives a SyntaxError too, while the code runs.)
  const head = found.find((x) => !x.inStack);
  if (head && /^SyntaxError/m.test(text) && !stack.some((x) => x.file === head.file && x.line === head.line)) return { ...head, unread: true };
  // The line of the file itself that was running, and not only the function it called: a try-out line is such a line.
  let at = stack.find((x) => x.top && /\w{3}/.test(x.code)) ?? stack.at(rejected ? -1 : 0) ?? found[0] ?? null;
  if (rejected && !at?.top) at = callerOf(at?.name, dir) ?? at;
  if (at && stack[0] && (stack[0].file !== at.file || stack[0].line !== at.line)) at.inner = stack[0];
  return at;
}
/** The JavaScript files that a chapter's program is made of: the ones already loaded here, and what server.js requires.
 *  Not the tests, the practice files, or what runs in the browser. */
function codeFiles(dir) {
  const files = Object.keys(require.cache).filter((k) => k.startsWith(dir + path.sep)).map((k) => k.slice(dir.length + 1));
  const todo = [...files, "server.js"];
  while (todo.length) {
    const file = todo.pop();
    if (!files.includes(file)) files.push(file);
    if (!fs.existsSync(path.join(dir, file))) { files.splice(files.indexOf(file), 1); continue; }
    for (const [, name] of codeOf(path.relative(W, dir), file).matchAll(/require\(\s*["'`](\.{1,2}\/[^"'`]+)["'`]/g)) {
      const next = path.join(path.dirname(file), name).replace(/(\.js)?$/, ".js");
      if (!files.includes(next) && !todo.includes(next)) todo.push(next);
    }
  }
  return files.filter((f) => f.endsWith(".js") && !f.includes("node_modules/")).sort();
}
/** A line of the file itself, outside every function, that calls name (or sends a query, or a request) and catches nothing. */
function callerOf(name, dir) {
  if (name && !/^\w+$/.test(name)) return null;
  const call = name ? new RegExp(`\\b${name}\\(`) : /\bpool\.query\(|\bfetch\(/;
  for (const file of codeFiles(dir)) {
    const lines = codeOf(path.relative(W, dir), file).split("\n");
    const i = lines.findIndex((l) => {
      const before = l.split(call)[0];
      return /^\S/.test(l) && call.test(l) && !/^(async )?function\b|=>/.test(before) && !l.includes(".catch(");
    });
    if (i >= 0) return { file, line: i + 1, code: oneLine(lines[i], 80), top: true };
  }
  return null;
}
/** An await outside every async function makes node read the file as an ES module. Then require cannot load the file, or
 *  knows no "require" in it, and the error names an innocent line or none. Gives back what to say, or null. */
function looseAwait(text, dir, what) {
  const t = String(text ?? "");
  const file = (t.match(/Required module: (.+)/) ?? (/require is not defined/.test(t) ? t.match(/file:\/\/([^\n]+?):\d+/) : null))?.[1];
  if (!file?.startsWith(dir + path.sep)) return null;
  const name = file.slice(dir.length + 1);
  const lines = codeOf(path.relative(W, dir), name).split("\n");
  const i = lines.findIndex((l) => /^\S/.test(l) && /\bawait\b/.test(l) && !/=>|\bfunction\b/.test(l.split(/\bawait\b/)[0]));
  const where = i < 0 ? `an await in ${name} stands` : `line ${i + 1} of ${name} has an await that stands`;
  return `${where} outside every async function${i < 0 ? "" : `: ${oneLine(lines[i], 80)}`} Node cannot load a file with require when it has one, so ${what} does not start. ` +
    "Remove it if it was only there to try something, or put it into a function of its own: (async () => { ... })();";
}
/** The error in what node printed before it ended, with its stack, or null: "TypeError: x is not a function\n    at ...". */
const errorOf = (out) => String(out ?? "").match(/^\w*error\b[^\n]*(?:\n(?!\s+at ).*)*(?:\n\s+at .*)*/im)?.[0] ?? null;
/** Says which line stops the program, with the error's own text. */
function stopText(e, text, dir, what = "Hivelog", rejected = false) {
  const loose = looseAwait(text, dir, what);
  if (loose) return loose;
  const at = placeOf(text, dir, rejected) ?? callerOf(null, dir);
  const said = dot(wordsOf(e));
  if (at?.unread) {
    const why = /^SyntaxError: await is only valid/.test(said) ? "The function around that line needs the word async in front: async (req, res) => { ... }."
      : "The mistake is in that line or just above it.";
    return `node cannot read ${at.file}. It gives up at line ${at.line} with ${said} The line is: ${at.code} ${why}`;
  }
  if (!at) return `${what} stops with an error: ${said} Start it yourself and read the error in the terminal.`;
  const inner = at.inner ? ` The error itself happens in line ${at.inner.line} of ${at.inner.file}.` : "";
  if (/ERR_HTTP_HEADERS_SENT|ERR_STREAM_WRITE_AFTER_END/.test(said)) {
    return `line ${at.line} of ${at.file} tries to answer a second time, and that stops ${what}: ${said} The line is: ${at.code}${inner} One request gets one answer: put a return behind the answer that comes first, so that the function ends there.`;
  }
  if (at.file === "raw-server.js" && /\bres\.(json|send|status|set|sendStatus) is not a function/.test(said)) {
    return `line ${at.line} of ${at.file} stops ${what} with an error: ${said} The line is: ${at.code} Only Express gives res this method. Node's own res has writeHead for the status and the headers, and end for the text.`;
  }
  const why = /^\w+\.use\(.*\w\(\)\)/.test(at.code) && /of undefined/.test(said) ? " app.use takes the function itself: write its name without brackets behind it, and Express calls it for every request."
    : /"listener" argument must be of type function/.test(said) ? " It wants the function itself: write its name, without brackets behind it."
    : at.file.startsWith("routes/") && /\bapp is not defined/.test(said) ? " There is no app in this file. Its routes belong to the router: router.get, router.post, router.delete."
    : ` ${REPAIR}`;
  return `line ${at.line} of ${at.file} stops ${what} with an error${rejected ? " that nothing catches" : ""}: ${said} The line is: ${at.code}${inner}${why}`;
}
/** For a process.exit() of the learner's own. stack: where it was called. */
function exitText(stack, dir) {
  const at = placeOf(stack, dir);
  return at && `line ${at.line} of ${at.file} ends the whole program, and Hivelog with it: ${at.code} A server has to go on running, so remove that line.`;
}

// An error that nothing catches ends node. Here it is only kept, so that the check can tell the learner about it. Errors
// of a connection that the check itself closed are not the learner's.
let escaped = null; // { e, during, exit }: the first one of this task
let during = null; // the request that is waiting for its answer
process.on("uncaughtException", (e, origin) => {
  realError("ignored:", e?.message);
  const rejected = origin === "unhandledRejection";
  // A line that asks http://localhost:3000 works for the learner, whose server listens there. Here nobody does.
  const own = [e?.cause, ...(e?.cause?.errors ?? [])].some((x) => x?.code === "ECONNREFUSED" && x.port === 3000);
  if (!own && (rejected || String(e?.stack).includes(W + path.sep))) escaped ??= { e, during, rejected };
});
const exit = process.exit.bind(process);
process.exit = (code) => {
  const e = new Error("process.exit");
  if (!e.stack.includes(W + path.sep)) exit(code);
  else escaped ??= { e, during, exit: true };
};
function escapeText({ e, during: request, exit: left, rejected }, dir, noAnswer = false) {
  if (left) return exitText(e.stack, dir);
  const at = placeOf(e?.stack, dir, rejected);
  const lead = !request ? "" : noAnswer ? `${request} never got an answer: ` : `during ${request}, `;
  if (at) return lead + stopText(e, e.stack, dir, "Hivelog", true);
  return `${lead}a promise in your code fails and nothing catches its error, which stops Hivelog: ${dot(wordsOf(e))} ` +
    "Look for a query or a fetch without await or .catch, perhaps a line that was only there to try something.";
}

// What the app printed about its last error: Express and the learner's error handler print it when they answer 500.
let printed = null;
const realError = console.error;
console.error = (...args) => {
  const e = args.find((a) => a instanceof Error) ?? args.find((a) => /^\w*error\b.*:/i.test(String(a)));
  if (e) printed = e instanceof Error ? e.stack : String(e);
  const answer = answers.get(answering.getStore());
  if (e instanceof Error && answer && !answer.byExpress) {
    answer.after ??= e; // the learner's error handler may print it first, and then it cannot answer a second time either
    if (/\blogerror\b/.test(new Error().stack)) late ??= { ...answer, e: answer.after }; // Express prints it: nobody could answer any more
  }
  realError(...args);
};
// One request gets one answer. When code answers and goes on (a forgotten return), the next line fails. The client has its
// answer and notices nothing, and Express prints the error in the terminal: here it is kept, so that the check can tell.
const http = require("node:http");
const answering = new (require("node:async_hooks").AsyncLocalStorage)(); // the response of the request that is being answered
const answers = new WeakMap(); // response -> { request, sent (the status), byExpress (Express's own error page) }
let late = null; // the first error of this task that came after an answer: the entry of that answer, and e
const emit = http.Server.prototype.emit;
http.Server.prototype.emit = function (event, req, res) {
  const go = () => emit.apply(this, arguments);
  return event === "request" ? answering.run(res, go) : go();
};
const writeHead = http.ServerResponse.prototype.writeHead;
http.ServerResponse.prototype.writeHead = function (status, ...rest) {
  if (!answers.has(this)) answers.set(this, { request: `${this.req.method} ${this.req.originalUrl ?? this.req.url}`, sent: status, byExpress: /[\\/]finalhandler[\\/]/.test(new Error().stack) });
  return writeHead.call(this, status, ...rest);
};
function lateText({ e, request, sent }, dir) {
  const at = placeOf(e.stack, dir);
  const did = e.code === "ERR_HTTP_HEADERS_SENT" ? "tried to answer a second time" : "failed";
  return `${request} got its answer, ${sent}, and the code went on after it. Then ${at ? `line ${at.line} of ${at.file}` : "a later line"} ${did}: ${dot(wordsOf(e.stack))} ` +
    `${at ? `The line is: ${at.code} ` : ""}One request gets one answer: put return in front of the answer that comes first, so that the function ends there.`;
}
for (const name of ["write", "writeSync"]) {
  const real = fs[name];
  fs[name] = (fd, data, ...rest) => {
    // pino writes its lines this way: {"level":50,...,"err":{"type":"...","message":"...","stack":"..."}}
    if (fd === 1 && String(data).includes('"stack":')) {
      try {
        printed = JSON.parse(String(data).trim().split("\n").at(-1)).err.stack;
        const answer = answers.get(answering.getStore());
        if (answer && !answer.byExpress) answer.after ??= { stack: printed }; // as with console.error above: this error came first
      } catch {}
    }
    return real(fd, data, ...rest);
  };
}
/** For a 500 that nobody expected: the error that the app printed, and its line. */
function because(res) {
  if (!res.printed) return "";
  const at = placeOf(res.printed, res.dir);
  const place = at?.inner ?? at;
  const said = wordsOf(res.printed);
  return ` The error in the terminal: ${place ? `${said} (line ${place.line} of ${place.file}).` : dot(said)}`;
}

let loaded = W; // the folder of the chapter that was loaded last
/** Loads a chapter's app.js fresh (every file of the chapter folder is reloaded), and waits for what it starts by itself. */
async function loadApp(folder, file = "app.js", { wantFunction = true, broken = false } = {}) {
  const dir = (loaded = path.join(W, folder));
  for (const key of Object.keys(require.cache)) if (key.startsWith(dir + path.sep)) delete require.cache[key];
  const full = path.join(dir, file);
  if (!fs.existsSync(full)) fail(`${folder}/${file} is missing. Press Reset lab to get the chapter's files back.`);
  const what = file === "app.js" ? "Hivelog" : "the program";
  let app;
  let second = null; // the learner's own listen(...): server.js starts the server, so this one would be the second
  const listen = net.Server.prototype.listen;
  net.Server.prototype.listen = function () {
    second = new Error("listen").stack;
    return this;
  };
  let write = null; // a query that changes a table while the files are being loaded: no request has asked for it
  const Pool = fs.existsSync(path.join(dir, "db.js")) ? require("pg").Pool : null;
  const query = Pool?.prototype.query;
  if (Pool) {
    Pool.prototype.query = function (config, ...rest) {
      if (/^\s*(INSERT|UPDATE|DELETE)\b/i.test(config?.text ?? config)) write ??= new Error("write").stack;
      return query.call(this, config, ...rest);
    };
  }
  try {
    app = require(full);
  } catch (e) {
    if (Pool) Pool.prototype.query = query;
    fail(stopText(e, e?.stack, dir, what));
  } finally {
    net.Server.prototype.listen = listen;
  }
  if (second && fs.existsSync(path.join(dir, "server.js")) && codeOf(folder, "server.js").includes("listen(")) {
    const at = placeOf(second, dir);
    fail(`line ${at?.line} of ${at?.file} starts a server: ${at?.code} server.js does that already, and two servers cannot share one port, so Hivelog stops with EADDRINUSE. Remove that line: app.js only builds the app and exports it.`);
  }
  // A line at the bottom of a file may still be waiting, for example for a query. What it does belongs to loading.
  await new Promise((r) => setTimeout(r, 20));
  const pool = require.cache[path.join(dir, "db.js")]?.exports;
  if (pool?.totalCount) await until(() => pool.idleCount === pool.totalCount && !pool.waitingCount, 3000);
  if (Pool) Pool.prototype.query = query;
  if (broken) escaped = null; // the database is missing on purpose
  if (escaped) fail(escapeText(escaped, dir));
  if (write && !broken) {
    const at = placeOf(write, dir, true);
    fail(`line ${at?.line} of ${at?.file} changes the database every time Hivelog starts, before anybody has asked for it: ${at?.code} Remove that line if it was only there to try something.`);
  }
  if (pool?.ending && !broken) {
    const at = Object.keys(require.cache).filter((k) => k.startsWith(dir + path.sep)).map((k) => k.slice(dir.length + 1))
      .map((name) => ({ name, line: codeOf(folder, name).split("\n").findIndex((l) => /pool\.end\(/.test(l)) + 1 })).find((x) => x.line);
    fail(`${at ? `line ${at.line} of ${at.name}` : "a line of your code"} closes the pool with pool.end(), and after that every query of Hivelog fails. A server keeps its pool open: remove that line.`);
  }
  if (wantFunction && typeof app !== "function") {
    const name = { "app.js": "app", "raw-server.js": "handler", "migrate.js": "migrate", "routes/hives.js": "router" }[file];
    const boxed = Object.keys(app ?? {}).find((k) => typeof app[k] === "function");
    fail(boxed ? `${folder}/${file} exports an object with ${boxed} inside it. Export it directly, without the curly brackets: module.exports = ${boxed};`
      : `${folder}/${file} must end with module.exports = ${name};`);
  }
  return app;
}

/** A file of the chapter without its comments: a check that reads the code must not see lines that are commented out. */
function codeOf(folder, file) {
  const src = fs.readFileSync(path.join(W, folder, file), "utf8");
  const text = /("(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*'|`(?:\\.|[^`\\])*`)|\/\/[^\n]*|\/\*[\s\S]*?\*\//g;
  return src.replace(text, (all, string) => string ?? all.replace(/[^\n]+/g, " ")); // the lines keep their numbers
}

/** Sends one request to the app: supertest listens on a free port of its own for as long as the request takes. */
const WAIT = 5000; // long enough for a busy computer; an answer normally takes a few milliseconds
async function call(app, method, url, body, headers = {}) {
  let r = request(app)[method.toLowerCase()](url).timeout({ response: WAIT, deadline: WAIT + 2000 });
  for (const [k, v] of Object.entries(headers)) r = r.set(k, v);
  if (body !== undefined) r = r.send(body);
  during = `${method} ${url}`;
  printed = null;
  try {
    const res = await r;
    if (res.status === 500) await new Promise((done) => setTimeout(done, 20)); // Express prints the error just after its answer
    return Object.assign(res, { printed, dir: loaded, app });
  } catch (e) {
    e.asked = during; // the message about a request without an answer names it
    if (e instanceof SyntaxError && "rawResponse" in e) {
      fail(`The answer to ${method} ${url} says that it is JSON (Content-Type: application/json), and its body is no JSON text. JSON.stringify(...) makes JSON text from an object.`, "JSON text", e.rawResponse ?? "an empty body");
    }
    throw e;
  } finally {
    during = null;
  }
}

/** For a 404 that nobody expected. Express's own page and Hivelog's "no route for ..." mean that no route fitted. Any other
 *  404 was sent by a route that did run, and its own words say why. */
/** The routes that stand on the app itself, as one sentence: a slip in a path or a method shows at once. Not with routers: their paths are only halves. */
function routesOf(app) {
  const layers = app?.router?.stack ?? [];
  if (!layers.length || layers.some((l) => l.handle?.stack && !l.route)) return "";
  const own = layers.filter((l) => l.route).flatMap((l) => Object.keys(l.route.methods).map((m) => `${m.toUpperCase()} ${l.route.path}`));
  return own.length && own.length <= 12 ? ` Hivelog has ${own.join(", ")}.` : "";
}
function whose404(res) {
  if (/Cannot [A-Z]+ \/|"no route for /.test(res.text ?? "")) return ` No route answered: it is missing, or its method or path is spelt differently.${routesOf(res.app)}`;
  return ` One of your routes ran and sent this 404 itself, ${res.text ? `with the body ${oneLine(res.text, 120)}` : "without a body"}: look for the reason inside that route.`;
}
function expectStatus(res, want, what) {
  if (res.status !== want) {
    const hint = res.status === 404 && want !== 404 ? whose404(res) : "";
    fail(`${what} should answer ${want}, but it answered ${res.status}.${hint}${res.status === 500 ? because(res) : ""}`, want, res.status);
  }
}

function expectJson(res, what, how = "use res.json(...)") {
  if (!/application\/json/.test(res.headers["content-type"] || "")) {
    fail(`${what} should answer with JSON (${how}).`, "application/json", res.headers["content-type"] || "no Content-Type");
  }
}

/** Equal in every value. The order of the keys of an object means nothing in JSON; the order of an array does. */
const same = (a, b) => require("node:util").isDeepStrictEqual(a, b);
/** What a JSON value is, in the words of the lessons: null, an array, an object, the text "7", the number 7. */
const kindOf = (v) => (v === null || v === undefined ? "null" : Array.isArray(v) ? "an array" : typeof v === "object" ? "an object"
  : `the ${typeof v === "string" ? "text" : typeof v === "number" ? "number" : "value"} ${oneLine(JSON.stringify(v), 60)}`);
/** Fails unless the body is an object with every one of these keys. More keys are welcome. */
function expectKeys(body, keys, what) {
  if (body === null || typeof body !== "object" || Array.isArray(body)) {
    fail(`${what} should send an object with ${keys.length > 1 ? "the keys" : "the key"} ${keys.join(", ")}, and it sent ${kindOf(body)}.`, `{ ${keys.join(", ")} }`, show(body));
  }
  const lost = keys.find((k) => !(k in body));
  if (lost) fail(`The JSON of ${what} has no key called ${lost}. Its keys: ${Object.keys(body).join(", ") || "none"}.`, `{ ${keys.join(", ")} }`, show(body));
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
    const app = await loadApp(f);
    const res = await call(app, "GET", "/health");
    expectStatus(res, 200, "GET /health");
    expectJson(res, "GET /health");
    await new Promise((r) => setTimeout(r, 20)); // Express prints the error of a second answer just after the first
    if (late && !["status", "hives"].every((k) => k in Object(res.body))) {
      fail("One request gets one answer, and the first res.json has sent it. What a second one should send never goes out: put both keys into one object.", '{"status":"ok","hives":7}', res.text);
    }
    expectKeys(res.body, ["status", "hives"], "GET /health");
    if (res.body.status !== "ok") fail(`status should be the text "ok", in small letters, and it is ${kindOf(res.body.status)}.`, '{"status":"ok","hives":7}', res.text);
    if (res.body.hives === "7") fail('hives arrives as the text "7", and it should be the number 7. hives.length is a number already: leave it without quotes.', '{"status":"ok","hives":7}', res.text);
    if (res.body.hives !== 7) {
      fail("hives should be the number of hives: hives.length counts them (7).", '{"status":"ok","hives":7}', res.text);
    }
    // A typed 7 is right today and wrong tomorrow: with one more hive in the array the answer must change.
    const { hives } = require(path.join(W, f, "data.js"));
    hives.push({ ...hives[0], id: 8, name: "MR-04" });
    const more = await call(app, "GET", "/health");
    hives.pop();
    if (more.body?.hives !== 8) {
      fail("The number does not follow the array: the check added an eighth hive, and GET /health still did not say 8. " +
        "Count the array with hives.length, inside the route's function.", '{"status":"ok","hives":8}', more.text);
    }
  },
  async hello_route(f) {
    const res = await call(await loadApp(f), "GET", "/apiaries");
    expectStatus(res, 200, "GET /apiaries");
    expectJson(res, "GET /apiaries");
    if (!same(res.body, APIARIES)) {
      const b = res.body;
      fail("GET /apiaries should send the whole apiaries array, as it is." + (
        same(b, "apiaries") ? " Yours sends only the word. The name of the array stands without quotes."
        : same(b?.apiaries, APIARIES) ? " Yours puts the array into an object. res.json takes the array itself."
        : same(b, APIARIES[0]) ? " Yours sends only the first apiary. One request gets one answer, so the whole array has to go out at once."
        : Array.isArray(b) && b.length === 3 && APIARIES.every((a) => b.some((x) => same(x, a))) ? " Yours has the right apiaries in another order."
        : !Array.isArray(b) ? ` Yours sends ${kindOf(b)}.` : ""), show(APIARIES), res.text);
    }
    // A copy that is typed into the route is right today: with one more apiary in the array the answer must change.
    const { apiaries } = require(path.join(W, f, "data.js"));
    apiaries.push({ id: 4, name: "Kas Plateau", village: "Kas" });
    const more = await call(res.app, "GET", "/apiaries");
    apiaries.pop();
    if (more.body?.length !== 4) {
      fail("The answer does not follow the array: the check added a fourth apiary to it, and GET /apiaries still sent three. Send the array that data.js gives you, not a copy of its lines.",
        "4 apiaries", `${more.body?.length} apiaries`);
    }
  },
});

// ---------- chapter 2: how the web works (Node's http module, no Express) ----------
function loadHandler(folder) {
  return loadApp(folder, "raw-server.js");
}
const HIVES = require("/check/tests/hives.json");
const BY_HAND = "say so in the header Content-Type: application/json, with res.writeHead(...)";

PASS.raw_server = "GET /hives answered by hand: a status line, a Content-Type header and JSON text in the body. Express does exactly this for you.";
PASS.status_codes = "405 with an Allow header and 404 with a JSON body: every request gets an honest answer, even the wrong ones.";
chapter("how-the-web-works", "02-how-the-web-works", {
  async raw_server(f) {
    const res = await call(await loadHandler(f), "GET", "/hives");
    expectStatus(res, 200, "GET /hives");
    expectJson(res, "GET /hives", BY_HAND);
    const { hives } = require(path.join(W, f, "data.js"));
    if (!same(res.body, HIVES)) {
      const b = res.body;
      fail("The body should be the hives array, as JSON text." + (
        !res.text ? " Yours has no body at all: res.end takes the text that goes out."
        : typeof b === "string" ? " Yours is a text with JSON in it: it went through JSON.stringify twice, and once is enough."
        : Array.isArray(b?.hives) ? " Yours puts the array into an object. JSON.stringify takes the array itself."
        : Array.isArray(b) && b[0]?.village ? " Yours is the list of the apiaries."
        : ` Yours is ${kindOf(b)}.`), "the 7 hives", res.text);
    }
    // A copy that is typed in is right today: with one more hive in data.js, before the server starts, the answer must change.
    for (const key of Object.keys(require.cache)) if (key.startsWith(path.join(W, f) + path.sep)) delete require.cache[key];
    require(path.join(W, f, "data.js")).hives.push({ ...hives[0], id: 8, name: "MR-04" });
    const more = await call(require(path.join(W, f, "raw-server.js")), "GET", "/hives");
    if (more.body?.length !== 8) {
      fail("The answer does not follow the array: the check put an eighth hive into data.js, started the server again, and GET /hives still sent seven. Make the JSON text out of hives, and do not type a copy of it.",
        "8 hives", `${more.body?.length} hives`);
    }
  },
  async status_codes(f) {
    const h = await loadHandler(f);
    const post = await call(h, "POST", "/hives");
    expectStatus(post, 405, "POST /hives");
    const del = await call(h, "DELETE", "/hives");
    if (del.status !== 405) {
      fail(`POST /hives gets its 405, but DELETE /hives answered ${del.status}. Every method except GET gets the 405, not only POST: ask about the path alone, after GET has been answered.`, 405, del.status);
    }
    if ((post.headers.allow || "") !== "GET") fail("A 405 must say which methods are allowed, in the Allow header. On /hives that is GET, and no other.", "Allow: GET", post.headers.allow || "no Allow header");
    const says = (res, what, text) => {
      if (!res.text) fail(`The ${what} has no body. It should be {"error":"${text}"}.`, `{"error":"${text}"}`, "no body");
      expectJson(res, `The ${what}`, BY_HAND);
      if (res.body?.error !== text) {
        fail(`The ${what} body should be {"error":"${text}"}.` + (typeof res.body?.error === "string" && res.body.error.toLowerCase() === text ? " Capitals count."
          : res.body && !("error" in Object(res.body)) ? ` Yours has no key called error: ${oneLine(res.text, 80)}` : ""), `{"error":"${text}"}`, res.text);
      }
    };
    says(post, "405", "method not allowed");
    for (const method of ["PUT", "PATCH"]) {
      const r = await call(h, method, "/hives");
      if (r.status !== 405) fail(`POST /hives gets its 405, but ${method} /hives answered ${r.status}. Every method except GET gets the 405: ask about the path alone, after GET has been answered.`, 405, r.status);
    }
    const missing = await call(h, "GET", "/queens");
    expectStatus(missing, 404, "GET /queens (a path Hivelog does not have)");
    says(missing, "404", "not found");
    for (const [method, url, why] of [["GET", "/hivez", "another path that Hivelog does not have"], ["GET", "/hives/1", "Hivelog has /hives, and no path below it: compare the whole path"],
      ["POST", "/queens", "the 405 is for the path /hives only: there is no /queens, whatever the method"]]) {
      const r = await call(h, method, url);
      if (r.status !== 404) fail(`${method} ${url} should answer 404, but it answered ${r.status}: ${why}.`, 404, r.status);
      says(r, `404 for ${method} ${url}`, "not found");
    }
    const home = await call(h, "GET", "/");
    expectStatus(home, 200, "GET / (keep the home route)");
  },
});

// ---------- chapter 3: npm and package.json ----------
function readJson(folder, file) {
  const full = path.join(W, folder, file);
  if (!fs.existsSync(full)) return null;
  const text = fs.readFileSync(full, "utf8");
  try {
    return JSON.parse(text);
  } catch (e) {
    const line = text.split("\n")[Number(e.message.match(/line (\d+)/)?.[1]) - 1] ?? "";
    fail(`${folder}/${file} is not valid JSON: ${e.message}. ` + (/after JSON at/.test(e.message) ? "Something stands behind the last curly bracket. A new field goes inside it."
      : /^\s*\/[/*]/.test(line) ? "JSON has no comments: take that line out."
      : /^\s*'/.test(line) ? "Names and texts stand in double quotes there, never in single ones."
      : "A missing comma or an extra one after the last item is the usual cause."));
  }
}

PASS.npm_script = "npm start and npm run dev now start Hivelog: scripts give every project the same, short commands.";
PASS.read_semver = "express ^5.3.0 in dependencies, and the exact 5.3.0 written in package-lock.json: any 5.x for the range, one version for the lock.";
chapter("npm-and-packages", "03-npm-and-packages", {
  async npm_script(f) {
    const pkg = readJson(f, "package.json");
    if (!pkg) fail(`${f}/package.json is missing.`);
    const scripts = pkg.scripts || {};
    if (!pkg.scripts && pkg.script) fail('package.json has a field called script. npm looks for scripts, with an s at the end.', "scripts", "script");
    if (Array.isArray(scripts)) fail("scripts is a list, in square brackets. It has to be an object, in curly ones: each script has a name, a colon and its command.", "{ ... }", show(scripts));
    if (!pkg.scripts && (pkg.start || pkg.dev)) fail("start and dev stand beside the other fields. They belong together inside one new field, scripts, as in the notebook project.", "scripts", Object.keys(pkg).join(", "));
    const near = (name) => { const k = Object.keys(scripts).find((x) => x !== name && x.trim().toLowerCase() === name); return k ? ` There is one called ${show(k)}: the name has to be exactly ${name}.` : ""; };
    const plain = (s) => String(s ?? "").trim().replace(/\s+/g, " ").replace(/ \.\/server/, " server").replace(/ server$/, " server.js"); // ./server.js is the same file
    if (plain(scripts.start) !== "node server.js") {
      const why = /app\.js/.test(scripts.start) ? " app.js only builds the app and hands it over; server.js starts it." : /^npm run/.test(plain(scripts.start)) ? " npm run is for other scripts: here stands the command itself." : near("start");
      fail(`package.json needs a script "start" that runs node server.js.${why}`, "node server.js", scripts.start ?? "no start script");
    }
    const dev = plain(scripts.dev);
    if (dev !== "node --watch server.js") {
      const why = /server\.js.* --?watch/.test(dev) ? " What stands behind server.js goes to Hivelog, and node never sees it: --watch belongs in front of the file."
        : / -watch/.test(dev) ? " --watch has two dashes." : /nodemon/.test(dev) ? " nodemon is a package of its own, and it is not installed here. Node restarts by itself, with --watch."
        : dev === "node server.js" ? " Yours starts Hivelog, but it does not watch the files: --watch is missing." : near("dev");
      fail(`package.json needs a script "dev" that runs node --watch server.js.${why}`, "node --watch server.js", scripts.dev ?? "no dev script");
    }
  },
  async read_semver(f) {
    const pkg = readJson(f, "package.json");
    if (!pkg) fail(`${f}/package.json is missing.`);
    const want = (pkg.dependencies || {}).express;
    if (!want && pkg.devDependencies?.express) {
      fail("express stands in devDependencies: those are only for building and testing, and a server that is installed without them has no Express. Install it again without --save-dev (or -D).",
        "express in dependencies", "express in devDependencies");
    }
    if (!want) {
      const others = Object.keys(pkg.dependencies ?? {});
      const there = fs.existsSync(path.join(W, f, "node_modules/express")) ? " It lies in node_modules, but package.json does not know it: with --no-save, npm writes nothing down."
        : others.length ? ` There: ${others.join(", ")}.` : "";
      fail(`express is not in dependencies yet.${there} Install it with npm install, in the chapter's folder. The cors example in the lesson shows how to ask for a major version.`, "^5.3.0", others.join(", ") || "missing");
    }
    if (!/^\^5\./.test(want)) {
      const why = /^~/.test(want) ? " A tilde accepts only new patches, 5.3.x." : /^\d/.test(want) ? " Yours accepts this one version only. npm writes the ^ by itself, unless it is told --save-exact."
        : /\*|latest|>/.test(want) ? " Yours would also accept Express 6, which may break your code." : "";
      fail(`The range for express should allow any 5.x release from 5.3.0 on: ^5.3.0.${why}`, "^5.3.0", want);
    }
    const lock = readJson(f, "package-lock.json");
    if (!lock) fail("There is no package-lock.json. npm install writes it: run it in the chapter's folder (not in /workspace).");
    const got = lock.packages?.["node_modules/express"]?.version;
    if (!got || !got.startsWith("5.")) fail("package-lock.json does not record Express 5. Install express once more, in the chapter's folder.", "5.3.0", got ?? "missing");
  },
});

// ---------- chapter 4: routes (kept ids from the old one-chapter lab: 01-orders-api, get_order, create_order) ----------
PASS.get_order = "GET /hives/:id: a route parameter, turned from text into a number, and an honest 404 when the hive is not there.";
PASS.create_order = "POST /hives: 201 Created, a Location header pointing at the new hive, and 400 for a body that makes no sense.";
chapter("01-orders-api", "04-routes", {
  async get_order(f) {
    const app = await loadApp(f);
    const res = await call(app, "GET", "/hives/3");
    if (res.status === 404 && /Cannot GET/.test(res.text)) fail(`There is no route for GET /hives/:id yet: Express answered with its own 404 page.${routesOf(app)}`, 200, 404);
    const param = (app.router?.stack ?? []).map((l) => l.route?.path?.match?.(/^\/hives\/:(\w+)$/)?.[1]).find(Boolean);
    if (res.status === 404 && param && !new RegExp(`params\\??\\.${param}\\b|params(?!\\??\\.)`).test(codeOf(f, "app.js"))) {
      fail(`GET /hives/3 answered 404, but hive 3 exists. Your path has :${param} in it, so the value stands in req.params.${param}, and your code never reads that.`, `req.params.${param}`, "404");
    }
    if (res.status === 404) {
      fail("GET /hives/3 answered 404, but hive 3 exists. req.params.id is the text \"3\", and the ids are numbers: " +
        "\"3\" === 3 is false. Turn it into a number with Number(req.params.id) first.", 200, 404);
    }
    expectStatus(res, 200, "GET /hives/3");
    expectJson(res, "GET /hives/3");
    const whole = (r, id) => {
      const hive = HIVES.find((h) => h.id === id);
      if (Object.keys(hive).every((k) => same(r.body?.[k], hive[k]))) return;
      const b = r.body;
      const lost = Object.keys(hive).filter((k) => !(k in Object(b)));
      fail(`GET /hives/${id} should send hive ${id} (${hive.name}), the whole record.` + (
        Array.isArray(b) ? " Yours is an array. filter gives an array of all that fit, and find gives the one hive."
        : b?.id === id && b.name && b.name !== hive.name ? " The id is right and the rest belongs to another hive: one = writes the id into that hive. Three, ===, compare."
        : lost.length && lost.length < 6 ? ` Yours has no ${lost.join(", ")}.` : ""), JSON.stringify(hive), r.text);
    };
    whole(res, 3);
    const five = await call(app, "GET", "/hives/5");
    expectStatus(five, 200, "GET /hives/5");
    whole(five, 5);
    for (const missing of ["/hives/99", "/hives/abc"]) {
      const r = await call(app, "GET", missing);
      expectStatus(r, 404, `GET ${missing}`);
      if (r.body?.error !== "hive not found") fail(`GET ${missing} should send {"error":"hive not found"}.`, '{"error":"hive not found"}', r.text);
    }
    const { hives } = require(path.join(W, f, "data.js"));
    hives.splice(hives.findIndex((h) => h.id === 1), 1);
    const later = await call(app, "GET", "/hives/3");
    if (later.body?.id !== 3) {
      fail("The check took hive 1 out of the list and asked for hive 3 again. A place in the list is not an id: the two differ as soon as one hive is gone. Look for the hive whose id fits, with find.", "hive 3", later.text);
    }
  },
  async create_order(f) {
    const app = await loadApp(f);
    const { hives } = require(path.join(W, f, "data.js"));
    const next = Math.max(...hives.map((h) => h.id)) + 1; // 8, or more when the learner has added a hive to the list
    const res = await call(app, "POST", "/hives", { name: "MR-04", apiaryId: 1 });
    if (res.status === 404) fail("POST /hives answered 404: there is no app.post route for /hives yet.", 201, 404);
    if (res.status === 500) fail(`POST /hives answered 500: the route crashed.${because(res) || " Run the server and read the error in its terminal."}`, 201, 500);
    expectStatus(res, 201, "POST /hives with a good body");
    expectJson(res, "POST /hives");
    const h = res.body || {};
    if (typeof h === "number") fail("POST /hives should send the new hive. Yours sends a number: push gives back the new length of the list, and not the hive.", "the new hive", res.text);
    if (h.id !== next || h.name !== "MR-04" || h.apiaryId !== 1) fail(`The new hive should have id ${next} (one more than ${next - 1}), the name and the apiaryId sent.`, `{"id":${next},"apiaryId":1,"name":"MR-04",...}`, res.text);
    if (h.species !== "Apis cerana" || h.frames !== 0 || h.status !== "new") fail('Defaults: species "Apis cerana", frames 0, status "new".', '{..."species":"Apis cerana","frames":0,"status":"new"}', res.text);
    if (res.headers.location !== `/hives/${next}`) {
      fail("A 201 should say where the new hive lives, in the Location header." + (/\$(\{|%7B)/.test(res.headers.location ?? "") ? " A value is filled in only between backticks, and not between quotes." : ""),
        `/hives/${next}`, res.headers.location ?? "no Location header");
    }
    const again = await call(app, "GET", `/hives/${next}`);
    expectStatus(again, 200, `GET /hives/${next} right after creating it`);
    if (!["id", "apiaryId", "name", "species", "frames", "status"].every((k) => same(again.body?.[k], h[k]))) {
      fail(`POST /hives sent the new hive, and GET /hives/${next} shows another record. Put the same hive into the list that you send.`, res.text, again.text);
    }
    const before = hives.length;
    for (const [body, what] of [[{}, "an empty body"], [{ name: "X", apiaryId: 9 }, "apiaryId 9, which does not exist"], [{ apiaryId: 1 }, "no name"]]) {
      const bad = await call(app, "POST", "/hives", body);
      if (bad.status === 500) fail(`POST /hives with ${what} crashed with 500. Check the body before using it.${because(bad)}`, 400, 500);
      expectStatus(bad, 400, `POST /hives with ${what}`);
      if (typeof bad.body?.error !== "string") fail("A 400 should explain itself in an error field.", '{"error":"..."}', bad.text);
      if (hives.length !== before) fail(`POST /hives with ${what} got its 400, and the hive was stored all the same. Check the body first, and only then put the hive into the list.`, `${before} hives`, `${hives.length} hives`);
    }
    const text = await call(app, "POST", "/hives", { name: "MR-06", apiaryId: "1" }); // a route may refuse it, or turn it into a number
    if (text.status === 201 && text.body?.apiaryId !== 1) {
      fail('The check sent apiaryId as the text "1", and the new hive has this text in it. No apiary has a text as its id: "1" == 1 is true, and "1" === 1 is false. Compare with three equals signs.',
        '400, or "apiaryId":1', `201 ${text.text}`);
    }
    if (text.status === 201) hives.pop();
    // The next id after a hive is gone: one more than the highest, not the length of the list.
    hives.splice(3, 1);
    const more = await call(app, "POST", "/hives", { name: "MR-05", apiaryId: 1 });
    if (more.status === 201 && more.body?.id !== next + 1) {
      fail(`The check removed hive 4 and added one more hive: it got the id ${more.body?.id}. The highest id was ${next}, so the new one is ${next + 1}. Work it out from the highest id, not from the length of the list, or two hives share one id.`, next + 1, more.body?.id);
    }
    const noBody = await request(app).post("/hives").timeout(WAIT).type("form").send("name=MR-05");
    if (noBody.status === 500) fail(`A POST with no JSON body crashed (500). In Express 5 req.body is undefined then: use req.body ?? {}.${because(noBody)}`, 400, 500);
    const full = await call(app, "POST", "/hives", { name: "TL-04", apiaryId: 3, species: "Apis mellifera", frames: 7 });
    if (full.status !== 201 || full.body?.species !== "Apis mellifera" || full.body?.frames !== 7) {
      fail("The check sent a hive with a species and frames of its own: Apis mellifera, 7 frames. The defaults are only for a client that leaves them out.", '201 {..."species":"Apis mellifera","frames":7}', `${full.status} ${full.text}`);
    }
    // What only Hivelog decides, although the client sends it along. (A route may also refuse such a body.)
    const own = { name: "TL-03", apiaryId: 3, status: "strong", id: 99 };
    const id = Math.max(...hives.map((h) => h.id)) + 1;
    const pushy = await call(app, "POST", "/hives", own);
    if (pushy.status === 201 && (pushy.body?.status !== "new" || pushy.body?.id !== id)) {
      fail(`The check sent ${JSON.stringify(own)}, and the new hive took its id or its status from the client. Both come only from Hivelog: take the fields that a client may choose out of the body one by one, or set id and status last.`,
        `"id":${id}, "status":"new"`, pushy.text);
    }
  },
});

// ---------- chapter 5: request and response ----------
const names = (res) => (Array.isArray(res.body) ? res.body.map((h) => h.name).join(",") : res.text);

PASS.read_query = "req.query read, texts turned into numbers where needed, and filters that combine: one route, many questions.";
PASS.set_status = "DELETE answers 204 with no body at all, and 404 for a hive that is not there: the status code says everything.";
chapter("request-and-response", "05-request-and-response", {
  async read_query(f) {
    const app = await loadApp(f);
    const ALL = "MR-01,MR-02,MR-03,BO-01,BO-02,TL-01,TL-02";
    const THREE = "/hives?status=strong&species=Apis%20cerana&apiaryId=1";
    const cases = [
      ["/hives?status=weak", "MR-03,TL-02"],
      ["/hives?status=queenless", "BO-02"],
      ["/hives?species=Apis%20mellifera", "MR-03,BO-01"],
      ["/hives?apiaryId=1", "MR-01,MR-02,MR-03"],
      ["/hives?apiaryId=3&status=strong", "TL-01"],
      ["/hives?species=Apis%20mellifera&apiaryId=1", "MR-03"],
      ["/hives?status=weak&species=Apis%20cerana", "TL-02"],
      [THREE, "MR-01,MR-02"],
      ["/hives", ALL],
      ["/hives?apiaryId=2&status=weak", ""],
    ];
    const { hives } = require(path.join(W, f, "data.js"));
    const records = JSON.parse(JSON.stringify(hives));
    for (const [url, want] of cases) {
      const res = await call(app, "GET", url);
      if (!same(JSON.parse(JSON.stringify(hives)), records)) {
        fail(`GET ${url} has changed the hives themselves, and a GET only reads. In a filter, === compares two values, and a single = writes one over the other.`, "the seven hives as they were", show(hives));
      }
      if (res.status === 200 && res.body?.hives) fail(`GET ${url} should send the list itself, an array, and yours is an object with the list inside it.`, want, res.text);
      if (want === "" && (res.status !== 200 || show(res.body) !== "[]")) {
        fail(`GET ${url} asks for the weak hives at apiary 2, and today there are none. "None" is a good answer to a question about a list: 200 with an empty list, [].`, "200 []", `${res.status} ${res.text}`);
      }
      expectStatus(res, 200, `GET ${url}`);
      const got = names(res);
      if (got !== want) {
        let hint = "";
        const all = got === "" ? names(await call(app, "GET", THREE)) : null;
        if (all === "MR-01,MR-02") hint = " With all three keys in the request the list is right, and with this one alone it is empty. A key that was not sent is undefined, and its question must not be asked.";
        else if (url.includes("apiaryId") && got === "") hint = " req.query values are text: compare with Number(apiaryId).";
        else if (got === "") hint = " Yours is empty. filter keeps an element when its function gives back true, and an arrow function with curly brackets gives back nothing without a return.";
        else if (got === ALL && !url.includes("&")) hint = url.includes("queenless") ? " For weak it was right: compare with the text that was sent, not with one word."
          : " All seven came back. The question stands in req.query, and filter leaves the old list alone: it gives back a new one, which has to be kept.";
        else if (got === want.split(",")[0] && want.includes(",")) {
          hint = url.includes("apiaryId") ? " Yours has one hive only. Two slips do that: find in place of filter, and the id of the hive in place of its apiaryId."
            : " Yours stops at the first one that fits: find does that. filter gives them all.";
        }
        else if (url.includes("&")) hint = " This request sends more than one key, and every one must count: one if for each key (not else if), and each filter starts from what the one before has left, not from hives.";
        fail(`GET ${url} should give the hives ${want}.${hint}`, want, got || "[]");
      }
      if (url === "/hives" && !same(res.body, records)) fail("The hives should come back whole, with every field they have in data.js.", show(records[0]), show(res.body[0]));
    }
  },
  async set_status(f) {
    const app = await loadApp(f);
    const res = await call(app, "DELETE", "/hives/5");
    if (res.status === 404 && /Cannot DELETE/.test(res.text)) fail("There is no app.delete route for /hives/:id yet.", 204, 404);
    if (res.status === 404) {
      const none = await call(app, "DELETE", "/hives/99");
      if (none.status !== 404) fail(`DELETE /hives/5 answered 404, and hive 5 exists. DELETE /hives/99 answered ${none.status}, and there is no hive 99. The condition stands the wrong way round: findIndex gives -1 when nothing fits.`, 204, 404);
      fail('DELETE /hives/5 answered 404, but hive 5 exists. Your route ran and did not find it. req.params.id is the text "5", and the ids in the array are numbers: ' +
        "compare with Number(req.params.id).", 204, `404 ${res.text}`);
    }
    if (res.status === 200) fail("DELETE /hives/5 answered 200. This route answers 204: it worked, and there is nothing to send back.", 204, `200 ${res.text}`);
    expectStatus(res, 204, "DELETE /hives/5");
    if (res.text) fail("A 204 has no body at all: end it with res.status(204).end().", "no body", res.text);
    /** The hives that Hivelog still has, asked for one by one. */
    const left = async () => {
      const ids = [];
      for (let id = 1; id <= 7; id++) {
        const one = await call(app, "GET", `/hives/${id}`);
        if (one.status === 500 && hives.includes(undefined)) fail("The place of the deleted hive is empty now, and every route that walks over the array stumbles on it. delete leaves such a hole; splice closes it.", "no empty place", because(one).trim());
        if (one.status === 200) ids.push(id);
      }
      return ids.join(", ");
    };
    const { hives } = require(path.join(W, f, "data.js"));
    /** Fails when the array holds others than these after `did`. */
    const expectLeft = async (want, did, why) => {
      const have = await left();
      if (have === want) return;
      const numbers = have.split(", ");
      const kept = numbers.filter((n) => !want.split(", ").includes(n));
      const lost = want.split(", ").filter((n) => !numbers.includes(n));
      const some = (list) => (list.length > 1 ? `the hives ${list.slice(0, -1).join(", ")} and ${list.at(-1)}` : `hive ${list[0]}`);
      fail(`After ${did}, ${kept.length ? `${some(kept)} ${kept.length > 1 ? "are" : "is"} still there` : ""}${kept.length && lost.length ? ", and " : ""}` +
        `${lost.length ? `${some(lost)} ${lost.length > 1 ? "are" : "is"} gone${kept.length ? "" : " too"}` : ""}. ${why(kept, lost)}`, `hives ${want}`, `hives ${have}`);
    };
    const how = (kept, lost) => kept.length ? "The hive has to leave the array hives itself, at the position that findIndex gave: not a copy, and not the position with the same number as its id."
      : "splice(position, 1) takes out one element. Without the 1, everything behind it goes as well.";
    await expectLeft("1, 2, 3, 4, 6, 7", "DELETE /hives/5", how);
    const again = await call(app, "DELETE", "/hives/5");
    if (again.status === 204) fail("Deleting hive 5 a second time should answer 404, but it answered 204. The hive is not there any more, so findIndex gives -1: look for exactly that number first. splice(-1, 1) takes out the last hive.", 404, 204);
    expectStatus(again, 404, "Deleting hive 5 a second time");
    if (again.body?.error !== "hive not found") fail('The 404 should say {"error":"hive not found"}.', '{"error":"hive not found"}', again.text);
    await expectLeft("1, 2, 3, 4, 6, 7", "the second DELETE /hives/5, which was refused with 404", () => "A refused request changes nothing: after the 404 the function has to end, with return. Otherwise it goes on to the splice.");
    expectStatus(await call(app, "DELETE", "/hives/7"), 204, "DELETE /hives/7");
    await expectLeft("1, 2, 3, 4, 6", "DELETE /hives/7", () => "One hive was gone already, so the positions have moved: position and id are two different numbers. findIndex gives the position.");
    expectStatus(await call(app, "DELETE", "/hives/99"), 404, "DELETE /hives/99");
    const word = await call(app, "DELETE", "/hives/abc");
    if (word.status !== 400) expectStatus(word, 404, "DELETE /hives/abc"); // 400 for something that is no number at all is sensible too
    await expectLeft("1, 2, 3, 4, 6", "a DELETE for hives that do not exist", () => "A refused request changes nothing.");
    const health = await call(app, "GET", "/health");
    if (health.body?.hives !== 5) fail("After two deletes Hivelog should count 5 hives: take them out of the array itself, with splice.", 5, health.body?.hives);
  },
});

// ---------- chapter 6: middleware ----------
/** Runs fn while collecting the lines that the app prints in the terminal, with console.log or in another way. */
async function captureLogs(fn) {
  let text = "";
  const original = process.stdout.write;
  process.stdout.write = (chunk, ...rest) => {
    text += chunk;
    rest.find((r) => typeof r === "function")?.();
    return true;
  };
  try {
    await fn();
    await new Promise((r) => setTimeout(r, 50)); // "finish" fires just after the response
  } finally {
    process.stdout.write = original;
  }
  return text.split("\n").filter(Boolean);
}

PASS.log_middleware = "One line per request, written when the response has finished: method, path, status and time. Every request passes through it.";
PASS.middleware_order = "requireJson stops a non-JSON POST with 415 before any route runs, and lets everything else through with next().";
chapter("middleware", "06-middleware", {
  async log_middleware(f) {
    const app = await loadApp(f);
    let ok;
    const lines = await captureLogs(async () => {
      ok = await call(app, "GET", "/apiaries").catch((e) => {
        if (!e.timeout || !/\bnext\b/.test(codeOf(f, "app.js"))) throw e;
        return fail("GET /apiaries never got an answer. next() hands the request on to its route, and \"finish\" comes only after the route has answered. So call next(), with its brackets, on the way in: " +
          "outside the listener, at the end of the middleware.", "an answer", "none after 5 seconds");
      });
      await call(app, "GET", "/hives/99");
      await call(app, "GET", "/hives?status=weak");
    });
    expectStatus(ok, 200, "GET /apiaries (with your middleware in front)");
    const want = /^GET \/apiaries 200 \d+\.\dms$/;
    if (!lines.some((l) => want.test(l))) {
      const mine = lines.find((l) => l.includes("/apiaries")) ?? "";
      const hint = !lines.length ? " Nothing was logged: is it registered with app.use, above the routes, and does it log inside res.on(\"finish\", ...)?"
        : /\d ms$/.test(mine) ? " Yours has a space in front of ms."
        : /\.\d{2,}ms$/.test(mine) ? " Yours has more than one decimal: toFixed(1) keeps one."
        : /\s\d+ms$/.test(mine) ? " Yours has no decimal: toFixed(1) keeps one, also when it is a 0."
        : /[,;|]/.test(mine) ? " One space stands between the parts, and nothing else." : "";
      fail("Each request should log one line like: GET /apiaries 200 1.3ms." + hint, "GET /apiaries 200 1.3ms", lines.join(" | ") || "no log lines");
    }
    if (lines.length > 3) {
      fail(`Three requests should print three lines, and yours printed ${lines.length}. One request is one line, when its answer has been sent: take away what is printed on the way in, and register the middleware once.`,
        "3 lines", lines.join(" | "));
    }
    if (!lines.some((l) => /^GET \/hives\/99 404 \d+\.\dms$/.test(l))) {
      if (!lines.some((l) => l.includes("/hives/99"))) {
        fail("GET /hives/99 was not logged at all. app.use without a path in front of the function runs for every request, whatever its path.", "GET /hives/99 404 0.6ms", lines.join(" | "));
      }
      fail("The 404 should be logged too, with its real status: read res.statusCode and log inside res.on(\"finish\", ...), after the route has answered.", "GET /hives/99 404 0.6ms", lines.join(" | "));
    }
    if (!lines.some((l) => /^GET \/hives\?status=weak 200 \d+\.\dms$/.test(l))) {
      fail("The line should hold the path with its query, as the client sent it: req.originalUrl, not req.path.", "GET /hives?status=weak 200 0.9ms", lines.join(" | "));
    }
    const [gone] = await captureLogs(() => call(app, "DELETE", "/hives/5"));
    if (!/^DELETE \/hives\/5 204 \d+\.\dms$/.test(gone ?? "")) {
      fail("DELETE /hives/5 should be logged with its own method, as the client sent it: req.method.", "DELETE /hives/5 204 0.8ms", gone ?? "no line");
    }
    // A route that needs a moment, as every route with a database does. A line that is printed too early shows it.
    app.get("/check-slow", (req, res) => setTimeout(() => res.status(202).json({ ok: true }), 60));
    const { stack } = app.router;
    stack.splice(stack.findIndex((l) => l.route), 0, stack.pop()); // behind the middleware, in front of the learner's routes
    const slow = (await captureLogs(() => call(app, "GET", "/check-slow"))).find((l) => l.startsWith("GET /check-slow"));
    if (/^GET \/check-slow 202 /.test(slow ?? "") && !(Number(slow.match(/ (\d+\.\d)ms$/)?.[1]) >= 50)) {
      fail("The check asked a route of its own that answers after 60 milliseconds. The status in your line is right, and the time is not. Read performance.now() once on the way in, before next(), and once in the listener: the difference is in milliseconds already.",
        "GET /check-slow 202 60.8ms", slow);
    }
    if (!(Number(slow?.match(/^GET \/check-slow 202 (\d+\.\d)ms$/)?.[1]) >= 50)) {
      fail("The check asked a route of its own that answers 202 after 60 milliseconds, as a route with a database does. Your line for it was printed before that answer had left, so it knows neither the status nor the time. " +
        "Work out the time and print the line inside res.on(\"finish\", ...).", "GET /check-slow 202 60.8ms", slow ?? "no line");
    }
  },
  async middleware_order(f) {
    const app = await loadApp(f);
    const form = await request(app).post("/hives").timeout(WAIT).type("form").send("name=MR-05");
    if (form.status !== 415) {
      const reached = /real apiary/.test(form.body?.error ?? "");
      const hint = !reached ? (form.status === 400 ? " Your requireJson stops it, and with 400. For a body of the wrong kind there is a status of its own: 415." : "")
        : " It reached the POST route (which answered 400), so requireJson is missing or registered after the routes, or its question lets a form through." +
          (/["'`](post|put|patch)["'`]/.test(codeOf(f, "app.js").replace(/app\.\w+\([^)]*\)/g, "")) ? " req.method is written in capitals: POST, PUT, PATCH." : "");
      fail("A POST that is not JSON should be stopped with 415." + hint, 415, form.status);
    }
    if (typeof form.body?.error !== "string") fail("The 415 should explain itself in an error field.", '{"error":"..."}', form.text);
    for (const method of ["put", "patch"]) {
      const res = await request(app)[method]("/hives/1").timeout(WAIT).type("form").send("name=MR-05");
      if (res.status !== 415) fail(`A ${method.toUpperCase()} with a form should be stopped with 415 as well, like a POST: requireJson let it through. It asks for the three methods, and app.use puts it in front of every route.`, 415, res.status);
    }
    const text = await request(app).post("/hives").timeout(WAIT).type("text/plain").send("MR-05, apiary 1");
    if (text.status !== 415) {
      fail("A POST with plain text should be stopped with 415 as well. A form is only one of the many bodies that are not JSON: ask whether the body is JSON, and not whether it is a form.", 415, text.status);
    }
    const good = await call(app, "POST", "/hives", { name: "MR-04", apiaryId: 1 });
    expectStatus(good, 201, "A JSON POST /hives (it must still get through)");
    const charset = await request(app).post("/hives").timeout(WAIT).set("Content-Type", "application/json; charset=utf-8").send('{"name":"MR-07","apiaryId":1}');
    if (charset.status !== 201) {
      fail("A client may also send Content-Type: application/json; charset=utf-8. That is JSON too, and your requireJson refused it. req.is(\"application/json\") knows such headers.", 201, charset.status);
    }
    const get = await call(app, "GET", "/hives");
    expectStatus(get, 200, "GET /hives (requireJson must let GETs through)");
    const del = await call(app, "DELETE", "/hives/5");
    expectStatus(del, 204, "DELETE /hives/5 (it carries no body, so requireJson must let it through)");
  },
});

// ---------- chapter 7: routers ----------
PASS.hives_router = "routes/hives.js is a Router with all four hive routes, written without the /hives prefix: it works wherever it is mounted.";
PASS.mount_router = "app.js mounts one router per resource, and GET /apiaries/:id/hives lives with the apiary routes. app.js just puts the pieces together.";
chapter("routers", "07-routers", {
  async hives_router(f) {
    const router = await loadApp(f, "routes/hives.js");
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
    const some = await call(test, "GET", "/somewhere?species=Apis%20mellifera&apiaryId=2");
    if (names(some) !== "BO-01") fail("The router's GET / should keep all three query filters from chapter 5: status, species and apiaryId.", "BO-01", names(some));
    const made = await call(test, "POST", "/somewhere", { name: "MR-04", apiaryId: 1 });
    expectStatus(made, 201, "The router's POST /");
    if (!/^\/(hives|somewhere)\/8$/.test(made.headers.location ?? "")) {
      fail("The router's POST / should keep its Location header, with the id of the new hive.", "/hives/8", made.headers.location ?? "no Location header");
    }
    const del = await call(test, "DELETE", "/somewhere/5");
    expectStatus(del, 204, "The router's DELETE /:id");
    // What is inside the functions stays as it was, also for a wrong id and a wrong body.
    for (const [method, url, body, want, what] of [["GET", "/somewhere/99", undefined, 404, "GET /:id with an id that no hive has"], ["DELETE", "/somewhere/5", undefined, 404, "DELETE /:id for a hive that is gone already"],
      ["POST", "/somewhere", { name: "X", apiaryId: 9 }, 400, "POST / with an apiary that does not exist"]]) {
      const r = await call(test, method, url, body);
      if (r.status !== want) fail(`The router's ${what} should answer ${want}, as it did in app.js, and it answered ${r.status}. What is inside the functions stays exactly as it was: cut the four routes out of app.js with everything in them.${r.status === 500 ? because(r) : ""}`, want, r.status);
    }
  },
  async mount_router(f) {
    const app = await loadApp(f);
    const src = codeOf(f, "app.js");
    const handed = src.match(/app\.(get|post|delete|all)\(\s*["'`]\/hives\/?["'`]\s*,\s*(\w+|require\([^()]*\))\s*\)/);
    if (handed) {
      fail(`app.js gives the router to app.${handed[1]}, which fits one method and exactly the path /hives. A router is mounted with app.use: then it gets every request whose path starts with /hives.`, 'app.use("/hives", ...)', handed[0]);
    }
    if (/app\.(get|post|delete)\(\s*["'`]\/hives/.test(src)) {
      fail("app.js still has its own /hives routes. Delete them there: they live in routes/hives.js now.");
    }
    const hive = await call(app, "GET", "/hives/3");
    if (hive.status === 404 && !/^\{/.test(hive.text)) {
      const at = src.match(/app\.use\(\s*["'`](\/hive[^"'`]*)["'`]/)?.[1];
      fail("GET /hives/3 found no route. " + (at && at !== "/hives" ? `Your router stands at ${at}, and it should stand at /hives.` : 'Mount the router of routes/hives.js with app.use("/hives", ...).'), 200, 404);
    }
    expectStatus(hive, 200, "GET /hives/3 (through the mounted router)");
    if (hive.body?.name !== "MR-03") {
      fail(`GET /hives/3 should send hive 3 (MR-03).${hive.body?.village ? " It sends an apiary: the router of the apiaries stands at /hives. Require routes/hives.js, and mount that one." : ""}`, "MR-03", hive.text);
    }
    const post = await call(app, "POST", "/hives", { name: "MR-04", apiaryId: 1 });
    if (post.status === 400) {
      fail("POST /hives with a good hive answered 400, although the route in the router is right. Your router stands above app.use(express.json()), so nobody has read the body yet: mount it below, in the place of the TODO.", 201, 400);
    }
    expectStatus(post, 201, "POST /hives (through the mounted router)");
    await call(app, "DELETE", "/hives/8");
    const list = await call(app, "GET", "/apiaries/1/hives");
    if (list.status === 404 && /Cannot GET/.test(list.text)) fail("There is no route for GET /apiaries/:id/hives yet: add it to routes/apiaries.js.", 200, 404);
    expectStatus(list, 200, "GET /apiaries/1/hives");
    if (names(list) !== "MR-01,MR-02,MR-03") fail("GET /apiaries/1/hives should send the three hives of apiary 1.", "MR-01,MR-02,MR-03", names(list));
    if (!same(list.body, HIVES.filter((h) => h.apiaryId === 1))) {
      fail("GET /apiaries/1/hives sends the right hives, but not the whole records. Send what filter gives you, as it is.", JSON.stringify(HIVES[0]), JSON.stringify(list.body[0]));
    }
    for (const id of ["9", "44", "abc"]) {
      const none = await call(app, "GET", `/apiaries/${id}/hives`);
      expectStatus(none, 404, `GET /apiaries/${id}/hives (there is no apiary ${id})`);
      if (none.body?.error !== "apiary not found") fail('It should say {"error":"apiary not found"}.', '{"error":"apiary not found"}', none.text);
    }
    // An apiary that is there, and has no hives (any more).
    const { hives } = require(path.join(W, f, "data.js"));
    hives.splice(0, hives.length, ...hives.filter((h) => h.apiaryId !== 2));
    const empty = await call(app, "GET", "/apiaries/2/hives");
    if (empty.status !== 200 || show(empty.body) !== "[]") {
      fail("The check took both hives of apiary 2 away. The apiary is still there, so GET /apiaries/2/hives answers 200 with an empty list. The 404 is only for an apiary that does not exist: look for the apiary first, then for its hives.", "200 []", `${empty.status} ${empty.text}`);
    }
    const { apiaries } = require(path.join(W, f, "data.js"));
    apiaries.shift();
    const third = await call(app, "GET", "/apiaries/3/hives");
    if (names(third) !== "TL-01,TL-02") {
      fail("The check took apiary 1 out of the list and asked for the hives of apiary 3. A place in the list is not an id: look for the apiary whose id fits, with some or find.", "TL-01,TL-02", names(third));
    }
  },
});

// ---------- chapter 8: validation ----------
const throws = (res) => (/ZodError/.test(res.printed ?? "") ? " parse throws an error for a wrong value. safeParse gives back an object instead: success, and then data or error." : "");
const paths = (res) => (Array.isArray(res.body?.details) ? res.body.details.map((d) => d.path).sort().join(",") : "no details list");

PASS.validate_hive = "Every field checked by one schema: types, sizes, allowed values and defaults, and a 400 that lists every problem at once.";
PASS.validate_query = "Query texts checked and turned into the right types before use: a wrong status is a clear 400, not a silent empty list.";
chapter("validation", "08-validation", {
  async validate_hive(f) {
    const app = await loadApp(f);
    const bad = await call(app, "POST", "/hives", { name: " M ", apiaryId: "1", frames: 12 });
    if (throws(bad)) fail(`POST /hives with a one-letter name, apiaryId as text and 12 frames should answer 400, but it answered ${bad.status}.${because(bad)}${throws(bad)}`, 400, bad.status);
    expectStatus(bad, 400, "POST /hives with a one-letter name, apiaryId as text and 12 frames");
    if (bad.body?.error !== "invalid hive") fail('A failed check should answer {"error":"invalid hive","details":[...]}.', "invalid hive", bad.text);
    if (paths(bad) !== "apiaryId,frames,name") {
      const hint = /species/.test(paths(bad)) ? " This body has no species, and that is no problem: a missing species becomes Apis cerana, with a default."
        : paths(bad) === "frames,name" ? ' Yours lets the text "1" through as an apiaryId. A JSON body has real numbers in it, so nothing has to be converted here: coerce is for the query.' : "";
      fail("details should list every problem, one entry per field, with its path: name (too short once trimmed), apiaryId (text, not a number), frames (above 10)." + hint, "apiaryId,frames,name", paths(bad));
    }
    const limits = await call(app, "POST", "/hives", { name: "MR-04 by the old mango tree", apiaryId: 1.5, frames: -1 });
    if (limits.status !== 400 || paths(limits) !== "apiaryId,frames,name") {
      fail("The other end of each rule: a name of 27 characters, apiary 1.5 and -1 frames should all be refused (at most 20 characters, a whole number, not below 0).",
        "400: apiaryId,frames,name", `${limits.status}: ${paths(limits)}`);
    }
    const half = await call(app, "POST", "/hives", { name: "MR-04", apiaryId: 1, frames: 7.5 });
    expectStatus(half, 400, "POST /hives with 7.5 frames (frames are whole numbers)");
    const species = await call(app, "POST", "/hives", { name: "MR-04", apiaryId: 1, species: "Apis dorsata" });
    expectStatus(species, 400, 'POST /hives with species "Apis dorsata" (a wild bee nobody keeps in a box)');
    for (const [body, what] of [[{ name: "x".repeat(21), apiaryId: 1 }, "a name of 21 characters"], [{ name: "M", apiaryId: 1 }, "a name of 1 character"], [{ name: "MR-04", apiaryId: 1, frames: 11 }, "11 frames"]]) {
      const r = await call(app, "POST", "/hives", body);
      if (r.status !== 400) fail(`POST /hives with ${what} should answer 400, but it answered ${r.status}. A name has 2 to 20 characters, and frames go from 0 to 10.`, 400, r.status);
    }
    for (const [body, what] of [[{ name: "M4", apiaryId: 1, species: "Apis mellifera", frames: 10 }, "a name of 2 characters, Apis mellifera and 10 frames"],
      [{ name: "x".repeat(20), apiaryId: 1, frames: 0 }, "a name of 20 characters and 0 frames"]]) {
      const r = await call(app, "POST", "/hives", body);
      if (r.status !== 201) {
        fail(`POST /hives with ${what} should answer 201: the ends of each rule are allowed, 2 and 20 characters, 0 and 10 frames, and both species.`, 201, `${r.status} ${r.text}`);
      }
      for (const [k, v] of Object.entries(body)) if (r.body?.[k] !== v) fail(`POST /hives with ${what} should store what was sent. ${k} is not what it was.`, show(v), show(r.body?.[k] ?? "missing"));
      await call(app, "DELETE", `/hives/${r.body.id}`);
    }
    const good = await call(app, "POST", "/hives", { name: "  MR-04  ", apiaryId: 1, queen: "yes", status: "strong" });
    expectStatus(good, 201, "POST /hives with a good body (spaces around the name, and an unknown field queen, which is simply dropped)");
    const id = good.body?.id; // 8, or more when the ids are counted
    if (good.body?.name === "MR-04" && !(id >= 8 && same([good.body.apiaryId, good.body.status, good.headers.location], [1, "new", `/hives/${id}`]))) {
      fail("The new hive is checked now, and the rest of the route stays as it was: the id one more than the highest, the status new whatever the client sends, and the Location header.",
        'id 8, status "new", Location /hives/8', `id ${good.body.id}, status ${show(good.body.status ?? "missing")}, Location ${good.headers.location ?? "missing"}`);
    }
    if (good.body?.name !== "MR-04") fail("The schema should trim the name: use the parsed data, not req.body.", "MR-04", good.body?.name);
    if (good.body?.species !== "Apis cerana" || good.body?.frames !== 0) fail("The defaults (species Apis cerana, frames 0) should come from the schema.", "Apis cerana, 0", `${good.body?.species}, ${good.body?.frames}`);
    if ("queen" in (good.body || {})) fail("An unknown field (queen) should not be stored: build the hive from the parsed data only.", "no queen field", good.text);
    const again = await call(app, "GET", `/hives/${id}`);
    if (!same(again.body, good.body)) {
      fail(`POST /hives sent the new hive, and GET /hives/${id} shows another record. Put the same hive into the list that you send, built from the checked values.`, good.text, again.text);
    }
    const noApiary = await call(app, "POST", "/hives", { name: "MR-05", apiaryId: 9 });
    expectStatus(noApiary, 400, "POST /hives for apiary 9, which does not exist");
  },
  async validate_query(f) {
    const app = await loadApp(f);
    const wrong = await call(app, "GET", "/hives?status=Weak");
    if (throws(wrong)) fail(`GET /hives?status=Weak (with a capital W) should answer 400, but it answered ${wrong.status}.${because(wrong)}${throws(wrong)}`, 400, wrong.status);
    expectStatus(wrong, 400, "GET /hives?status=Weak (with a capital W)");
    if (wrong.body?.error !== "invalid query" || paths(wrong) !== "status") {
      const hint = /species|apiaryId/.test(paths(wrong)) ? " The status is the only mistake in this query. The filters that were not sent are no mistake: all three are optional." : "";
      fail('It should answer {"error":"invalid query","details":[{"path":"status",...}]}.' + hint, "invalid query, path status", wrong.text);
    }
    const wild = await call(app, "GET", "/hives?species=Apis%20dorsata");
    expectStatus(wild, 400, "GET /hives?species=Apis%20dorsata (not one of the two species)");
    const nan = await call(app, "GET", "/hives?apiaryId=abc");
    expectStatus(nan, 400, "GET /hives?apiaryId=abc");
    for (const [odd, what] of [["0", "the ids begin at 1"], ["1.5", "an id is a whole number"]]) {
      expectStatus(await call(app, "GET", `/hives?apiaryId=${odd}`), 400, `GET /hives?apiaryId=${odd} (${what})`);
    }
    const good = await call(app, "GET", "/hives?apiaryId=3&status=strong");
    if (good.status === 400) fail("GET /hives?apiaryId=3&status=strong is a good query, and it got 400. Query values are text: apiaryId needs z.coerce.number(), which converts it before the check.", 200, good.text);
    expectStatus(good, 200, "GET /hives?apiaryId=3&status=strong");
    if (names(good) !== "TL-01") {
      fail("GET /hives?apiaryId=3&status=strong should give the one hive that passes both filters." + (names(good) === names({ body: HIVES })
        ? " Yours gives every hive, so the filters got nothing: the checked values stand in the data of what safeParse gives back." : " A hive has to pass every filter that was sent."), "TL-01", names(good));
    }
    const all = await call(app, "GET", "/hives");
    if (names(all) !== "MR-01,MR-02,MR-03,BO-01,BO-02,TL-01,TL-02") fail("GET /hives with no query should still give every hive.", "all seven", names(all));
    for (const [query, want, what] of [["status=queenless", "BO-02", "every one of the STATUSES is allowed"], ["status=new", "", "new is one of the STATUSES too, and no hive has it"],
      ["species=Apis%20mellifera", "MR-03,BO-01", "both species are allowed, and the filter works as before"], ["species=Apis%20cerana&apiaryId=1", "MR-01,MR-02", "both filters count"]]) {
      const r = await call(app, "GET", `/hives?${query}`);
      if (r.status !== 200 || names(r) !== want) fail(`GET /hives?${query} should answer 200 with ${want || "an empty list"}: ${what}.`, `200 ${want || "[]"}`, `${r.status} ${r.status === 200 ? names(r) || "[]" : r.text}`);
    }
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
    const app = await loadApp(f);
    const res = await call(app, "GET", "/queens");
    expectStatus(res, 404, "GET /queens");
    if (/Cannot GET/.test(res.text)) {
      fail("GET /queens still gets Express's own page, so no function of yours has run for it. It is an ordinary middleware behind the routers: app.use without a path, and a function of req and res. (With four parameters, Express takes it for an error handler.)",
        '{"error":"no route for GET /queens"}', "Cannot GET /queens");
    }
    expectJson(res, "The 404 for an unknown path");
    if (res.body?.error !== "no route for GET /queens") {
      fail('It should say {"error":"no route for GET /queens"} (the method and req.path).' + (/\$\{/.test(res.text) ? " A value is filled in only between backticks, and not between quotes." : ""), '{"error":"no route for GET /queens"}', res.text);
    }
    const del = await call(app, "DELETE", "/nowhere");
    if (/Cannot DELETE/.test(del.text)) fail("GET /queens gets your 404, and DELETE /nowhere still gets Express's own page: your function runs for one method only. Register it with app.use, for every method and every path.", '{"error":"no route for DELETE /nowhere"}', del.text);
    if (del.body?.error !== "no route for DELETE /nowhere") fail("Use the request's own method and path in the message.", '{"error":"no route for DELETE /nowhere"}', del.text);
    const page = await call(app, "GET", "/queens?page=2");
    if (page.body?.error !== "no route for GET /queens") fail("The message holds the path without its query: req.path, not req.originalUrl or req.url.", '{"error":"no route for GET /queens"}', page.text);
    const deep = await call(app, "GET", "/hives/3/honey");
    if (deep.body?.error !== "no route for GET /hives/3/honey") {
      fail("GET /hives/3/honey is a path that Hivelog does not have either. The answer holds the whole path, and it comes for every path, however long it is.", '{"error":"no route for GET /hives/3/honey"}', oneLine(deep.text, 120));
    }
    const hive = await call(app, "GET", "/hives/3");
    if (hive.status === 404 && /no route for/.test(hive.text)) {
      fail("GET /hives/3 should answer 200, and your 404 for unknown paths answers it. It stands above the routers, so it catches every request first. The 404 handler must come after the routers.", 200, 404);
    }
    expectStatus(hive, 200, "GET /hives/3 (the 404 handler must come after the routers)");
  },
  async error_handler(f) {
    const app = await loadApp(f);
    let crash;
    const logged = await captureErrors(async () => {
      crash = await call(app, "GET", "/apiaries/2/inspections");
    });
    expectStatus(crash, 500, "GET /apiaries/2/inspections (its notebook cannot be read)");
    if (/<pre>/.test(crash.text)) {
      fail("The 500 should answer with JSON, and Express's own error page came: no error handler of yours has run. It is the last app.use of app.js, and Express knows it by its four parameters: (err, req, res, next)." +
        (/next\(\s*\w+\s*\)/.test(codeOf(f, "app.js")) ? " (Or it hands the error on with next: the last rule has to send the answer itself.)" : ""), "application/json", crash.headers["content-type"]);
    }
    expectJson(crash, "The 500");
    if (crash.body?.error !== "something went wrong on our side") {
      fail('A 500 should answer {"error":"something went wrong on our side"}, never the error\'s own message or stack.', "something went wrong on our side", crash.text);
    }
    if (/notebook/.test(crash.text)) {
      fail("The 500 has the fixed words, and beside them the error's own message still goes out to the client. The whole story belongs into the log, and nowhere else.", '{"error":"something went wrong on our side"}', crash.text);
    }
    if (!logged.some((l) => l.includes("inspection notebook"))) fail("The 500 should be logged with console.error(err), so the team can see what happened.", "the error in the log", "nothing logged");
    if (!logged.some((l) => /inspection notebook[\s\S]*\n\s+at /.test(l))) {
      fail("The log has the words of the error, and not its stack, so nobody can see in which file and line it began. Log the error itself: console.error(err).", "Error: the inspection notebook ... at loadInspections (...)", logged.join(" | "));
    }
    const bad = await request(app).post("/hives").timeout(WAIT).set("Content-Type", "application/json").send("{name:MR}");
    expectStatus(bad, 400, "POST /hives with broken JSON");
    if (bad.body?.error !== "the body is not valid JSON") {
      fail('Broken JSON should answer {"error":"the body is not valid JSON"}.' + (bad.status === 400 ? " An error of express.json brings the status 400 of its own, so the rule for broken JSON has to be asked first, and it sends its fixed text." : ""), "the body is not valid JSON", bad.text);
    }
    const big = await request(app).post("/hives").timeout(WAIT).set("Content-Type", "application/json").send(JSON.stringify({ name: "x".repeat(200000) }));
    expectStatus(big, 413, "A body over 100 KB (express.json sends a 413 error)");
    if (!/too large/i.test(big.body?.error || "")) fail("An error with a 4xx status should keep it, with its own message in JSON.", '{"error":"request entity too large"}', big.text);
    // Other errors with a 4xx of their own: a route for them, put in front of the learner's.
    app.get("/check-own/:status", (req) => { throw Object.assign(new Error(`the hive is being moved (${req.params.status})`), { status: Number(req.params.status) }); });
    app.router.stack.unshift(app.router.stack.pop());
    for (const status of [400, 409]) {
      let mine;
      await captureErrors(async () => { mine = await call(app, "GET", `/check-own/${status}`); });
      if (mine.status !== status || mine.body?.error !== `the hive is being moved (${status})`) {
        fail(`The check threw an error of its own with the status ${status}. Every error with a status from 400 to 499 keeps that status and its own message, and not only the 413.`,
          `${status} {"error":"the hive is being moved (${status})"}`, `${mine.status} ${mine.text}`);
      }
    }
    // An error that brings a 5xx of its own: a route for it, put in front of the learner's.
    app.get("/check-503", () => { throw Object.assign(new Error("lost the disk at 10.4.0.17"), { status: 503 }); });
    app.router.stack.unshift(app.router.stack.pop());
    let own;
    await captureErrors(async () => { own = await call(app, "GET", "/check-503"); });
    if (own.status !== 500 || own.body?.error !== "something went wrong on our side") {
      fail("An error that brings a status of its own, 503, is our failure too: only a 4xx status and its message may reach the client. Everything else gets the 500 with the fixed message.",
        '500 {"error":"something went wrong on our side"}', `${own.status} ${own.text}`);
    }
  },
});

// ---------- chapter 10: designing the API ----------
/** A 400 in the shape of chapter 8: {"error": <error>, "details": [{ path, message }, ...]}, with an entry for every one of these fields. */
function expectDetails(res, error, fields, what) {
  const want = `{"error":"${error}","details":[{"path":"${fields[0]}","message":"..."}${fields.length > 1 ? ", ..." : ""}]}`;
  expectStatus(res, 400, what);
  if (res.body?.error !== error) fail(`${what} got its 400, and the body should say {"error":"${error}","details":[...]}.`, want, res.text);
  const list = res.body.details;
  if (!Array.isArray(list)) {
    fail(`${what} got its 400, and "details" should be a list that says what is wrong with which field. ${list === undefined ? "Yours has none" : "Yours is zod's own error"}: ` +
      "details(parsed.error) from schemas.js makes the list, as in chapter 8.", want, res.text);
  }
  const lost = fields.find((field) => !list.some((d) => d?.path === field && d.message));
  if (lost) fail(`The details of ${what} should have an entry for ${lost}, with its path and its message.`, want, res.text);
}

PASS.paginate = "One page at a time, newest first, with the numbers a client needs to draw page buttons: page, perPage, total and pages.";
PASS.conflict_409 = "201 for a new apiary, 400 for a bad body, 409 for a name that is taken: three different answers a client can act on.";
chapter("rest-design", "10-rest-design", {
  async paginate(f) {
    const app = await loadApp(f);
    const res = await call(app, "GET", "/inspections?page=2&perPage=5");
    if (res.status === 400) {
      fail("GET /inspections?page=2&perPage=5 answered 400, and both numbers are fine. Everything in req.query is text, and z.number() refuses a text: z.coerce.number() turns it into a number first, as HiveQuery does in schemas.js.", 200, `400 ${res.text}`);
    }
    expectStatus(res, 200, "GET /inspections?page=2&perPage=5");
    const b = res.body || {};
    if (!Array.isArray(b.items)) fail('The answer should be an object with the page in "items": {"items":[...],"page":2,...}.', '{"items":[...],"page":2,"perPage":5,"total":24,"pages":5}', res.text);
    const ids = b.items.map((i) => i.id).join(",");
    if (ids !== "19,18,17,16,15") {
      const days = b.items.map((i) => i.date).join(",");
      const hint = ids === "6,7,8,9,10" ? " These are the oldest first: sort newest first (by date, then by id), before slicing."
        : ids === "14,13,12,11,10" ? " That is one page too far: positions count from 0, so page 2 begins at (page - 1) * perPage."
        : ids === "10,9,8,7,6" ? " The page was cut out first and put in order afterwards. Sort the whole list, and then slice."
        : ids === "" ? " slice takes two positions, where the page begins and where it ends, and not how many it should take."
        : b.items.length === 6 ? " One too many came. slice stops before its second position, so (page - 1) * perPage + perPage is the end."
        : b.items.length > 5 ? ' More than 5 came. Everything in req.query is text, and 5 + "5" is "55": use the checked numbers, from parsed.data.'
        : days === "2026-11-23,2026-11-19,2026-11-19,2026-11-19,2026-11-16" ? " The dates are in order. When two inspections share a date, the higher id comes first."
        : "";
      const got = ids ? ids.replace(/,/g, ", ").replace(/, (\d+)$/, " and $1") : "nothing";
      fail(`Page 2 of 5 a page, newest first (by date, then by id), should hold inspections 19, 18, 17, 16 and 15, and yours holds ${got}.${hint}`, "19,18,17,16,15", ids || "none");
    }
    const nineteen = require(path.join(W, f, "data.js")).inspections.find((i) => i.id === 19);
    if (!same(b.items[0], JSON.parse(JSON.stringify(nineteen)))) fail("The items should be the inspections themselves, whole, with every field that they have in data.js.", show(nineteen), show(b.items[0]));
    const says = {
      page: "which page was asked for",
      perPage: "how many items a page the client asked for",
      total: "how many inspections there are in all. Count the whole list, not the items of this page",
      pages: "how many pages that makes. 24 inspections, 5 a page, fill 4 pages, and the 4 that are left over need a page too: divide and round up, with Math.ceil",
    };
    for (const [field, want] of Object.entries({ page: 2, perPage: 5, total: 24, pages: 5 })) {
      if (b[field] === want) continue;
      const got = field in b ? JSON.stringify(b[field]) : "missing";
      const hint = typeof b[field] === "string" ? "That is a text, in quotes. Send the checked number, from parsed.data." : `It says ${says[field]}.`;
      fail(`For ?page=2&perPage=5, "${field}" should be the number ${want}, and it is ${got}. ${hint}`, `"${field}":${want}`, field in b ? `"${field}":${got}` : `no field "${field}"`);
    }
    const even = await call(app, "GET", "/inspections?perPage=8");
    expectStatus(even, 200, "GET /inspections?perPage=8, which leaves page out and so means page 1,");
    if (even.body?.pages !== 3) fail(`24 inspections, 8 a page, fill exactly 3 pages, and "pages" is ${show(even.body?.pages)}: Math.ceil(total / perPage) adds no page when nothing is left over.`, 3, even.body?.pages);
    const first = require(path.join(W, f, "data.js")).inspections[0];
    if (first.id !== 1) fail("The stored list itself has changed its order: sort a copy, [...inspections], because every other route reads the same list.", "inspection 1 stays first in data.js", `inspection ${first.id} is first now`);
    const list = require(path.join(W, f, "data.js")).inspections;
    list.push({ ...list[0], id: 25, date: "2026-11-01" });
    const late = await call(app, "GET", "/inspections?page=5&perPage=5");
    list.pop();
    if (late.body?.total !== 25 || late.body?.items?.at(-1)?.id !== 25) {
      fail("The check typed in one more inspection, number 25, of 1 November: the oldest of all, so it belongs at the very end of the list, and total is 25. Sort by the date itself, inside the route. (Two texts cannot be subtracted: localeCompare compares them.)",
        "total 25, the last one is 25", `total ${late.body?.total}, the last one is ${late.body?.items?.at(-1)?.id}`);
    }
    const def = await call(app, "GET", "/inspections");
    if (def.body?.items?.length !== 10 || def.body?.page !== 1) fail("With no query: page 1, ten inspections.", "page 1, 10 items", `page ${def.body?.page}, ${def.body?.items?.length} items`);
    const past = await call(app, "GET", "/inspections?page=9&perPage=5");
    expectStatus(past, 200, "A page after the last one (page 9)");
    if (!Array.isArray(past.body?.items) || past.body.items.length !== 0) fail("A page after the last one has an empty items list.", "[]", JSON.stringify(past.body?.items));
    const most = await call(app, "GET", "/inspections?perPage=50");
    if (most.body?.items?.length !== 24) fail("perPage may be 1 to 50, and 50 itself is allowed. GET /inspections?perPage=50 should send all 24 inspections on one page.", "200, 24 items", `${most.status}, ${most.body?.items?.length ?? "no"} items`);
    for (const [q, field] of [["perPage=500", "perPage"], ["perPage=51", "perPage"], ["perPage=0", "perPage"], ["page=0", "page"], ["page=1.5", "page"], ["page=abc", "page"]]) {
      const bad = await call(app, "GET", `/inspections?${q}`);
      if (bad.status === 200) fail(`GET /inspections?${q} should answer 400: ${field === "page" ? "page is a whole number from 1" : "perPage is a whole number from 1 to 50"}.`, 400, `200, ${bad.body?.items?.length} items`);
      expectDetails(bad, "invalid query", [field], `GET /inspections?${q}`);
    }
  },
  async conflict_409(f) {
    const app = await loadApp(f);
    const wai = { name: "Wai Riverbank", village: "Wai" };
    const made = await call(app, "POST", "/apiaries", wai);
    if (made.status === 404 && (await call(app, "POST", "/apiaries/apiaries", wai)).status !== 404) {
      fail("Your route answers at /apiaries/apiaries. app.js puts /apiaries in front of every path in this file, so write only what comes after it: a slash.", "/apiaries", "/apiaries/apiaries");
    }
    if (made.status === 404) fail("There is no POST route on the apiaries router yet.", 201, 404);
    if (made.status === 409) fail('"Wai Riverbank" is a new name, and it got a 409. Look at the two things that you compare: toLowerCase, for one, only gives a text when it is called, with its brackets.', 201, `409 ${made.text}`);
    expectStatus(made, 201, "POST /apiaries for a new apiary");
    expectKeys(made.body, ["id", "name", "village"], "POST /apiaries");
    if (made.body.id !== 4 || made.headers.location !== "/apiaries/4") {
      const where = made.headers.location;
      fail("The new apiary gets id 4 and Location: /apiaries/4." + (typeof made.body.id === "string" ? " Yours has the id as a text; the others have numbers." : made.body.id !== 4 ? " The highest id is 3, and the next one is one more."
        : !where ? " The header Location is missing: res.location(...) sets it, as in chapter 4." : " The Location is the address of the new apiary, from the first slash on."), "id 4, /apiaries/4", `id ${show(made.body.id)}, ${where ?? "no Location"}`);
    }
    if (made.body.name !== wai.name || made.body.village !== wai.village) fail("The new apiary should have the name and the village that were sent.", show({ id: 4, ...wai }), made.text);
    const stored = await call(app, "GET", "/apiaries/4");
    if (stored.status !== 200) fail("POST /apiaries answers as if it had worked, but GET /apiaries/4 does not find the new apiary. Put it into the array apiaries too, with push.", 200, stored.status);
    const list = async () => (await call(app, "GET", "/apiaries")).body?.map?.((a) => a?.name).join(", ");
    for (const [name, village, why] of [["Manghar", "Manghar", "is only a part of the name Manghar Ridge, so it is another name"], ["Tapola Hilltop", "Tapola", "is a new name, only the village Tapola has an apiary already"]]) {
      const other = await call(app, "POST", "/apiaries", { name, village });
      if (other.status === 409) fail(`"${name}" ${why}, and it got a 409. Compare the whole names, and only the names.`, 201, `409 ${other.text}`);
      expectStatus(other, 201, `POST /apiaries for "${name}"`);
    }
    const before = await list();
    const unchanged = async (what) => {
      const now = await list();
      if (now !== before) fail(`${what} was refused, and all the same there is one more apiary in the list now. Look first, and push only when nothing is wrong; after a refusal the function has to end, with return.`, before, now);
    };
    const dup = await call(app, "POST", "/apiaries", { name: "manghar ridge", village: "Manghar" });
    expectStatus(dup, 409, 'POST /apiaries for "manghar ridge" (Manghar Ridge already exists, capital letters aside)');
    const says = String(dup.body?.error ?? "");
    if (!/^an apiary called manghar ridge already exists\.?$/i.test(says)) {
      fail('The 409 should say {"error":"an apiary called manghar ridge already exists"}, with the name that was sent.' +
        (/<name>/.test(says) ? " Yours has the word <name> itself: put the real name in its place." : says.includes("${") ? " Yours has the ${...} itself: only a text in backticks, `...`, puts the value in its place." : ""),
        "an apiary called manghar ridge already exists", dup.text);
    }
    await unchanged('"manghar ridge"');
    const loud = await call(app, "POST", "/apiaries", { name: "TAPOLA LAKESIDE", village: "Tapola" });
    if (loud.status === 201) {
      fail('POST /apiaries for "manghar ridge" got its 409, and "TAPOLA LAKESIDE" was let in as a second Tapola Lakeside. Only one of the two names you compare is in small letters: turn both sides into small letters.', 409, 201);
    }
    expectStatus(loud, 409, 'POST /apiaries for "TAPOLA LAKESIDE" (Tapola Lakeside already exists, capital letters aside)');
    const spaces = await call(app, "POST", "/apiaries", { name: "  Tapola Lakeside ", village: "Tapola" });
    expectStatus(spaces, 409, 'POST /apiaries for "  Tapola Lakeside " (the same name once it is trimmed: compare the checked name, not the one in req.body)');
    const bad = await call(app, "POST", "/apiaries", { name: "W" });
    expectDetails(bad, "invalid apiary", ["name", "village"], "POST /apiaries with a one-letter name and no village");
    await unchanged("A one-letter name without a village");
    const { apiaries } = require(path.join(W, f, "data.js"));
    apiaries.splice(1, 1); // one of the old ones closes: how many there are is not the highest id any more
    const next = Math.max(...apiaries.map((a) => a.id)) + 1;
    const late = await call(app, "POST", "/apiaries", { name: "  Kas Plateau ", village: "Kas" });
    if (late.body?.id !== next) fail(`The check took an apiary out of the list and added a new one. The highest id there is ${next - 1}, so the new one gets ${next}: one more than the highest, and not one more than how many there are.`, `id ${next}`, `id ${late.body?.id}`);
    if (late.body?.name !== "Kas Plateau") fail('"  Kas Plateau " was sent, and ApiaryInput trims it. Store the checked data, from parsed.data, and not what stands in req.body.', "Kas Plateau", show(late.body?.name));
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

/** Runs fn and gives back every query it sent to Postgres: [{ text, values, client }]. The queries run as they are. */
async function queriesOf(fn) {
  const { Client } = require("pg");
  const original = Client.prototype.query;
  const seen = [];
  Client.prototype.query = function (config, values, ...rest) {
    const list = Array.isArray(values) ? values : [];
    if (typeof config === "string") seen.push({ text: config, values: list, client: this });
    else if (config && typeof config.text === "string") seen.push({ text: config.text, values: config.values ?? list, client: this });
    return original.call(this, config, values, ...rest);
  };
  try {
    await fn();
  } finally {
    Client.prototype.query = original;
  }
  return seen;
}

// ---------- chapter 11: Postgres from Node ----------
PASS.pool_query = "GET /hives/:id reads Postgres through the pool, with the id as a parameter, and an honest 404 for a hive that is not there.";
PASS.no_injection = "The name travels as a parameter, never inside the SQL text: ' OR 1=1 -- is just a strange name that matches nothing.";
chapter("postgres", "11-postgres", {
  async pool_query(f) {
    await freshDb();
    await sql("UPDATE hives SET frames = 2 WHERE id = 3");
    const app = await loadApp(f);
    const res = await call(app, "GET", "/hives/3");
    const code = codeOf(f, "routes/hives.js");
    if (res.status === 404 && /no route/.test(res.text)) {
      fail("There is no route for GET /hives/:id in routes/hives.js yet." + (/router\.get\(\s*["'`]\/hives\/:/.test(code) ? " The router stands at /hives already, so inside it the path is /:id." : ""), 200, 404);
    }
    if (res.status === 500 && /=\s*\?/.test(code)) fail(`GET /hives/3 should answer 200, but it answered 500.${because(res)} The placeholders of Postgres are called $1, $2 and so on. (The question mark belongs to other databases.)`, 200, 500);
    expectStatus(res, 200, "GET /hives/3");
    if (res.body?.name !== "MR-03") {
      fail("GET /hives/3 should send hive 3 from Postgres." + (Array.isArray(res.body) ? " Yours is an array: rows is a list, also when one row fits, and rows[0] is that row."
        : Array.isArray(res.body?.rows) ? " Yours is everything that pg knows about the query. The hives stand in its field rows." : ""), "MR-03", res.text);
    }
    if (res.body?.frames !== 2) fail("The hive should come from the database (the check changed hive 3's frames to 2 there).", 2, res.body?.frames);
    if (res.body?.apiaryId !== 1) fail('Send apiary_id as "apiaryId", like the HIVE query at the top of the file does.', '"apiaryId":1', res.text);
    for (const [k, v] of [["species", "Apis mellifera"], ["status", "weak"]]) {
      if (res.body?.[k] !== v) fail(`GET /hives/3 should send the whole hive, with every column of HIVE. ${k} is ${k in res.body ? "not right" : "missing"}.`, `"${k}":"${v}"`, res.text);
    }
    const sent = await queriesOf(() => call(app, "GET", "/hives/3"));
    if (sent.length && !sent.some((q) => /\bWHERE\b/i.test(q.text))) {
      fail("The answer is right, and to find it your query reads every hive: it has no WHERE. Let Postgres pick the one hive, with its id as a parameter.", "... WHERE id = $1, with the value 3", sent.map((q) => q.text.replace(/\s+/g, " ")).join(" | "));
    }
    if (!sent.some((q) => q.values.some((v) => String(v) === "3"))) {
      fail("The id stands inside the SQL text. Send it as a parameter: $1 in the text, and the id in the array of values.", "... WHERE id = $1, with the value 3", sent.map((q) => q.text.replace(/\s+/g, " ")).join(" | ") || "no query");
    }
    const words = (r, url) => {
      if (r.body?.error !== "hive not found") fail(`GET ${url} answers 404, and it should say {"error":"hive not found"}.`, '{"error":"hive not found"}', r.text || "no body");
    };
    const missing = await call(app, "GET", "/hives/99");
    expectStatus(missing, 404, "GET /hives/99");
    words(missing, "/hives/99");
    const text = await call(app, "GET", "/hives/abc");
    if (text.status === 500) fail(`GET /hives/abc crashed with 500: Postgres refuses NaN as an integer. Use idFrom and answer 404 when it gives null.${because(text)}`, 404, 500);
    expectStatus(text, 404, "GET /hives/abc");
    words(text, "/hives/abc");
    // A number too big for Postgres. (In a workspace from before December 2026 the given idFrom has no upper limit yet.)
    if (require(path.join(W, f, "schemas.js")).idFrom?.("99999999999") !== null) return;
    const big = await call(app, "GET", "/hives/99999999999");
    if (big.status === 500) fail(`GET /hives/99999999999 crashed with 500: the number is too big for Postgres's type integer. idFrom gives null for such a number too.${because(big)}`, 404, 500);
    expectStatus(big, 404, "GET /hives/99999999999");
  },
  async no_injection(f) {
    await freshDb();
    const app = await loadApp(f);
    const mr = await call(app, "GET", "/hives?name=MR");
    expectStatus(mr, 200, "GET /hives?name=MR");
    if (names(mr) !== "MR-01,MR-02,MR-03") fail("?name=MR should find the hives whose name starts with MR.", "MR-01,MR-02,MR-03", names(mr));
    const attack = await call(app, "GET", "/hives?name=" + encodeURIComponent("' OR 1=1 --"));
    if (Array.isArray(attack.body) && attack.body.length > 0) {
      fail("?name=' OR 1=1 -- returned every hive: the name is still glued into the SQL text, so it changed the query. Send it as a parameter ($n) in values.", "[]", names(attack));
    }
    expectStatus(attack, 200, "GET /hives?name=' OR 1=1 --");
    const quote = await call(app, "GET", "/hives?name=" + encodeURIComponent("O'Brien"));
    if (quote.status === 500) fail(`?name=O'Brien crashed the query (500): a quote in the name broke the SQL text.${because(quote)}`, 200, 500);
    expectStatus(quote, 200, "GET /hives?name=O'Brien");
    const sent = await queriesOf(() => call(app, "GET", "/hives?name=" + encodeURIComponent("O'Brien")));
    const glued = sent.find((q) => q.text.includes("Brien"));
    if (glued) fail("The name is still a part of the SQL text, only with its apostrophe treated by hand. The next special character finds the next hole: put a placeholder in the text, and the name in values.", "name ILIKE $1", glued.text.replace(/\s+/g, " "));
    const small = await call(app, "GET", "/hives?name=mr");
    if (names(small) !== "MR-01,MR-02,MR-03") fail("?name=mr should find the same hives as ?name=MR: ILIKE ignores capital letters, and LIKE does not.", "MR-01,MR-02,MR-03", names(small));
    const both = await call(app, "GET", "/hives?name=mr&status=weak");
    if (names(both) !== "MR-03") {
      fail(`?name=mr&status=weak should give MR-03: both filters count.${both.status === 500 ? because(both) : ""} Each value has its own number: the place where it stands in values, counted after the push, as in the three filters above.`, "MR-03", names(both));
    }
    // An honest name with an apostrophe, and a whole name with its dash.
    await sql("INSERT INTO hives (apiary_id, name, species, frames) VALUES (2, 'O''Brien-1', 'Apis cerana', 3)");
    for (const [name, want, why] of [["O'Brien", "O'Brien-1", "the check has added a hive called O'Brien-1. An apostrophe is a sign like any other, and nothing has to be refused or taken out"],
      ["MR-0", "MR-01,MR-02,MR-03", "a dash is a sign like any other"], ["MR-01", "MR-01", "a name also starts with the whole name: nothing has to follow"]]) {
      const r = await call(app, "GET", "/hives?name=" + encodeURIComponent(name));
      if (names(r) !== want) fail(`?name=${name} should find ${want}: ${why}.`, want, names(r) || "[]");
    }
    const middle = await call(app, "GET", "/hives?name=01");
    if (names(middle) !== "") fail("?name=01 should find nothing: no name starts with 01. The % stands only behind the name (\"and then anything\"), not in front of it.", "[]", names(middle));
  },
});

// ---------- chapter 12: a data layer and transactions ----------
PASS.repository = "All the hive SQL lives in repos/hives.js; the routes only check input and choose status codes.";
PASS.harvest_tx = "Both changes in one transaction: a failed insert rolls the honey back too, so the totals always match the harvests.";
chapter("data-layer", "12-data-layer", {
  async repository(f) {
    await freshDb();
    await sql("UPDATE hives SET frames = 8 WHERE id = 1"); // Postgres keeps a changed row in a new place: without ORDER BY it comes last
    const repo = await loadApp(f, "repos/hives.js", { wantFunction: false });
    for (const fn of ["list", "findById", "create", "remove"]) {
      if (typeof repo[fn] !== "function") fail(`repos/hives.js should export ${fn}.`, "list, findById, create, remove", Object.keys(repo).join(", ") || "nothing");
    }
    const weak = await repo.list({ status: "weak" });
    if (!Array.isArray(weak)) fail("list({ status: \"weak\" }) should give back an array of hives. Does the function end with return rows?", "an array", String(weak));
    if (weak.map((h) => h.name).join(",") !== "MR-03,TL-02") fail("list({ status: \"weak\" }) should give MR-03 and TL-02.", "MR-03,TL-02", weak.map((h) => h.name).join(","));
    let all;
    try {
      all = await repo.list();
    } catch (e) {
      fail(`list() without any argument should give every hive, and it crashed: ${e.message.replace(/\.$/, "")}. Give the parameter a default: ({ status, ... } = {}).`, "seven hives", e.message);
    }
    if (all.length !== 7) fail("list() with no filters should give all seven hives.", 7, all.length);
    const order = all.map((h) => h.id).join(",");
    if (order !== "1,2,3,4,5,6,7") fail("list() should give the hives in the order of their ids. Postgres promises no order without ORDER BY: the check changed hive 1, and now it comes last.", "1,2,3,4,5,6,7", order);
    for (const [filter, want] of [[{ species: "Apis mellifera" }, "MR-03,BO-01"], [{ apiaryId: 3 }, "TL-01,TL-02"], [{ name: "bo" }, "BO-01,BO-02"], [{ apiaryId: 1, status: "strong" }, "MR-01,MR-02"]]) {
      const got = (await repo.list(filter)).map((h) => h.name).join(",");
      if (got !== want) fail(`list(${JSON.stringify(filter)}) should give ${want}. All four filters move from the route into list, with their conditions.`, want, got || "no hives");
    }
    await sql("INSERT INTO hives (apiary_id, name, species, frames) VALUES (2, 'O''Brien-1', 'Apis cerana', 3)");
    const brien = await repo.list({ name: "O'Brien" }).catch((e) => fail(`list({ name: "O'Brien" }) stopped with an error: ${dot(oneLine(e.message, 120))} The name stands inside the SQL text, and its apostrophe ended the text. That is the hole of chapter 11: the name goes into values, and only its placeholder into the text.`, "O'Brien-1", e.message));
    if (brien.map((h) => h.name).join(",") !== "O'Brien-1") fail(`list({ name: "O'Brien" }) should give the hive O'Brien-1, which the check has added.`, "O'Brien-1", brien.map((h) => h.name).join(",") || "no hives");
    await sql("DELETE FROM hives WHERE name = 'O''Brien-1'");
    let made;
    try {
      made = await repo.create({ apiaryId: 1, name: "MR-04", species: "Apis cerana", frames: 3 });
    } catch (e) {
      fail(`create({ apiaryId: 1, name: "MR-04", species: "Apis cerana", frames: 3 }) stopped with an error: ${dot(oneLine(e.message, 170))} It gets one object that holds the four fields.`, "the new hive", e.message);
    }
    if (made?.name !== "MR-04" || typeof made?.id !== "number") fail("create should give back the new hive, with its id (RETURNING).", '{"id":8,"name":"MR-04",...}', JSON.stringify(made));
    if (made.apiaryId !== 1 || made.honeyKg !== 0) fail("create should give back the new hive with every column of COLUMNS, as findById does: RETURNING takes the same list, and honeyKg is a part of it.", '{"id":8,"apiaryId":1,...,"honeyKg":0}', JSON.stringify(made));
    const next = await repo.create({ apiaryId: 1, name: "MR-05", species: "Apis cerana", frames: 0 });
    const first = await repo.remove(made.id);
    if ((await repo.list()).length !== 8) fail(`The check made two hives, with the ids ${made.id} and ${next.id}, and called remove(${made.id}). Only that one hive should go.`, "8 hives left", `${(await repo.list()).length} hives left`);
    if (first !== true) fail("remove(id) should give true when it deleted a hive.", true, show(first));
    const second = await repo.remove(made.id);
    if (second !== false) fail("remove(id) should give false when there was no such hive (rowCount 0).", false, show(second));
    await repo.remove(next.id);
    const src = codeOf(f, "routes/hives.js");
    if (/pool\.query/.test(src)) fail("routes/hives.js still runs SQL itself (pool.query). Let it call the functions in repos/hives.js.");
    const at = src.search(/["'`]\s*(SELECT\s[\s\S]{0,400}?\sFROM\s|INSERT\s+INTO\s|UPDATE\s+\w+\s+SET\s|DELETE\s+FROM\s)/i);
    const line = at < 0 ? null : src.slice(0, at).split("\n").at(-1) + src.slice(at).split("\n")[0];
    if (line) fail(`routes/hives.js still has SQL of its own: ${oneLine(line, 90)} All the SQL about hives lives in repos/hives.js, and the routes call its functions.`, "no SQL in routes/hives.js", oneLine(line, 120));
    const changes = /\.update\(/.test(src); // a workspace from before December 2026 has no PUT and PATCH
    if (changes && typeof repo.update !== "function") {
      fail("routes/hives.js calls hives.update for PUT and PATCH, and repos/hives.js does not export it any more. Export all five: list, findById, create, update and remove.", "list, findById, create, update, remove", Object.keys(repo).join(", "));
    }
    const app = await loadApp(f);
    const res = await call(app, "GET", "/hives?name=mr&status=weak");
    if (names(res) !== "MR-03") fail("GET /hives should still filter, through the repository (every call of a repository function needs an await).", "MR-03", names(res));
    const two = await call(app, "GET", "/hives?species=Apis%20mellifera&apiaryId=2");
    if (names(two) !== "BO-01") fail("GET /hives?species=Apis mellifera&apiaryId=2 should give BO-01. The route hands all four filters on to list: status, species, apiaryId and name.", "BO-01", names(two));
    const one = await call(app, "GET", "/hives/3");
    if (one.body?.name !== "MR-03" || one.body?.honeyKg !== 0) {
      fail(`GET /hives/3 should send hive 3 as findById gives it, with honeyKg.${Array.isArray(one.body) ? " Yours is an array with the hive in it." : ""}`, '{"id":3,...,"name":"MR-03",...,"honeyKg":0}', one.text);
    }
    // The routes answer as before: the codes, not only the good cases.
    const still = async (method, url, want, body, why = "") => {
      const r = await call(app, method, url, body);
      if (r.status !== want) fail(`${method} ${url}${body ? " with " + JSON.stringify(body) : ""} answered ${want} before the SQL moved, and ${r.status} now.${why}`, want, r.status);
      return r;
    };
    await still("GET", "/hives/99", 404);
    await still("GET", "/hives?status=Weak", 400, undefined, " The route still checks the query with HiveQuery, before it asks the repository.");
    await still("DELETE", "/hives/99", 404, undefined, " hives.remove gives back a promise: await it, then look at true or false.");
    await still("POST", "/hives", 409, { name: "MR-03", apiaryId: 1 }, " Keep the try/catch with the error codes 23503 and 23505 in the route.");
    await still("POST", "/hives", 400, { name: "MR-05", apiaryId: 9 }, " Keep the try/catch with the error codes 23503 and 23505 in the route.");
    const post = await still("POST", "/hives", 201, { name: "MR-05", apiaryId: 1 });
    if (post.body?.name !== "MR-05" || post.headers.location !== `/hives/${post.body?.id}`) {
      fail("POST /hives should still send the new hive, and its address in the Location header.", "MR-05, /hives/<its id>", `${post.body?.name}, ${post.headers.location}`);
    }
    await still("DELETE", `/hives/${post.body.id}`, 204);
    if (changes) {
      await still("PATCH", "/hives/99", 404, { frames: 5 });
      const patched = await still("PATCH", "/hives/2", 200, { frames: 0 });
      if (patched.body?.frames !== 0 || patched.body?.name !== "MR-02") fail('PATCH /hives/2 with {"frames":0} should send back the changed hive: 0 frames, and still called MR-02.', '"name":"MR-02", "frames":0', patched.text);
    }
  },
  async harvest_tx(f) {
    await freshDb();
    const app = await loadApp(f);
    const good = await call(app, "POST", "/harvests", { hiveId: 4, date: "2026-11-28", kg: 6.5 });
    expectStatus(good, 201, "POST /harvests for hive 4, 6.5 kg");
    if (!same([good.body?.hiveId, good.body?.date, good.body?.kg], [4, "2026-11-28", 6.5])) fail("POST /harvests should send the new harvest, as before.", '{"id":1,"hiveId":4,"date":"2026-11-28","kg":6.5}', good.text);
    const bad = await call(app, "POST", "/harvests", { hiveId: 4, date: "2026-02-30", kg: 6.5 });
    const honey = Number((await sql("SELECT honey_kg FROM hives WHERE id = 4")).rows[0].honey_kg);
    const count = Number((await sql("SELECT count(*) FROM harvests")).rows[0].count);
    if (honey === 0 && count === 0 && good.status === 201) {
      fail("POST /harvests answered 201 for the good harvest, and the database has nothing of it: neither the honey nor the harvest. The changes of a transaction count only after its COMMIT.", "6.5 kg, 1 harvest", `${honey} kg, ${count} harvest(s)`);
    }
    if (honey !== 6.5 || count !== 1) {
      const loose = /\bpool\s*\.\s*query\(\s*["'`]\s*(BEGIN|START TRANSACTION|COMMIT|ROLLBACK)\b/i.exec(codeOf(f, "routes/harvests.js"));
      fail(`After one good harvest and one with an impossible date (30 February), hive 4 should have 6.5 kg and one harvest. The failed request still changed the hive: ${loose ? `${loose[1].toUpperCase()} went through the pool, and the pool sends every statement over whatever connection is free. A transaction lives on one connection. Send BEGIN, the statements, COMMIT and ROLLBACK all through the same client.` : "put both statements in one transaction."}`, "6.5 kg, 1 harvest", `${honey} kg, ${count} harvest(s)`);
    }
    expectStatus(bad, 400, "POST /harvests with the date 2026-02-30 (Postgres says 22008)");
    if (bad.body?.error !== "invalid harvest" || paths(bad) !== "date") {
      fail('The 400 for an impossible date should answer {"error":"invalid harvest","details":[...]}, and its one detail names the path date, like every other 400 of Hivelog.', '{"error":"invalid harvest","details":[{"path":"date","message":"..."}]}', bad.text || "no body");
    }
    const open = async () => (await sql("SELECT count(*)::int AS n FROM pg_stat_activity WHERE datname = 'hivelog_check' AND state LIKE 'idle in transaction%'")).rows[0].n;
    if ((await open()) > 0) {
      fail("After the harvest that failed, its connection went back to the pool with the transaction still open. Send ROLLBACK in catch, before you answer.", "no open transaction", "one is still open");
    }
    const missing = await call(app, "POST", "/harvests", { hiveId: 99, date: "2026-11-28", kg: 2 });
    expectStatus(missing, 404, "POST /harvests for hive 99");
    if (missing.body?.error !== "hive not found") fail('The 404 for hive 99 should say {"error":"hive not found"}, as before.', '{"error":"hive not found"}', missing.text || "no body");
    if ((await open()) > 0) {
      fail("After the 404 for hive 99, the connection went back to the pool with the transaction still open. A return leaves the try block without going through catch: send ROLLBACK before it.", "no open transaction", "one is still open");
    }
    const src = codeOf(f, "routes/harvests.js");
    if (/pool\.query\(\s*["'`]BEGIN/.test(src)) {
      fail("BEGIN goes through pool.query, so each statement may run on a different connection and the transaction does not hold them together. Borrow one connection with pool.connect() and run every statement on it.");
    }
    // The two changes of a good harvest, as they reach the database: between BEGIN and COMMIT, on one connection.
    let more;
    const seen = await queriesOf(async () => { more = await call(app, "POST", "/harvests", { hiveId: 4, date: "2026-11-29", kg: 2 }); });
    const total = Number((await sql("SELECT honey_kg FROM hives WHERE id = 4")).rows[0].honey_kg);
    if (more.status === 201 && total !== 8.5) fail("Hive 4 had 6.5 kg, and a second harvest of 2 kg came. The total should be 8.5 now: the UPDATE adds to what is there. It was right as it stood.", "8.5 kg", `${total} kg`);
    const writes = seen.filter((q) => /^\s*(WITH|INSERT|UPDATE|DELETE)\b/i.test(q.text));
    if (writes.length > 1) {
      const mine = seen.filter((q) => q.client === writes[0].client);
      const begin = mine.findIndex((q) => /^\s*(BEGIN|START TRANSACTION)\b/i.test(q.text));
      const commit = mine.findIndex((q) => /^\s*(COMMIT|END)\b/i.test(q.text));
      if (begin < 0 || commit < 0 || !writes.every((w) => mine.indexOf(w) > begin && mine.indexOf(w) < commit)) {
        fail("The honey and the harvest are two changes, and no transaction holds them together: they have to stand between BEGIN and COMMIT, on one connection from pool.connect(). A check beforehand, or taking the honey back by hand, is not enough: when Hivelog or the database stops between the two, nobody repairs it.",
          "BEGIN, UPDATE, INSERT, COMMIT on one connection", seen.map((q) => q.text.trim().split(/\s+/)[0].toUpperCase()).join(", "));
      }
    }
    // Another error than the date: the total would not fit its column any more (22003).
    await sql("UPDATE hives SET honey_kg = 9990 WHERE id = 5");
    let full;
    await captureErrors(async () => { full = await call(app, "POST", "/harvests", { hiveId: 5, date: "2026-11-29", kg: 20 }); });
    if (full.status !== 500) {
      fail(`The check let another error happen: a total that is too big for its column. Only the impossible date, code 22008, is the client's mistake. Every other error goes on to chapter 9's handler, with throw, and answers 500. Yours answered ${full.status}.`, 500, `${full.status} ${full.text}`);
    }
    const left = (await sql("SELECT count(*)::int AS n FROM harvests WHERE hive_id = 5")).rows[0].n;
    if (left > 0 || (await open()) > 0) fail("After an error that is not about the date, a half of the harvest stayed behind, or its transaction is still open. Send ROLLBACK for every error.", "nothing of it", left ? "the harvest without its honey" : "an open transaction");
    // The answer waits for the COMMIT: before it, nothing is sure yet.
    const { Client } = require("pg");
    const query = Client.prototype.query;
    let sure = null;
    Client.prototype.query = function (config, ...rest) {
      if (!/^\s*(COMMIT|END)\b/i.test(config?.text ?? config ?? "")) return query.call(this, config, ...rest);
      sure = false;
      return new Promise((r) => setTimeout(r, 80)).then(() => query.call(this, config, ...rest)).then((r) => { sure = true; return r; });
    };
    let early;
    try {
      await call(app, "POST", "/harvests", { hiveId: 4, date: "2026-11-30", kg: 1 });
      early = sure === false;
      if (early) await new Promise((r) => setTimeout(r, 150));
    } finally {
      Client.prototype.query = query;
    }
    if (early) {
      fail("The 201 goes out before the COMMIT has come back. A COMMIT can fail too, and then the client was told about a harvest that does not exist. Await the COMMIT first, and answer after it.", "COMMIT, then 201", "201, then COMMIT");
    }
    // Many requests at once: a transaction that is not on one connection shows up here.
    await sql("UPDATE hives SET honey_kg = 0 WHERE id = 6");
    const batch = [];
    for (let i = 0; i < 6; i++) batch.push(call(app, "POST", "/harvests", { hiveId: 6, date: i % 2 ? "2026-02-30" : "2026-11-27", kg: 1 }));
    try {
      await Promise.all(batch);
      for (let i = 0; i < 6; i++) await call(app, "POST", "/harvests", { hiveId: 6, date: "2026-02-30", kg: 1 });
    } catch (e) {
      if (e && (e.timeout || e.code === "ECONNABORTED") && /pool\.connect\([\s\S]*\bpool\.query\(/.test(src)) {
        fail("With six harvests at the same moment Hivelog stopped answering. Every request holds one of the pool's five connections, and one of its statements still goes through pool.query, which waits for another one. Run every statement of the transaction on the connection that you borrowed.", "client.query(...)", "pool.query(...) after pool.connect()");
      }
      if (e && (e.timeout || e.code === "ECONNABORTED")) {
        fail("After a few harvests Hivelog stopped answering: the pool ran out of connections. Give each one back with client.release() in finally, whatever happened.");
      }
      throw e;
    }
    const totals = (await sql("SELECT (SELECT honey_kg FROM hives WHERE id = 6)::float AS honey, (SELECT coalesce(sum(kg), 0) FROM harvests WHERE hive_id = 6)::float AS harvested")).rows[0];
    if (totals.honey !== totals.harvested && /SELECT[^;`"']*honey_kg/i.test(src) && !/FOR UPDATE/i.test(src)) {
      fail("With several harvests at the same moment, hive 6's honey and its harvests disagree. Your code reads the total, adds to it in JavaScript, and writes it back: two requests read the same number, and one harvest is lost. Let the UPDATE do the sum, as it did.", `${totals.harvested} kg`, `${totals.honey} kg`);
    }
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
  const migrate = await loadApp(f, "migrate.js");
  if (require.cache[path.join(W, f, "db.js")]?.exports?.totalCount) {
    const line = codeOf(f, "migrate.js").split("\n").findIndex((l) => /^(await |void )?migrate\(/.test(l)) + 1;
    fail(`${line ? `line ${line} of migrate.js` : "a line of migrate.js"} runs the migrations as soon as the file is loaded, so npm run migrate runs them twice at the same time. Remove that line: the block if (require.main === module) at the bottom already calls migrate() once.`);
  }
  try {
    return await migrate();
  } catch (e) {
    const practice = /^900_/.test(String(e.message)) ? " (900_paint_colour.sql is the practice file of \"A migration that fails\": delete it.)" : "";
    fail(`migrate() stopped with an error: ${e.message}${practice}`);
  }
}
/** A connection that migrate() borrowed and never gave back. pool.end() waits for it, so npm run migrate would hang. */
async function poolIsWhole(dir) {
  const pool = require.cache[path.join(dir, "db.js")]?.exports;
  if (pool?.totalCount === undefined || (await until(() => pool.idleCount === pool.totalCount, 500))) return;
  fail("migrate() has ended, and a connection that it borrowed never went back to the pool. npm run migrate then prints its line and hangs, because pool.end() waits for that connection. Call client.release() in finally, whatever happened.",
    "0 connections in use", `${pool.totalCount - pool.idleCount} in use`);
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
    const at = (await columnsOf("schema_migrations")).find((c) => c.column_name === "applied_at");
    if (at?.data_type !== "timestamp with time zone" || at.is_nullable !== "NO" || !at.column_default) {
      fail("schema_migrations needs a column applied_at that says when a file was applied: a timestamptz that is never empty and fills itself with now().", "applied_at timestamptz, not null, default now()",
        at ? `${at.data_type}, nullable ${at.is_nullable}, default ${at.column_default ?? "none"}` : "no column applied_at");
    }
    const keys = (await sql("SELECT a.attname FROM pg_index i JOIN pg_attribute a ON a.attrelid = i.indrelid AND a.attnum = ANY(i.indkey) WHERE i.indrelid = 'schema_migrations'::regclass AND i.indisprimary")).rows.map((r) => r.attname);
    if (keys.join(",") !== "name") {
      fail("The column name of schema_migrations should be its primary key. Then Postgres itself refuses a second record of one file, also when two people start the runner at the same moment.", "name ... PRIMARY KEY", keys.join(",") || "no primary key");
    }
    await poolIsWhole(path.join(W, f));
    const second = await runMigrate(f);
    if (!Array.isArray(second) || second.length !== 0) fail("A second run should apply nothing: skip every name already in schema_migrations.", "[]", JSON.stringify(second));
    if (/pool\.query\(\s*["'`]\s*(BEGIN|START TRANSACTION)/i.test(codeOf(f, "migrate.js"))) {
      fail("BEGIN goes through pool.query, so nothing promises that the statements after it run on the same connection. Borrow one connection with pool.connect() and run every statement of the transaction on it, as in chapter 12.");
    }

    // The same folder once more, copied, with a migration that fails after 001: it must stop the runner and leave nothing.
    const dir = fs.mkdtempSync(path.join(require("node:os").tmpdir(), "migrations-"));
    try {
      fs.cpSync(path.join(W, f), dir, { recursive: true });
      for (const n of fs.readdirSync(path.join(dir, "migrations"))) if (!n.startsWith("001_")) fs.rmSync(path.join(dir, "migrations", n));
      fs.writeFileSync(path.join(dir, "migrations", "900_broken.sql"), "ALTER TABLE hives ADD COLUMN paint_colour textt;\n");
      fs.writeFileSync(path.join(dir, "migrations", "950_after.sql"), "CREATE TABLE check_after (id integer);\n");
      fs.writeFileSync(path.join(dir, "migrations", "010_notes.txt"), "Ask Meera which colour she paints her queens this year.\n");
      await emptyDb();
      let error = null;
      const migrate = require(path.join(dir, "migrate.js"));
      const sent = await queriesOf(async () => { try { await migrate(); } catch (e) { error = e; } });
      if (!error) fail("The check added a migration that cannot work (900_broken.sql, with the type textt). migrate() should stop with an error, and it ended as if all were well: throw in catch.", "900_broken.sql failed: type \"textt\" does not exist", "no error");
      if (String(error.message).includes("010_notes.txt") || sent.some((q) => q.text.includes("Ask Meera"))) {
        fail("The check put a text file, 010_notes.txt, into the folder, and your runner sent it to Postgres. Only the files whose names end with .sql are migrations.", "010_notes.txt is skipped", error.message);
      }
      if (!String(error.message).startsWith("900_broken.sql")) {
        fail("The error of a failed migration should start with the name of its file, so everybody knows where to look.", "900_broken.sql failed: type \"textt\" does not exist", error.message);
      }
      if (!/textt/.test(error.message)) {
        fail("The error names the file, and it does not say what Postgres said about it. Put the message of the first error behind the name.", "900_broken.sql failed: type \"textt\" does not exist", error.message);
      }
      if ((await sql("SELECT to_regclass('check_after') IS NOT NULL AS there")).rows[0].there) {
        fail("A second file stood behind the broken one, 950_after.sql, and it was applied. A failure stops the runner: the files behind it may need what the broken one should have made.", "950_after.sql is not applied", "it is applied");
      }
      const halfway = async () => (await sql("SELECT count(*)::int AS n FROM pg_stat_activity WHERE datname = 'hivelog_check' AND state LIKE 'idle in transaction%'")).rows[0].n;
      if ((await halfway()) > 0) {
        fail("After the broken file, its connection went back to the pool with the transaction still open. Undo the file with ROLLBACK, in catch, before you throw.", "no open transaction", "one is still open");
      }
      const names = (await sql("SELECT name FROM schema_migrations ORDER BY name")).rows.map((r) => r.name).join(",");
      if (names !== "001_create_tables.sql") fail("After a migration that failed, schema_migrations should hold only the ones that worked.", "001_create_tables.sql", names || "nothing");
      // The file and its record in one transaction: BEGIN before both, COMMIT after both, on the same connection.
      const at = sent.findIndex((q) => /CREATE TABLE apiaries/i.test(q.text));
      const same = sent.filter((q) => q.client === sent[at]?.client).map((q) => q.text).join("\n;;\n");
      const order = [/\b(BEGIN|START TRANSACTION)\b/i, /CREATE TABLE apiaries/i, /INSERT INTO\s+(public\.)?"?schema_migrations/i, /\bCOMMIT\b/i].map((r) => same.search(r));
      const inside = order.every((x) => x >= 0) && order[0] < Math.min(order[1], order[2]) && Math.max(order[1], order[2]) < order[3];
      if (!inside) {
        fail("The file's SQL and the INSERT of its name should be one transaction, on one connection from pool.connect(): BEGIN, both statements, COMMIT. Otherwise a crash between the two leaves a change that nobody recorded.",
          "BEGIN, the file, INSERT, COMMIT on one connection", sent.map((q) => q.text.trim().split("\n")[0].slice(0, 60)).join(" | "));
      }
      await poolIsWhole(dir);
      // Two people write migrations: 003 has run already when 002 arrives.
      for (const n of ["900_broken.sql", "950_after.sql"]) fs.rmSync(path.join(dir, "migrations", n));
      const { Client } = require("pg");
      const query = Client.prototype.query;
      let sure = null;
      Client.prototype.query = function (config, ...rest) {
        if (!/^\s*(COMMIT|END)\b/i.test(config?.text ?? config ?? "")) return query.call(this, config, ...rest);
        sure = false;
        return new Promise((r) => setTimeout(r, 80)).then(() => query.call(this, config, ...rest)).then((r) => { sure = true; return r; });
      };
      const late = async (name, table) => {
        fs.writeFileSync(path.join(dir, "migrations", name), `CREATE TABLE ${table} (id integer);\n`);
        await require.cache[path.join(dir, "db.js")]?.exports?.end?.(); // a new run of the program: every file is loaded again
        for (const key of Object.keys(require.cache)) if (key.startsWith(dir + path.sep)) delete require.cache[key];
        try {
          return await require(path.join(dir, "migrate.js"))();
        } catch (e) {
          return e.message;
        }
      };
      let third;
      let early;
      try {
        third = await late("003_third.sql", "check_third");
        early = sure === false;
        if (early) await new Promise((r) => setTimeout(r, 200));
      } finally {
        Client.prototype.query = query;
      }
      if (show(third) !== '["003_third.sql"]') fail("001 had run, and the check added 003_third.sql. migrate() should apply this one file and give back its name, and no other.", '["003_third.sql"]', show(third));
      if (early) fail("migrate() gave back its names before the COMMIT had come back. A COMMIT can fail too, and then nobody hears of it: await it.", "COMMIT, then the names", "the names, then COMMIT");
      const between = await late("002_between.sql", "check_between");
      if (show(between) !== '["002_between.sql"]') {
        fail("001 and 003 had run, and then a colleague's 002_between.sql arrived. Pending is every file whose name is not in schema_migrations, wherever it stands in the order: compare the names, and not how many there are or which was the last.",
          '["002_between.sql"]', show(between));
      }
      await poolIsWhole(dir);
    } finally {
      fs.rmSync(dir, { recursive: true, force: true });
    }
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
    if (!Array.isArray(applied)) fail("migrate() should give back an array with the names that it applied (the first task).", `["001_create_tables.sql","${files[0]}"]`, String(applied));
    if (!applied.includes(files[0])) fail(`migrate() should apply ${files[0]} after 001.`, files[0], JSON.stringify(applied));
    const col = (await columnsOf("hives")).find((c) => c.column_name === "queen_marked");
    if (!col) fail("After the migrations, hives should have a column queen_marked.", "queen_marked", "missing");
    if (col.data_type !== "boolean" || col.is_nullable !== "NO" || col.column_default !== "false") {
      fail("queen_marked should be boolean NOT NULL DEFAULT false, so every existing hive gets false.", "boolean, not null, default false", `${col.data_type}, nullable ${col.is_nullable}, default ${col.column_default}`);
    }
    // The same file on a database that has been in use for a while.
    await emptyDb();
    await sql(fs.readFileSync(path.join(__dirname, "001_create_tables.sql"), "utf8"));
    await sql("INSERT INTO apiaries (name, village) VALUES ('Manghar Ridge', 'Manghar'); INSERT INTO hives (apiary_id, name, species, frames, honey_kg) VALUES (1, 'MR-01', 'Apis cerana', 8, 6.5), (1, 'MR-02', 'Apis cerana', 6, 0)");
    await sql(fs.readFileSync(path.join(W, f, "migrations", files[0]), "utf8")).catch((e) => fail(`${files[0]} works on empty tables, and on a table with hives in it Postgres refuses it: ${e.message}. "Never empty" needs a value for the hives that are there: a default.`, "2 hives with queen_marked false", e.message));
    const kept = (await sql("SELECT name, honey_kg::float AS kg, queen_marked FROM hives ORDER BY id")).rows;
    if (kept.length !== 2 || kept[0].kg !== 6.5) {
      fail(`Two hives stood in the table before ${files[0]} ran, and ${kept.length ? "their honey is gone" : "both are gone"} after it. On the cooperative's database that would be every record. ALTER TABLE adds the column and leaves the rows as they are.`, "2 hives, 6.5 kg", `${kept.length} hives`);
    }
    if (kept.some((h) => h.queen_marked !== false)) fail(`The hives that stood in the table before ${files[0]} ran should have queen_marked false.`, "false, false", kept.map((h) => h.queen_marked).join(", "));
  },
});

// ---------- chapter 14: static files and downloads ----------
PASS.serve_static = "public/ is served as it is: the dashboard at /, its style sheet at /style.css, each with the right Content-Type and caching headers.";
PASS.csv_export = "A real CSV download: the right type, an attachment name, a header line, and quoting that keeps a comma inside a name from splitting the row.";
chapter("static-files", "14-static-files", {
  async serve_static(f) {
    await freshDb();
    const app = await loadApp(f); // the check runs from /check/workspace, not from the chapter's folder
    const home = await call(app, "GET", "/");
    if (home.status === 404 && (await call(app, "GET", "/public/index.html")).status === 200) {
      fail("The files are there, but under /public: GET / answered 404 and GET /public/index.html answered 200. Leave the first argument of app.use out, so that they stand at the top of the site.", "GET / gives the dashboard", 404);
    }
    const code = codeOf(f, "app.js");
    if (home.status === 404 && !/static\(\s*["'`]/.test(code)) {
      fail("GET / answered 404: express.static found no file for it, or the request never came that far. It wants the folder public, spelt in small letters and without the name of a file behind it, and it stands above the routers and above the 404 for unknown paths.",
        'express.static(path.join(__dirname, "public")), right after the logger', 404);
    }
    if (home.status === 500 && /root path/.test(home.printed ?? "")) {
      fail("GET / answered 500: express.static is written there without its brackets. express.static(folder) makes the middleware, and app.use takes what it gives back.", 200, 500);
    }
    if (home.status === 404) {
      fail("GET / answered 404. If the page shows when you run node server.js inside the chapter's folder, the folder name is relative: express.static(\"public\") looks in the folder node was started from. Use path.join(__dirname, \"public\").", 200, 404);
    }
    expectStatus(home, 200, "GET /");
    if (!/text\/html/.test(home.headers["content-type"] || "") || !home.text.includes("<h1>Hivelog</h1>")) {
      const hint = /Hivelog is running/.test(home.text) ? " The old GET / route still answers first: remove it, or put express.static above it." : "";
      fail("GET / should send public/index.html, the dashboard." + hint, "the HTML page with <h1>Hivelog</h1>", (home.text || "").slice(0, 80));
    }
    let css;
    const logged = await captureLogs(async () => { css = await call(app, "GET", "/style.css"); });
    if (css.status === 404) fail("GET /style.css answered 404. If it works when you run node server.js in the folder, the folder is relative: express.static(\"public\") looks in the folder you started node from. Use path.join(__dirname, \"public\").", 200, 404);
    expectStatus(css, 200, "GET /style.css");
    if (!/text\/css/.test(css.headers["content-type"] || "")) fail("The style sheet should arrive as text/css.", "text/css", css.headers["content-type"]);
    if (!logged.some((l) => l.includes("/style.css"))) {
      fail("The style sheet arrives, and the log does not know about it: express.static stands above app.use(logger), and it answers before the logger has run. Put it right after the logger.", "GET /style.css 200 1.2ms", logged.join(" | ") || "no log line");
    }
    if (home.text !== fs.readFileSync(path.join(W, f, "public/index.html"), "utf8")) {
      fail("GET / sends a page, and it is not the one in public/index.html. Hivelog sends the file as it is.", "public/index.html", home.text.slice(0, 80));
    }
    // The same folder once more, copied, with one more file in public/.
    const dir = fs.mkdtempSync(path.join(require("node:os").tmpdir(), "static-"));
    try {
      fs.cpSync(path.join(W, f), dir, { recursive: true });
      fs.writeFileSync(path.join(dir, "public", "check-note.txt"), "one more file\n");
      const more = await call(require(path.join(dir, "app.js")), "GET", "/check-note.txt");
      if (more.status !== 200) {
        fail("The check put one more file into public/, check-note.txt, and Hivelog does not send it. A route for each file has to be written again for every new one: express.static serves the whole folder with one line.", 200, more.status);
      }
    } finally {
      fs.rmSync(dir, { recursive: true, force: true });
    }
    const inside = await call(app, "GET", "/db.js");
    if (inside.status === 200) fail("GET /db.js answered 200 with the source code: the whole project folder is served, to everybody. Give express.static the folder public/ and nothing more.", 404, 200);
    const api = await call(app, "GET", "/hives/3");
    expectStatus(api, 200, "GET /hives/3 (the API must still answer)");
  },
  async csv_export(f) {
    await freshDb();
    await sql("UPDATE hives SET name = CASE id WHEN 1 THEN 'MR-01, east' WHEN 5 THEN E'BO-02\\nold box' ELSE 'TL-01 \"north\"' END WHERE id IN (1, 5, 6)");
    await sql(`UPDATE apiaries SET name = 'Tapola, "Lakeside"' WHERE id = 3`);
    await sql(`INSERT INTO harvests (hive_id, harvested_on, kg) VALUES (4, '2026-11-28', 6.5), (1, '2026-11-20', 4), (6, '2026-11-20', 3), (5, '2026-11-29', 2)`);
    await sql("UPDATE harvests SET kg = 4.25 WHERE id = 2"); // a changed row stands behind the others now: without ORDER BY id it comes after 3
    const app = await loadApp(f);
    const res = await call(app, "GET", "/harvests/export.csv");
    if (res.status === 404) fail("There is no GET /export.csv route on the harvests router yet.", 200, 404);
    expectStatus(res, 200, "GET /harvests/export.csv");
    if (!/^text\/csv/.test(res.headers["content-type"] || "")) fail("A CSV should arrive as text/csv: res.type(\"text/csv\").", "text/csv; charset=utf-8", res.headers["content-type"]);
    if (!/attachment;.*harvests\.csv/.test(res.headers["content-disposition"] || "")) fail("Ask the browser to save it as a file: res.attachment(\"harvests.csv\").", "attachment; filename=harvests.csv", res.headers["content-disposition"] ?? "no Content-Disposition");
    const want = ["id,hive,apiary,date,kg", '2,"MR-01, east",Manghar Ridge,2026-11-20,4.25', '3,"TL-01 ""north""","Tapola, ""Lakeside""",2026-11-20,3', "1,BO-01,Bhilar Orchard,2026-11-28,6.5", '4,"BO-02\nold box",Bhilar Orchard,2026-11-29,2'];
    // A line break inside quotes belongs to the value. Every other one ends a line.
    const got = (res.text.match(/(?:"(?:[^"]|"")*"|[^"\n])+/g) ?? []).map((l) => l.replace(/\r$/, "")).filter(Boolean);
    // Read each line as a spreadsheet does, so that a file with every value in quotes is right as well, and so is 6.50 for 6.5.
    const read = (line) => {
      const values = []; let text = "", quoted = false;
      for (let i = 0; i < line.length; i++) {
        if (quoted) { if (line[i] !== '"') text += line[i]; else if (line[i + 1] === '"') { text += '"'; i++; } else quoted = false; }
        else if (line[i] === '"' && text === "") quoted = true;
        else if (line[i] === ",") { values.push(text); text = ""; }
        else text += line[i];
      }
      values.push(text);
      return JSON.stringify(values.map((v) => (/^\d+(\.\d+)?$/.test(v) ? Number(v) : v)));
    };
    for (let i = 0; i < want.length; i++) {
      if (read(got[i] ?? "") !== read(want[i])) {
        let hint = "";
        if (/MR-01, east/.test(got[i]) && !/"MR-01, east"/.test(got[i])) hint = " A name with a comma must be in double quotes, or the comma splits it into two columns.";
        else if (/^\["|^"id,hive/.test(got[i])) hint = " The body is JSON. A CSV file is plain text: send it with res.send.";
        else if (i === 0 && /;/.test(got[i])) hint = " The values stand between commas, not between semicolons.";
        else if (/,Tapola, "Lakeside",/.test(got[i])) hint = " The name of this apiary has a comma and double quotes in it. The rule holds for every value, and not only for the hive's name.";
        else if (/, /.test(got[i].replace(/"(?:[^"]|"")*"/g, ""))) hint = " Between two values stands the comma alone, without a space.";
        else if (i === 1 && /^3,/.test(got[i])) hint = " Harvests 2 and 3 are of the same day, and then the smaller id comes first: ORDER BY takes both columns.";
        else if (/TL-01 "north"/.test(got[i])) hint = ' A double quote inside a value is doubled, and the value stands in double quotes: "TL-01 ""north""".';
        else if (/00:00:00/.test(got[i])) hint = " The date came as a JavaScript Date. Ask Postgres for text: harvested_on::text.";
        else if (/\\"/.test(got[i])) hint = " A backslash in front of a double quote is the way of JSON and of JavaScript. In a CSV the double quote is doubled.";
        else if (i === 4 && /^4,BO-02$/.test(got[i])) hint = " The name of this hive has a line break in it. A value with a line break stands in double quotes, or the row ends in the middle.";
        fail(`Line ${i + 1} of the CSV is not what a spreadsheet expects (oldest first, then by id).${hint}`, want[i], got[i] ?? "missing");
      }
    }
    if (got.length > want.length) fail("The check recorded four harvests, so the file has a header and four lines.", want.length, got.length);
    const outside = res.text.replace(/"(?:[^"]|"")*"/g, '""');
    if (/[^\r]\n/.test(outside) || !outside.includes("\r\n")) fail("The lines should end with \\r\\n, the two characters RFC 4180 asks for: join them with \"\\r\\n\".", "...,kg\\r\\n", "...,kg\\n");
    await sql("DELETE FROM harvests");
    const none = await call(app, "GET", "/harvests/export.csv");
    if (none.status !== 200 || none.text.trim() !== "id,hive,apiary,date,kg") {
      fail(`At the start of a season there are no harvests yet. The file then has its first line, with the names of the columns, and nothing more.${none.status === 500 ? because(none) : ""}`, "200 id,hive,apiary,date,kg", `${none.status} ${none.text.trim() || "nothing"}`);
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
/** An error text that a task gives word for word. Capitals and a full stop at the end do not matter. */
function expectSays(res, text, what, before = text) { // before: the words that an older version of the lesson asked for
  const plain = (s) => String(s ?? "").trim().toLowerCase().replace(/\.$/, "");
  if (![text, before].map(plain).includes(plain(res.body?.error))) fail(`${what} should say {"error":"${text}"}.`, `{"error":"${text}"}`, res.text || "an empty body");
}

// For workspaces from before auth/passwords.js had it: the same hash as in the starter.
const DUMMY_HASH = "scrypt$05710507ed5c72edbb1d46afa19d19a6$abbe036ed5111db706d66364eb2e816b4bb9a8457606db2f90c55265265c9087";
/** Counts the scrypt hashes that code loaded from now on computes. Gives back a function that reads the counter. */
function countHashes(names = ["scrypt", "scryptSync"]) {
  const crypto = require("node:crypto");
  let n = 0;
  for (const name of names) {
    const real = crypto[name].real || crypto[name];
    crypto[name] = Object.assign(function (...args) { n += 1; return real.apply(this, args); }, { real });
  }
  return () => n;
}

PASS.login_token = "POST /login checks the password against its scrypt hash and hands out a signed token; a wrong email and a wrong password get the same answer, after the same work.";
PASS.require_role = "401 when we do not know who you are, 403 when we do and you may not: anyone reads, keepers add, only admins delete.";
PASS.own_hive = "Another number in the address opens nothing any more: a keeper changes only what stands in their own apiaries, an admin everything, and every other answer is as it was.";
chapter("auth", "15-auth", {
  async login_token(f) {
    await freshDb();
    const hashes = countHashes(); // before the app loads: auth/passwords.js takes crypto.scrypt when it is loaded
    const app = await loadApp(f);
    const wrong = await call(app, "POST", "/login", { email: "ravi@hivelog.example", password: "wrong" });
    if (wrong.status === 404 && (await call(app, "POST", "/login/login", { email: "ravi@hivelog.example", password: "wrong" })).status !== 404) {
      fail("Your route answers at /login/login. app.js puts /login in front of every path in this file, so write only what comes after it: a slash.", "/login", "/login/login");
    }
    if (wrong.status === 404) fail("There is no POST route on the login router yet.", 401, 404);
    if (wrong.status === 200) {
      const waits = /await\s+verifyPassword\(|verifyPassword\([^;]*\)\s*\.then/.test(codeOf(f, "routes/login.js"));
      fail("POST /login gave a token for a wrong password. " + (waits ? "What verifyPassword says has to decide: refuse when there is no keeper with the email, or when the password does not fit."
        : "verifyPassword gives back a promise: without await in front of it you test the promise, and a promise always counts as true."), 401, 200);
    }
    expectStatus(wrong, 401, "POST /login with a wrong password");
    const before = hashes();
    if (before === 0) {
      fail("POST /login for Ravi refused the wrong password, but nothing was hashed, so the right one would be refused too. verifyPassword takes the typed password first and the stored hash second, and gives up at once " +
        "when the second is no hash. The stored one stands in the column password_hash, in the first of the rows.", "one scrypt hash", "none");
    }
    const nobody = await call(app, "POST", "/login", { email: "nobody@hivelog.example", password: "wrong" });
    expectStatus(nobody, 401, "POST /login with an email nobody has");
    if (hashes() === before) {
      const has = /DUMMY_HASH/.test(fs.readFileSync(path.join(W, f, "auth/passwords.js"), "utf8"));
      fail("An email nobody has is refused without hashing anything, so its 401 comes much sooner than the one for a wrong password, and a stopwatch tells which emails exist. Verify the password in both cases, " +
        (has ? "with DUMMY_HASH from auth/passwords.js when there is no keeper." : `with a hash that belongs to nobody. Add it to auth/passwords.js and export it: const DUMMY_HASH = "${DUMMY_HASH}";`));
    }
    if (!same(wrong.body, nobody.body)) fail("A wrong email and a wrong password must get the same answer, or attackers can find out which emails exist.", wrong.text, nobody.text);
    expectSays(wrong, "wrong email or password", "The 401");
    for (const [body, what] of [[{ email: 42 }, "with a number as the email and no password"], [{}, "with an empty object"]]) {
      const bad = await call(app, "POST", "/login", body);
      expectStatus(bad, 400, `POST /login ${what}`);
      expectSays(bad, "send an email and a password", "The 400");
    }
    const ok = await call(app, "POST", "/login", { email: "Ravi@hivelog.example", password: "waggle-dance-7" });
    if (ok.status === 401 && (await call(app, "POST", "/login", { email: "ravi@hivelog.example", password: "waggle-dance-7" })).status === 200) {
      fail('Ravi can sign in with "ravi@hivelog.example", and not with "Ravi@hivelog.example". LoginInput has made the email lowercase already: take it from parsed.data, and not from req.body.', 200, 401);
    }
    if (ok.status === 401) fail("POST /login refused Ravi with his own password. What does the condition of your 401 say? It should be true only when there is no keeper, or when verifyPassword said no.", 200, 401);
    expectStatus(ok, 200, "POST /login for Ravi with his password (email with a capital R)");
    if (/scrypt\$/.test(ok.text)) fail("The answer of POST /login carries the stored password hash to the client. It should have the token, and nothing from the table.", '{"token":"..."}', ok.text);
    const { verify } = await loadApp(f, "auth/tokens.js", { wantFunction: false });
    /** What the token of this answer says, or a sentence about what is wrong with it. */
    const claimsOf = (res, sub, role, who) => {
      if (typeof res.body?.token !== "string") fail('The answer should be an object with the token in it: {"token":"..."}.' + (typeof res.body === "string" ? " Yours is the token alone." : typeof res.body?.token === "object" ? " Yours has the claims themselves there: sign(...) makes the token out of them." : ""), '{"token":"eyJ..."}', res.text);
      const claims = verify(res.body.token);
      if (!claims) fail("verify in auth/tokens.js does not accept the token: only sign, from the same file, makes one that Hivelog believes.", "a signed token", res.body.token);
      if (claims.sub !== sub) fail(`The token for ${who} should name the keeper by number, in sub, and ${who} is keeper ${sub}.` + ("sub" in claims ? "" : " Yours has no sub."), `"sub":${sub}`, JSON.stringify(claims));
      if (claims.role !== role) fail(`The token for ${who} should hold the role from the table, and that is ${role}.` + ("role" in claims ? "" : " Yours has none: is the column in your SELECT?"), `"role":"${role}"`, JSON.stringify(claims));
    };
    claimsOf(ok, 2, "keeper", "Ravi");
    const asha = await call(app, "POST", "/login", { email: "asha@hivelog.example", password: "honeycomb-42" });
    expectStatus(asha, 200, "POST /login for Asha with her password");
    claimsOf(asha, 1, "admin", "Asha");
    const quote = await call(app, "POST", "/login", { email: "x' or role = 'admin", password: "honeycomb-42" });
    if (![400, 401].includes(quote.status)) { // 400: a stricter schema has refused it before the query
      fail(`The check sent the email  x' or role = 'admin  and got ${quote.status}: the text of a stranger became a part of your SQL${quote.status === 200 ? ", and let them in as Asha" : ""}. Put $1 into the query, and the email into the list behind it (chapter 11).`, 401, quote.status);
    }
  },
  async require_role(f) {
    await freshDb();
    const app = await loadApp(f);
    const hive = { name: "MR-04", apiaryId: 1 };
    const anon = await call(app, "POST", "/hives", hive);
    if (anon.status === 201) fail("POST /hives worked without signing in. requireAuth must answer 401 when there is no valid token.", 401, 201);
    if (anon.status === 500) fail('POST /hives with no token answered 500: requireAuth stopped with an error. When a client sends no Authorization header, req.get("authorization") is undefined, and undefined has no split. Use an empty text instead.' + because(anon), 401, 500);
    expectStatus(anon, 401, "POST /hives with no token");
    if (typeof anon.body?.error !== "string") fail('The 401 should say why, as JSON: {"error":"sign in first"}.', '{"error":"sign in first"}', anon.text || "an empty body");
    expectSays(anon, "sign in first", "The 401");
    if (!/^bearer\b/i.test(anon.headers["www-authenticate"] ?? "")) fail("A 401 should say how to sign in: the header WWW-Authenticate: Bearer.", "Bearer", anon.headers["www-authenticate"] ?? "missing");
    const keeper = { Authorization: `Bearer ${tokenFor({ sub: 2, role: "keeper", exp: later() })}` };
    const admin = { Authorization: `Bearer ${tokenFor({ sub: 1, role: "admin", exp: later() })}` };
    // The two functions by themselves, on a small app of the check: what do they leave in req.keeper, and is any role possible?
    const { requireAuth, requireRole } = require(path.join(W, f, "auth/middleware.js"));
    const probe = require("express")();
    probe.get("/who", requireAuth, (req, res) => res.json(req.keeper ?? null));
    probe.get("/keepers-only", requireAuth, (req, res, next) => requireRole("keeper")(req, res, next), (req, res) => res.json("in"));
    const who = await call(probe, "GET", "/who", undefined, keeper);
    if (who.status === 401) fail("Ravi's token is good, and requireAuth refused it. verify wants the token alone: the part behind the word Bearer and the space.", 200, 401);
    expectStatus(who, 200, "A request with Ravi's token");
    if (who.body?.id !== 2 || who.body?.role !== "keeper") {
      fail("requireAuth lets Ravi go on, and the routes behind it should find him in req.keeper, as an object with id and role." +
        (who.body === null ? " There is no req.keeper." : who.body?.sub ? " In the claims his id is called sub; here it is called id." : ""), '{"id":2,"role":"keeper"}', show(who.body));
    }
    const made = await call(app, "POST", "/hives", hive, keeper);
    expectStatus(made, 201, "POST /hives as Ravi, a keeper");
    const stranger = await call(app, "POST", "/apiaries", { name: "Hiker was here", village: "Nowhere" });
    if (stranger.status === 201) {
      const asks = /\.post\(\s*["'`]\/["'`]\s*,\s*requireAuth\b/.test(codeOf(f, "routes/apiaries.js"));
      fail("POST /apiaries still adds an apiary for a stranger." + (asks
        ? ""
        : ' Its route does not ask for requireAuth. Do in routes/apiaries.js what routes/hives.js does: import it with  const { requireAuth } = require("../auth/middleware");  and write  router.post("/", requireAuth, async (req, res) => {'), 401, 201);
    }
    expectStatus(stranger, 401, "POST /apiaries with no token");
    const small = await call(app, "POST", "/apiaries", { name: "Wai Riverbank", village: "Wai" }, { Authorization: keeper.Authorization.replace("Bearer", "bearer") });
    if (small.status === 401) fail('A token sent as "Authorization: bearer <token>", in small letters, got 401. HTTP does not care about capitals in that word: compare it in one case, for example with toLowerCase().', 201, 401);
    expectStatus(small, 201, "POST /apiaries as Ravi, a keeper");
    const basic = await call(app, "POST", "/hives", { name: "MR-05", apiaryId: 1 }, { Authorization: keeper.Authorization.replace("Bearer", "Basic") });
    expectStatus(basic, 401, 'POST /hives with "Authorization: Basic ..." instead of Bearer');
    const forged = { Authorization: `Bearer ${tokenFor({ sub: 2, role: "admin", exp: later() }, "not-the-secret")}` };
    const f1 = await call(app, "DELETE", `/hives/${made.body?.id}`, undefined, forged);
    expectStatus(f1, 401, "DELETE with a token signed with the wrong secret");
    const expired = { Authorization: `Bearer ${tokenFor({ sub: 1, role: "admin", exp: 1000 })}` };
    const e1 = await call(app, "DELETE", `/hives/${made.body?.id}`, undefined, expired);
    expectStatus(e1, 401, "DELETE with an admin token that expired long ago");
    const asKeeper = await call(app, "DELETE", `/hives/${made.body?.id}`, undefined, keeper);
    if (asKeeper.status === 204) fail("Ravi, a keeper, has deleted a hive. requireRole(\"admin\") lets only an admin go on: everybody whose role is another one gets 403.", 403, 204);
    if (asKeeper.status === 401) fail("Ravi got 401 for DELETE /hives/:id. That says: we do not know who you are. Hivelog does know him, and the answer is still no: that is 403.", 403, 401);
    expectStatus(asKeeper, 403, "DELETE /hives/:id as a keeper (only admins may delete)");
    expectSays(asKeeper, "this needs the role admin", "The 403", "only an admin may do this");
    const own = await call(app, "DELETE", `/hives/${made.body?.id}`, { role: "admin" }, keeper);
    if (own.status !== 403) fail('Ravi sent {"role":"admin"} along, and Hivelog believed him. The role comes from the signed token, never from what a client writes.', 403, own.status);
    await new Promise((r) => setTimeout(r, 60)); // time for code that goes on after its answer
    if ((await call(app, "GET", `/hives/${made.body?.id}`)).status !== 200) {
      fail("Ravi got his 403, and the hive is gone all the same: after the answer the code went on to next(), and so to the route. A refusal ends the function, with return in front of it.", "the hive is still there", "deleted");
    }
    const other = await call(probe, "GET", "/keepers-only", undefined, admin);
    if (other.status === 403) expectSays(other, "this needs the role keeper", 'The 403 of requireRole("keeper"), when an admin calls,', "only an keeper may do this");
    const fits = await call(probe, "GET", "/keepers-only", undefined, keeper);
    if (other.status !== 403 || fits.status !== 200) {
      fail(`requireRole("keeper") should let a keeper go on and refuse an admin, and it answered ${fits.status} and ${other.status}. The role to look for is the one in the brackets, role, and not always admin.`, "200 and 403", `${fits.status} and ${other.status}`);
    }
    const asAdmin = await call(app, "DELETE", `/hives/${made.body?.id}`, undefined, admin);
    expectStatus(asAdmin, 204, "DELETE /hives/:id as Asha, an admin");
    const open = await call(app, "GET", "/hives/3");
    expectStatus(open, 200, "GET /hives/3 without a token (reading stays open)");
  },
  async own_hive(f) {
    await freshDb();
    const app = await loadApp(f);
    const as = (sub, role) => ({ Authorization: `Bearer ${tokenFor({ sub, role, exp: later() })}` });
    const ravi = as(2, "keeper"), meera = as(3, "keeper"), asha = as(1, "admin");
    // Without requireAuth from the task before, nobody knows who is calling.
    const { requireAuth } = require(path.join(W, f, "auth/middleware.js"));
    const probe = require("express")();
    probe.get("/who", requireAuth, (req, res) => res.json(req.keeper ?? null));
    if ((await call(probe, "GET", "/who", undefined, ravi)).body?.id !== 2) {
      fail("This task needs requireAuth from the task before: it has to put the caller into req.keeper. Finish that one first, and then come back.");
    }
    // Workspaces from before chapter 10 had PUT and PATCH: their chapter 15 has only the two POST routes to close.
    const old = !/HivePatch/.test(codeOf(f, "schemas.js"));
    if (old) tidy = " (The files of your chapter are older than PUT and PATCH, so Check has looked at the two POST routes only.)";

    /** Everything that a refused request must not touch. */
    const records = async () => JSON.stringify([(await sql("SELECT * FROM hives ORDER BY id")).rows, (await sql("SELECT * FROM harvests ORDER BY id")).rows]);
    const theirs = "this belongs to another keeper's apiary";
    /** One request that the rule has to refuse, and nothing in the database may change. */
    const refused = async (who, token, whose, method, url, body, hint = "") => {
      const before = await records();
      const res = await call(app, method, url, body, token);
      const what = `${method} ${url}${/POST/.test(method) ? ` with ${JSON.stringify(body)}` : ""} as ${who}`;
      if (res.status < 300) fail(`${what} answered ${res.status}, and ${whose}.${hint}`, 403, res.status);
      if (res.status === 401) fail(`${what} answered 401. That says: we do not know who you are. Hivelog does know ${who}, and the answer is still no: that is 403.`, 403, 401);
      if (res.status === 500) {
        const noCaller = /reading '(role|id)'/.test(res.printed ?? "") ? " requireAuth puts the caller into req.keeper, so in the route it has to stand in front of your rule." : "";
        fail(`${what} answered 500: the rule stopped with an error.${because(res)}${noCaller}`, 403, 500);
      }
      expectStatus(res, 403, `${what} (${whose})`);
      expectSays(res, theirs, "The 403");
      await new Promise((r) => setTimeout(r, 60)); // time for code that goes on after its answer
      if ((await records()) !== before) {
        fail(`${who} got the 403 for ${method} ${url}, and the records have changed all the same: after the answer the code went on to the route. A refusal ends the function, with return in front of it.`, "nothing has changed", "the database has changed");
      }
    };
    /** One request that has nothing to do with the rule, or that the rule has to let through. */
    const answers = async (want, who, token, method, url, body, why) => {
      const res = await call(app, method, url, body, token);
      const what = `${method} ${url}${body && /POST/.test(method) ? ` with ${JSON.stringify(body)}` : ""} as ${who}`;
      if (res.status !== want) {
        const hint = res.status === 500 ? because(res) : res.status === 404 && want !== 404 ? whose404(res) : "";
        fail(`${what} should answer ${want}, and it answered ${res.status}. ${why}${hint}`, want, res.status);
      }
      return res;
    };

    const own1 = "Hive 2 stands in apiary 1, and that one is Ravi's own.", own4 = "Hive 4 stands in apiary 2, and that one is Ravi's own.";
    const notHis = "hive 6 stands in apiary 3, which Meera looks after";
    if (!old) {
      await refused("Ravi", ravi, notHis, "PATCH", "/hives/6", { status: "queenless" });
      await answers(200, "Ravi", ravi, "PATCH", "/hives/2", { status: "weak" }, own1);
      await refused("Ravi", ravi, notHis, "PUT", "/hives/6", { name: "TL-01", species: "Apis cerana", frames: 0, status: "weak" }, " PATCH asks whose hive it is, and PUT changes the same hive.");
      await answers(200, "Ravi", ravi, "PUT", "/hives/4", { name: "BO-01", species: "Apis mellifera", frames: 9, status: "strong" }, own4);
      await refused("Ravi", ravi, `${notHis}. The number of an apiary that a client writes into the body proves nothing`, "PATCH", "/hives/6", { status: "weak", apiaryId: 1 });
    }
    await refused("Ravi", ravi, "apiary 3 is Meera's", "POST", "/hives", { name: "TL-09", apiaryId: 3 });
    await answers(201, "Ravi", ravi, "POST", "/hives", { name: "MR-09", apiaryId: 1 }, "Apiary 1 is his own.");
    await refused("Ravi", ravi, notHis, "POST", "/harvests", { hiveId: 6, date: "2026-12-01", kg: 4.5 });
    await answers(201, "Ravi", ravi, "POST", "/harvests", { hiveId: 4, date: "2026-12-01", kg: 4.5 }, own4);
    await refused("Meera", meera, "apiary 1 is Ravi's", "POST", "/hives", { name: "MR-10", apiaryId: 1 });
    await answers(201, "Meera", meera, "POST", "/harvests", { hiveId: 6, date: "2026-12-01", kg: 2 }, "Hive 6 stands in apiary 3, and that one is Meera's own.");
    if (!old) await answers(200, "Meera", meera, "PATCH", "/hives/6", { frames: 8 }, "Hive 6 stands in apiary 3, and that one is Meera's own.");
    const admin = "Asha is an admin, and an admin may change everything.";
    await answers(201, "Asha", asha, "POST", "/hives", { name: "TL-08", apiaryId: 3 }, admin);
    await answers(201, "Asha", asha, "POST", "/harvests", { hiveId: 1, date: "2026-12-02", kg: 3 }, admin);
    if (!old) await answers(200, "Asha", asha, "PATCH", "/hives/7", { status: "strong" }, admin);

    // What was right before stays right.
    const gone = "There is no such hive, so it belongs to nobody, and the route has its own answer for that.";
    const odd = "The rule must not stumble over a value that makes no sense: the route has its own answer for that.";
    const stranger = "A stranger is still asked to sign in first: the rule comes after requireAuth.";
    if (!old) {
      await answers(401, "a stranger", {}, "PATCH", "/hives/6", { status: "weak" }, stranger);
      await answers(404, "Ravi", ravi, "PATCH", "/hives/999", { status: "weak" }, gone);
      await answers(404, "Ravi", ravi, "PATCH", "/hives/abc", { status: "weak" }, odd);
      await answers(404, "Ravi", ravi, "PATCH", "/hives/99999999999", { status: "weak" }, odd + " (Postgres's integer ends at 2147483647, and idFrom knows that.)");
      await answers(400, "Ravi", ravi, "PATCH", "/hives/2", { status: "sleepy" }, "It is his own hive, and the body does not fit.");
    }
    await answers(401, "a stranger", {}, "POST", "/harvests", { hiveId: 6, date: "2026-12-01", kg: 4.5 }, stranger);
    await answers(404, "Ravi", ravi, "POST", "/harvests", { hiveId: 999, date: "2026-12-01", kg: 4.5 }, gone);
    await answers(400, "Ravi", ravi, "POST", "/harvests", { date: "2026-12-01", kg: 4.5 }, "The body has no hiveId. " + odd);
    await answers(400, "Ravi", ravi, "POST", "/hives", { name: "MR-11", apiaryId: "three" }, odd);
    await answers(400, "Ravi", ravi, "POST", "/hives", { name: "MR-11" }, "The body has no apiaryId. " + odd);
    await answers(400, "Ravi", ravi, "POST", "/hives", { name: "MR-11", apiaryId: 99 }, "There is no apiary 99, so it belongs to nobody, and the route has its own answer for that.");
    await answers(200, "a stranger", {}, "GET", "/hives/6", undefined, "Reading stays open for everybody.");
    await answers(403, "Ravi", ravi, "DELETE", "/hives/2", undefined, "Hives are still deleted by an admin only, also a keeper's own.");
    if (!old) {
      const mine = await answers(201, "Ravi", ravi, "POST", "/apiaries", { name: "Kas Plateau", village: "Kas" }, "Every keeper may add an apiary.");
      await answers(201, "Ravi", ravi, "POST", "/hives", { name: "KP-01", apiaryId: mine.body?.id }, "Ravi has just added this apiary, so he looks after it (keeper_id says so).");
    }

    // Both at the same moment, twenty requests: what the rule knows about one caller must not reach the other.
    const [m, u, b] = old ? ["POST", "/harvests", { hiveId: 6, date: "2026-12-03", kg: 1 }] : ["PATCH", "/hives/6", { frames: 6 }];
    const many = await Promise.all(Array.from({ length: 20 }, (_, i) => call(app, m, u, b, i % 2 ? ravi : meera)));
    const mixed = many.findIndex((r, i) => (i % 2 ? r.status !== 403 : r.status >= 300));
    if (mixed >= 0) {
      fail(`When Ravi and Meera send ${m} ${u} at the same moment, ${mixed % 2 ? "Ravi" : "Meera"} got ${many[mixed].status}. One after the other, the answers were right: does something outside of the function remember who called, or whose it was?`, mixed % 2 ? 403 : old ? 201 : 200, many[mixed].status);
    }

    // Tomorrow Meera is on holiday, and Ravi looks after her apiary.
    await sql("UPDATE apiaries SET keeper_id = 2 WHERE id = 3");
    const now = "Apiary 3 has just got a new keeper, Ravi: the table apiaries decides at every request, and not what the code knew earlier.";
    await answers(201, "Ravi", ravi, "POST", "/harvests", { hiveId: 7, date: "2026-12-04", kg: 2 }, now);
    await refused("Meera", meera, "apiary 3 has just got a new keeper, Ravi", "POST", "/hives", { name: "TL-10", apiaryId: 3 }, " The table apiaries decides at every request, and not what the code knew earlier.");
  },
});

// ---------- chapter 16: security headers, CORS and rate limits ----------
PASS.helmet_cors = "helmet's safety headers on every response, no X-Powered-By, CORS for the office site only, and a dashboard whose script lives in its own file.";
PASS.rate_limit = "Five tries from one address, then 429 for fifteen minutes, with RateLimit headers that say so: one computer gets 480 guesses a day instead of millions.";
chapter("security", "16-security", {
  async helmet_cors(f) {
    await freshDb();
    const app = await loadApp(f);
    const res = await call(app, "GET", "/hives/3");
    expectStatus(res, 200, "GET /hives/3");
    const there = /\bhelmet\(/.test(codeOf(f, "app.js"));
    if (res.headers["x-powered-by"]) {
      fail("Responses still say X-Powered-By: Express. " + (there ? "helmet() is in app.js, and it only works for what comes after it: it has to stand in front of the routes." : "helmet() removes it."), "no X-Powered-By", res.headers["x-powered-by"]);
    }
    if (!res.headers["content-security-policy"] && res.headers["x-content-type-options"] === "nosniff") {
      fail("helmet is at work, and its strongest header, the Content-Security-Policy, is switched off. Leave it on: it is what stops a script that an attacker smuggles into a page.", "Content-Security-Policy", "missing");
    }
    if (!res.headers["content-security-policy"] || res.headers["x-content-type-options"] !== "nosniff") fail("The safety headers are missing. helmet() makes a middleware that adds them, and it belongs in front of everything that answers.", "Content-Security-Policy, X-Content-Type-Options: nosniff, ...", "missing");
    const office = await call(app, "GET", "/hives/3", undefined, { Origin: "https://office.hivelog.example" });
    if (office.headers["access-control-allow-origin"] === "*") fail("Every site is allowed (Access-Control-Allow-Origin: *): cors() with no options does that. Give it the one origin.", "https://office.hivelog.example", "*");
    if (office.headers["access-control-allow-origin"] !== "https://office.hivelog.example") {
      const named = office.headers["access-control-allow-origin"];
      fail("Pages of the office site should be allowed to read Hivelog. " + (named ? `Your answer names ${named}, and a browser compares the two letter by letter: the origin is the scheme and the host, https://office.hivelog.example, with no slash at the end.`
        : "The answer does not name any site: a middleware of the package cors, in front of the routes, adds the header."), "Access-Control-Allow-Origin: https://office.hivelog.example", named ?? "missing");
    }
    const evil = await call(app, "GET", "/hives/3", undefined, { Origin: "https://evil.example" });
    const allow = evil.headers["access-control-allow-origin"];
    if (allow === "*" || allow === "https://evil.example") {
      fail("Another site must not be allowed. " + (allow === "*" ? "cors() with no options allows every site (*): give it the one origin." : "Hivelog repeats the name of whichever site asks, so every site is let in: give cors the one origin, as a text."), "only https://office.hivelog.example", allow);
    }
    const home = await call(app, "GET", "/");
    if (!home.headers["content-security-policy"]) {
      fail("GET /hives/3 has helmet's headers, and GET / (the dashboard, the page that needs them most) does not: express.static sends the files before helmet gets its turn. Move app.use(helmet()) above it.", "Content-Security-Policy on GET /", "missing");
    }
    const inline = /<script(?![^>]*\ssrc\s*=)[^>]*>\s*[^<\s]/i.test(home.text), loads = /<script[^>]*\ssrc\s*=\s*["']?(\.?\/)?dashboard\.js/i.test(home.text);
    const scripts = /script-src ([^;]*)/.exec(home.headers["content-security-policy"])?.[1] ?? "";
    if (inline && /'unsafe-inline'/.test(scripts)) {
      fail("Your Content-Security-Policy allows code inside the page again ('unsafe-inline'), so a script that an attacker smuggles in runs as well. Leave helmet's policy as it is, and move the dashboard's code to public/dashboard.js.", "script-src 'self'", `script-src ${scripts}`);
    }
    if (inline && !loads) {
      fail("public/index.html still has its code inside <script>...</script>. helmet's Content-Security-Policy makes browsers refuse that, so the dashboard stays empty: move it to public/dashboard.js.", '<script src="dashboard.js"></script>', "an inline script");
    }
    if (inline) tidy = " One thing to tidy up: the old code still stands between the script tags of public/index.html. Browsers refuse it now, and dashboard.js does its work: take it out.";
    if (!loads) {
      const odd = home.text.match(/<script[^>]*\ssrc\s*=\s*["']?([^"'\s>]+)/i)?.[1];
      fail("public/index.html does not load public/dashboard.js, so nothing fills the table. " + (/^\/?public\//.test(odd ?? "") ? "express.static sends the files of public/ without the word public in their address: the page and dashboard.js lie next to each other."
        : odd ? `Its script tag asks for ${odd}.` : "Put a script tag with a src where the code was, as the page with the map has one."), "a script tag that loads dashboard.js", odd ? `src="${odd}"` : "no script tag with a src");
    }
    const js = await call(app, "GET", "/dashboard.js");
    if (js.status === 404) fail("GET /dashboard.js answers 404: there is no such file in the folder public." + (fs.existsSync(path.join(W, f, "dashboard.js")) ? " It lies next to app.js, and express.static sends only what is in public/." : ""), "public/dashboard.js", "404");
    expectStatus(js, 200, "GET /dashboard.js");
    if (/<\/?script/i.test(js.text)) fail("public/dashboard.js still has a <script> tag in it. The tags belong to the page; the file holds only the code that stood between them.", "only JavaScript", js.text.trim().slice(0, 60));
    if (!/fetch\(/.test(js.text)) fail("public/dashboard.js should hold the dashboard's code (the fetch of hives).", "the fetch(...) code", js.text.slice(0, 60));
    try {
      if (!/^\s*(import|export)\b/m.test(js.text)) new (require("node:vm").Script)(`(async () => {${js.text}\n})`); // only read, never run
    } catch (e) {
      fail(`A browser cannot read public/dashboard.js: ${dot(wordsOf(e))} Is a part of the code missing? The file holds everything that stood between the two script tags.`, "the whole code", js.text.trim().split("\n").at(-1).slice(0, 80));
    }
  },
  async rate_limit(f) {
    await freshDb();
    const app = await loadApp(f);
    if (/\.(use|post)\([^)]*\brateLimit\s*[,)]/.test(codeOf(f, "app.js"))) {
      fail("rateLimit itself stands where the middleware belongs. It is the function that makes one: call it with its settings, and put what it gives back in front of the router.", "the limiter that rateLimit(...) made", "rateLimit");
    }
    const codes = [];
    const who = ["ravi", "asha", "meera", "ravi", "nobody", "ravi"]; // one address tries several accounts
    for (let i = 0; i < 6; i++) {
      const r = await call(app, "POST", "/login", { email: `${who[i]}@hivelog.example`, password: `guess${i}` });
      codes.push(r.status);
      if (i === 5) {
        if (r.status !== 429) {
          const old = /app\.use\(\s*["'`]\/login["'`]\s*,\s*loginRouter\s*\)/.test(codeOf(f, "app.js")) && /rateLimit\(/.test(codeOf(f, "app.js"));
          const code = codeOf(f, "app.js") + codeOf(f, "routes/login.js");
          fail("The sixth login attempt in 15 minutes should be refused with 429." + (old ? ' app.js still has the old line app.use("/login", loginRouter): the router answers there, before the limiter is asked.'
            : r.status !== 401 ? ` It was refused with ${r.status}. 429 is the limiter's own status: leave it as it is.`
            : /\bq=([^5]|\d\d)|^([^5]|\d\d);/.test(r.headers["ratelimit-policy"] ?? "") ? ` Your limiter is at work, and it says so in its header: ${r.headers["ratelimit-policy"].split(";").slice(0, 3).join(";")}. The number of attempts that it lets through should be 5.`
            : /keyGenerator/.test(code) ? " The six came from one address, for four different e-mails: this limit counts addresses, not accounts."
            : /rateLimit\(/.test(code) ? " The limiter has to stand in front of loginRouter, and it has to be made once, when the file is loaded: one that is made for every request always counts from zero." : ""), "401 401 401 401 401 429", codes.join(" "));
        }
        if (typeof r.body?.error !== "string") fail('The 429 should explain itself, as JSON: {"error":"too many login attempts, try again in 15 minutes"}. The setting message takes such an object.', '{"error":"too many login attempts, ..."}', r.text || "an empty body");
        expectSays(r, "too many login attempts, try again in 15 minutes", "The 429");
        if (!r.headers["ratelimit-policy"] && !r.headers.ratelimit) fail('Send the standard RateLimit headers: standardHeaders: "draft-8".', "RateLimit, RateLimit-Policy", "missing");
        const seconds = Number(/\bw=(\d+)/.exec(r.headers["ratelimit-policy"] || "")?.[1] ?? 900);
        if (seconds !== 900) {
          fail(`The window is ${seconds} second${seconds === 1 ? "" : "s"} long, and 15 minutes are 900 seconds. windowMs counts in milliseconds: minutes * 60 * 1000.`, "a window of 900 seconds (w=900)", `w=${seconds}`);
        }
      }
    }
    if (codes.slice(0, 5).some((c) => c !== 401)) fail("The first five attempts (wrong passwords) should still reach the login route and get 401.", "401 401 401 401 401", codes.slice(0, 5).join(" "));
    const other = await call(app, "GET", "/hives/3");
    if (other.status === 429) fail("GET /hives/3 got a 429 as well: the limiter stands in front of every route. Give app.use the path /login in front of it.", 200, 429);
    expectStatus(other, 200, "GET /hives/3 (the limit is for /login only)");
    const again = await loadApp(f); // a fresh Hivelog, whose limiter counts from zero
    const good = [];
    for (let i = 0; i < 6; i++) good.push((await call(again, "POST", "/login", { email: "ravi@hivelog.example", password: "waggle-dance-7" })).status);
    if (good.join(" ") !== "200 200 200 200 200 429") {
      fail("Six logins with the right password, one after the other: five of them get a token, and the sixth gets 429. The limit counts attempts, right or wrong.", "200 200 200 200 200 429", good.join(" "));
    }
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
      ["the 404 for a missing hive says something else than hive not found", "routes/hives.js",
        '  if (!hive) {\n    return res.status(404).json({ error: "hive not found" });\n  }', '  if (!hive) {\n    return res.status(404).json({ error: "nothing here" });\n  }'],
      ["GET /hives/3 comes back with the wrong status", "routes/hives.js", "  res.json(hive);\n", '  res.json({ ...hive, status: "new" });\n'],
      ["GET /hives/3 comes back with the name of another hive", "routes/hives.js", "  res.json(hive);\n", '  res.json({ ...hive, name: "MR-01" });\n'],
      ["?status=weak gives the right hives in another order", "repos/hives.js", " ORDER BY id`", " ORDER BY id DESC`"],
      ["?status=weak loses the last of its hives", "repos/hives.js", "  return rows;", "  return rows.length > 1 ? rows.slice(0, -1) : rows;"],
    ],
  },
  test_errors: {
    file: "auth.test.js",
    bugs: [
      ["a new hive answers 200 instead of 201", "routes/hives.js", "res.status(201).location(", "res.status(200).location("],
      ["a keeper may delete hives (requireRole lets everyone through)", "auth/middleware.js", "if (req.keeper?.role !== role) {", "if (false) {"],
      ["a keeper who may not delete gets 401 instead of 403", "auth/middleware.js", "return res.status(403).json({ error: `this needs the role", "return res.status(401).json({ error: `this needs the role"],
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

/** The first line of a test file that is a statement of its own, outside every test. */
function looseLine(dir, file) {
  const lines = codeOf(path.relative(W, dir), file).split("\n");
  const i = lines.findIndex((l) => /^\S/.test(l) && !/^(test|it|describe|suite|before|after|beforeEach|afterEach|const|let|var|function|async function|require|module|import|["'`})\]])/.test(l));
  return i < 0 ? null : { line: i + 1, code: oneLine(lines[i], 80) };
}

/** Why tests cannot turn red although they look right: the first line that proves nothing, in words. */
function provesNothing(dir, file, out) {
  const lines = codeOf(path.relative(W, dir), file).split("\n");
  const at = (r) => lines.findIndex((l) => r.test(l)) + 1;
  const two = at(/\bassert(\.ok)?\(\s*[\w.\[\]]+\s*,\s*(\d|\{|\[|[\w.]+\))/);
  if (two) return ` Line ${two} of ${file} calls assert with two values. It looks only at the first one, and the second is the message for a red test: assert.equal compares the two.`;
  const one = at(/\bassert(\.\w+)?\(.*[\w\])]\s=\s[^=>]/);
  if (one) return ` Line ${one} of ${file} has one = inside an assert. That writes the value and compares nothing.`;
  const thrown = at(/^\s*[\w.()[\]"'`/]+ [!=]==? [^;=]+;\s*$/);
  if (thrown) return ` Line ${thrown} of ${file} compares two things, and nobody looks at the result: give both to assert.equal.`;
  if (/ℹ (skipped|todo) [1-9]/.test(out)) return " One of your tests is skipped, and a skipped test proves nothing.";
  if (/\btry\s*\{[^}]*\bassert\b/.test(lines.join("\n"))) return " One of your asserts stands in a try block, and its catch takes the failure away. A test is red only when the error gets out.";
  return "";
}

function testerTask(task) {
  return async (f) => {
    const { file, bugs } = BUGS[task];
    const mine = path.join(W, f, "test", file);
    if (!fs.existsSync(mine)) fail(`${f}/test/${file} is missing. Press Reset lab to get it back.`);
    const src = fs.readFileSync(mine, "utf8");
    const count = (src.match(/\b(test|it)\(/g) || []).length;
    await freshDb();
    const os = require("node:os");
    const base = fs.mkdtempSync(path.join(os.tmpdir(), "t17-"));
    const prepare = (bug) => {
      const dir = fs.mkdtempSync(path.join(base, "run-"));
      fs.cpSync(path.join(__dirname, BUGS[task].ref || "ref17"), dir, { recursive: true });
      fs.copyFileSync(mine, path.join(dir, "test", file));
      if (!/ownership/.test(codeOf(f, "routes/hives.js"))) {
        // A workspace from before chapter 15 asked whose hive it is: there every keeper may change every hive.
        for (const r of ["routes/hives.js", "routes/harvests.js"]) {
          const text = fs.readFileSync(path.join(dir, r), "utf8");
          fs.writeFileSync(path.join(dir, r), text.replace(/ own(?:Hive|Apiary)\(\(req\) => [^)]+\),/g, ""));
        }
      }
      if (bug) {
        const target = path.join(dir, bug[1]);
        const text = fs.readFileSync(target, "utf8");
        if (!text.includes(bug[2])) throw new Error(`the planted bug did not apply to ${bug[1]}`);
        fs.writeFileSync(target, text.replace(bug[2], bug[3]));
      }
      return dir;
    };
    const dir = prepare(null);
    const good = runTests(dir, file);
    const ran = Number(good.out.match(/ℹ tests (\d+)/)?.[1] ?? count);
    if (!good.ok && /Cannot use a pool after calling end/.test(good.out)) {
      // The tests were over, helpers.js had closed the pool, and a request of a test was still on its way.
      const code = codeOf(path.relative(W, dir), `test/${file}`).split("\n");
      const i = code.findIndex((l) => /\brequest\(\s*\w+\s*\)|\bfetch\(/.test(l) && !/\b(await|return)\b|=>\s*\(?\s*(request|fetch)\(/.test(l));
      fail(`A test in test/${file} was over before its request had an answer, so its asserts came too late to count. A test has to wait: write await in front of the request, in an async function.${i < 0 ? "" : ` Look at line ${i + 1}: ${oneLine(code[i], 80)}`}`,
        "const res = await request(app)...", "a request without await");
    }
    if (!good.ok) {
      const lines = good.out.split("\n").map((l) => l.trim());
      const name = (lines.find((l) => l.startsWith("✖ ") && !l.startsWith("✖ failing tests")) || "").slice(2).replace(/ \([\d.]+ms\)$/, "");
      if (name === `test/${file}`) {
        // No test is red, the file is: a line outside every test stopped it.
        const late = good.out.match(/This activity created the error "([\s\S]*?)" which triggered/)?.[1]; // the runner says no line
        const at = late && placeOf(late, dir) ? null : late && looseLine(dir, `test/${file}`);
        fail(at ? `line ${at.line} of test/${file} stands outside every test, and it fails with an error that nothing catches: ${dot(oneLine(late, 170))} The line is: ${at.code} ${REPAIR}`
          : stopText(late ?? errorOf(good.out) ?? "an error", good.out, dir, "the test file"));
      }
      // The first red test by name, and why: "401 !== 201", or the error.
      const why = lines.find((l) => / !== /.test(l)) || lines.find((l) => /^(\w*Error)\b/.test(l)) || "";
      const at = placeOf(good.out, dir);
      fail(`Your tests in test/${file} fail on a correct Hivelog. Run npm test and read the first failure${name ? `: "${name.slice(0, 90)}"` : ""}${why ? ` (${why.slice(0, 140)})` : ""}${at ? `, line ${at.line}: ${at.code}` : ""}`);
    }
    if (/^✔ test\//m.test(good.out)) {
      // The file is green and shows no test: it ended before its tests could run.
      const line = codeOf(path.relative(W, dir), `test/${file}`).split("\n").findIndex((l) => /\bprocess\.exit\(/.test(l)) + 1;
      fail(line ? `line ${line} of test/${file} ends the program with process.exit() before one test has run. Remove that line: node --test ends by itself when the tests are done.`
        : `No test in test/${file} ran. Each test is a call of its own at the left edge of the file: test("what it is about", async () => { ... });`, `${count} test(s)`, "0 tests ran");
    }
    for (const bug of bugs) {
      const run = runTests(prepare(bug), file);
      if (run.ok) {
        fail(`Your ${ran} ${ran === 1 ? "test" : "tests"} in test/${file} still pass${ran === 1 ? "es" : ""} when ${bug[0]}. Add a test that this bug would break, or let one look closer.${provesNothing(dir, `test/${file}`, good.out)}`,
          "a failing test", "all passed");
      }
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
  const p = spawnSync(process.execPath, ["--require", path.join(__dirname, "exit-probe.js"), "-e", "const c = require('./config'); process.stdout.write('\\n@@config ' + JSON.stringify(c))"], { cwd: path.join(W, f), env, encoding: "utf8", timeout: 15000 });
  let value = null;
  try {
    value = JSON.parse(p.stdout.split("\n@@config ").at(-1)); // config.js may print something itself
  } catch {}
  const [err, left] = (p.stderr || "").split("\n@@exit\n"); // left: where the learner's code called process.exit
  // The line a learner would read first: "Error: Hivelog's settings are wrong: ...", not the line of code that threw it.
  const line = err.split("\n").find((l) => /^\w*Error\b/.test(l)) || err.split("\n").find((l) => /Error/.test(l)) || err.slice(0, 160);
  return { ok: p.status === 0, value, err, line, left };
}
const SECRET32 = "a-long-random-secret-for-the-check-0123456789";
/** The JSON lines the app writes to the terminal while it answers the given requests (code that uses request and app). */
function logLinesOf(f, code, extra = {}) {
  const { spawnSync } = require("node:child_process");
  const env = { PATH: process.env.PATH, NODE_PATH: process.env.NODE_PATH, PGHOST: PG.host, PGUSER: PG.user, PGPASSWORD: PG.password, PGDATABASE: "hivelog_check", ...extra };
  const script = `const request = require("supertest"); const app = require("./app"); (async () => { ${code} setTimeout(() => process.exit(0), 100); })();`;
  const p = spawnSync(process.execPath, ["-e", script], { cwd: path.join(W, f), env, encoding: "utf8", timeout: 20000 });
  return p.stdout.split("\n").flatMap((l) => { try { return [JSON.parse(l.slice(l.indexOf("{")))]; } catch { return []; } }); // something may stand in front
}

PASS.config_env = "Settings read once, checked, typed and defaulted: a wrong PORT or a missing production secret stops Hivelog at start-up with a clear message.";
PASS.request_id = "Every request has an id, in the response, in every log line and in the 500 body: a keeper can quote it and you can find the exact log line.";
chapter("config-logging", "18-config-logging", {
  async config_env(f) {
    const plain = loadConfig(f, {});
    if (plain.left && !plain.value && !/error/i.test(plain.err)) fail(exitText(plain.left, path.join(W, f)) ?? "config.js ends the program with process.exit().");
    if (!plain.ok && !/settings are wrong/.test(plain.err)) fail(stopText(errorOf(plain.err) ?? plain.line, plain.err, path.join(W, f), "the program"));
    if (!plain.ok) fail(`config.js fails with no settings at all; every setting has a default. ${plain.line}`);
    if (plain.value?.port !== 3000 || plain.value?.logLevel !== "info" || plain.value?.env !== "development") {
      const v = plain.value;
      const why = !v || typeof v !== "object" ? " config.js should export the object itself, as the file did before." : "PORT" in v || "LOG_LEVEL" in v ? " The names in the object are env, port, logLevel and secret, as the file had them before." : "";
      fail(`With nothing set: port 3000 (a number), logLevel info, env development.${why}`, '{"env":"development","port":3000,"logLevel":"info",...}', JSON.stringify(plain.value));
    }
    const port = loadConfig(f, { PORT: "8080" });
    if (port.value?.port !== 8080) fail("PORT=8080 should give the number 8080 (environment variables are text: coerce it).", 8080, port.ok ? JSON.stringify(port.value?.port) : port.line);
    if (typeof plain.value?.secret !== "string" || !plain.value.secret) fail("Without HIVELOG_SECRET, outside production, secret should be the development secret, or no token can be signed.", "the development secret", JSON.stringify(plain.value?.secret) ?? "undefined");
    const bad = loadConfig(f, { PORT: "abc" });
    if (bad.ok) fail("PORT=abc should stop Hivelog with an error, not start on port NaN.", "an error naming PORT", JSON.stringify(bad.value));
    if (!/PORT/.test(bad.err)) fail("The error should name the setting that is wrong (PORT).", "...PORT: ...", bad.line);
    if (bad.left) {
      fail("config.js ends the whole program with process.exit(). Throw an error in its place, with the same message: node stops at it as well, and a test that loads config.js can catch it. Nobody can catch an exit.", "throw new Error(...)", "process.exit()");
    }
    for (const [odd, why] of [["70000", "Ports end at 65535"], ["0", "The first port is 1"], ["80.5", "A port is a whole number"]]) {
      const p = loadConfig(f, { PORT: odd });
      if (p.ok) fail(`PORT=${odd} should be refused. ${why}: give the number its limits.`, "an error naming PORT", JSON.stringify(p.value));
    }
    const last = loadConfig(f, { PORT: "65535" });
    if (last.value?.port !== 65535) fail("PORT=65535 is the last port there is, and it is allowed: 1 to 65535, both ends included.", 65535, last.ok ? show(last.value?.port) : last.line);
    const chosen = loadConfig(f, { LOG_LEVEL: "debug", NODE_ENV: "test", HIVELOG_SECRET: SECRET32 });
    if (!chosen.ok || chosen.value?.logLevel !== "debug" || chosen.value?.env !== "test") {
      fail("LOG_LEVEL=debug NODE_ENV=test should give logLevel debug and env test: the object holds what the environment says.", '{"env":"test","logLevel":"debug",...}', chosen.ok ? JSON.stringify({ env: chosen.value?.env, logLevel: chosen.value?.logLevel }) : chosen.line);
    }
    if (chosen.value.secret !== SECRET32) fail("HIVELOG_SECRET was set, and NODE_ENV=test. The secret that is given counts everywhere; the development secret only fills in when there is none.", SECRET32, show(chosen.value.secret));
    const level = loadConfig(f, { LOG_LEVEL: "loud" });
    if (level.ok) fail("LOG_LEVEL=loud should be refused: only debug, info, warn and error.", "an error", JSON.stringify(level.value));
    const stage = loadConfig(f, { NODE_ENV: "staging" });
    if (stage.ok) fail("NODE_ENV=staging should be refused: only development, production and test.", "an error", JSON.stringify(stage.value));
    const both = loadConfig(f, { PORT: "abc", LOG_LEVEL: "loud" });
    if (!/PORT/.test(both.err) || !/LOG_LEVEL/.test(both.err)) fail("With PORT=abc and LOG_LEVEL=loud the error should name both settings, so that they can be repaired in one go: list every issue, not only the first.", "...PORT: ...; LOG_LEVEL: ...", both.line);
    if (!/settings are wrong/.test(both.err)) fail("The message should begin with \"Hivelog's settings are wrong:\", so that the reader knows at once what this is about.", "Error: Hivelog's settings are wrong: PORT: ...", both.line);
    if (!/\bPORT: +[^\s;,]/.test(both.err) || !/\bLOG_LEVEL: +[^\s;,]/.test(both.err)) {
      fail("The message should list every problem as NAME: what is wrong, so that a person can read it: the path of an issue, a colon, and its message, as the scales did.", "PORT: ...; LOG_LEVEL: ...", both.line);
    }
    const prod = loadConfig(f, { NODE_ENV: "production" });
    if (prod.ok) fail("In production, a missing HIVELOG_SECRET must stop Hivelog: tokens signed with the development secret could be forged by anyone who read the code.", "an error naming HIVELOG_SECRET", "it started");
    if (!/HIVELOG_SECRET/.test(prod.err)) fail("The production error should name HIVELOG_SECRET.", "HIVELOG_SECRET ...", prod.line);
    const short = loadConfig(f, { NODE_ENV: "production", HIVELOG_SECRET: "short" });
    if (short.ok) fail("HIVELOG_SECRET=short should be refused: a secret has at least 32 characters, or it can be guessed.", "an error naming HIVELOG_SECRET", "it started");
    const weak = loadConfig(f, { HIVELOG_SECRET: "short" });
    if (weak.ok) fail("HIVELOG_SECRET=short was accepted, because this is not production. It may be missing there, but a secret that is given has at least 32 characters everywhere.", "an error naming HIVELOG_SECRET", "it started");
    const good = loadConfig(f, { NODE_ENV: "production", HIVELOG_SECRET: SECRET32 });
    if (!good.ok || good.value?.secret !== SECRET32) fail("NODE_ENV=production with a long HIVELOG_SECRET should start, using that secret.", SECRET32, good.ok ? good.value?.secret : good.line);
  },
  async request_id(f) {
    await freshDb();
    const app = await loadApp(f);
    const uuid = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/;
    const a = await call(app, "GET", "/hives/3");
    if (!uuid.test(a.headers["x-request-id"] || "")) fail("Every response should carry X-Request-Id, a new id from crypto.randomUUID(). Set the header before next(): when the answer has gone out, it is too late.", "X-Request-Id: 3a0725a0-b86b-...", a.headers["x-request-id"] ?? "missing");
    const b = await call(app, "GET", "/hives/3");
    if (b.headers["x-request-id"] === a.headers["x-request-id"]) fail("Each request needs its own id: make it inside the middleware, per request.", "two different ids", "the same id twice");
    const kept = await call(app, "GET", "/hives/3", undefined, { "X-Request-Id": "phone-7f3a-2026" });
    if (kept.headers["x-request-id"] !== "phone-7f3a-2026") fail("An id the caller sent (8 to 64 letters, digits and dashes) should be kept and sent back.", "phone-7f3a-2026", kept.headers["x-request-id"]);
    const odd = await call(app, "GET", "/hives/3", undefined, { "X-Request-Id": "drop table; <script>" });
    if (!uuid.test(odd.headers["x-request-id"] || "")) fail("An id that does not look sane must be replaced by a new one, never copied into logs and headers.", "a new uuid", odd.headers["x-request-id"]);
    const tail = await call(app, "GET", "/hives/3", undefined, { "X-Request-Id": "phone-7f3a-2026; <script>" });
    if (!uuid.test(tail.headers["x-request-id"] || "")) fail("A good id with something behind it was kept. The pattern must fit the whole text: ^ at its start and $ at its end.", "a new uuid", tail.headers["x-request-id"]);
    const capitals = await call(app, "GET", "/hives/3", undefined, { "X-Request-Id": "Phone-7F3A-2026" });
    if (capitals.headers["x-request-id"] !== "Phone-7F3A-2026") fail("The id Phone-7F3A-2026 is sane (15 letters, digits and dashes), and it was replaced. Capital letters are letters too: A-Z next to a-z.", "Phone-7F3A-2026", capitals.headers["x-request-id"]);
    for (const [id, what] of [["abc", "has only 3 characters, and a sane id has at least 8"], ["phone_7f3a_2026", "has an underscore, and a sane id has only letters, digits and dashes"], ["a".repeat(65), "has 65 characters, and a sane id has at most 64"]]) {
      const r = await call(app, "GET", "/hives/3", undefined, { "X-Request-Id": id });
      if (!uuid.test(r.headers["x-request-id"] || "")) fail(`The id ${id.length > 20 ? "aaaa..." : id} was kept. It ${what}: such an id gets a new one instead.`, "a new uuid", r.headers["x-request-id"]);
    }
    for (const id of ["phone-7f", "a".repeat(64)]) {
      const r = await call(app, "GET", "/hives/3", undefined, { "X-Request-Id": id });
      if (r.headers["x-request-id"] !== id) fail(`An id of ${id.length} characters was replaced. 8 to 64 are allowed, and both ends count.`, id, r.headers["x-request-id"]);
    }
    // The rest of the code finds the id in req.id: a route of the check, in front of the app's own ones, looks for it.
    app.get("/check-id", (req, res) => res.json({ id: req.id ?? null }));
    const stack = app.router.stack;
    stack.splice(Math.max(1, stack.findIndex((l) => l.route)), 0, stack.pop());
    const inside = await call(app, "GET", "/check-id", undefined, { "X-Request-Id": "phone-7f3a-2026" });
    if (inside.body?.id !== "phone-7f3a-2026") fail("The header has the id, and req.id does not. The rest of the code, like the error handler, looks for it there: store it in req.id.", "phone-7f3a-2026", show(inside.body?.id));
    await sql("ALTER TABLE inspections RENAME TO inspections_gone");
    const crash = await call(app, "GET", "/inspections");
    await sql("ALTER TABLE inspections_gone RENAME TO inspections");
    expectStatus(crash, 500, "GET /inspections with its table missing");
    if (!crash.body?.requestId || crash.body.requestId !== crash.headers["x-request-id"]) {
      fail("The 500 body should include requestId, the same id as the X-Request-Id header, so a keeper can quote it.", `"requestId":"${crash.headers["x-request-id"]}"`, crash.text);
    }
    // The log lines: pino writes them straight to the terminal, so the app runs in a program of its own for this.
    await sql("ALTER TABLE inspections RENAME TO inspections_gone");
    const lines = logLinesOf(f, 'for (const url of ["/hives/3", "/inspections"]) await request(app).get(url).set("X-Request-Id", "phone-7f3a-2026");');
    await sql("ALTER TABLE inspections_gone RENAME TO inspections");
    const about = lines.filter((l) => l.url === "/hives/3");
    if (!about.length) fail("GET /hives/3 wrote no log line with its url. Keep the req.log.info(...) that runs when the answer has been sent.", '{"reqId":"phone-7f3a-2026","method":"GET","url":"/hives/3",...}', lines.length ? JSON.stringify(lines[0]).slice(0, 160) : "no lines");
    if (about.some((l) => l.reqId !== "phone-7f3a-2026")) {
      const other = Object.keys(about[0]).find((k) => about[0][k] === "phone-7f3a-2026");
      fail(other ? `The log line has the id in a field called ${other}. Its name there is reqId, and that is what the team searches for.`
        : "The id is in the header, and the log line does not have it, so nobody can find the request in the log. Give req.log a logger that adds reqId to every line: log.child({ ... }).", '"reqId":"phone-7f3a-2026"', JSON.stringify(about[0]).slice(0, 200));
    }
    // The line that matters most: the error, with its stack. The error handler in app.js writes it.
    const errors = lines.filter((l) => l.level >= 50);
    if (!errors.length) fail("The 500 wrote no error line. Keep the req.log.error({ err }, \"request failed\") in the error handler of app.js: it holds the stack.", '{"level":50,"reqId":"phone-7f3a-2026","err":{...},"msg":"request failed"}', "no line of level 50");
    if (errors.some((l) => l.reqId !== "phone-7f3a-2026")) {
      const { err, ...rest } = errors.find((l) => l.reqId !== "phone-7f3a-2026");
      fail("The line of the request has its reqId, and the line of the error, the one with the stack, has none: a search for the id finds no error. Do not add the id to one line by hand. Make req.log a logger that adds it to every line: log.child({ ... }).",
        '{"level":50,"reqId":"phone-7f3a-2026","err":{...},"msg":"request failed"}', JSON.stringify({ level: rest.level, reqId: rest.reqId, err: err && "{...}", msg: rest.msg }));
    }
  },
});

// ---------- chapter 19: performance ----------
PASS.unblock_loop = "Password checks run outside the event loop again: while keepers sign in, everybody else still gets an answer.";
PASS.etag = "Cache-Control lets clients keep the apiaries for a minute, and Express's ETag turns a repeat question into a tiny 304.";
const RAVI_HASH = "scrypt$a7e3c1d9f0b24e6c8d5a1f3b7e9c2d40$0a0da2ce0d65dae0ad835e6ea6144e7befc795c42bc8a5d24a9becef3ad9b176";
chapter("performance", "19-performance", {
  async unblock_loop(f) {
    await freshDb();
    const blocking = countHashes(["scryptSync"]); // before the app loads: auth/passwords.js takes its functions when it is loaded
    const app = await loadApp(f);
    const { hashPassword, verifyPassword } = await loadApp(f, "auth/passwords.js", { wantFunction: false });
    if (typeof verifyPassword !== "function") fail("auth/passwords.js no longer exports verifyPassword, which the login route needs.", "a function", typeof verifyPassword);
    let right, wrong;
    const NEVER = Symbol("never");
    let timer;
    try {
      right = await Promise.race([verifyPassword("waggle-dance-7", RAVI_HASH), new Promise((r) => { timer = setTimeout(r, WAIT, NEVER); })]);
      clearTimeout(timer);
      if (right === NEVER) {
        fail("verifyPassword never gives an answer: it waits for a promise that nothing ends. promisify is for functions that take a callback, and scryptSync takes none. The promise version of scrypt is made at the top of the file.", "true or false", "it still waits");
      }
      wrong = await verifyPassword("waggle-dance-8", RAVI_HASH);
      await hashPassword?.("waggle-dance-7");
    } catch (e) {
      if (e instanceof Fail) throw e;
      const said = e.message.split("\n")[0].replace(/\.?$/, ".");
      const why = /callback/.test(said) ? "crypto.scrypt itself wants a callback. The version that gives back a promise is made with promisify at the top of the file."
        : /ArrayBuffer/.test(said) ? "The asynchronous scrypt gives back a promise. Without await in front of it, the promise itself is compared with the stored hash."
        : /byte length/.test(said) ? "The new hash must be as long as the stored one: the third argument of scrypt is expected.length."
        : /keylen/.test(said) ? "scrypt takes three things here, as scryptSync did: the password, the salt, and how many bytes the hash should have."
        : /is not defined/.test(said) ? "Nobody has made that name in this file. Look at the lines at its top."
        : "Run node server.js, sign in, and read the error in its log.";
      fail(`auth/passwords.js stops with an error now, so every login answers 500: ${said} ${why}`, "true or false", e.code || e.name);
    }
    if (right !== true || wrong !== false) {
      fail("verifyPassword must still say true for Ravi's password and false for a wrong one: the same password, the same salt, the same length, and then the comparison.", "true and false", `${show(right)} and ${show(wrong)}`);
    }
    if (blocking() > 0) {
      fail("auth/passwords.js still calls crypto.scryptSync. Until the hash is ready, Node's only JavaScript thread can do nothing else, and everybody waits. " +
        "An await in front of the call, or a timer around it, changes nothing: use the asynchronous scrypt.", "scryptSync is never called", `scryptSync was called ${blocking()} times`);
    }
    // The event loop has to turn while a password is being checked. No clock, so a slow computer makes no difference:
    // a synchronous function never lets setImmediate run before it is done, an asynchronous one always gives it the chance.
    let turned = false;
    for (let i = 0; i < 5 && !turned; i++) {
      let now = false;
      setImmediate(() => (now = true));
      await verifyPassword("waggle-dance-8", RAVI_HASH);
      turned = now;
      await new Promise((r) => setImmediate(r));
    }
    if (!turned) fail("While verifyPassword works, the event loop stands still: nothing else could run until the hash was ready. Use the asynchronous scrypt, which hands the work to the thread pool.", "the event loop turns", "it stands still");
    // And the real thing: five logins and a GET /health together. How long they take does not matter here.
    const five = Array.from({ length: 5 }, () => call(app, "POST", "/login", { email: "ravi@hivelog.example", password: "waggle-dance-7" }));
    const health = await call(app, "GET", "/health");
    const statuses = (await Promise.all(five)).map((r) => r.status);
    if (statuses.some((s) => s !== 200)) fail("Five logins for Ravi at the same moment should all succeed.", "200 200 200 200 200", statuses.join(" "));
    expectStatus(health, 200, "GET /health, asked together with five logins,");
  },
  async etag(f) {
    await freshDb();
    const app = await loadApp(f);
    const first = await call(app, "GET", "/apiaries");
    expectStatus(first, 200, "GET /apiaries");
    const cc = first.headers["cache-control"] || "";
    if (!/public/.test(cc) || !/max-age=60\b/.test(cc)) {
      const age = cc.match(/max-age=(\d+)/)?.[1];
      fail("GET /apiaries should say Cache-Control: public, max-age=60." + (!cc ? " The header has to be set in the route before res.json, which sends the headers and the body."
        : /no-(cache|store)/.test(cc) ? " Yours says the opposite: ask again every time." : age && age !== "60" ? ` max-age counts seconds, and yours says ${age}. A minute has 60.` : !/public/.test(cc) ? " The word public lets everyone on the way keep a copy, and not only the browser." : ""), "public, max-age=60", cc || "no Cache-Control");
    }
    const etag = first.headers.etag;
    if (!etag) fail("GET /apiaries has no ETag. Send it with res.json, which lets Express compute one.", "an ETag", "none");
    const again = await call(app, "GET", "/apiaries", undefined, { "If-None-Match": etag });
    expectStatus(again, 304, "GET /apiaries with If-None-Match set to its ETag");
    for (const url of ["/hives/3", "/hives", "/apiaries/1/hives"]) {
      const other = await call(app, "GET", url);
      const kept = other.headers["cache-control"] || "";
      if (/max-age=(?!0\b)/.test(kept)) {
        fail(`GET ${url} carries the header too, and its answer holds the status of hives: a keeper could see a hive as strong a minute after it was marked weak. Set the header inside the one route that lists the apiaries, not with app.use or router.use.`, `no max-age on ${url}`, kept);
      }
    }
    process.env.PGDATABASE = "no_such_database";
    const broken = await call(await loadApp(f, "app.js", { broken: true }), "GET", "/apiaries"); // a fresh copy, whose pool points at a database that does not exist
    process.env.PGDATABASE = "hivelog_check";
    if (/max-age=(?!0\b)/.test(broken.headers["cache-control"] || "")) {
      fail(`When the database is down, GET /apiaries answers ${broken.status} and says "keep this for 60 seconds": a browser would go on showing the error for a minute after the database is back. Set the header after the query has worked, just before res.json.`, "no Cache-Control on an error", broken.headers["cache-control"]);
    }
  },
});

// ---------- chapter 20: ready for production ----------
const { spawn } = require("node:child_process");

/** Asks again and again until the answer is yes, and gives up after ms milliseconds. No check waits for a fixed time. */
async function until(yes, ms) {
  const end = Date.now() + ms;
  for (;;) {
    if (await yes()) return true;
    if (Date.now() > end) return false;
    await new Promise((r) => setTimeout(r, 25));
  }
}
const accepts = (port) => new Promise((resolve) => {
  const sock = net.connect(port, "127.0.0.1", () => { sock.destroy(); resolve(true); });
  sock.on("error", () => resolve(false));
});
const freePort = () => new Promise((resolve) => {
  const s = net.createServer().listen(0, () => { const { port } = s.address(); s.close(() => resolve(port)); });
});

/** For a Hivelog that shuts down right after its start: the exit is the learner's shutdown, and something calls it at once. */
function stopsItself(left, dir) {
  const at = placeOf(left, dir);
  const lines = codeOf(path.relative(W, dir), "server.js").split("\n");
  if (!at || at.file !== "server.js" || /^\S/.test(lines[at.line - 1])) return null; // process.exit stands at the left edge: a line of its own
  const names = lines.flatMap((l) => l.match(/^(?:async )?function (\w+)|^(?:const|let) (\w+) = (?:async )?(?:\(|function\b|\w+ =>)/)?.slice(1).filter(Boolean) ?? []);
  const i = lines.findIndex((l) => new RegExp(`^(?:${[...names, "process\\.kill"].join("|")})\\(`).test(l));
  return "Hivelog shuts down right after its start, although no signal has come: something calls your shutdown at once. " + (i < 0
    ? "Look in server.js for the line that calls it: only process.on(...) may do that, when a signal arrives."
    : `It is line ${i + 1} of server.js: ${oneLine(lines[i], 80)} Remove that line: only process.on(...) may call it, when a signal arrives.`);
}

/** The learner's server.js, started on a free port. It is ready when it accepts a connection. */
async function startServer(dir, env = {}) {
  const port = await freePort();
  const child = spawn(process.execPath, ["--require", path.join(__dirname, "stop-probe.js"), "server.js"], {
    cwd: dir, env: { ...process.env, PORT: String(port), LOG_LEVEL: "info", ...env },
  });
  const s = { port, child, out: "", exit: null };
  child.stdout.on("data", (d) => (s.out += d));
  child.stderr.on("data", (d) => (s.out += d));
  child.on("close", (code, signal) => (s.exit = { code, signal }));
  s.up = await until(async () => s.exit || (await accepts(port)), 25000);
  // One request that needs the database. A line at the bottom of a file that fails has failed by the time it is answered.
  if (s.up && !s.exit) await request(`http://127.0.0.1:${port}`).get("/hives/3").timeout(WAIT).then(() => new Promise((r) => setTimeout(r, 50)), () => until(() => s.exit, 1000));
  if (s.exit) {
    const [printedText, left] = s.out.split("\n@@exit\n");
    const error = errorOf(printedText);
    fail(error ? stopText(error, printedText, dir) : (left && (stopsItself(left, dir) ?? exitText(left, dir))) || "server.js ended before anybody could connect. Start it yourself and read what it prints.", "a running server", how(s.exit));
  }
  if (!s.up) { child.kill("SIGKILL"); fail("server.js does not listen on the port from config.port.", "a running server", "nobody answers"); }
  return s;
}
const how = (exit) => (!exit ? "it is still running" : exit.signal ? `ended by ${exit.signal}` : `exit code ${exit.code}`);
/** Begins a login and gives the socket back when Hivelog has the head of it. "Expect: 100-continue" makes Node say so. */
async function beginLogin(s) {
  const body = JSON.stringify({ email: "ravi@hivelog.example", password: "waggle-dance-7" });
  const sock = net.connect(s.port, "127.0.0.1");
  const login = { got: "", closed: false, finish: () => { if (!login.closed) sock.write(body); } };
  sock.on("data", (d) => (login.got += d));
  sock.on("error", () => {});
  sock.on("close", () => (login.closed = true));
  sock.write(`POST /login HTTP/1.1\r\nHost: hivelog\r\nContent-Type: application/json\r\nContent-Length: ${body.length}\r\nExpect: 100-continue\r\nConnection: close\r\n\r\n`);
  await until(() => login.closed || login.got.includes("100 Continue"), 10000);
  login.reply = () => login.got.replace(/^HTTP\/1\.1 100 Continue\r\n\r\n/, "").split("\r\n")[0];
  return login;
}

/** SIGTERM in the middle of a login, a second SIGTERM while Hivelog is stopping, and then the rest of the login. */
async function stopMidRequest(dir) {
  const s = await startServer(dir);
  const login = await beginLogin(s);
  s.child.kill("SIGTERM");
  const refuses = await until(async () => s.exit || !(await accepts(s.port)), 5000);
  const survived = !s.exit; // the first signal was handled
  s.child.kill("SIGTERM");
  login.finish();
  await until(() => login.closed, 10000);
  await until(() => s.exit, 8000); // sooner than the 10 s after which an idle pool lets a process end by itself
  s.child.kill("SIGKILL");
  return { ...s, refuses, survived, reply: login.reply() };
}
/** Ctrl + C, with nothing in progress. */
async function stopIdle(dir) {
  const s = await startServer(dir);
  s.child.kill("SIGINT");
  await until(() => s.exit, 8000);
  s.child.kill("SIGKILL");
  return s;
}
/** SIGTERM while a login is in progress whose second half never comes. */
async function stopStuck(dir) {
  const s = await startServer(dir, { PROBE_FAST: "1" });
  await beginLogin(s);
  s.child.kill("SIGTERM");
  await until(() => s.exit, 15000);
  s.child.kill("SIGKILL");
  return s;
}

PASS.health_check = "/healthz says the process is alive, /readyz says it can do real work: 200 with the database, 503 without it.";
PASS.graceful_shutdown = "On SIGTERM and on Ctrl + C Hivelog stops taking new connections, finishes the request in progress, closes the pool and exits with 0. A request that never ends cannot hold it up.";
chapter("deploy", "20-deploy", {
  async health_check(f) {
    await freshDb();
    const app = await loadApp(f);
    const live = await call(app, "GET", "/healthz");
    if (live.status === 404) {
      fail("There is no GET /healthz yet." + (/["'`]\/healthz/.test(codeOf(f, "app.js")) && /no route for/.test(live.text) ? " The route stands in app.js, below the 404 for unknown paths, and that one answers first: put it below /health." : ""), 200, 404);
    }
    expectStatus(live, 200, "GET /healthz");
    if (live.body?.status !== "alive") fail('GET /healthz should answer {"status":"alive"}.', '{"status":"alive"}', live.text);
    const ready = await call(app, "GET", "/readyz");
    expectStatus(ready, 200, "GET /readyz with the database up");
    if (ready.body?.ready !== true) fail('GET /readyz should answer {"ready":true}.', '{"ready":true}', ready.text);
    const asked = await queriesOf(() => call(app, "GET", "/healthz"));
    if (asked.length) fail("GET /healthz sends a query to the database, also when it forgives the failure. It asks nobody: when Postgres is slow, this answer would be late too, and the platform would restart every copy.", "no query", oneLine(asked[0].text, 80));
    for (const time of ["first", "second"]) {
      const sent = await queriesOf(async () => {
        await call(app, "GET", "/readyz");
        await new Promise((r) => setTimeout(r, 60)); // without await, the query goes out after the answer: the check with the broken database tells
      });
      if (!sent.length) fail("GET /readyz answers without asking the database: it only remembers what it heard before. The database can go away at any moment, so send SELECT 1 each time somebody asks.", "one query for every GET /readyz", `no query for the ${time} one`);
    }
    process.env.PGDATABASE = "no_such_database";
    const broken = await loadApp(f, "app.js", { broken: true }); // a fresh copy, whose pool points at a database that does not exist
    const down = await call(broken, "GET", "/readyz");
    const liveDown = await call(broken, "GET", "/healthz");
    process.env.PGDATABASE = "hivelog_check";
    if (down.status === 500 && down.body?.ready === false) fail("With the database unreachable, /readyz answers with the right body and the status 500. That one says that Hivelog itself has a bug. For \"not now, ask another copy\" there is 503.", 503, 500);
    if (down.status === 500) fail("With the database unreachable, /readyz ended in the error handler (500). Catch the failed query and answer 503 yourself.", 503, 500);
    if (down.status === 200 && down.body?.ready === false) fail('With the database unreachable, the body of /readyz says {"ready":false}, and the status is still 200. A platform reads only the status: answer with 503.', 503, 200);
    if (down.status === 200) fail("With the database unreachable, /readyz still says that Hivelog is ready. The answer has to wait for the query: without await in front of it, the 200 is sent before the query has failed.", 503, 200);
    expectStatus(down, 503, "GET /readyz with the database unreachable");
    if (show(down.body) !== '{"ready":false}') fail(`It should answer exactly {"ready":false}.${down.body?.ready === false ? " The reason is for your own log, and not for whoever asks." : ""}`, '{"ready":false}', down.text);
    expectStatus(liveDown, 200, "GET /healthz with the database unreachable (liveness must not depend on it)");
    // The reason in the log: pino writes it straight to the terminal, so the app runs in a program of its own for this.
    const about = logLinesOf(f, 'await request(app).get("/readyz");', { PGDATABASE: "no_such_database" }).filter((l) => l.level >= 40);
    if (!about.some((l) => l.level === 40)) {
      fail(about.length ? "The log has a line about the database at the level error. This is no bug in Hivelog, only something the team should know: the level is warn." : "/readyz answered 503, and the log does not say why. Write the reason into it at the level warn, as the weather route of the lesson does.",
        '{"level":40,...,"msg":"not ready"}', about.length ? JSON.stringify(about[0]).slice(0, 200) : "no line of level 40");
    }
  },
  async graceful_shutdown(f) {
    await freshDb();
    const dir = path.join(W, f);
    const runs = await Promise.allSettled([stopMidRequest(dir), stopIdle(dir), stopStuck(dir)]);
    const broken = runs.find((r) => r.status === "rejected");
    if (broken) throw broken.reason;
    const [login, idle, stuck] = runs.map((r) => r.value);
    if (!/^HTTP\/1\.1 200/.test(login.reply)) {
      const why = login.exit?.signal === "SIGTERM" && login.survived ? " The first signal was handled, and a second one, sent while Hivelog was finishing, ended the process: process.once listens only one time. Use process.on, and ignore every signal after the first."
        : login.exit?.signal === "SIGTERM" ? " The signal ended the process at once: nothing handles SIGTERM yet."
        : /^HTTP\/1\.1 500/.test(login.reply) && /after calling end on the pool/.test(login.out) ? " It got a 500: the pool was closed while the login still needed it. First server.close, and pool.end() inside its callback, when the last request is done."
        : login.exit?.code === 0 && /closeAllConnections\(/.test(codeOf(f, "server.js")) ? " server.closeAllConnections() cuts every open connection, also the one that the login came on. server.close() alone waits for the requests in progress."
        : login.exit?.code === 1 && !errorOf(login.out) ? " The process ended with 1 while the login was still in progress: your limit was over long before the 10 seconds."
        : login.exit?.code === 0 ? " The process ended by itself with 0 while the login was still in progress: process.exit ends everything at once, so it belongs inside the callback of server.close, which runs when the last request is done."
        : login.exit && errorOf(login.out) ? ` The reason: ${stopText(errorOf(login.out), login.out, dir)}` : "";
      fail(`A login in progress when SIGTERM arrived ${login.reply ? "got no good answer" : "never got its answer"}.` + why, "HTTP/1.1 200 OK", login.reply || "nothing, the connection was cut");
    }
    if (!login.refuses) fail("Five seconds after SIGTERM, Hivelog still accepts new connections. server.close() stops that, and lets the requests in progress finish.", "new connections are refused", "a new connection was accepted");
    if (/end on pool more than once/.test(login.out)) fail("A second SIGTERM during the shutdown started the shutdown a second time, and closing the pool twice is an error. Remember that Hivelog is already stopping, and ignore the second signal.", "exit code 0", how(login.exit));
    if (!login.exit) fail("The login got its answer, and then Hivelog went on running. After the last request, close the pool and end the process with code 0, in the callback of server.close.", "exit code 0", "still running after 8 seconds");
    if (login.exit.code !== 0) fail(`After the last request, Hivelog should end by itself with code 0, which means "all went well".${errorOf(login.out) ? ` It stopped with an error: ${stopText(errorOf(login.out), login.out, dir)}` : ""}`, "exit code 0", how(login.exit));
    if (/@@pool open/.test(login.out)) fail("Hivelog stopped and left its connections to Postgres open. Close the pool with pool.end(), and wait for it, before the process ends.", "the pool is closed", "the pool was still open");
    if (idle.exit?.code !== 0) {
      fail(idle.exit?.signal === "SIGINT" ? "SIGTERM is handled well, but Ctrl + C (SIGINT) still ends Hivelog on the spot. Handle both signals with the same function."
        : "SIGTERM is handled well, but after Ctrl + C (SIGINT), with no request in progress, Hivelog did not end with code 0.", "exit code 0", how(idle.exit));
    }
    if (!stuck.exit) fail("One request never ends (its second half never comes), and Hivelog waits for it for ever. Give the shutdown a limit: a timer that ends the process with code 1 after 10 seconds.", "exit code 1", "still running");
    if (stuck.exit.code !== 1) fail("When a request never ends, the shutdown did not go well, and the exit code has to say so: 1, not 0.", "exit code 1", how(stuck.exit));
    const limits = [...stuck.out.matchAll(/^@@timer (\d+)/gm)].map((m) => Number(m[1]));
    if (limits.length && !limits.some((ms) => ms >= 9000 && ms <= 11000)) {
      const s = Math.max(...limits) / 1000;
      fail(`The limit works, and it is ${s} ${s === 1 ? "second" : "seconds"}. A request gets 10 seconds to end: setTimeout counts in milliseconds.`, "10000 milliseconds", `${Math.max(...limits)} milliseconds`);
    }
    // Everything ends as it should. The team reads in the log what happened, and why.
    const said = (s, ...words) => s.out.split("\n").some((l) => words.every((w) => l.includes(w)));
    const last = (s) => oneLine(s.out.replace(/^@@timer.*\n/gm, "").replace(/@@(pool|exit)[\s\S]*/, "").trim().split("\n").at(-1), 200);
    if (said(login, "shutting down") && !said(login, "shutting down", "SIGTERM")) {
      fail("The log says that Hivelog is shutting down, and not which signal has asked for it. Add the name of the signal to that line: process.on hands it to your function.", '{..."signal":"SIGTERM","msg":"shutting down: finishing the requests in progress"}', oneLine(login.out.split("\n").find((l) => l.includes("shutting down")), 200));
    }
    if (!said(login, "shutting down")) {
      fail("The shutdown works, and the log does not say that it has begun. Write a line when the signal arrives: shutting down: finishing the requests in progress, with the name of the signal.", '{..."signal":"SIGTERM","msg":"shutting down: finishing the requests in progress"}', last(login));
    }
    const begun = login.out.split("\n").filter((l) => /shutting down: finishing/.test(l));
    if (begun.length > 1) fail("The check sent SIGTERM twice, and the log says twice that Hivelog is shutting down. A second signal changes nothing: ask first whether Hivelog is already stopping, and only then write the line.", "one line", `${begun.length} lines`);
    if (!said(idle, "shutting down", "SIGINT")) {
      fail("After Ctrl + C the log names another signal. process.on hands the name of the signal to your function: write that one into the line, and not a fixed word.", '{..."signal":"SIGINT","msg":"shutting down: finishing the requests in progress"}', oneLine(idle.out.split("\n").find((l) => l.includes("shutting down")) ?? "no line", 200));
    }
    if (!said(login, "stopped cleanly")) fail("The shutdown works, and the log does not say that it went well: stopped cleanly, when the pool is closed.", '{...,"msg":"stopped cleanly"}', last(login));
    if (said(stuck, "stopped cleanly")) {
      fail("One request never ended, Hivelog gave up after its limit, and the log says all the same that it stopped cleanly. That line comes last, in the callback of server.close, when the pool is closed.", "no such line when a request was cut", "stopped cleanly");
    }
    if (!said(stuck, '"level":50')) fail("When the 10 seconds are over, Hivelog ends with code 1, and the log does not say why. Write a line at the level error before process.exit(1).", '{"level":50,...}', last(stuck));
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
    const app = await loadApp(f);
    const anon = await call(app, "GET", "/reports/season?year=2026");
    if (anon.status === 404 && (await call(app, "GET", "/reports/reports/season?year=2026")).status !== 404) {
      fail("Your route answers at /reports/reports/season. app.js puts /reports in front of every path in this file, so write only what comes after it: /season.", "/reports/season", "/reports/reports/season");
    }
    if (anon.status === 404) fail("There is no GET /reports/season yet. Write it in routes/reports.js (app.js already mounts the router at /reports).", 401, 404);
    if (anon.status !== 401) fail("Without a token the report should answer 401: put requireAuth before the handler.", 401, anon.status);
    const early = await call(app, "GET", "/reports/season?year=abc");
    if (early.status !== 401) fail(`A stranger asked for ?year=abc and got ${early.status}. The token comes first: a stranger gets 401 before Hivelog looks at anything else, so requireAuth stands in front of the route's function.`, 401, early.status);
    // Since chapter 18 the development secret comes from config.js.
    const secret = (await loadApp(f, "config.js", { wantFunction: false })).secret;
    const keeper = { Authorization: `Bearer ${tokenFor({ sub: 2, role: "keeper", exp: later() }, secret)}` };
    for (const q of ["year=abc", "", "year=1850", "year=2150", "year=2026.5"]) {
      const bad = await call(app, "GET", `/reports/season?${q}`, undefined, keeper);
      if (bad.status === 500) fail(`?${q || "(no year)"} crashed with 500. Check req.query with a zod schema first and answer 400: year is a whole number from 2000 to 2100.${because(bad)}`, 400, 500);
      if (bad.status === 200) fail(`?${q || "(no year)"} got a report. The year is a whole number from 2000 to 2100, and everything else gets 400.`, 400, 200);
      expectStatus(bad, 400, `GET /reports/season?${q || "(no year)"}`);
      expectDetails(bad, "invalid query", ["year"], `GET /reports/season?${q || "(no year)"}`);
      const message = bad.body.details[0].message;
      if (message.trim().toLowerCase().replace(/\.$/, "") !== "a year such as 2026") {
        fail(`The 400 for ?${q || "(no year)"} should tell the reader what would be right, in the words of the lesson: a year such as 2026. The number in the schema takes such a message for all its problems, as days did: z.coerce.number({ error: "..." }).`, "a year such as 2026", message);
      }
    }
    for (const year of [2026, 2025]) {
      const res = await call(app, "GET", `/reports/season?year=${year}`, undefined, keeper);
      if (res.status === 400) fail(`?year=${year} was refused with 400. Everything in req.query is text ("${year}"), so the schema needs z.coerce.number(), which turns it into a number first.`, 200, 400);
      const code = codeOf(f, "routes/reports.js");
      if (res.status === 500 && /(?<!await\s+|return\s+)pool\s*\.query\([^;]*;/.test(code) && !/\.then\(/.test(code)) {
        fail(`GET /reports/season?year=${year} answered 500. pool.query gives back a promise, and the rows are there only when it is done: put await in front of it.${because(res)}`, 200, 500);
      }
      expectStatus(res, 200, `GET /reports/season?year=${year}`);
      const got = res.body?.apiaries;
      if (!Array.isArray(got)) fail('The answer should look like {"year":2026,"apiaries":[...],"totalKg":53.5}.', '{"year":...,"apiaries":[...],"totalKg":...}', res.text);
      if (res.body.year !== year) fail(`"year" should be the number ${year} (after zod's coerce), not text.`, year, short(res.body.year));
      const want = SEASON[year];
      const FIELDS = ["apiary", "village", "hives", "harvests", "kg"];
      const lacking = FIELDS.filter((k) => got.length > 0 && !(k in Object(got[0])));
      if (lacking.length) fail(`Each apiary in the report needs five fields: ${FIELDS.join(", ")}. Yours has no ${lacking.join(" and no ")}. The names come from the SQL, where AS gives a column its name.`, FIELDS.join(", "), Object.keys(Object(got[0])).join(", "));
      const byName = Object.fromEntries(got.map((a) => [a?.apiary, a]));
      const WHERE_HINT = /JOIN\s+harvests/i.test(code) && !/LEFT\s+(OUTER\s+)?JOIN\s+harvests/i.test(code) ? " A plain JOIN with the harvests drops every hive that has none that year, and with it perhaps a whole apiary. LEFT JOIN keeps them."
        : " A WHERE on the harvest date throws away the rows where the LEFT JOIN found no harvest (a hive, or a whole apiary, with nothing that year); put the date condition in the LEFT JOIN's ON instead.";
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
        if (a.harvests !== w.harvests) {
          fail(`${w.apiary} had ${w.harvests} harvests in ${year}. ` + (a.harvests > w.harvests && /count\(\s*\*\s*\)/i.test(code) ? "count(*) counts every row, also the empty ones of hives without a harvest. count(hv.id) counts only the rows that have one."
            : "Count only that year's (from 1 January up to, not including, 1 January of the next year)."), w.harvests, a.harvests);
        }
        if (a.kg !== w.kg) {
          const hint = a.kg === null && w.kg === 0 ? " The sum of no rows is NULL in SQL; coalesce turns it into 0." : "";
          fail(`${w.apiary} gave ${w.kg} kg in ${year}.${hint}`, w.kg, a.kg);
        }
        if (a.village !== w.village) fail(`Each line should also carry the apiary's village.`, w.village, short(a.village));
      }
      if (got.length !== want.length) fail(`The ${year} report should have one line per apiary, ${want.length} in all.`, want.length, got.length);
      const order = got.map((a) => a.apiary).join(", ");
      if (order !== want.map((a) => a.apiary).join(", ")) fail(`Order the apiaries by kg, the most first (then by name).`, want.map((a) => a.apiary).join(", "), order);
      const total = Math.round(want.reduce((t, a) => t + a.kg, 0) * 100) / 100;
      if (res.body.totalKg !== total) {
        const mine = res.body.totalKg;
        fail(`totalKg should be the sum of the apiaries' kg for ${year}.` + (mine === undefined ? " There is no totalKg in the answer." : Number(mine) === total ? " Yours is a text; toFixed, for one, gives a text. It should be a number."
          : Math.round(total) === mine ? " Yours is rounded to whole kilograms, and it should keep two decimals." : typeof mine !== "number" ? " reduce needs the 0 to start from, behind its function. Without it, it starts with the first row itself." : ""), total, short(mine));
      }
    }
    // A year of the check's own: a harvest on its first and on its last day, and kilograms that a computer cannot add up exactly.
    await sql("INSERT INTO harvests (hive_id, harvested_on, kg) VALUES (4, '2024-01-01', 0.70), (1, '2024-06-15', 0.20), (6, '2024-12-31', 0.10)");
    const edges = await call(app, "GET", "/reports/season?year=2024", undefined, keeper);
    expectStatus(edges, 200, "GET /reports/season?year=2024");
    const line = (name) => edges.body?.apiaries?.find?.((a) => a.apiary === name);
    if (line("Bhilar Orchard")?.kg !== 0.7) fail("The check recorded a harvest on 1 January 2024 at Bhilar Orchard, and the report of 2024 does not have it. The year begins with that day: from 1 January on, so >= and not >.", 0.7, short(line("Bhilar Orchard")?.kg));
    if (line("Tapola Lakeside")?.kg !== 0.1) fail("The check recorded a harvest on 31 December 2024 at Tapola Lakeside, and the report of 2024 does not have it. The range ends before 1 January of the next year.", 0.1, short(line("Tapola Lakeside")?.kg));
    if (edges.body.totalKg !== 1) {
      fail("Three small harvests, 0.7, 0.2 and 0.1 kg, are 1 kg together. A computer adds decimal numbers in binary, and a tiny remainder is left: round the total to two decimals, as the lesson does with the scales.", 1, short(edges.body.totalKg));
    }
    const empty = await call(app, "GET", "/reports/season?year=2030", undefined, keeper);
    expectStatus(empty, 200, "GET /reports/season?year=2030");
    if (empty.body?.apiaries?.length !== 3) fail("A year with no harvests still lists all three apiaries, each with 0 kg.", 3, empty.body?.apiaries?.length);
    if (empty.body.apiaries.some((a) => a.kg !== 0)) fail("In 2030 nobody harvested anything, so every apiary has 0 kg. The sum of no rows is NULL in SQL; coalesce turns it into 0.", 0, short(empty.body.apiaries[0].kg));
    const names = empty.body.apiaries.map((a) => a.apiary).join(", ");
    if (names !== "Bhilar Orchard, Manghar Ridge, Tapola Lakeside") fail("In 2030 all apiaries have 0 kg, and then the name decides the order: ORDER BY the kilograms first and the name second.", "Bhilar Orchard, Manghar Ridge, Tapola Lakeside", names);
  },
  report_tests: testerTask("report_tests"),
});

// ---------- run ----------
let tidy = ""; // a word behind the praise: what is left over and does no harm
// The chapters whose checks refuse code that goes on after its answer. Chapter 4 teaches it: one request, one response.
const ONE_ANSWER = new Set(["01-orders-api", "request-and-response", "middleware", "routers", "validation", "errors", "rest-design", "auth", "security", "config-logging", "postgres", "data-layer", "static-files", "capstone"]);
(async () => {
  const chapters = CHAPTER ? [CHAPTER] : Object.keys(CHECKS);
  for (const id of chapters) {
    const ch = CHECKS[id];
    if (!ch) continue;
    for (const [task, fn] of Object.entries(ch.tasks)) {
      if (TASKS.size && !TASKS.has(task)) continue;
      escaped = late = null;
      tidy = "";
      const dir = path.join(W, ch.folder);
      const wentOn = async () => {
        await new Promise((r) => setTimeout(r, 20)); // Express prints such an error just after the answer
        return late && ONE_ANSWER.has(id);
      };
      try {
        await fn(ch.folder);
        if (escaped) report(task, false, escapeText(escaped, dir)); // the answers are right, and the program still ends
        else if (await wentOn()) report(task, false, lateText(late, dir));
        else report(task, true, (PASS[task] || "ok") + tidy);
      } catch (e) {
        const noAnswer = e && (e.timeout || e.code === "ECONNABORTED");
        if (await wentOn()) {
          report(task, false, lateText(late, dir)); // what failed later may well come from it
        } else if (noAnswer && escaped) {
          report(task, false, escapeText(escaped, dir, true));
        } else if (noAnswer) {
          report(task, false, `${e.asked ?? "the request"} never got an answer (the check waited ${WAIT / 1000} seconds). Every path through the code must end the ` +
            "response with res.end(...), res.send(...) or res.json(...) or, in a middleware, call next(). (A return alone sends nothing.)");
        } else if (e instanceof Fail) report(task, false, e.message, e.expected, e.actual);
        else report(task, false, `the check stopped with an error: ${String(e.message || e).split("\n")[0]}`);
      }
    }
  }
  process.exit(0);
})();

// The check of chapter 20 loads this file into the learner's server.js (node --require). It changes nothing in what
// the server does; it only tells the check, on stderr, whether the pool was closed before the process ended.
// With PROBE_FAST=1, timers of two seconds and more run ten times faster, so nobody has to wait 10 seconds for a safety timer.
// It also says how long a timer of the learner's own files was asked to wait: "@@timer 10000".
const fs = require("node:fs");
const timers = require("node:timers");
require("./exit-probe.js"); // and from which line the program was ended, if it was

// A line of the learner's that asks http://localhost:3000 means this server, which listens on another port here.
const ask = globalThis.fetch;
globalThis.fetch = (url, ...rest) => ask(typeof url === "string" ? url.replace(/(localhost|127\.0\.0\.1):3000/, `$1:${process.env.PORT}`) : url, ...rest);

try {
  // The pg that the learner's own code gets, also when the chapter's folder has a node_modules of its own.
  const { Pool } = require(require.resolve("pg", { paths: [process.cwd()] }));
  const end = Pool.prototype.end;
  let closed = false;
  Pool.prototype.end = function (...args) {
    closed = true;
    return end.apply(this, args);
  };
  process.on("exit", () => fs.writeSync(2, `@@pool ${closed ? "closed" : "open"}\n`));
} catch {
  // No pg to watch: the check then says nothing about the pool.
}

if (process.env.PROBE_FAST === "1") {
  const real = timers.setTimeout;
  const own = (line) => line.includes(process.cwd() + "/") && !line.includes("node_modules/");
  const fast = (fn, ms, ...args) => {
    if (new Error().stack.split("\n").some(own)) fs.writeSync(2, `@@timer ${ms}\n`);
    return real(fn, ms >= 2000 ? ms / 10 : ms, ...args);
  };
  globalThis.setTimeout = fast;
  timers.setTimeout = fast;
}

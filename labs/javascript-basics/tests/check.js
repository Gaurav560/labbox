// Hidden checks for JavaScript from zero. One @@RESULT line per task; never prints the solution.
// Each chapter loads only its own file, so a mistake in one chapter never breaks another chapter's
// check. LABBOX_CHAPTER (set by LabBox) limits the run to the chapter being checked.
const path = require("node:path");
const fs = require("node:fs");
const os = require("node:os");

const W = process.env.LABBOX_WORKSPACE || "/check/workspace";
const show = (v) => (v === undefined ? "undefined" : typeof v === "number" && Number.isNaN(v) ? "NaN" : JSON.stringify(v) ?? String(v));
const same = (a, b) => show(a) === show(b);

function report(task, passed, message, expected, actual) {
  const r = { task, passed, message };
  if (expected !== undefined) Object.assign(r, { expected: String(expected), actual: String(actual) });
  console.log("@@RESULT " + JSON.stringify(r));
}

// What each task teaches when it passes (Content standard: passes teach too).
const PASS = {
  read_playlist: "You read a real, messy file and kept only the good rows, with seconds as numbers. A missing file still throws, as it should.",
  playlist_cli: "A real command-line tool: a clean summary, a usage line, a friendly message for a missing file and the right exit codes.",
  fix_skip: "Red to green: the test told you exactly what was wrong, and % wraps the playlist around. Now that test guards the rule for good.",
  test_duration: "Your tests pass on the real formatDuration and caught all three planted bugs. That is what good tests do.",
  save_playlist: "A playlist turned into JSON text with JSON.stringify: now it can go into a file, a database or across the internet.",
  load_playlist: "JSON.parse brought the text back to life, and ?? [] handled a playlist with no songs. That pair is how every web app talks.",
  hello_mixtape: "Mixtape said its first words: two console.log lines, run from top to bottom. Every program starts like this.",
  fix_first_errors: "Two different errors fixed: a SyntaxError (nothing ran) and a ReferenceError (it stopped at the line). You read both like a detective.",
  fix_total_length: "Found it: the loop started at position 1 and skipped the first song. Off-by-one bugs are everywhere, and now you can catch one.",
  fix_can_add: "Fixed: at the limit there is no room left. Boundaries (> or >=) are where bugs love to hide; printing the values made it visible.",
  greet: "Your first function: it takes a name and gives back new text. A template literal (`Hello, ${name}!`) built it.",
  total_minutes: "Arithmetic in a function: hours * 60 + minutes. JavaScript does * before +, just like school maths.",
  percent: "A guarded division: you checked for 0 first, then rounded to one decimal. That guard prevents a classic Infinity bug.",
  format_rupees: "toFixed(2) always shows two decimals, which is exactly what money needs.",
  grade: "Impossible values first, then the ranges from the top down: the first true condition wins.",
  leap_year: "Three rules in one line with && and ||, and the remainder operator % doing the dividing test.",
  sum_to: "A running total: start at 0 and add inside the loop. The same pattern adds up prices, marks and minutes.",
  count_vowels: "A loop over characters with a counter. Lower-casing first meant one check covered both cases.",
  count_words: "trim and split on runs of spaces: the empty-text case is the one most people miss, and you did not.",
  clean_name: "Split, change each piece, join: the three moves behind almost every text clean-up.",
  top_n: "You sorted a copy, so the caller's array is untouched. Changing data you were only lent is a common bug.",
  unique: "Each item once, in the order it first appeared: you kept the order a Set alone would also keep, by hand.",
  cart_total: "A loop over objects, reading each one's fields: the shape of almost every shopping cart and invoice.",
  with_discount: "You made a new object with { ...item } instead of changing the one you were given.",
  word_counts: "Counting with an object: (counts[key] ?? 0) + 1. The most used pattern in data work.",
  common_items: "A Set answers \"is it in there?\" instantly, and removed the duplicates for free.",
  passing: "filter with an arrow function: the whole loop in one readable line.",
  sort_by_length: "A compare function with a tie-break, on a copy: sort changes the array it is called on.",
  same_tracks: "Track by track, after checking the lengths: you compared what the arrays hold, not where they live. === alone only asks \"is it the same array?\"",
  id_maker: "Each maker remembers its own count between calls, and no other code can touch it. That is a closure, and JavaScript uses them everywhere.",
  parse_age: "Clear errors for bad input: the right type of error, and a message that names the value.",
  safe_sum: "Robust: good values added, bad ones reported, nothing crashes.",
  bank_account: "The private #balance can only change through your two methods, so it can never go wrong.",
  total_area: "Different classes, one method name: totalArea never needs to know which shape it has.",
  fetch_all: "All the fetches ran at once and Promise.all kept the order: the core of fast JavaScript.",
  retry: "await inside try/catch in a loop: a pattern used for every flaky network call.",
  read_totals: "You read a real, messy file and skipped what you could not use, without crashing.",
  monthly_report: "A complete report from messy data, with the right line numbers. You have finished JavaScript from zero: well done.",
};
const pass = (task) => report(task, true, PASS[task] ?? "ok");
const fail = (task, msg, expected, actual) => report(task, false, "Not yet: " + msg, expected, actual);

/** Runs `node <file>` in a chapter folder: { out, err, code }. */
function runNode(dir, file) {
  const r = require("node:child_process").spawnSync(process.execPath, [file], { cwd: path.join(W, dir), encoding: "utf8", timeout: 15000 });
  return { out: r.stdout ?? "", err: r.stderr ?? "", code: r.status };
}
const firstError = (err) => (err.split("\n").find((l) => /^[A-Za-z]*Error\b/.test(l)) ?? err.trim().split("\n")[0] ?? "").trim();

function load(file) {
  const full = path.join(W, file);
  delete require.cache[require.resolve(full)];
  return require(full);
}

/** Calls fn(...args) for each case; returns true when every case matches, or reports the first miss. */
function cases(task, mod, fn, list, advice = () => "") {
  if (typeof mod[fn] !== "function") {
    fail(task, `${fn} is not exported. Keep it in module.exports at the bottom of the file.`);
    return false;
  }
  for (const [args, want] of list) {
    let got;
    try {
      got = mod[fn](...args.map((a) => structuredClone(a)));
    } catch (e) {
      fail(task, `${fn}(${args.map(show).join(", ")}) threw ${e.name}: ${e.message}`);
      return false;
    }
    if (!same(got, want)) {
      const tip = advice(args, got, want);
      fail(task, `${fn}(${args.map(show).join(", ")}) gave ${show(got)}, but it should be ${show(want)}.${tip ? " " + tip : ""}`, show(want), show(got));
      return false;
    }
  }
  return true;
}

const CHAPTERS = {
  "hello-js": [null, () => {
    if (!fs.existsSync(path.join(W, "01-hello-js", "mixtape.js"))) fail("hello_mixtape", "01-hello-js/mixtape.js is missing from your workspace.");
    else {
      const r = runNode("01-hello-js", "mixtape.js");
      const want = "Hello! I am Mixtape.\nI will play your songs.\n";
      if (r.code !== 0) fail("hello_mixtape", `node mixtape.js stopped with ${firstError(r.err)}. Run it in the terminal to see the line.`);
      else if (r.out === want) pass("hello_mixtape");
      else if (r.out.trim() === "") fail("hello_mixtape", "node mixtape.js printed nothing yet. Add two console.log lines.");
      else fail("hello_mixtape", `node mixtape.js printed ${show(r.out.trimEnd())}, but it should print the two lines exactly, capitals and full stops included.`, show(want.trimEnd()), show(r.out.trimEnd()));
    }
    if (!fs.existsSync(path.join(W, "01-hello-js", "fixme.js"))) fail("fix_first_errors", "01-hello-js/fixme.js is missing from your workspace.");
    else {
      const r = runNode("01-hello-js", "fixme.js");
      const want = "Mixtape is starting...\nReady to play your songs.\nSongs in the playlist: 12\n";
      if (r.code !== 0) fail("fix_first_errors", `node fixme.js still stops with ${firstError(r.err)}. Fix one mistake, run it again, and read the next message.`);
      else if (r.out === want) pass("fix_first_errors");
      else fail("fix_first_errors", `fixme.js runs now, but prints ${show(r.out.trimEnd())}. Only fix the mistakes: keep the three messages as they were.`, show(want.trimEnd()), show(r.out.trimEnd()));
    }
  }],
  "01-first-program": ["02-functions/hello.js", (m) => {
    if (cases("greet", m, "greet", [[["Asha"], "Hello, Asha!"], [["Kabir"], "Hello, Kabir!"]], (a, got) =>
      got === undefined ? "The function has no return: add return before the text." : "Mind the comma, the space and the !")) pass("greet");
    if (cases("total_minutes", m, "totalMinutes", [[[2, 15], 135], [[0, 45], 45], [[1, 0], 60]], (a, got) =>
      typeof got === "string" ? "That is text: + joined the values. Make sure both are numbers." : "")) pass("total_minutes");
  }],
  "02-values-and-types": ["03-values-and-types/numbers.js", (m) => {
    if (cases("percent", m, "percent", [[[45, 50], 90], [[1, 3], 33.3], [[2, 3], 66.7], [[7, 0], 0]], (a, got) =>
      a[1] === 0 ? "Check for a total of 0 before dividing." : "Round to one decimal: Math.round(x * 10) / 10.")) pass("percent");
    if (cases("format_rupees", m, "formatRupees", [[[1250], "₹12.50"], [[5], "₹0.05"], [[0], "₹0.00"], [[120000], "₹1200.00"]], () =>
      "Divide by 100 for rupees, then toFixed(2) for exactly two decimals.")) pass("format_rupees");
  }],
  "03-decisions": ["04-decisions/decisions.js", (m) => {
    if (cases("grade", m, "grade", [[[80], "A"], [[79], "B"], [[60], "B"], [[40], "C"], [[39], "F"], [[0], "F"], [[100], "A"], [[101], "Invalid"], [[-1], "Invalid"]], (a) =>
      a[0] > 100 || a[0] < 0 ? "Check for impossible marks first." : "Look at the boundary: 80, 60 and 40 themselves count (>=).")) pass("grade");
    if (cases("leap_year", m, "isLeapYear", [[[2024], true], [[2023], false], [[1900], false], [[2000], true], [[2100], false]], (a) =>
      a[0] % 100 === 0 ? "Years divisible by 100 are not leap years, unless divisible by 400." : "")) pass("leap_year");
  }],
  "04-loops": ["05-loops/loops.js", (m) => {
    if (cases("sum_to", m, "sumTo", [[[5], 15], [[1], 1], [[0], 0], [[100], 5050]], (a, got) =>
      got === 10 && a[0] === 5 ? "The loop stops one too early: let it run while i <= n." : "")) pass("sum_to");
    if (cases("count_vowels", m, "countVowels", [[["Hello World"], 3], [["AEIOU"], 5], [["rhythm"], 0], [[""], 0]], (a) =>
      a[0] === "AEIOU" ? "Capital vowels count too: lower-case the text first." : "")) pass("count_vowels");
  }],
  "finding-bugs": ["06-finding-bugs/playlist.js", (m) => {
    if (cases("fix_total_length", m, "totalLength", [[[[200, 180, 240]], 620], [[[200]], 200], [[[]], 0], [[[30, 40]], 70]], (a, got) =>
      a[0].length && got === a[0].slice(1).reduce((x, y) => x + y, 0) ? "The first song is missing from the total. Where does the loop start?" : "")) pass("fix_total_length");
    if (cases("fix_can_add", m, "canAdd", [[[9, 10], true], [[10, 10], false], [[0, 0], false], [[0, 5], true], [[12, 10], false]], (a) =>
      a[0] === a[1] ? "At the limit there is no room left. Compare the symbols > and >= on the last line." : "")) pass("fix_can_add");
  }],
  "05-strings": ["07-strings/words.js", (m) => {
    if (cases("count_words", m, "countWords", [[["JavaScript is fun"], 3], [["  lots   of   spaces  "], 3], [[""], 0], [["   "], 0]], (a, got) =>
      a[0].trim() === "" ? "Empty text has no words: trim first, and check for nothing left." : "Split on runs of spaces: split(/\\s+/) after trim().")) pass("count_words");
    if (cases("clean_name", m, "cleanName", [[["  riya   SHARMA "], "Riya Sharma"], [["ARJUN"], "Arjun"], [["   "], ""]], () =>
      "Split into words, make the first letter upper case and the rest lower case, then join with one space.")) pass("clean_name");
  }],
  "06-arrays": ["08-arrays/arrays.js", (m) => {
    const nums = [72, 45, 90, 66];
    let ok = cases("top_n", m, "topN", [[[[72, 45, 90, 66], 2], [90, 72]], [[[5, 1], 5], [5, 1]], [[[3, 1, 2], 0], []], [[[10, 9, 100], 2], [100, 10]]], (a, got) =>
      "Biggest first needs a compare function, (a, b) => b - a: sort() on its own compares numbers as text, so 100 comes before 9.");
    if (ok) {
      m.topN(nums, 2);
      if (!same(nums, [72, 45, 90, 66])) { fail("top_n", `topN changed the array it was given: it is now ${show(nums)}. Sort a copy: [...numbers].`, show([72, 45, 90, 66]), show(nums)); ok = false; }
    }
    if (ok) pass("top_n");
    if (cases("unique", m, "unique", [[[["jelly", "cookie", "jelly", "mint"]], ["jelly", "cookie", "mint"]], [[[3, 1, 3, 2, 1]], [3, 1, 2]], [[[]], []]])) pass("unique");
  }],
  "07-objects": ["09-objects/cart.js", (m) => {
    const cart = [{ name: "jelly", price: 20, qty: 2 }, { name: "bun", price: 15, qty: 1 }];
    if (cases("cart_total", m, "cartTotal", [[[cart], 55], [[[]], 0], [[[{ name: "pen", price: 12.5, qty: 4 }]], 50]], (a, got) =>
      got === 35 ? "Multiply each price by its qty before adding." : "")) pass("cart_total");
    let ok = cases("with_discount", m, "withDiscount", [[[{ name: "jelly", price: 20 }, 10], { name: "jelly", price: 18 }], [[{ name: "bag", price: 999, stock: 3 }, 50], { name: "bag", price: 499.5, stock: 3 }]], (a, got) =>
      got && got.name === undefined ? "Keep every other field: start the new object with ...item." : "");
    if (ok) {
      const item = { name: "jelly", price: 20 };
      m.withDiscount(item, 10);
      if (item.price !== 20) { fail("with_discount", "withDiscount changed the item it was given. Build a new object: { ...item, price: ... }.", "20", show(item.price)); ok = false; }
    }
    if (ok) pass("with_discount");
  }],
  "08-objects-and-sets": ["10-counting/counting.js", (m) => {
    if (cases("word_counts", m, "wordCounts", [[[["jelly", "Cookie", "JELLY", "jelly"]], { jelly: 3, cookie: 1 }], [[[]], {}]], (a, got) =>
      got && got.JELLY ? "Lower-case each word before counting." : "")) pass("word_counts");
    if (cases("common_items", m, "commonItems", [[[["toast", "cookie", "mint"], ["mint", "toast", "jelly"]], ["mint", "toast"]], [[["b", "a", "b"], ["b", "b", "a"]], ["a", "b"]], [[[], ["jelly"]], []]], (a, got) =>
      Array.isArray(got) && new Set(got).size !== got.length ? "Each item once: a Set removes the repeats." : "Sort the result so the order is always the same.")) pass("common_items");
  }],
  "09-array-methods": ["11-array-methods/marks.js", (m) => {
    if (cases("passing", m, "passing", [[[[72, 30, 90, 40, 39]], [72, 90, 40]], [[[]], []]], (a, got) =>
      Array.isArray(got) && !got.includes(40) ? "40 itself passes: use >= 40." : "")) pass("passing");
    const words = ["banana", "fig", "apple", "kiwi", "date"];
    let ok = cases("sort_by_length", m, "sortByLength", [[[words], ["fig", "date", "kiwi", "apple", "banana"]]], (a, got) =>
      same(got, ["fig", "kiwi", "date", "apple", "banana"]) ? "Ties need an order: when lengths are equal, compare the words (a.localeCompare(b))." : "");
    if (ok) {
      const w = [...words];
      m.sortByLength(w);
      if (!same(w, words)) { fail("sort_by_length", "sortByLength changed the array it was given. sort works in place, so sort a copy: [...words].", show(words), show(w)); ok = false; }
    }
    if (ok) pass("sort_by_length");
  }],
  "closures": ["11b-closures/tracks.js", (m) => {
    const A = ["Neon Lanes", "Slow Sunday"];
    const same2 = (x, y) => x.length === y.length && x.every((t, i) => t === y[i]);
    let ok = cases("same_tracks", m, "sameTracks", [
      [[A, [...A]], true],
      [[A, ["Slow Sunday", "Neon Lanes"]], false],
      [[["Neon Lanes"], A], false],
      [[A, ["Neon Lanes"]], false],
      [[["Rain,Rain"], ["Rain", "Rain"]], false],
      [[[], []], true],
    ], ([x, y], got, want) => {
      if (got === false && want === true) return "=== on two arrays asks whether they are the same array, not whether they hold the same tracks. Compare them track by track.";
      if (got === true && x.join() === y.join()) return "Joined with commas they look alike, but one track called \"Rain,Rain\" is not two tracks. Compare the tracks themselves, not text made from them.";
      if (got === true && x.length !== y.length) return "The lengths differ, so they cannot be the same playlist. every() only walks through the first array: check the lengths first.";
      if (got === true && same2([...x].sort(), [...y].sort())) return "The same tracks in a different order are a different playlist. Compare position by position; do not sort.";
      if (typeof got !== "boolean") return "Give back true or false.";
      return "";
    });
    if (ok) {
      const x = ["Neon Lanes"];
      if (m.sameTracks(x, x) !== true) { fail("same_tracks", "sameTracks(x, x), the very same array twice, should be true."); ok = false; }
    }
    if (ok) pass("same_tracks");

    if (typeof m.makeIdMaker !== "function") { fail("id_maker", "makeIdMaker is not exported. Keep it in module.exports at the bottom of the file."); return; }
    let next;
    try { next = m.makeIdMaker("track"); } catch (e) { fail("id_maker", `makeIdMaker("track") threw ${e.name}: ${e.message}`); return; }
    if (typeof next !== "function") {
      fail("id_maker", `makeIdMaker("track") gave back ${show(next)}, not a function. Give back a function (an arrow function works) that makes the next id each time it is called.`);
      return;
    }
    try {
      const got = [next(), next(), next()];
      const want = ["track-1", "track-2", "track-3"];
      if (!same(got, want)) {
        let tip = "";
        if (same(got, ["track-0", "track-1", "track-2"])) tip = " The first id is track-0: n++ gives back the old value, then adds 1. Add 1 first, then build the id.";
        else if (same(got, ["track-1", "track-1", "track-1"])) tip = " The count starts again at every call: its variable is made inside the inner function. Make it in makeIdMaker, so the inner function keeps it between calls.";
        else if (same(got, [1, 2, 3])) tip = " Those are numbers: build the text prefix-number, like track-1.";
        else if (same(got, ["track", "track", "track"])) tip = " The count is missing: keep a number in makeIdMaker and add 1 on each call.";
        fail("id_maker", `three calls gave ${show(got)}, but they should give ${show(want)}.${tip}`, show(want), show(got));
        return;
      }
      const t = m.makeIdMaker("track"), mix = m.makeIdMaker("mix");
      const two = [t(), t(), mix(), t()];
      const want2 = ["track-1", "track-2", "mix-1", "track-3"];
      if (!same(two, want2)) {
        const tip = /^mix-[2-9]/.test(String(two[2])) ? " The two makers share one count, so the variable lives outside makeIdMaker. Declare it inside makeIdMaker: each call to makeIdMaker then gets a count of its own." : "";
        fail("id_maker", `with two makers, t(), t(), mix(), t() gave ${show(two)}, but it should be ${show(want2)}.${tip}`, show(want2), show(two));
        return;
      }
      pass("id_maker");
    } catch (e) {
      fail("id_maker", `calling the function from makeIdMaker threw ${e.name}: ${e.message}`);
    }
  }],
  "modules-and-json": ["12-modules-and-json/playlist.js", (m) => {
    const songs = [{ title: "Monsoon Drive", seconds: 245 }, { title: "Neon Lanes", seconds: 198 }];
    if (typeof m.savePlaylist !== "function") fail("save_playlist", "savePlaylist is not exported. Keep it in module.exports at the bottom of the file.");
    else {
      const got = m.savePlaylist("Rainy day", structuredClone(songs));
      let parsed;
      try { parsed = typeof got === "string" ? JSON.parse(got) : undefined; } catch { parsed = undefined; }
      if (typeof got !== "string") fail("save_playlist", `savePlaylist gave back ${typeof got === "object" ? "an object" : show(got)}, but it should give back text: JSON.stringify turns an object into JSON text.`);
      else if (parsed === undefined) fail("save_playlist", `savePlaylist gave back ${show(got)}, which is not JSON. Build an object, then JSON.stringify it.`);
      else if (parsed.name !== "Rainy day" || parsed.count !== 2 || !same(parsed.songs, songs)) fail("save_playlist", `the JSON holds ${show(parsed)}, but it should hold name "Rainy day", count 2 and the two songs.`, show({ name: "Rainy day", count: 2, songs }), show(parsed));
      else if (JSON.parse(m.savePlaylist("Empty", [])).count !== 0) fail("save_playlist", "a playlist with no songs should have count 0.");
      else pass("save_playlist");
    }
    const two = JSON.stringify({ name: "Rainy day", count: 2, songs });
    if (cases("load_playlist", m, "loadPlaylist", [[[two], ["Monsoon Drive", "Neon Lanes"]], [['{"name":"Quiet","songs":[]}'], []], [['{"name":"Old"}'], []]], (a, got) =>
      a[0] === '{"name":"Old"}' ? "This JSON has no songs at all: playlist.songs is undefined. Use ?? [] before map." : typeof got === "string" ? "Parse the text first: JSON.parse(text)." : "")) pass("load_playlist");
  }],
  "10-errors": ["13-errors/ages.js", (m) => {
    let ok = cases("parse_age", m, "parseAge", [[["17"], 17], [[" 42 "], 42], [["0"], 0], [["150"], 150]]);
    for (const [bad, kind] of ok ? [["abc", TypeError], ["12.5", TypeError], ["", TypeError], ["-1", [TypeError, RangeError]], ["151", RangeError]] : []) {
      try {
        const got = m.parseAge(bad);
        fail("parse_age", `parseAge(${show(bad)}) returned ${show(got)}; it should throw a ${[].concat(kind).map((k) => k.name).join(" or ")}.`); ok = false; break;
      } catch (e) {
        // "-1" may be read as "not digits only" (TypeError) or "a number out of range" (RangeError): both pass (28 November).
        const kinds = [].concat(kind);
        if (!kinds.some((k) => e instanceof k)) { fail("parse_age", `parseAge(${show(bad)}) threw a ${e.name}; it should be a ${kinds.map((k) => k.name).join(" or ")}.`, kinds.map((k) => k.name).join(" or "), e.name); ok = false; break; }
        if (!String(e.message).includes(bad.trim() || "\"\"") && bad !== "") { fail("parse_age", `The message for ${show(bad)} should name the value, so people know which one was wrong.`); ok = false; break; }
      }
    }
    if (ok) pass("parse_age");
    if (cases("safe_sum", m, "safeSum", [[[["10", "x", "2.5", ""]], { total: 12.5, bad: ["x", ""] }], [[["1", "2"]], { total: 3, bad: [] }], [[[]], { total: 0, bad: [] }]], (a, got) =>
      got && got.total === 12.5 && got.bad && got.bad.length === 1 ? "An empty string is not a number either, even though Number(\"\") gives 0." : "")) pass("safe_sum");
  }],
  "11-classes": ["14-classes/bank.js", (m) => {
    try {
      const a = new m.BankAccount("Riya");
      a.deposit(500);
      a.withdraw(200);
      if (a.balance !== 300) throw new Error(`after deposit(500) and withdraw(200) the balance is ${a.balance}, but it should be 300`);
      for (const [label, act] of [["deposit(0)", () => a.deposit(0)], ["deposit(-5)", () => a.deposit(-5)], ["withdraw(1000)", () => a.withdraw(1000)], ["withdraw(-1)", () => a.withdraw(-1)]]) {
        let threw = null;
        try { act(); } catch (e) { threw = e; }
        if (!(threw instanceof RangeError)) throw new Error(`${label} should throw a RangeError${threw ? `, not a ${threw.name}` : ""}`);
        if (a.balance !== 300) throw new Error(`${label} changed the balance to ${a.balance}; a refused amount must leave it at 300`);
      }
      pass("bank_account");
    } catch (e) {
      fail("bank_account", e.message + ".");
    }
    try {
      const c = new m.Circle(2);
      if (typeof c.area !== "function") throw new Error("Circle has no area() method yet");
      const got = m.totalArea([new m.Rect(3, 4), new m.Circle(1)]);
      if (got !== 15.14) throw new Error(`totalArea([Rect(3, 4), Circle(1)]) gave ${show(got)}, but it should be 15.14 (12 + 3.14...)`);
      if (m.totalArea([]) !== 0) throw new Error("totalArea([]) should be 0");
      pass("total_area");
    } catch (e) {
      fail("total_area", e.message + ".");
    }
  }],
  "12-async": ["15-async/prices.js", async (m) => {
    try {
      let running = 0, most = 0;
      const fetchPrice = (item) => {
        running++; most = Math.max(most, running);
        return new Promise((ok) => setTimeout(() => { running--; ok(item.length * 5); }, 150 - item.length * 10));
      };
      const started = Date.now();
      const got = await m.fetchAll(["cookie", "bun", "samosa", "poha"], fetchPrice);
      if (Array.isArray(got) && got.some((p) => p instanceof Promise)) fail("fetch_all", "fetchAll gave back an array of promises (receipts), not prices. Wrap the array in Promise.all and await it.", show([30, 15, 30, 20]), "[Promise, Promise, Promise, Promise]");
      else if (!same(got, [30, 15, 30, 20])) fail("fetch_all", "The prices must come back in the order of the items. Promise.all keeps that order for you.", show([30, 15, 30, 20]), show(got));
      else if (most < 4) fail("fetch_all", `The fetches ran one after another (${Date.now() - started} ms). Start them all, then await them together.`, "4 at once", `${most} at once`);
      else pass("fetch_all");
    } catch (e) {
      fail("fetch_all", `fetchAll threw ${e.name}: ${e.message}`);
    }
    try {
      let calls = 0;
      const flaky = async () => { calls++; if (calls < 3) throw new Error(`try ${calls} failed`); return "ok"; };
      const got = await m.retry(flaky, 5);
      if (got !== "ok" || calls !== 3) throw new Error(`retry(flaky, 5) gave ${show(got)} after ${calls} tries; it should give "ok" on the third try`);
      let tries = 0, err = null;
      try { await m.retry(async () => { tries++; throw new Error(`fail ${tries}`); }, 2); } catch (e) { err = e; }
      if (!err) throw new Error("when every try fails, retry should throw");
      if (tries !== 2) throw new Error(`retry(task, 2) tried ${tries} times; it should try exactly 2`);
      if (err.message !== "fail 2") throw new Error(`it threw "${err.message}"; throw the last error ("fail 2")`);
      pass("retry");
    } catch (e) {
      fail("retry", e.message + ".");
    }
  }],
  "files-and-cli": ["16-files-and-cli/library.js", (m) => {
    const tmp = fs.mkdtempSync(path.join(os.tmpdir(), "labbox-cli-"));
    const csv = path.join(tmp, "mix.csv");
    fs.writeFileSync(csv, "title,seconds\nAlpha,100\n\nBeta,abc\n,90\nGamma,215\nDelta,-5\n");
    if (cases("read_playlist", m, "readPlaylist", [[[csv], [{ title: "Alpha", seconds: 100 }, { title: "Gamma", seconds: 215 }]]], (a, got) =>
      Array.isArray(got) && got.some((x) => typeof x.seconds === "string") ? "seconds should be a number: Number(seconds)." :
      Array.isArray(got) && got.some((x) => !x.title) ? "A row with no title is not a song: skip it." :
      Array.isArray(got) && got.length > 2 ? "Skip the header, blank lines, and seconds that are not a whole number (abc, -5)." : "")) {
      let threw = false;
      try { m.readPlaylist(path.join(tmp, "missing.csv")); } catch { threw = true; }
      if (threw) pass("read_playlist");
      else fail("read_playlist", "a missing file should throw. readFileSync does that for you: do not catch it inside readPlaylist.");
    }
    const run = (...args) => {
      const r = require("node:child_process").spawnSync(process.execPath, ["cli.js", ...args], { cwd: path.join(W, "16-files-and-cli"), encoding: "utf8", timeout: 15000 });
      return { out: r.stdout ?? "", err: r.stderr ?? "", code: r.status };
    };
    if (!fs.existsSync(path.join(W, "16-files-and-cli", "cli.js"))) { fail("playlist_cli", "16-files-and-cli/cli.js is missing from your workspace."); return; }
    const ok = run(csv);
    const want = "2 songs, 5:15 in all\nLongest: Gamma\n";
    const missing = path.join(tmp, "nope.csv");
    if (ok.code !== 0) fail("playlist_cli", `node cli.js mix.csv stopped with exit code ${ok.code}: ${firstError(ok.err) || "see Output"}.`);
    else if (ok.out !== want) fail("playlist_cli", `for a playlist of Alpha (100 s) and Gamma (215 s), node cli.js printed ${show(ok.out.trimEnd())}, but it should print two lines: "2 songs, 5:15 in all" and "Longest: Gamma".`, show(want.trimEnd()), show(ok.out.trimEnd()));
    else {
      const gone = run(missing);
      const none = run();
      if (gone.code !== 1 || !gone.err.includes(`File not found: ${missing}`)) fail("playlist_cli", `for a missing file, console.error should say "File not found: <path>" and the exit code be 1; got exit code ${gone.code} and ${show(gone.err.trim().split("\n")[0] ?? "")}.`);
      else if (/\n\s+at /.test(gone.err)) fail("playlist_cli", "for a missing file, show only the friendly message, not a stack trace: catch the ENOENT error.");
      else if (none.code !== 2 || none.err.trim() === "") fail("playlist_cli", `with no file name, print a usage line with console.error and exit with code 2; got exit code ${none.code}.`);
      else pass("playlist_cli");
    }
  }],
  "testing": ["17-testing/skip.js", (m) => {
    if (cases("fix_skip", m, "nextIndex", [[[0, 3], 1], [[1, 3], 2], [[2, 3], 0], [[4, 5], 0], [[0, 1], 0]], (a) =>
      a[0] === a[1] - 1 ? "After the last song, Skip goes back to position 0. The remainder operator % wraps around." : "")) pass("fix_skip");
    const test = path.join(W, "17-testing", "duration.test.js");
    if (!fs.existsSync(test)) { fail("test_duration", "17-testing/duration.test.js is missing. Your tests for formatDuration go there."); return; }
    const runWith = (variant) => {
      const dir = fs.mkdtempSync(path.join(os.tmpdir(), `labbox-test-${variant}-`));
      fs.copyFileSync(path.join("/check/tests/testing", variant, "duration.js"), path.join(dir, "duration.js"));
      fs.copyFileSync(test, path.join(dir, "duration.test.js"));
      const r = require("node:child_process").spawnSync(process.execPath, ["--test", "--test-reporter=spec", "duration.test.js"], { cwd: dir, encoding: "utf8", timeout: 30000 });
      return { code: r.status, out: (r.stdout ?? "") + (r.stderr ?? "") };
    };
    const good = runWith("good");
    if (good.code !== 0) {
      const line = good.out.split("\n").map((l) => l.trim()).find((l) => l.startsWith("✖") || l.includes("Error")) ?? "see Output";
      console.log(good.out);
      fail("test_duration", `your tests fail on the correct formatDuration, so one of them expects the wrong answer (${line}). Work it out from the rules again.`);
    } else if (runWith("nopad").code === 0) fail("test_duration", "your tests all pass even when formatDuration forgets the leading zero (245 seconds shown as 4:5). Test a song whose seconds are below ten.");
    else if (runWith("nohours").code === 0) fail("test_duration", "your tests all pass even when hours only start at two hours (3600 seconds shown as 60:00). Test exactly one hour.");
    else if (runWith("negative").code === 0) fail("test_duration", "your tests all pass even when formatDuration quietly gives 0:00 for -1 instead of refusing it. Test that a negative number throws, with assert.throws.");
    else pass("test_duration");
  }],
  "13-capstone": ["18-capstone/report.js", (m) => {
    const dir = fs.mkdtempSync(path.join(os.tmpdir(), "lb-"));
    process.chdir(dir); // the files below are named as a learner would name them
    const csv = "march.csv";
    fs.writeFileSync(csv, "date,category,amount\n2026-03-02,food,120\n2026-03-02,travel,40.50\n\n2026-03-03,food,80\n2026-03-04,food,abc\n2026-03-04,travel,\n2026-03-05,,30\n");
    if (cases("read_totals", m, "readTotals", [[[csv], { food: 200, travel: 40.5 }]], (a, got) =>
      got && "" in got ? "A row with no category cannot be counted: skip it." : "Skip the header, blank lines and amounts that are not numbers.")) pass("read_totals");
    const five = "five.csv";
    fs.writeFileSync(five, "date,category,amount\n2026-03-02,food,120\n2026-03-03,,45\n2026-03-03,travel,abc\n2026-03-04,rent,18000\n");
    const blank = "blank.csv";
    fs.writeFileSync(blank, "date,category,amount\n\n2026-03-02,food,10\n2026-03-02,food,x\n");
    const empty = "empty.csv";
    fs.writeFileSync(empty, "date,category,amount\n");
    // An empty amount is bad too, though Number("") is 0 (chapter 14's trap; the real file's line 16). Added 28 November.
    const gap = "gap.csv";
    fs.writeFileSync(gap, "date,category,amount\n2026-03-02,food,10\n2026-03-03,food,\n");
    if (cases("monthly_report", m, "monthlyReport", [
      [[five], { total: 18120, count: 2, average: 9060, perCategory: { food: 120, rent: 18000 }, badLines: [3, 4] }],
      [[blank], { total: 10, count: 1, average: 10, perCategory: { food: 10 }, badLines: [4] }],
      [[empty], { total: 0, count: 0, average: 0, perCategory: {}, badLines: [] }],
      [[gap], { total: 10, count: 1, average: 10, perCategory: { food: 10 }, badLines: [3] }],
    ], (a, got) => a[0] === blank && got && same(got.badLines, [3]) ? "Line numbers count the blank line too: use the line's place in the file (index + 1)." : a[0] === empty ? "No rows: the average is 0, not NaN." :
      a[0] === gap ? "A row with an empty amount is a bad line too, even though Number(\"\") gives 0 (chapter 14)." : "")) pass("monthly_report");
  }],
};

const TASKS = {
  "hello-js": ["hello_mixtape", "fix_first_errors"], "finding-bugs": ["fix_total_length", "fix_can_add"], "modules-and-json": ["save_playlist", "load_playlist"],
  "01-first-program": ["greet", "total_minutes"], "02-values-and-types": ["percent", "format_rupees"],
  "03-decisions": ["grade", "leap_year"], "04-loops": ["sum_to", "count_vowels"], "05-strings": ["count_words", "clean_name"],
  "06-arrays": ["top_n", "unique"], "07-objects": ["cart_total", "with_discount"], "08-objects-and-sets": ["word_counts", "common_items"],
  "09-array-methods": ["passing", "sort_by_length"], "closures": ["same_tracks", "id_maker"], "10-errors": ["parse_age", "safe_sum"], "11-classes": ["bank_account", "total_area"],
  "12-async": ["fetch_all", "retry"], "files-and-cli": ["read_playlist", "playlist_cli"], "testing": ["fix_skip", "test_duration"], "13-capstone": ["read_totals", "monthly_report"],
};

(async () => {
  const only = process.env.LABBOX_CHAPTER;
  for (const [chapter, [file, run]] of Object.entries(CHAPTERS)) {
    if (only && only !== chapter) continue;
    let mod;
    try {
      if (file) mod = load(file);
    } catch (e) {
      const why = e.code === "MODULE_NOT_FOUND" ? `${file} is missing from your workspace.` : `${file} could not be loaded: ${e.name}: ${e.message.split("\n")[0]}. Run node ${file} in the terminal to see the line.`;
      for (const t of TASKS[chapter]) report(t, false, "Not yet: " + why);
      continue;
    }
    try {
      await run(mod);
    } catch (e) {
      for (const t of TASKS[chapter]) report(t, false, `Not yet: the check stopped with ${e.name}: ${e.message}`);
    }
  }
})();

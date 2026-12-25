// Hidden checks for JavaScript from zero. One @@RESULT line per task; never prints the solution.
// Every task runs in a Node process of its own (node check.js <task id>) and loads only its own file, so a crash, an
// endless loop or a process.exit() in one task never spoils the other task's result.
// LABBOX_CHAPTER (set by LabBox) limits the run to the chapter being checked.
const path = require("node:path");
const fs = require("node:fs");
const os = require("node:os");
const vm = require("node:vm");
const { AsyncLocalStorage } = require("node:async_hooks");
const { spawnSync } = require("node:child_process");

const W = process.env.LABBOX_WORKSPACE || "/check/workspace";
const SECONDS_PER_TASK = 15; // three tasks a chapter stay below the 60 seconds LabBox gives the whole check, also on a busy server

// ---------- comparing two values ----------

const isObject = (v) => v !== null && typeof v === "object";
const kind = (v) => Object.prototype.toString.call(v).slice(8, -1); // "Object", "Array", "Set", "Promise", "Number"...
const has = (v, key) => Object.hasOwn(v, key) && v[key] !== undefined; // a property that holds undefined counts as missing, as in JSON
const keysOf = (v) => Object.keys(v).filter((key) => has(v, key));

/** The same values, whatever order an object's properties were written in: { title, seconds } is { seconds, title }. */
function same(got, want) {
  if (got === want || (Number.isNaN(got) && Number.isNaN(want))) return true;
  if (!isObject(got) || !isObject(want) || kind(got) !== kind(want)) return false;
  if (Array.isArray(want)) return got.length === want.length && want.every((x, i) => same(got[i], x));
  if (kind(want) !== "Object") return false; // no task asks for a Set, a Map or a promise
  const keys = keysOf(want);
  return keysOf(got).length === keys.length && keys.every((key) => has(got, key) && same(got[key], want[key]));
}

/** got without the properties that want does not have. Their names go into more. */
function asked(got, want, more) {
  if (Array.isArray(got) && Array.isArray(want)) return got.map((x, i) => asked(x, want[i], more));
  if (kind(got) !== "Object" || kind(want) !== "Object") return got;
  keysOf(got).filter((key) => !has(want, key)).forEach((key) => more.add(key));
  return Object.fromEntries(keysOf(want).filter((key) => has(got, key)).map((key) => [key, asked(got[key], want[key], more)]));
}

// ---------- showing values, and what is different ----------

const name = (key) => (/^[A-Za-z_$][\w$]*$/.test(key) ? key : JSON.stringify(key));
const a = (word) => `${/^[AEIOU]/i.test(word) ? "an" : "a"} ${word}`; // "a TypeError", "an Error"
const many = (n, one, more = `${one}s`) => `${n} ${n === 1 ? one : more}`;
/** The properties of v: first those that `like` has too, in like's order, so that two objects are easy to compare. */
const lined = (v, like) => {
  const first = kind(like) === "Object" ? keysOf(like).filter((key) => Object.hasOwn(v, key)) : [];
  return [...first, ...Object.keys(v).filter((key) => !first.includes(key))];
};

/** Text in quotes; in single quotes when it holds double ones, as JSON text does. */
const quoted = (s) => (s.includes("\"") && !s.includes("'") ? `'${JSON.stringify(s).slice(1, -1).replaceAll("\\\"", "\"")}'` : JSON.stringify(s));

/** A value on one line, the way the lessons write it: { title: "Alpha", seconds: 100 }. */
function show(v, like, depth = 0) {
  if (typeof v === "string") return quoted(v);
  if (typeof v === "function") return "a function";
  if (typeof v === "bigint") return `${v}n`;
  if (!isObject(v)) return String(v); // numbers, true, false, null, undefined, NaN
  if (depth > 4) return "...";
  const inside = (x, l) => show(x, l, depth + 1);
  if (Array.isArray(v)) return `[${Array.from(v, (x, i) => inside(x, like?.[i])).join(", ")}]`;
  if (v instanceof Error) return `${a(v.name)}: ${v.message}`;
  if (v instanceof Promise) return "a promise";
  if (v instanceof Set) return `Set(${v.size}) { ${[...v].map((x) => inside(x)).join(", ")} }`;
  if (v instanceof Map) return `Map(${v.size}) { ${[...v].map(([k, x]) => `${inside(k)} => ${inside(x)}`).join(", ")} }`;
  const parts = lined(v, like).map((key) => `${name(key)}: ${inside(v[key], like?.[key])}`);
  return parts.length ? `{ ${parts.join(", ")} }` : "{}";
}

/** The same for the two boxes "Expected" and "Got": a long array or object gets one line per item or property. */
function box(v, like) {
  const one = show(v, like);
  if (one.length <= 48 || !["Array", "Object"].includes(kind(v))) return one;
  if (Array.isArray(v)) return `[\n${v.map((x, i) => `  ${show(x, like?.[i])}`).join(",\n")}\n]`;
  return `{\n${lined(v, like).map((key) => `  ${name(key)}: ${show(v[key], like?.[key])}`).join(",\n")}\n}`;
}

/** `the text "33.3"` and `the number 33.3` when the kinds differ, so that nobody has to spot two small quotes. */
const typed = (v) => (typeof v === "string" ? `the text ${show(v)}` : typeof v === "number" && !Number.isNaN(v) ? `the number ${show(v)}` : show(v));
const isBut = (got, want, is = "is") => (typeof got !== typeof want && !isObject(want) && got !== undefined
  ? `${is} ${typed(got)}, but it should be ${typed(want)}` : `${is} ${show(got, want)}, but it should be ${show(want)}`);

/** Where a value stands: "average", "perCategory.radio", "badLines[0]", "seconds of the item at position 1". */
const place = (where) => (where.length === 0 ? "it"
  : typeof where[0] === "number" ? [where.slice(1).map(name).join("."), `the item at position ${where[0]}`].filter(Boolean).join(" of ")
  : where.map((step, i) => (typeof step === "number" ? `[${step}]` : `${i ? "." : ""}${name(step)}`)).join(""));

/** The first difference between two values, in words: "average is 3.3333333333333335, but it should be 3.33". */
function difference(got, want, where = []) {
  const it = place(where);
  if (Array.isArray(want) && Array.isArray(got)) {
    if (got.length !== want.length) return `${it} has ${many(got.length, "item")}, but it should have ${want.length}`;
    const i = want.findIndex((x, n) => !same(got[n], x));
    return difference(got[i], want[i], [...where, i]);
  }
  if (kind(want) === "Object" && kind(got) === "Object") {
    for (const key of keysOf(want)) {
      if (!has(got, key)) {
        const close = keysOf(got).find((k) => k.toLowerCase() === key.toLowerCase());
        return `${place([...where, key])} is missing${close ? `, there is only ${name(close)}: capital and small letters are different letters` : ""}`;
      }
      if (!same(got[key], want[key])) return difference(got[key], want[key], [...where, key]);
    }
    return `${it} has a property that should not be there, ${name(keysOf(got).find((key) => !has(want, key)))}`;
  }
  return `${it} ${isBut(got, want)}`;
}

/** Help for slips that can happen in any task. */
function anyTip(got, want) {
  if (got === undefined) return "undefined means that the function gave nothing back. Does every path end with a return?";
  if (got instanceof Promise) return "A promise is not the value itself: is there an async that should not be there?";
  if (typeof want === "number" && typeof got === "number" && Math.abs(got - want) < 0.01) return "The number is right, but it is not rounded yet.";
  if (typeof want === "number" && typeof got === "string") return "That is a text, and the task wants a number. + joins as soon as one side is a text, and toFixed and a template literal always make a text.";
  if (typeof want === "boolean" && typeof got !== "boolean") return `Give back true or false${typeof got === "string" ? ", without quotes: in quotes it is only a text" : ""}.`;
  if (Array.isArray(want) && isObject(got) && !Array.isArray(got)) return `Give back an array, not ${a(kind(got) === "Object" ? "object" : kind(got))}.`;
  return "";
}

// ---------- reporting ----------

// What each task teaches when it passes (Content standard: passes teach too). True for every right answer, however it is written.
const PASS = {
  hello_mixtape: "Mixtape said its first words: Node ran your file from top to bottom, one line after the other.",
  fix_first_errors: "Two different errors fixed: a SyntaxError (nothing ran) and a ReferenceError (it stopped at that line). You read both like a detective.",
  greet: "Your first function: it takes a name and gives back new text. Whoever calls it decides what to do with that text.",
  total_minutes: "The hours became minutes first, then the rest was added. JavaScript does * before +, just like school maths.",
  percent: "A guarded division: a total of 0 is answered before anything is divided, and the rest is rounded to one decimal, as a number.",
  format_rupees: "The ₹ sign and exactly two decimals, every time: ₹12.50, never ₹12.5. That is what money needs.",
  grade: "Impossible marks are refused, and every mark from 0 to 100 gets exactly one grade.",
  leap_year: "All three rules together: 2024 is a leap year, 1900 is not, 2000 is.",
  sum_to: "1 to n added up, and 0 for anything below 1. A running total like this also adds up prices, marks and minutes.",
  count_vowels: "Every vowel counted, capitals too. In lower-case text one check covers both cases.",
  fix_total_length: "Found it: the loop started at position 1 and skipped the first song. Off-by-one bugs are very common, and now you can catch one.",
  fix_can_add: "Fixed: at the limit there is no room left. Boundaries (> or >=) are where bugs love to hide, and printing the values shows them.",
  count_words: "Spaces, tabs, new lines, empty text: all counted right. The empty text is the case that is easy to miss, and you did not.",
  clean_name: "Tidy: nothing at the ends, one space between words, capitals where they belong. Split, change each piece, join: you will use that often.",
  top_n: "The biggest first, and the caller's array is untouched. Changing data you were only lent is a common bug.",
  unique: "Each item once, in the order it first appeared. Chapter 10 shows a ready-made tool for this: the Set.",
  cart_total: "Price times quantity for every line, all of it added up: the heart of every shopping cart and invoice.",
  with_discount: "A new object with the lower price, and the old one untouched: whoever lent you the item gets no surprise.",
  word_counts: "Each word once as a key, its count as the value. The same pattern counts votes, visitors and errors in a log.",
  common_items: "What both lists share, each once, sorted. A Set makes the question \"is it in there?\" fast, however long the list is.",
  passing: "The marks of 40 or more, in their order, 40 itself included. With filter, that is one readable line.",
  sort_by_length: "Shortest first, ties in alphabetical order, and the caller's array untouched. sort changes the array it is called on, so that matters.",
  top_artists: "A long list of plays became a short list of names: the times added up, put in order, cut off after n. Nobody showed you the way: you found it.",
  same_tracks: "You compared what the two arrays hold. === alone only asks \"is it the same array?\"",
  id_maker: "Each maker remembers its own count between calls, and no other code can touch it. That is a closure, and JavaScript uses them everywhere.",
  save_playlist: "A playlist turned into JSON text: now it can go into a file, a database or across the internet.",
  load_playlist: "The text became an object again, and a file without songs gave an empty list instead of a crash. Web pages and servers talk to each other in JSON like this.",
  parse_age: "Clear errors for bad input: the right type of error, and a message that names the value.",
  safe_sum: "Robust: good values added, bad ones reported, nothing crashes.",
  bank_account: "The private #balance changes only through your two methods, and both refuse a bad amount before they touch it.",
  total_area: "Different classes, one method name: every shape answers area() in its own way.",
  fetch_all: "Every price was asked for at once, and they came back in the items' order: four waits in the time of the slowest one.",
  retry: "It stops at the first success, never tries more often than it was told, and throws the last error when nothing worked. Programs treat a shaky network like this.",
  read_playlist: "You read a real, messy file and kept only the good rows, with seconds as numbers. A missing file still throws, as it should.",
  playlist_cli: "A real command-line tool: a clean summary, a usage line, a friendly message for a missing file and the right exit codes.",
  fix_skip: "Red to green: the failing test told you exactly what was wrong. Now it guards the rule for good.",
  test_duration: "Your tests pass on the real formatDuration and caught all three planted bugs. That is what good tests do.",
  read_totals: "You read a real, messy file and skipped what you could not use, without crashing.",
  monthly_report: "A complete report from messy data, rounded, with the right line numbers. That was the last task of JavaScript from zero: well done.",
};

const print = (r) => console.log("@@RESULT " + JSON.stringify(r));
let send = print; // while one task is checked, its result waits until the very end: see checkOne
/** remark: something small that is left to tidy up. The answer is right all the same. */
const pass = (task, remark = "") => send({ task, passed: true, message: `${PASS[task]} ${remark}`.trim() });
/** expected and got are the texts of the two boxes under the message. Gives back false, so a check can say: return fail(...). */
function fail(task, message, expected, got) {
  send({ task, passed: false, message: `Not yet: ${message.trim()}`, ...(expected === undefined ? {} : { expected: String(expected), actual: String(got) }) });
  return false;
}
const notExported = (task, fn) => fail(task, `${fn} is not exported. Keep it in module.exports at the bottom of the file.`);

/** " (line 12)": where in the learner's file an error happened, when the error's text says so. */
function lineIn(file, text) {
  const at = file && new RegExp(`${path.basename(file).replace(/\./g, "\\.")}:(\\d+)`).exec(String(text));
  return at ? ` (line ${at[1]})` : "";
}
const NO_SUCH_NAME = "That name does not exist there. Is it spelled the same everywhere? A let or const made inside { } exists only inside them.";
/** What the usual SyntaxErrors mean. Every text was tried in Node 26; the ones of JSON.parse are longer and do not match. */
const GRAMMAR = [
  [/^Unexpected end of input$/, "Something is opened and never closed: a {, a ( or a backtick. Node notices it only at the end of the file, so look further up, first at the part that you changed last."],
  [/^Unexpected token '\}'$/, "Either there is one } too many, or a ( above it is still open."],
  [/^Unexpected token '\{'$/, "Look at what stands before this {. else if is two words, a question stands in round brackets, a plain else has no question, and a function starts with the word function."],
  [/^Unexpected token 'else'$/, "An else stands directly after the } of its if, without a ; between them."],
  [/^Unexpected token '(<|>|<=|>=|===?|!==?)'$/, "Behind && and behind || a whole question begins again, so the name stands in front of that sign too."],
  [/^Unexpected token '\.'$/, "Three dots make a spread, ...item, and two are none. And between { and } a property has a plain name, without a dot in it."],
  [/^Rest parameter must be last formal parameter$/, "JavaScript took this { } for the body of the function. When an arrow gives back an object, round brackets stand around it: => ({ ... })."],
  [/^Unexpected token '='$/, "Is there a space in the middle of >=, <= or ===, or an = too many?"],
  [/^Unexpected identifier/, "Something is missing just before that word: a round bracket, a comma, a quote, or && or || (JavaScript does not know the words and, or)."],
  [/^missing \) after argument list$/, "A ( that was opened here or further up is not closed, or a comma or a quote is missing between two values."],
  [/^Invalid left-hand side in assignment$/, "One = stores a value, and there is nothing here that could hold one. To compare, write ===."],
  [/^Invalid shorthand property initializer$/, "In an object, a : stands between a name and its value, not a =."],
  [/^Identifier '.*' has already been declared$/, "The name is made twice with let or const in the same place: leave out the second let or const. (And between the parts of a for stands a ;, not a comma.)"],
  [/^Missing initializer in const declaration$/, "A const gets its value in the same line. If the value comes later, make the name with let."],
  [/^Invalid or unexpected token$/, "Most often a quote is not closed in its line, or it is a curly quote copied from somewhere: JavaScript wants the straight ones."],
  [/^Private field '#.*' must be declared/, "A private field is named at the top of its class, such as #balance = 0;, and spelled the same everywhere."],
];
const grammarTip = (text) => GRAMMAR.find(([says]) => says.test(text))?.[1] ?? "";
/** Return in place of return, or def in place of function: the first word of a line that Node could not read. "" for every other line. */
function wordTip(line) {
  const first = /^\s*([A-Za-z]+)/.exec(line)?.[1] ?? "";
  if (first !== first.toLowerCase() && ["return", "if", "else", "for", "while", "function", "const", "let", "class", "try", "throw", "new", "true", "false", "null", "undefined"].includes(first.toLowerCase())) return `JavaScript's own words have small letters: ${first.toLowerCase()}, and not ${first}.`;
  if (/=>\s*await\b/.test(line) && !/\basync\b[^=]*=>/.test(line)) return "await works only inside a function that is marked async, and the small arrow function in this line is not. Start the work there without await, and wait once, for all of it, outside the arrow.";
  if (/\b\d+\.to[A-Z]\w*\(/.test(line)) return "JavaScript takes the dot right behind a number for a decimal point. Put round brackets around the whole calculation, and the dot behind them.";
  return /^\s*(def|func|fn|fun) \w+ *\(/.test(line) ? "In JavaScript, a function starts with the word function, and its body stands between { and }." : "";
}

/** Help for an error that says little to a beginner, or "". file: the learner's file, for help that depends on what is written there. */
function errorTip(e, file) {
  const says = String(e?.message), source = file ? fs.readFileSync(path.join(W, file), "utf8") : "";
  if (e?.name === "SyntaxError") {
    const line = source.split("\n")[Number(/\d+/.exec(lineIn(file, e.stack))?.[0]) - 1] ?? "";
    return /^Unexpected identifier/.test(says) && /^\s+function \w+\(/.test(line) && /^class /m.test(source) ? "Inside a class, a method is written without the word function." : wordTip(line) || grammarTip(says);
  }
  if (e?.name === "ReferenceError") {
    const lost = /^(\w+) is not defined$/.exec(says)?.[1];
    if (lost && wordTip(lost)) return wordTip(lost);
    if (!lost) return /^Cannot access/.test(says) ? "The name is used before the line that makes it with let or const has run." : "";
    if (["parse", "stringify"].includes(lost)) return `${lost} belongs to JSON, so JSON and a dot stand in front of it.`;
    if (/^(json|math|number|object|array)$/i.test(lost)) return `Capital and small letters are different letters: it is ${lost.toLowerCase() === "json" ? "JSON, all in capitals" : lost[0].toUpperCase() + lost.slice(1).toLowerCase()}.`;
    const wants = new RegExp(`\\.(filter|map|find|some|every|forEach)\\( *${lost} *\\)`).exec(source)?.[1];
    if (wants) return `${wants} wants a small function in its brackets, and ${lost} is only a word there. Give one item a name, then write the arrow, and then what you want from that item.`;
    const own = new RegExp(`this\\.#?${lost}\\b`).exec(source)?.[0];
    if (own) return `Inside a class, the data of an object needs this. in front of its name: ${own}.`;
    if (new RegExp(`\\.(filter|map|find|some|every)\\(\\s*${lost}\\b(?!\\s*(=>|\\)|,))`).test(source)) return `The brackets need a function there. Give one item a name first, then write the arrow, then the question: (${lost}) => ...`;
    if (new RegExp(`\\.(sort|toSorted)\\( *[\\w.]+ *- *${lost}\\b|\\.(sort|toSorted)\\( *${lost}[\\w.]* *- *\\w+`).test(source)) return "sort wants a small function that compares two items, and this is only its second half. The two names in brackets and the arrow stand in front: (a, b) =>.";
    if (new RegExp(`[!=]==? *${lost}\\b`).test(source)) return `Without quotes, ${lost} is a name, and nothing has that name. If it is meant as a text, it stands in quotes.`;
    return NO_SUCH_NAME;
  }
  const readOnly = /^Cannot set property (\w+) of .* which has only a getter$/.exec(says)?.[1];
  if (readOnly) return `${readOnly} has only a getter, so it can be read and not changed.${source.includes(`#${readOnly}`) ? ` Change the private field behind it: this.#${readOnly}.` : ""}`;
  if (/^Cannot read properties of null/.test(says) && /\.match\(/.test(source)) return "match gives back null when nothing in the text fits the pattern, and null has no properties. Ask about that before you go on.";
  const noMethod = /(?:^|\.)(\w+) is not a function/.exec(says)?.[1] ?? "";
  if (e?.code === "ENOENT" && e.path && ["\"", "'", "`"].some((q) => source.includes(`(${q}${e.path}${q}`))) return `The name ${e.path} stands in your code. Open the file whose path the function was given, whatever it is called.`;
  if (noMethod === "split" && /\breadFile\(/.test(source)) return "readFile gives you a promise, and that is no text yet. readFileSync waits for the file and gives back its text.";
  if (noMethod === "split" && /readFileSync\(/.test(source) && !/utf-?8/i.test(source)) return "Without \"utf8\" behind the path, readFileSync gives back the raw bytes of the file and no text.";
  if (/^(toLowerCase|toUpperCase|trim|split|charAt)$/.test(noMethod)) return `${noMethod} belongs to a text, and what stands in front of its dot is none. If it is a list, take the texts out of it one by one.`;
  if (noMethod && says === `${noMethod} is not a function` && new RegExp(`\\b${noMethod}(\\[|\\.length)`).test(source)) return `Round brackets call a function. What stands at a position of a list is read with square brackets: ${noMethod}[...].`;
  const other = { append: "An array takes a new item at its end with push.", copy: "An array has no copy method. Three dots in square brackets, [...array], make a new array with the same items.", contains: "The question whether something is inside is asked with includes.", len: "How many there are stands in length, without brackets.", size: "How many items an array has stands in length, without brackets.", sorted: "The method is called sort, and it changes the array itself. toSorted gives back a new, sorted array.", reversed: "The method is called reverse, and it changes the array itself." }[noMethod];
  if (other) return other;
  if (noMethod === "add" && !/new Set\(/.test(source)) return "add belongs to a Set. An array takes a new item with push.";
  const written = /^(?:string )?"([^"]*)" is not a function$/.exec(says)?.[1];
  if (written) return `In quotes, ${written} is only a text, and here a function is needed: a name for one item, the arrow, and then the question, all without quotes.`;
  if (noMethod === "has") return "has belongs to a Set or a Map. An array answers the same question with includes. Or make a Set of the array first.";
  if (noMethod === "includes" && /new Set\(/.test(source)) return "A Set answers that question with has. includes belongs to arrays and texts.";
  if (noMethod === "push" && /new Set\(/.test(source)) return "A Set has add. push belongs to arrays.";
  if (/^(filter|map|sort|toSorted|join|slice)$/.test(noMethod) && /new Set\(/.test(source)) return `${noMethod} belongs to arrays, and a Set is none. Square brackets with three dots in them, [...set], make an array of a Set.`;
  if (/^(filter|map|sort|toSorted|slice|forEach|reduce)$/.test(noMethod) && /= *\{ *\}/.test(source)) return `${noMethod} belongs to arrays, and an object made with { } is none. Object.entries(...) makes an array of its pairs, a key and its value each (chapter 10).`;
  return /^Assignment to constant variable/.test(says) ? "A const keeps its value. If the value has to change, make the name with let."
    : /is not iterable/.test(says) && /= *\{ *\}/.test(source) ? "for...of and [...] cannot walk through an object made with { }. Object.entries(...) makes an array of its pairs, a key and its value each (chapter 10)."
    : /is not iterable/.test(says) ? "for...of and [...] walk through a text, an array, a Set or a Map, and this is none of them. For a number, use a for loop with a counter. A method such as toLowerCase has to be called, with ( ), before it gives you anything."
    : /\.length is not a function/.test(says) ? "length is a property, not a method: write it without ( )."
    : /\.toFixed is not a function/.test(says) ? "toFixed belongs to a number, and what stands in front of the dot is a text by now. Call toFixed first, and join the texts after that."
    : /^Class constructor \w+ cannot be invoked without 'new'/.test(says) ? "An object is made from a class with the word new in front."
    : /^Invalid array length/.test(says) ? "The array grew far too long. Is there a loop that never ends?"
    : /^Maximum call stack/.test(says) ? "The function calls itself again and again, without an end." : "";
}

/** What stands between the bracket at position i and the one that closes it. */
function inBrackets(code, i) {
  let depth = 0;
  for (let j = i; j < code.length; j++) {
    if ("([{".includes(code[j])) depth += 1;
    if (")]}".includes(code[j])) depth -= 1;
    if (depth === 0) return code.slice(i + 1, j);
  }
  return code.slice(i + 1);
}
/** Slips that JavaScript accepts without a word, and that are never what somebody meant. They are looked for in the text of the
 * learner's own function, and only after it gave a wrong answer. */
function silentSlip(fn) {
  const code = String(fn).replace(/\/\/.*|\/\*[^]*?\*\//g, "");
  const bare = code.replace(/`[^`]*`|"[^"\n]*"|'[^'\n]*'/g, "\"\""); // texts are emptied, so that nothing inside them is taken for code
  const pushed = /(\b\w+) = \1\.push\(/.exec(bare)?.[1];
  if (pushed) return `push adds to the array itself and gives back the new length, a number. Do not store that in ${pushed}, or the array is lost: write the push without ${pushed} = in front.`;
  if (/\b(if|while) *\((?:[^()]*(?:\|\||&&))? *[\w.[\]]+ *=>|\breturn \w+ *=> *\d|=> *\w+ *=> *\d/.test(bare)) return "The sign => does not compare: it makes a small function, and a function always counts as true. Greater than or equal is written >=.";
  if (/[\w.\])] *[<>]=? *[\w.]+ *[<>]=? *[\w.(]/.test(bare.replaceAll("=>", ""))) return "JavaScript cannot compare three values in a row. It compares the first two, gets true or false, and compares that with the third. Ask two questions, with && or || between them.";
  if (/(?:[!=]==?|[<>]=?) *(\( *)?[\w".[\]]+ *(\|\||&&) *(""|\d+) *(\)|\|\||&&)/.test(bare)) return "|| and && join whole questions, not values: write the name and the comparison again on each side. A text or a number that stands there alone counts as true.";
  const fixed = /(?:^|[(&|,]|return) *(\d+ *[!=]==? *\d+)/m.exec(bare)?.[1];
  if (fixed) return `${fixed} compares two fixed numbers, so its answer never changes. The name belongs into that question too.`;
  const stored = /\bif *\((?:[^()]|\([^()]*\))*?([\w.[\]]+) *=(?![=>]) *([\w"]+)/.exec(bare.replace(/[!=<>]=+/g, "  "));
  if (stored) return `One = in the brackets of an if stores a value and compares nothing: ${stored[1]} is changed there, and the if then looks at the stored value alone. To compare, write ===, or >= for "at least".`;
  if (/\breturn *\(? *[\w.]+ *=(?![=>])/.test(bare)) return "One = stores a value and compares nothing. The answer to a question comes from ===, <, <=, > or >=.";
  const byItem = /\bfor *\( *(?:const|let|var) (\w+) of (\w+) *\)[^]*?\b\2\[\1\]/.exec(bare);
  if (byItem) return `for...of hands out the things themselves, one on each lap, and not their positions. So ${byItem[1]} is one of them already, and it needs no ${byItem[2]}[...] around it.`;
  const cutOff = /(?<!\} *)\b(if|for|while) *\((?:[^()]|\((?:[^()]|\([^()]*\))*\))*\) *;/.exec(bare)?.[1];
  if (cutOff) return `The ; right behind the brackets of ${cutOff} ends the ${cutOff === "if" ? "if" : "loop"} at once, so the block below it does not belong to it any more. Leave that ; out.`;
  if (/\bswitch *\( *(?!true\b)[^)]*\)\s*\{\s*case [^:]*[<>]/.test(bare)) return "A case asks only whether its value is exactly equal to the one in the switch, and a comparison there is just true or false. For questions with < and >, take if and else if.";
  if (/\bcase [^:]*:\s*\w+ = [^;]*;\s*(case|default)\b/.test(bare)) return "A case runs on into the next one, until a break stops it. So the last line wins: each case needs a break; at its end.";
  if (/[!=]==? *(Number\.)?NaN\b|\bNaN *[!=]==?/.test(bare)) return "Nothing is ever equal to NaN, not even NaN itself, so that question always gets the same answer. Ask Number.isNaN(...).";
  if (/\b(if|while) *\( *!? *[\w."]+\.indexOf\([^()]*\) *\)/.test(bare)) return "indexOf answers with a position. 0, the first place, counts as false, and -1, not found, counts as true. For a yes or a no, ask includes.";
  if (/\.(sort|toSorted)\( *\(\w+, *\w+\) *=> *[\w.[\]]+ *[<>]=? *[\w.[\]]+ *\)/.test(bare)) return "A compare function has to give back a number: below 0, 0 or above 0. < and > give only true or false.";
  if (/\.(filter|map|flatMap|find|some|every|sort|toSorted|reduce)\(\s*(\([^()]*\)|\w+)\s*=>\s*\{(?![^{}]*\breturn\b)[^{}]*\}/.test(bare)) return "An arrow function with { } needs a return; without the { } it gives its answer back by itself.";
  const again = /([\w.\]]+) *=\+ ?([\w.]+(?:\[[^\]]*\])?)/.exec(bare);
  if (again) return `=+ stores ${again[2]} anew every time, and what was in ${again[1]} is gone. To add it to what is there, the plus stands in front: +=.`;
  const unkept = /^\s*([\w.#[\]]+(?: *[-+*/] *[\w.#[\]]+)+) *;/m.exec(bare)?.[1];
  if (unkept) return `The line ${unkept}; works out a new value, and nobody keeps it. Store it, with = or with +=.`;
  const rounded = /^\s*(Math\.(?:round|floor|ceil))\([^=\n]*;/m.exec(bare)?.[1];
  if (rounded) return `The line with ${rounded}(...) alone changes nothing. It gives back a new number: store that number, or put the line right behind return.`;
  const nameless = /^\s*(\[\.\.\.\w+\])\.(sort|reverse)\(/m.exec(bare);
  if (nameless) return `The line ${nameless[1]}.${nameless[2]}(...) ${nameless[2] === "sort" ? "sorts" : "turns round"} a copy without a name, and then the copy is gone. Give it a name first, or use it right there.`;
  const bald = /\b(?:let|var) (\w+);[^]*\b(?:for|while)\b[^]*\b\1 *(?:\+=|= *\1 *\+)/.exec(bare)?.[1];
  if (bald) return `let ${bald}; gives it no value yet, so it is undefined, and undefined + a number makes NaN. A sum starts with 0, and a text with "".`;
  const each = bare.indexOf(".forEach(");
  if (each !== -1 && /\breturn +[^;}\s]/.test(inBrackets(bare, each + 8))) return "A return inside forEach ends only the small function of this lap, and never your own function. A for loop can be left with return, and every or some answer a question about all the items.";
  if (/\breturn [\w.[\]]+\.forEach\(/.test(bare)) return "forEach only visits the items: it gives nothing back.";
  const lost = /^\s*(\w+)\.(trim|toLowerCase|toUpperCase|replace|replaceAll|slice|concat|split|join|toFixed|padStart|filter|toSorted|toReversed)\((?:[^()\n;]|\([^()\n]*\))*\)(;|\s*\n(?!\s*\.))/m.exec(bare);
  if (lost) return `The line with ${lost[1]}.${lost[2]}(...) alone changes nothing: ${lost[2]} gives back something new and leaves ${lost[1]} as it was. Store what it gives back, or use it right there.`;
  return "";
}
/** Code behind a return that always runs is never reached. Most often it is the starter's own line, such as return 0;, that still stands
 * above the learner's lines. Looked for only after a wrong answer. */
function tooEarly(fn) {
  const lines = String(fn).replace(/\/\/.*|\/\*[^]*?\*\//g, "").split("\n").filter((l) => l.trim()).slice(1, -1);
  const indent = (l) => /^\s*/.exec(l)[0].length, left = Math.min(...lines.map(indent));
  const i = lines.findIndex((l) => indent(l) === left && /^\s*return\b.*;\s*$/.test(l));
  const next = i === -1 ? undefined : lines[i + 1];
  return next && !/^\s*([}\])]|function\b)/.test(next) ? `A function ends at its first return. Your line ${lines[i].trim()} comes first, so the lines below it never run. Is it left over from the starter? Delete it.` : "";
}

/** The starter's last line, such as return 0;, still ends the function, and it is the only return there is. */
function leftOver(fn, got) {
  const code = String(fn).replace(/\/\/.*|\/\*[^]*?\*\//g, ""), last = /\breturn (0|""|false|null|\[\]);\s*\}\s*$/.exec(code)?.[1];
  return last && last === show(got) && code.match(/\breturn\b/g).length === 1 && /\b(let|var|const)\b/.test(code)
    ? `Your function ends with return ${last};, so it gives back ${last}, whatever it has worked out before. Give back the name that holds your answer.` : "";
}
/** The total or the count that starts anew on every lap, or "". */
function resetInLoop(fn) {
  const name = /\b(?:for|while)\b[^{]*\{\s*(\w+) = 0;/.exec(String(fn))?.[1];
  return name ? `The line ${name} = 0; stands inside the loop, so ${name} starts again on every lap. It belongs above the loop.` : "";
}

/** Why did a function give back undefined? "" when its own text does not show it. */
function lostReturn(fn) {
  const code = String(fn).replace(/\/\/.*|\/\*[^]*?\*\//g, "");
  if (/\breturn +console\.log\(/.test(code)) return "console.log shows a value to a person and gives back undefined itself. Leave it out: the answer belongs right behind return.";
  if (/^\s*return\s*\n\s*[^\s}]/m.test(code)) return "return stands alone in its line, so JavaScript gives back nothing and never reads the next line. The answer has to begin in the same line as return.";
  if (/\bconsole\.log\(/.test(code) && !/\breturn\b *[^\s;}]/.test(code)) return "console.log only shows the answer to a person. return hands it to whoever called the function.";
  if (!/\breturn\b/.test(code) && !/=>\s*[^{\s]/.test(code)) return "There is no return in the function, so its answer never comes out. return hands it to whoever called the function.";
  return "";
}
const forIn = (fn) => /\bfor *\( *(const|let|var) +\w+ +in\b/.test(String(fn));
/** "TypeError: ... (line 12)" for something thrown, even when it is not an Error. */
const thrown = (e, file) => (e instanceof Error ? `${e.name}: ${String(e.message).split("\n")[0].replace(/\.$/, "")}${lineIn(file, e.stack)}` : `the value ${show(e)}`);

/** What was thrown, in words: "an Error", "the text \"RangeError\"", or the kind of error itself, without new. */
const thrownKind = (e) => (e instanceof Error ? a(e.name) : typeof e === "function" ? `${e.name || "a function"} itself, which is no error yet. An error is made with new: throw new ${e.name || "RangeError"}("...")` : typeof e === "string" ? `the text ${show(e)}` : `the value ${show(e)}`);

/** The lines of the learner's file that an error's stack names, the newest call first: [{ line, top }]. top: outside every function. */
function linesIn(file, e) {
  const own = new RegExp(`^ *at (.*\\()?.*/${path.basename(file).replace(/\./g, "\\.")}:(\\d+):\\d+\\)?$`, "gm");
  return [...String(e?.stack).matchAll(own)].map((m) => ({ line: Number(m[2]), top: m[1] === "Object.<anonymous> (" }));
}

/** The line outside the functions that led to this error (or to this print): { line, code, bottom, own }. bottom: it stands
 * under module.exports, the last line of every starter. own: it looks like a try of the learner, not like a line of the starter. */
function lineOutside(file, e, later = false) {
  const source = fs.readFileSync(path.join(W, file), "utf8").split("\n");
  const ends = source.findLastIndex((l) => /\bexports\b/.test(l)) + 1 || Infinity;
  const steps = linesIn(file, e);
  // The step that called one of the functions; or else any step at the bottom; or else the one outside every function.
  const at = steps[steps.findLastIndex((s) => s.line <= ends) + 1] ?? steps.find((s) => s.line > ends) ?? steps.find((s) => s.top) ?? (later ? steps.at(-1) : undefined);
  if (!at) return undefined;
  const code = source[at.line - 1].trim();
  return { line: at.line, code: code.length > 100 ? `${code.slice(0, 97)}...` : code, bottom: at.line > ends, own: at.line > ends || /^(await )?(console\b|[\w$.]+\()/i.test(code) };
}
/** Where a learner's own tries never disturb Check: inside the block, or inside main when only the block calls it (chapter 16). */
function safe(file) {
  const source = fs.readFileSync(path.join(W, file), "utf8");
  if (!source.includes("require.main")) return ""; // the two test files and skip.js have no such block
  return `Your own tries are safe inside ${/module\) \{\s*main\(\);?\s*\}/.test(source) ? "main" : "the if (require.main === module) block"}: it runs for you, and Check skips it.`;
}

/** Where an await stands outside an async function: the line at which Node stops reading the file as one that uses require. */
function awaitOutside(source) {
  try {
    vm.compileFunction(source, ["exports", "require", "module"], { filename: "file.js" });
  } catch (e) {
    return Number(/^file\.js:(\d+)/.exec(e.stack)?.[1] ?? 0);
  }
  return 0;
}

/** An error that comes from the file's own lines, not from a call of this check: most often a try that was left at the
 * bottom. Names the error, that line, and what to do. later: a promise failed after loading, and nobody caught it. */
function ownFault(file, e, later = false) {
  const short = path.basename(file);
  if (/in ES module scope/.test(e?.message)) return `${short} uses import or export, so Node reads it as an ES module, and there is no module.exports in one (chapter 13). Use require and module.exports here, as the file did when you got it.`;
  if (e?.code === "ERR_REQUIRE_ASYNC_MODULE") {
    const source = fs.readFileSync(path.join(W, file), "utf8"), n = awaitOutside(source);
    return `${short} cannot be loaded, because an await stands outside an async function${n ? `. Look at line ${n}: ${source.split("\n")[n - 1].trim()}` : "."} Put it inside an async function, like main in forgot.js (an if block alone is not one), or remove the line.`;
  }
  const at = lineOutside(file, e, later);
  if (!at && !later) return [`${file} could not be loaded: ${thrown(e, file)}.`, errorTip(e, file), `Run it in the terminal to see more: node ${short}`].filter(Boolean).join(" ");
  const parts = file.endsWith(".test.js") ? "tests" : "functions";
  const says = [`${short} ${later ? "leaves an error that nobody catches" : "stops while it is loaded"}: ${thrown(e, at?.line === linesIn(file, e)[0]?.line ? undefined : file)}.`, errorTip(e, file)];
  if (at) says.push(`Look at line ${at.line}: ${at.code}`);
  if (!at) says.push(`It comes from a line of your own outside the ${parts}: fix or remove it.`, safe(file));
  else if (at.bottom) says.push("This line at the bottom of your file stops it; fix or remove it.", safe(file));
  else if (at.own) says.push(`This line stands outside your ${parts}, so it runs whenever the file is loaded, and it stops the file; fix or remove it.`, safe(file));
  return says.filter(Boolean).join(" ");
}

/** What a module of the learner does on its own while another file loads it, in words: it stops with an error, or it prints. "" when it is quiet. */
function ownNoise(file) {
  const full = path.join(W, file), here = process.cwd(), { log } = console;
  let said = "";
  if (!fs.existsSync(full)) return said;
  console.log = () => {
    const at = lineOutside(file, new Error());
    said ||= `${path.basename(file)} prints something of its own whenever another file loads it. ${at ? `Look at line ${at.line}: ${at.code} ` : ""}Remove that line, or put it inside the if (require.main === module) block: that one runs only for you.`;
  };
  process.chdir(path.dirname(full));
  try {
    require(full);
  } catch (e) {
    said = ownFault(file, e);
  } finally {
    console.log = log;
    process.chdir(here);
  }
  return said;
}

/** Calls the function for each case and gives back true when every answer is right; otherwise it reports the first that is
 * not. A case is [arguments, right answer, tip, call, crash]:
 *   tip    help for a wrong answer in this case: a text, or a function that gets the wrong answer
 *   call   how the message names the call, when the arguments alone do not say enough (a file, for example)
 *   crash  help when the function throws here (without it, a tip that is a text is shown)
 * A silent slip in the function's own text comes before all of them: it is the cause.
 * more: a Set, for a task whose answer may hold a property that nobody asked for. Their names go into it. */
function cases(task, mod, fn, list, more) {
  if (typeof mod[fn] !== "function") return notExported(task, fn);
  const { file } = TASKS[task], slip = silentSlip(mod[fn]) || tooEarly(mod[fn]);
  for (const [args, want, tip = "", call = `${fn}(${args.map((x) => show(x)).join(", ")})`, crash = typeof tip === "string" ? tip : ""] of list) {
    let got;
    try {
      got = mod[fn](...structuredClone(args));
    } catch (e) {
      const lost = /^(\w+) is not defined$/.exec(e?.message)?.[1]; // price in place of line.price
      const owned = lost && JSON.stringify(args).includes(`"${lost}":`) ? `${lost} is a property, not a variable of its own: write whose ${lost} you mean in front of it, with a dot.` : "";
      const noQuotes = lost && list.some(([, right]) => right === lost) ? `Without quotes, ${lost} is a name, and nothing has that name. It is a text, so it stands in quotes.` : "";
      return fail(task, `${call} stopped with ${thrown(e, file)}. ${slip || owned || noQuotes || errorTip(e, file) || crash}`);
    }
    if (same(got, want) || (more && same(asked(got, want, more), want))) continue;
    const short = show(got, want).length <= 60 && show(want).length <= 60;
    const what = !short && isObject(got) && kind(got) === kind(want) ? `${call} is not right yet: ${difference(got, want)}.` : `${call} ${isBut(got, want, "gave")}.`;
    return fail(task, `${what} ${slip || (got === undefined && lostReturn(mod[fn])) || leftOver(mod[fn], got) || (typeof tip === "function" ? tip(got) : tip) || anyTip(got, want)}`, box(want), box(got, want));
  }
  return true;
}

/** Runs node with these arguments: { out, err, code, slow }. */
function node(args, cwd) {
  const r = spawnSync(process.execPath, args, { cwd, encoding: "utf8", timeout: 8000, killSignal: "SIGKILL" });
  return { out: r.stdout ?? "", err: r.stderr ?? "", code: r.status, slow: r.error?.code === "ETIMEDOUT" };
}
const firstError = (err) => (err.split("\n").find((l) => /^[A-Za-z]*Error\b/.test(l)) ?? err.trim().split("\n")[0]).trim();

/** What a person sees of an output. Nobody sees spaces at the end of a line, or empty lines at the very end. */
const seen = (out) => out.split("\n").map((line) => line.trimEnd()).join("\n").trimEnd();

/** The remark for an output that looks right and still holds spaces or empty lines that nobody sees, or "". */
function unseen(out) {
  const got = out.replace(/\n$/, "").split("\n"), at = got.findIndex((line) => line.trim() && line !== line.trimEnd());
  return at !== -1 ? `One thing to tidy up: line ${at + 1} ends with a space. Nobody sees it on the screen, but another program that reads your output does.`
    : got.join("\n") !== seen(out) ? "One thing to tidy up: your program prints an empty line at the very end." : "";
}

/** The first line that a program printed differently, in words. */
function lineDifference(out, want) {
  const got = seen(out).split("\n");
  const need = want.split("\n");
  const i = need.findIndex((line, n) => got[n] !== line);
  if (got.length < need.length && got.some((line) => need.filter((l) => line.includes(l)).length > 1)) return "two sentences stand on one line. Each console.log makes a line of its own, so every sentence gets its own console.log.";
  if (i === -1 || got[i] === undefined) return `it printed ${many(got.length, "line")}, but it should print ${need.length}.`;
  if (got.length === need.length && need.every((line) => got.includes(line))) return "the lines are right, but in another order. Node runs a file from top to bottom.";
  const letters = (s) => s.toLowerCase().replace(/[^\p{L}\p{N}]/gu, "");
  const why = got[i].trim() === need[i] ? " There is a space too many in front."
    : got[i].toLowerCase() === need[i].toLowerCase() ? " Only capital and small letters differ."
    : letters(got[i]) === letters(need[i]) ? " The words are right: compare the spaces, commas and full stops." : "";
  return `line ${i + 1} is ${got[i] === "" ? "empty" : show(got[i])}, but it should be ${show(need[i])}.${why}`;
}

/** What to do about the errors of a very first program, or "". source: the learner's file. */
function firstProgramTip(error, source) {
  const lost = /^ReferenceError: (\w+) is not defined/.exec(error)?.[1];
  if (/^\s*#/m.test(source)) return "In JavaScript, a note for people starts with // and not with #.";
  if (/^SyntaxError/.test(error) && /[“”‘’]/.test(source)) return "The quotes are curly ones, copied from somewhere. Type straight ones in the editor.";
  if (lost?.toLowerCase() === "console" || /console\.\w+ is not a function/.test(error)) return "Capital and small letters are different letters for JavaScript: it is console.log, all of it small.";
  if (/console is not a function/.test(error)) return "The dot and the word log belong to the name: console.log.";
  if (/^SyntaxError: Unexpected (string|number|template string)/.test(error)) return "What console.log should print stands in round brackets behind it.";
  if (/^SyntaxError/.test(error) && /^\s*(node|cd) \S/m.test(source)) return "A command such as node mixtape.js is for the terminal. It does not belong into the file.";
  if (["print", "printf", "puts", "echo", "alert", "document", "System"].includes(lost)) return "That is how other languages print, or a web page. In Node it is console.log.";
  return grammarTip(error.replace(/^SyntaxError: /, ""));
}

/** A program that only has to print the right lines. nothing: the message when it prints nothing. first: the learner's very first program,
 * where an error gets a word of help as well. (In fixme.js, reading the error is the task.) */
function prints(task, file, want, nothing, first = false) {
  const short = path.basename(file);
  if (!fs.existsSync(path.join(W, file))) return fail(task, `${file} is missing from your workspace.`);
  const source = fs.readFileSync(path.join(W, file), "utf8");
  const r = node([short], path.join(W, path.dirname(file)));
  if (r.slow) return fail(task, `node ${short} did not finish. Is there a loop that never ends?`);
  if (r.code !== 0) return fail(task, [`node ${short} stops with ${firstError(r.err)}${lineIn(short, r.err)}.`, first && firstProgramTip(firstError(r.err), source), "Fix that one mistake, run it again, and read what it says next."].filter(Boolean).join(" "));
  if (r.out.trim() === "" && first && /\bfunction\b[^]*console\.log|=>[^]*console\.log/.test(source.replace(/\/\/.*/g, ""))) return fail(task, `node ${short} printed nothing. Your console.log lines stand inside a function, and a function runs only when something calls it. This program needs none: write both lines at the very left.`, want, "(nothing)");
  if (r.out.trim() === "") return fail(task, nothing, want, "(nothing)");
  if (seen(r.out) !== want) return fail(task, `node ${short} runs, and ${lineDifference(r.out, want)}`, want, r.out.replace(/\n$/, ""));
  pass(task, unseen(r.out));
}

let folder;
/** Writes a small CSV file for one case and gives back its name. The check moves into a folder of its own first, so the
 * messages can name the file as a learner would. */
function csvFile(fileName, header, rows) {
  if (!folder) {
    folder = fs.mkdtempSync(path.join(os.tmpdir(), "check-"));
    process.chdir(folder);
  }
  fs.writeFileSync(fileName, [header, ...rows, ""].join("\n"));
  return fileName;
}
/** The same for a file whose last line has no line break behind it. */
function noLastBreak(rows) {
  const name = csvFile("open.csv", "", []);
  fs.writeFileSync(name, rows.join("\n"));
  return name;
}
const LAST_PIECE = "This file ends right behind its last row, without a line break. Its last piece is a row like the others, so do not cut it off. Where the last piece is empty, it is a blank line and falls out by itself.";
/** A learner cannot open the check's files, so the message shows what is in them. */
const onRows = (fn, rows) => `${fn}, on a file with ${rows.length ? `the ${rows.length === 1 ? "row" : "rows"} ${rows.map((r) => (r === "" ? "(a blank line)" : show(r))).join(", ")} under the header` : "only a header"},`;

// ---------- the tasks ----------

const TASKS = {
  // Chapter 1
  hello_mixtape: { chapter: "hello-js", run(task) {
    prints(task, "01-hello-js/mixtape.js", "Hello! I am Mixtape.\nI will play your songs.",
      "node mixtape.js printed nothing yet. It needs a console.log for each of the two lines.", true);
  } },
  fix_first_errors: { chapter: "hello-js", run(task) {
    prints(task, "01-hello-js/fixme.js", "Mixtape is starting...\nReady to play your songs.\nSongs in the playlist: 12",
      "node fixme.js prints nothing now. Only the two mistakes needed a fix: keep the three console.log lines.");
  } },

  // Chapter 2
  greet: { chapter: "01-first-program", file: "02-functions/hello.js", run(task, m) {
    const letters = (s) => s.replace(/[^\p{L}]/gu, "").toLowerCase();
    const tip = (who) => (got) => (got === undefined ? "The function has no return: put return before the text."
      : got === "!" ? "A comma does not join texts: of three values with commas between them, only the last one comes back. Use + between them, or one template literal."
      : typeof got !== "string" ? "Give back one text: a template literal, or pieces joined with +."
      : got.includes("${") ? "The ${...} came out as it is: only backticks (`) fill it in, ordinary quotes do not."
      : /[<>]/.test(got) ? `The signs < and > only show you the place of the name in the task. ${got.includes(who) ? "Leave them out." : "Leave them out, and let ${...} put the real name there."}`
      : /[{(]name[})]/.test(got) ? "A template literal puts a value into the text with a dollar sign and curly braces: ${...}."
      : /\bname\b/.test(got) ? "There, name is only a word of the text. In a template literal, ${...} puts the real name in its place."
      : /^["'].*["']$/.test(got) ? "Your text has quotes inside it as well. The ones in the task only show where the text begins and ends."
      : got === "" ? ""
      : letters(got) === letters(`Hello, ${who}!`) && got.toLowerCase() === `hello, ${who}!`.toLowerCase() ? "Only capital and small letters differ. The name goes into the text exactly as it came in."
      : letters(got) === letters(`Hello, ${who}!`) ? "The text must be exactly the same: mind the comma, the space and the exclamation mark."
      : got.includes(who) ? "The words around the name have to be exactly those of the task, and no others."
      : got.includes("Asha") || got.includes("Kabir") ? "The name has to come from the parameter, whoever is greeted." : "");
    if (cases(task, m, "greet", ["Asha", "Kabir", "mia lin"].map((who) => [[who], `Hello, ${who}!`, tip(who)]))) pass(task);
  } },
  total_minutes: { chapter: "01-first-program", file: "02-functions/hello.js", run(task, m) {
    const tip = (got) => (got === 902 ? "Here the 15 minutes were multiplied by 60, and the 2 hours stayed 2. It is the hours that need * 60."
      : got === 17 ? "That is 2 + 15. An hour is 60 minutes, so turn the hours into minutes first."
      : got === 120 ? "Those are the 2 hours alone. The 15 minutes come on top."
      : got === 1020 ? "Here the 15 minutes were multiplied by 60 too. Only the hours need * 60: without brackets, * comes before +."
      : got === 1800 ? "Here everything was multiplied. The hours need * 60, and the minutes are added."
      : got === 215 ? "An hour has 60 minutes, not 100."
      : got === 8100 ? "Those are seconds. The task asks for minutes."
      : typeof got === "string" ? "Calculate with the two numbers and give back the result, without quotes or backticks around it." : "");
    if (cases(task, m, "totalMinutes", [[[2, 15], 135, tip], [[0, 45], 45, tip], [[1, 0], 60, tip], [[3, 75], 255, "3 hours are 180 minutes, and the 75 are added to them, although they are more than an hour."]])) pass(task);
  } },

  // Chapter 3
  percent: { chapter: "02-values-and-types", file: "03-values-and-types/numbers.js", run(task, m) {
    const tip = (got) => (String(got).includes("%") ? "Leave out the % sign. With it the answer is a text, and the task wants a number."
      : typeof got === "string" ? "toFixed gives back text. To keep a number: times 10, Math.round, divided by 10."
      : got === 0.9 ? "45 / 50 is 0.9. Times 100 makes it a percentage."
      : got === 111.1 ? "That is 50 / 45. The part comes first, and the whole behind it."
      : got === 900 ? "The 10 for the rounding is still in there. After Math.round, divide by 10 again."
      : got === 33.4 ? "Math.ceil always rounds up. Math.round takes the nearest, and 33.333... is nearer to 33.3."
      : got === 33 || got === 67 ? "That is rounded to a whole number. For one decimal: times 10, Math.round, divided by 10."
      : got === 66.6 ? "Math.floor always rounds down. Math.round takes the nearest, and 66.666... is nearer to 66.7."
      : got === 30 ? "The fraction was rounded too early. Make it a percentage first, times 100, and round after that."
      : got > 33 && got < 34 ? "Round it to one decimal: times 10, Math.round, divided by 10."
      : got === Infinity || Number.isNaN(got) ? "The total is not 0 here, and still something was divided by 0. Is there a single = in your if? One = stores the 0 in total; three, ===, compare."
      : got === 0 ? "The total is not 0 here, and still 0 came back. Look at the question in your if: it should be true only when total is 0." : "");
    const divided = (got) => got === Infinity || Number.isNaN(got);
    const zero = (got) => (divided(got) && /if *\( *(total *===? *0|0 *===? *total|!total) *\)/.test(String(m.percent)) ? "Your if asks the right question, but the function goes on to the division all the same. A return inside the if ends it there: give back the number 0."
      : divided(got) ? "Something was divided by 0. Ask about a total of 0 first, before the division."
      : got === "0" ? "In quotes it is a text. The number 0 stands there without them." : "When total is 0, give back 0.");
    const zeroOfZero = (got) => (Number.isNaN(got) ? "0 / 0 is NaN, not Infinity, and nothing is ever equal to NaN. Ask about a total of 0 before you divide, and neither of the two can come up." : zero(got));
    if (cases(task, m, "percent", [[[45, 50], 90, tip], [[1, 3], 33.3, tip], [[2, 3], 66.7, tip], [[7, 0], 0, zero], [[0, 0], 0, zeroOfZero]])) pass(task);
  } },
  format_rupees: { chapter: "02-values-and-types", file: "03-values-and-types/numbers.js", run(task, m) {
    const dropped = /^\s*[\w.() /]+\.toFixed\(\d*\);?\s*$/m.test(String(m.formatRupees));
    const tip = (paise) => (got) => (typeof got === "number" ? "The task wants a text, with the ₹ sign in front of the amount." : typeof got !== "string" ? ""
      : got.includes("${") ? "The ${...} came out as it is: only backticks (`) fill it in, ordinary quotes do not."
      : got.includes(",") ? "No commas, please: only the ₹ sign, the rupees, a full stop and two decimals."
      : !got.startsWith("₹") ? "The text starts with the ₹ sign." : /^₹\s/.test(got) ? "There is no space after the ₹ sign."
      : dropped ? "toFixed does not change the number. It gives back a text, and nobody keeps that text: store it, or use it right there."
      : got === `₹${paise.toFixed(2)}` ? "Those are the paise. 100 paise are one rupee, so divide by 100 first."
      : got === "₹0.5" || got === "₹1.5" ? "5 paise are .05, not .5. toFixed(2) writes the 0 in front of a single digit for you."
      : /\.\d\d0$/.test(got) ? "One 0 too many. Do not add one yourself: toFixed(2) writes exactly two decimals for every amount."
      : !/\.\d\d$/.test(got) ? "There are always exactly two decimals, also when the last one is a 0. That is what toFixed(2) does."
      : got.endsWith(".00") && paise % 100 ? "The paise were rounded away. toFixed(2) keeps two decimals, so nothing else has to round."
      : "There are 100 paise in a rupee, and there are always exactly two decimals.");
    if (cases(task, m, "formatRupees", [[1250, "₹12.50"], [5, "₹0.05"], [0, "₹0.00"], [120000, "₹1200.00"], [1999, "₹19.99"], [105, "₹1.05"]].map(([paise, want]) => [[paise], want, tip(paise)]))) pass(task);
  } },

  // Chapter 4
  grade: { chapter: "03-decisions", file: "04-decisions/decisions.js", run(task, m) {
    const code = String(m.grade);
    const order = (got) => (got === "Invalid" ? "Only marks below 0 and above 100 are invalid."
      : /^[abcf]$/.test(got) ? "The grades are capital letters."
      : got === "" ? "The empty text comes from the line return \"\";, which stood in the file from the start. Give back the grade in its place."
      : got === undefined ? ""
      : /^Grade|[ABCF]\W|\W[ABCF]/.test(got) ? "The answer is the letter alone, with nothing in front of it or behind it."
      : /marks *===? *\d/.test(code) ? "=== 80 is true for 80 and for no other mark. For 80 and everything above it, ask with >=."
      : /= *["'`]A["'`]/.test(code) && !/\belse if\b/.test(code) ? "Each if asks anew, so a later one puts another letter in the place of the first. Join them with else if: then the first question that is true decides."
      : "Ask from the top down: 80 first, then 60, then 40. The first question that is true decides.");
    const edge = (mark) => (got) => (got === "Invalid" ? `${mark} is a possible mark: only marks below 0 and above 100 are invalid.` : `Look at the boundary: ${mark} itself counts too, so ask with >=.`);
    const invalid = (got) => (typeof got === "string" && got.toLowerCase().trim() === "invalid" ? "The word is right, and it begins with a capital letter: \"Invalid\"."
      : /0 *&& *\w+ *>|100 *&& *\w+ *</.test(code) ? "No mark is below 0 and above 100 at the same time, so && is never true here. One of the two is enough: join them with ||."
      : "No exam gives a mark like that. Ask about impossible marks first, before the grades.");
    const crash = "For a mark that cannot be, the function gives back the text \"Invalid\". It does not throw an error.";
    if (cases(task, m, "grade", [
      [[95], "A", order], [[80], "A", edge(80)], [[79], "B", order], [[60], "B", edge(60)], [[59], "C", order], [[40], "C", edge(40)], [[39], "F", order],
      [[0], "F", edge(0)], [[100], "A", edge(100)], [[101], "Invalid", invalid, undefined, crash], [[-1], "Invalid", invalid, undefined, crash],
      [[79.5], "B", "79.5 lies between 79 and 80. After the question for 80, asking for 60 and up is enough: it needs no upper end."],
      [[100.5], "Invalid", "Marks can have decimals, and 100.5 is above 100 too."],
      [[-0.5], "Invalid", "Marks can have decimals, and -0.5 is below 0 too."],
    ])) pass(task);
  } },
  leap_year: { chapter: "03-decisions", file: "04-decisions/decisions.js", run(task, m) {
    const code = String(m.isLeapYear);
    const say = (text) => (got) => (typeof got === "number" ? "A remainder is a number. With === 0 or !== 0 behind it, it becomes a question, and its answer is true or false."
      : typeof got === "boolean" ? text : "");
    const by100 = "It is divisible by 100 and not by 400, so it is not a leap year." + (/if *\( *\w+ % 4 *===? *0 *\) *\{?\s*return true/.test(code)
      ? " Your first question, about 4, says yes already, and then the function has ended. Ask about 400 first, then about 100, and about 4 at the end." : "");
    const by4 = /year *\/ *4/.test(code) ? "/ divides: 2024 / 4 is 506. What is left over is a job for %."
      : /%\s*400 *===? *0/.test(code) && !/\|\||\bif\b|\?/.test(code) ? "With && between all three rules, all three have to be true at once, and 2024 is not divisible by 400. That rule needs || in front of it."
      : /&& *\(? *\w+ % 100 *===? *0/.test(code) ? "year % 100 === 0 asks for the years that are divisible by 100, and those are the exception. For all the others it is !== 0."
      : /return *!\(/.test(code) ? "The ! in front of the brackets turns every answer round: true becomes false."
      : "2024 is divisible by 4: nothing is left over.";
    const by400 = (year) => say(`${year} is divisible by 400, so it is a leap year again: that is the third rule.`);
    if (cases(task, m, "isLeapYear", [[[2024], true, say(by4)], [[2023], false, say("2023 is not divisible by 4: 3 is left over.")], [[1900], false, say(by100)],
      [[2000], true, by400(2000)], [[2100], false, say(by100)], [[1996], true, say("1996 is divisible by 4, and not by 100. Work it out from the number itself: there are too many years for a list.")],
      [[1800], false, say(by100)], [[2400], true, by400(2400)]])) pass(task);
  } },

  // Chapter 5
  sum_to: { chapter: "04-loops", file: "05-loops/loops.js", run(task, m) {
    const code = String(m.sumTo);
    const tip = (got) => (Number.isNaN(got) ? "NaN comes from undefined + a number. Give the total its first value, 0, before the loop."
      : got === "12345" ? "The numbers were joined, and not added. With quotes at the start the total is a text: start with the number 0."
      : typeof got === "string" ? "Without quotes, i is the counter. In quotes it is only a letter."
      : resetInLoop(m.sumTo) ? resetInLoop(m.sumTo)
      : got === 10 ? "The loop stops one lap too early: 5 itself has to be added too."
      : got === 14 ? "The 1 is missing. At which number does your loop start?"
      : got === 16 ? "That is one too many. Before the loop nothing has been added yet, so the total starts at 0."
      : got === 25 ? "On every lap you add n, always the same number. The number that changes is the counter."
      : got === 120 ? "* multiplies all the numbers. The task adds them."
      : got === 5 && /\+\+;?\s*\}/.test(code) ? "++ adds 1 on every lap, so you count the laps. Add the counter itself."
      : got === 5 ? "Only the last number is left. Each lap has to add its number to the total so far."
      : got === 1 ? "Only the first number was added. Is the return inside the loop? It ends the function at once."
      : got === 0 && /for *\([^;]*; *\w+ *>=? *\w+ *; *\w+\+\+/.test(code) ? "The question in the middle of the for is asked before every lap, also the first. 1 >= 5 is false, so there is not even one lap."
      : "");
    const none = "When n is 0 or less, there is nothing to add: give back 0.";
    const any = "n can be any number. The loop ends at n, whatever n is, and the total comes out of the loop.";
    if (cases(task, m, "sumTo", [[[5], 15, tip], [[1], 1, any], [[0], 0, none], [[-3], 0, none], [[100], 5050], [[7], 28, any]])) pass(task);
  } },
  count_vowels: { chapter: "04-loops", file: "05-loops/loops.js", run(task, m) {
    const code = String(m.countVowels);
    const first = (got) => (typeof got === "string" || Array.isArray(got) ? "Those are the vowels themselves. The task asks how many there are."
      : resetInLoop(m.countVowels) ? resetInLoop(m.countVowels)
      : got === 2 ? "The two o's both count: go through the letters of the text, not through the five vowels."
      : got === 1 && /\.match\(\/[^/]*\/[a-fh-z]*\)/.test(code) ? "Without a g behind the pattern, match finds only the first place that fits. With g it finds all of them."
      : got === 1 ? "Is the return inside the loop? It ends the function at once."
      : got === 11 ? "11 is the number of all characters: the question in your if is true for every one of them."
      : got === 8 ? "Those are the characters that are not vowels, the space too. The question is the other way round: the ! turns it."
      : got === 0 && forIn(m.countVowels) ? "for...in hands out positions: 0, 1, 2. To get the letters themselves, write of in place of in."
      : got === 0 && /\.includes\(["'`]aeiou/i.test(code) ? "Turn the question round: is the letter in the text \"aeiou\"?"
      : got === 0 && /===? *["'`]aeiou/i.test(code) ? "One letter is never equal to five. Ask whether it is in the text \"aeiou\": that is what includes is for."
      : got === 0 && /&&/.test(code) ? "One letter cannot be a and e at the same time. One of the five is enough, so || stands between the questions."
      : got === 0 && /\.split\(["'`] ["'`]\)/.test(code) ? "split(\" \") makes whole words, and no word is a vowel. for...of over the text itself gives one letter after the other." : "");
    const capitals = (got) => (got === 0 ? "Capital vowels count too: make the text lower case first."
      : got === 4 && /= 1;/.test(code) ? "The first letter stands at position 0, and your loop starts at 1."
      : got === 4 && /length *- *1/.test(code) ? "The last letter is left out: the loop has to go on while i < length."
      : got === 4 ? "One of the five is missing from your list: a, e, i, o, u." : "");
    if (cases(task, m, "countVowels", [[["Hello World"], 3, first], [["AEIOU"], 5, capitals],
      [["rhythm"], 0, (got) => (got === 1 ? "y is not one of the five vowels here: a, e, i, o, u." : "There is no vowel in it, and that is the number 0. A count starts at 0.")],
      [[""], 0]])) pass(task);
  } },

  // Chapter 6
  fix_total_length: { chapter: "finding-bugs", file: "06-finding-bugs/playlist.js", run(task, m) {
    const code = String(m.totalLength), sum = (list) => list.reduce((x, y) => x + y, 0);
    const past = /= *-1\b/.test(code) ? "The loop begins at position -1, and nothing stands there: undefined was added, and that makes NaN. The first song has position 0."
      : /< *\d+ *;/.test(code) ? "The loop always goes round the same number of times. How many songs there are, seconds.length knows. Behind the last one stands undefined, and adding that makes NaN."
      : "NaN means that undefined was added: the loop goes one position past the end. It must stop before seconds.length.";
    const tip = (list) => (got) => (Number.isNaN(got) ? past
      : /\bin seconds\b/.test(code) ? "for...in hands out the positions 0, 1 and 2, as texts. To get the seconds themselves, write of in place of in."
      : typeof got === "string" && got.includes(",") ? "The whole list was added on every lap, and a list makes a text of the total. Add only what stands at this position: seconds[i]."
      : typeof got !== "number" ? ""
      : resetInLoop(m.totalLength) ? resetInLoop(m.totalLength)
      : [420, 40, 0].includes(got) ? "The first song is missing from the total. Where does the loop start?"
      : list.length > 1 && got === list[0] ? "Only the first song was added. Is the return inside the loop? It ends the function at once."
      : list.length > 1 && got === sum(list.slice(0, -1)) ? "Now the last song is missing. The loop has to go on while i is smaller than seconds.length."
      : got === 440 ? "The song in the middle is missing. i++ goes on by one position, and a bigger step jumps over a song."
      : list.length > 1 && got === list.at(-1) ? "Only the last song is left. Every lap has to add its song to the total so far."
      : got === 3 ? "That is not the seconds: either the positions were added, or the songs were counted. What stands at position i is seconds[i]."
      : got === sum(list) / list.length ? "That is the average. The total is all songs added up, and nothing is divided."
      : "It has to work for every list, not only for the three songs. Start the total at 0, and add what stands in the list that comes in.");
    const none = (got) => (got === undefined || Number.isNaN(got) ? "An empty list has no first song: seconds[0] is undefined there. Start the total at 0, and let the loop add every song."
      : "No songs make 0 seconds: give back the number 0.");
    if (cases(task, m, "totalLength", [[[[200, 180, 240]], 620, tip([200, 180, 240])], [[[30, 40]], 70, tip([30, 40])], [[[200]], 200, tip([200])], [[[]], 0, none]])) pass(task);
  } },
  fix_can_add: { chapter: "finding-bugs", file: "06-finding-bugs/playlist.js", run(task, m) {
    const say = (text) => (got) => (typeof got === "boolean" ? text : "");
    const full = say("At the limit there is no room left. Look at the last line of the function: is 0 enough room for another song?");
    const free = (room) => say(`There is still room: fewer songs than the limit. limit - count is ${room} here. Put that number into your comparison: what does it say?`);
    if (cases(task, m, "canAdd", [[[9, 10], true, free(1)], [[10, 10], false, full], [[0, 0], false, full], [[0, 5], true, free(5)],
      [[12, 10], false, say("This playlist already has more songs than the limit.")]])) pass(task);
  } },

  // Chapter 7
  count_words: { chapter: "05-strings", file: "07-strings/words.js", run(task, m) {
    const none = "A text without any word has 0 words, but splitting it still gives one empty piece. Check for that.";
    const code = String(m.countWords);
    const first = (got) => (Array.isArray(got) ? "Those are the words themselves. The task asks how many there are."
      : got === 17 ? "17 is the number of characters."
      : /\.split\(\s*["'`]\//.test(code) ? "In quotes, /\\s+/ is an ordinary text, and it does not stand anywhere in there. A pattern has only its two slashes around it, and no quotes."
      : /\.split\(\s*\/s\+?\//.test(code) ? "Without its backslash, s is only the letter s. In a pattern, \\s means a space, a tab or a new line." : "");
    if (cases(task, m, "countWords", [[["JavaScript is fun"], 3, first], [["  lots   of   spaces  "], 3, "Several spaces in a row are one gap: trim the ends first, then split on runs of spaces."],
      [["one\ttwo\nthree"], 3, "\\t is a tab and \\n is a new line, and they separate words too. In a pattern, \\s means any of them."], [[""], 0, none], [["   "], 0, none],
      [["don't stop"], 2, "Only spaces, tabs and new lines separate words. don't is one word, together with its apostrophe."]])) pass(task);
  } },
  clean_name: { chapter: "05-strings", file: "07-strings/words.js", run(task, m) {
    const code = String(m.cleanName), want = "Riya Sharma";
    const how = (got) => (Array.isArray(got) ? "Those are the pieces. The last move is still missing: join glues them into one text."
      : typeof got !== "string" ? ""
      : /\w\[0\] *= *[^=]/.test(code) ? "A text never changes in place, so a line that puts a letter into w[0] does nothing. Build a new text from the first letter and the rest."
      : /\bfor *\( *let +(\w+) +of\b[^{]*\{[^}]*\b\1 *= /.test(code) ? "The new word goes into the loop's own variable, and that is gone after the lap. The list still holds the old words: collect the new ones in a list or a text of your own."
      : got === "Riya,Sharma" ? "join without a value puts a comma between the pieces. Tell it what stands between two words: one space."
      : got === "RiyaSharma" ? "The words are glued together. One space belongs between them."
      : got.trim() === want ? "The name is right, and there is still a space at the start or at the end."
      : got.replace(/\s+/g, " ").trim() === want ? "There is still more than one space between the words. split(\" \") cuts at every single space. A pattern can cut a whole gap at once."
      : got === "Riya SHARMA" ? "The capitals are right. Now the rest of each word has to become small."
      : got === "Riya sharma" ? "Only the first word has its capital. Every word needs one."
      : got === "Rriya Ssharma" || got === "RRIYA SSHARMA" ? "The first letter is in it twice. The rest of a word begins at position 1."
      : got === "Rya Sarma" ? "A letter is lost in every word. The first letter has position 0, so the rest begins at position 1."
      : got === "riya sharma" ? "Everything is small now. The first letter of each word becomes a capital."
      : got === "RIYA SHARMA" ? "Only the first letter of each word is a capital."
      : "Split into words, make the first letter of each upper case and the rest lower case, then join them with one space.");
    if (cases(task, m, "cleanName", [[["  riya   SHARMA "], want, how], [["ARJUN"], "Arjun", "Only the first letter is a capital, and the rest is small, also when a name is a single word."],
      [["asha devi RAO"], "Asha Devi Rao", "A name can have more than two words: treat every piece, however many there are."],
      [["   "], "", "A name of only spaces has no first letter. Check for empty text after trim()."]])) pass(task);
  } },

  // Chapter 8
  top_n: { chapter: "06-arrays", file: "08-arrays/arrays.js", run(task, m) {
    const nums = [72, 45, 90, 66], code = String(m.topN);
    const tip = (numbers, n) => (got) => {
      const best = [...numbers].sort((x, y) => y - x);
      if (typeof got === "string") return "That is one text. The task wants an array with the numbers in it, so leave out join and the quotes.";
      if (typeof got === "number") return "That is one number. The task wants an array, even for one number: slice gives several items at once.";
      if (!Array.isArray(got)) return "";
      if (Array.isArray(got[0])) return "That is your array inside another one. The three dots are missing: [...numbers] is a copy of its items.";
      if (got.some(Number.isNaN)) return "Math.max wants single numbers, and this is a whole array. Three dots in front of it hand the numbers over one by one: Math.max(...numbers).";
      if (n === 0 && /slice\( *-/.test(code)) return "slice(-n) with n = 0 is slice(0), and that is the whole array. Put the biggest first, and take slice(0, n).";
      if (n === 0) return "The 0 biggest numbers are none at all: [].";
      if (same(got, best.slice(0, n).reverse()) && got.length > 1) return "The right numbers, but the biggest comes first.";
      if (same(got, [...new Set(best)].slice(0, n))) return "A Set keeps only one of two equal numbers, and both of them belong to the biggest.";
      if (same(got, [...numbers].sort().reverse().slice(0, n))) return "sort() on its own compares numbers as text, so 9 counts as bigger than 100. It needs a compare function: (a, b) => b - a.";
      if (/slice\( *0 *, *n *\)\.(sort|toSorted)/.test(code)) return "slice stands in front of the sort, so only the first n numbers get sorted. Sort all of them first, and then take the first n.";
      if (same(got, numbers)) return "That is the array just as it came in. It has to be sorted first, also when n is bigger than the array.";
      if (same(got, numbers.slice(0, n))) return "Those are the first ones of the array as it came in: nothing has sorted it yet.";
      if (same(got, [...numbers].reverse().slice(0, n))) return "That is the array backwards. reverse only turns an array round, so it has to be sorted first.";
      if (same(got, best.slice(n))) return "slice(n) begins behind the n biggest and takes the rest. slice(0, n) takes the first n.";
      if (same(got, best.slice(0, n - 1))) return "The last one is missing. slice(0, n) stops right before position n, and that makes n items.";
      if (got.length > 1 && new Set(got).size === 1 && /Math\.max/.test(code)) return "Math.max finds the same number again, because it is still in the array. Sort a copy, and take the first n.";
      if (got.length > numbers.length) return "When n is bigger than the array, give back all of it, biggest first: slice stops at the end by itself.";
      if (got.length > n) return "Give back only the first n of the sorted numbers.";
      if (same(got, [...best].reverse().slice(0, n))) return "Those are the smallest. Biggest first: b - a in the compare function.";
      return numbers.some((x) => x < 0) ? "Numbers below 0 can be the biggest too: -1 is bigger than -3. A search begins with the first number of the array, and not with 0." : "";
    };
    const lists = [[nums, 2, [90, 72]], [[10, 9, 100], 2, [100, 10]], [[5, 1], 5, [5, 1]], [[3, 1, 2], 0, []], [[-5, -1, -3], 2, [-1, -3]], [[4, 4, 1], 2, [4, 4]], [[1, 4, 2], 9, [4, 2, 1]]];
    if (!cases(task, m, "topN", lists.map(([numbers, n, want]) => [[numbers, n], want, tip(numbers, n)]))) return;
    const mine = [...nums];
    m.topN(mine, 2);
    const alias = /\b(?:const|let|var) (\w+) = numbers;/.exec(code)?.[1];
    if (!same(mine, nums)) return fail(task, `the answer is right, but topN changed the array it was given. ${alias ? `${alias} = numbers makes no copy, only a second name for the same array. ` : ""}Sort a copy: [...numbers].`, `after the call, still ${show(nums)}`, `after the call, ${show(mine)}`);
    pass(task);
  } },
  unique: { chapter: "06-arrays", file: "08-arrays/arrays.js", run(task, m) {
    const code = String(m.unique), own = code.replace(/\/\/.*/g, "");
    const tip = (items) => (got) => {
      const once = [...new Set(items)], twice = Array.isArray(got) && new Set(got).size !== got.length;
      if (got instanceof Set) return "A Set is not an array yet: [...] around it makes one.";
      if (typeof got === "string") return "That is one text. The task wants an array with the items in it, so leave out join.";
      if (typeof got === "number") return "That is how many there are. The task wants the items themselves, in an array.";
      if (!Array.isArray(got)) return "";
      if (got.length && Array.isArray(got[0])) return "The whole array goes in on every lap. Push only the item of this lap.";
      if (forIn(m.unique)) return "for...in hands out the positions 0, 1, 2 as texts. To get the items themselves, write of in place of in.";
      if (/\.includes *(\)|&&|\|\|)/.test(own)) return "includes stands there without its brackets, and its name alone counts as true. In brackets comes the item that you ask about.";
      if (!got.length && /! *items\.includes\(/.test(own)) return "Every item is in items, so a question about items never lets one through. Ask about your new array.";
      if (!got.length && /\bfor\b[^]*\{[^]*\bfor\b/.test(own)) return "The inner loop goes through your new array. That is empty at the start, so the inner loop has no lap at all, and nothing ever gets in. includes asks about the whole array at once.";
      if (!got.length && /if *\( *\w+\.includes\(/.test(own)) return "The question is the wrong way round: an item goes in when the new array does not have it yet. A ! in front turns the answer round.";
      if (twice && /\.splice\(/.test(own)) return "When splice takes an item out, the next one moves into its place, and the loop steps over it. Building a new array is easier.";
      if (same(got, items) && /[^!]\bitems\.includes\(/.test(own)) return "Every item is in items, the array it comes from, so that question says yes each time. Ask about your new array.";
      if (same(got, items) && /\breturn items;/.test(own) && /\.push\(/.test(own)) return "Your function gives back items, the array that came in. Your new array has a name of its own: give that one back.";
      if (same(got, items) && /!==? *\w+ *\)/.test(own) && !/\.at\(|\[/.test(own.split("{").slice(2).join("{"))) return "One item is never equal to a whole array, so !== says yes every time. includes asks whether the item is inside.";
      if (same(got, items) && /\(\w+ in \w+\)/.test(own)) return "in asks whether an array has this position, and not whether it holds this item. That is a question for includes.";
      if (same(got, items) && /\.filter\(/.test(own)) return "The array that your question looks at stays empty, because nothing is ever pushed into it. So every item looks new.";
      if (twice) return "Something is in there twice: add an item only when the new array does not have it yet.";
      if (got.length > 0 && got.length < once.length && /\bfor\b[^{]*\{\s*(?:let |const )?\w+ = \[\];/.test(own)) return "The new array is made again on every lap, and what was in it is gone. Make it once, above the loop.";
      if (got.length < once.length && /\bbreak\b/.test(own)) return "break ends the whole loop at the first item that comes again. Leave it out: the loop goes on with the next item by itself.";
      if (same(got, items.filter((x) => items.indexOf(x) === items.lastIndexOf(x)))) return "Only what was there once came back. Every item belongs in the answer, one time each.";
      if (got.length === 1 && once.length > 1) return "Only the first item came back. Is the return inside the loop? It ends the function at once.";
      if (got.length === once.length && got.every((x) => typeof x === "string") && typeof items[0] === "number") return "The keys of an object are always texts, and keys that look like numbers come out sorted. A second array, or a Set, keeps every item as it is.";
      if (got.length === once.length) return `Keep the order in which each item first appears.${/unshift/.test(own) ? " unshift puts a new item in front of the others, and push puts it at the end." : ""}`;
      return `Every item must be there, once.${/length *- *1/.test(own) ? " The last one is left out: the loop has to go on while i is smaller than items.length." : ""}`;
    };
    const lists = [["jelly", "cookie", "jelly", "mint"], [3, 1, 3, 2, 1], ["mint", "mint", "mint", "jelly"], [], ["bun", "jelly"]];
    if (cases(task, m, "unique", lists.map((items) => [[items], [...new Set(items)], tip(items)]))) pass(task);
  } },

  // Chapter 9
  cart_total: { chapter: "07-objects", file: "09-objects/cart.js", run(task, m) {
    const cart = [{ name: "jelly", price: 20, qty: 2 }, { name: "bun", price: 15, qty: 1 }], pen = [{ name: "pen", price: 12.5, qty: 3 }];
    const code = String(m.cartTotal);
    const text = (got) => (/object Object/.test(got) ? (/\.reduce\(/.test(code) ? "[object Object] is a whole line of the cart, made into a text. Without a second value, reduce starts with the first line itself: give it 0 to start with, behind the function."
      : "[object Object] is a whole line of the cart, made into a text. Take its price and its qty out of it, with a dot.")
      : "That is a text, and the task wants a number. toFixed, quotes and a template literal make a text of it.");
    const tip = (got) => (typeof got === "string" ? text(got)
      : Array.isArray(got) ? "Those are the amounts of the single lines. The total is one number, all of them added up."
      : resetInLoop(m.cartTotal) ? resetInLoop(m.cartTotal)
      : got === 35 ? "35 is the two prices alone. Two jellies cost 40: multiply each price by its qty before you add."
      : got === 38 ? "That adds the price and the qty. Two jellies at 20 cost 2 times 20, so * stands between the two."
      : got === 3 ? "3 is the number of pieces. Each piece has its price: multiply the two."
      : got === 105 ? "That takes all the prices together times all the pieces. Every line has a price and a qty of its own: multiply inside the line, and then add."
      : got === 40 ? "Only the first line of the cart was counted. Is the return inside the loop?"
      : got === 15 ? "15 is the last line alone: every lap wrote over the total. Add to the total that is there already."
      : Number.isNaN(got) && forIn(m.cartTotal) ? "for...in hands out positions: 0, 1, 2. To get the lines of the cart themselves, write of in place of in."
      : Number.isNaN(got) ? "NaN means that something was multiplied by undefined. The properties are called price and qty, and each line of the cart has its own: the cart itself has none." : "");
    const other = (got) => (got === 38 || got === 37 || got === 36 ? "Give back the exact total, without rounding it." : got === 55 ? "55 belongs to one cart only. Work the total out from the cart that comes in." : tip(got));
    const crash = "A cart can have any number of lines, also one or none. Go through all of them with a loop.";
    if (cases(task, m, "cartTotal", [[[cart], 55, tip], [[pen], 37.5, other, undefined, crash], [[[]], 0, "An empty cart costs 0.", undefined, crash]])) pass(task);
  } },
  with_discount: { chapter: "07-objects", file: "09-objects/cart.js", run(task, m) {
    const code = String(m.withDiscount);
    const tip = (item, percent) => (got) => {
      if (typeof got === "number") return "Give back a whole item, not only the price: a new object with every field of the old one.";
      if (typeof got === "string") return "That is a text that looks like an item. Give back the object itself, without JSON.stringify and without quotes.";
      if (Array.isArray(got)) return "That is an array with the item inside. Give back the object itself, without the square brackets.";
      if (!isObject(got)) return "";
      if (isObject(got.item)) return "The whole item sits inside your object now, as one property. Three dots in front of it, ...item, copy its fields one by one.";
      const lost = Object.keys(item).find((key) => !(key in got)), extra = Object.keys(got).find((key) => !(key in item));
      if (got.price === item.price && extra?.toLowerCase() === "price") return `${extra} with a capital letter is another property. The field is called price, all of it small.`;
      if (got.price === item.price && extra) return `${extra} is a new property, and price is still the old one. The new value goes under the name price itself.`;
      if (got.price === item.price && /\breturn item;/.test(code) && /\{ *\.\.\.item/.test(code)) return "Your function gives back item, the old one. The copy has a name of its own: give that one back.";
      if (got.price === item.price && !/price *[:=]/.test(code) && !/\bprice *\}/.test(code)) return "The price is still the old one: nothing puts a new one into the object. ...item copies every field, and price: with the new number stands behind it.";
      if (got.price === item.price) return "The price is still the old one. When you write ...item and a new price in one object, the last one wins: ...item goes first.";
      if (lost) return `The field ${lost} is lost. An item can have any fields, so keep every other field: start the new object with ...item.`;
      if (typeof got.price === "string") return "toFixed gives back text. Keep the price a number: Math.round, as in chapter 3.";
      const exact = (item.price * (100 - percent)) / 100, near = (x) => Math.abs(got.price - x) < 0.0001;
      if (near((item.price * percent) / 100)) return `${show(got.price)} is the discount itself. The new price is what remains of the ${item.price}.`;
      if (near(item.price - percent)) return "Here the percent was taken away as if it were rupees. 10 percent off means: 90 of every 100 stay.";
      if (near((item.price * (100 + percent)) / 100)) return "That made it more expensive. 10 percent off keeps 100 - 10 of every 100, and not 100 + 10.";
      if (near(item.price * (1 - percent))) return "Percent means out of a hundred, so percent has to be divided by 100 before you take it from 1.";
      if (percent !== 10 && near(Math.round(item.price * 90) / 100)) return `That is 10 percent off, and here it is ${percent}. The calculation has to use the name percent.`;
      if (near(exact)) return "The price is right, but it is not rounded to two decimals yet.";
      if (near(Math.floor(exact * 100) / 100)) return `Before rounding it is ${show(Number(exact.toFixed(4)))}, and Math.floor cuts off the rest. Math.round goes to the nearest one.`;
      if (near(Math.round(exact)) || near(Math.round(exact * 10) / 10)) return "That is rounded too much. For two decimals, multiply by 100 before Math.round and divide by 100 after it.";
      return "";
    };
    const list = [[{ name: "jelly", price: 20 }, 10, { name: "jelly", price: 18 }], [{ name: "bag", price: 999, stock: 3 }, 50, { name: "bag", price: 499.5, stock: 3 }], [{ name: "pen", price: 19.99 }, 10, { name: "pen", price: 17.99 }],
      [{ name: "cup", price: 9.95 }, 15, { name: "cup", price: 8.46 }]];
    const more = new Set();
    if (!cases(task, m, "withDiscount", list.map(([item, percent, want]) => [[item, percent], want, tip(item, percent)]), more)) return;
    const item = { name: "jelly", price: 20 };
    m.withDiscount(item, 10);
    const alias = /\b(?:const|let|var) (\w+) = item;/.exec(code)?.[1];
    const how = alias ? `${alias} = item makes no copy, only a second name for the same object. ` : /assign\( *item\b/.test(code) ? "Object.assign writes into its first object, and that is the item itself. " : "";
    if (item.price !== 20) return fail(task, `the answer is right, but withDiscount changed the item it was given. ${how}Build a new object that starts with ...item, and leave the old one alone.`, "after the call, item.price is still 20", `after the call, item.price is ${show(item.price)}`);
    pass(task, more.size ? `One thing to tidy up: the new item also holds ${[...more].map(name).join(" and ")}, and the old one does not. The task asks only for a lower price.` : "");
  } },

  // Chapter 10
  word_counts: { chapter: "08-objects-and-sets", file: "10-counting/counting.js", run(task, m) {
    const code = String(m.wordCounts), key = (got) => Object.keys(got)[0] ?? "";
    const tip = (got) => (got instanceof Map ? "A Map counts well too, but this task wants a plain object, { }."
      : Array.isArray(got) ? "That is a list of pairs. The task wants the object itself, with every word as a key."
      : got === 4 ? "4 is how many words came in. The task wants an object that says for every word how often it came."
      : !isObject(got) ? "" : has(got, "JELLY") ? "jelly and JELLY are the same word: make each word lower case before you count it."
      : key(got).startsWith("function") ? "toLowerCase stands there without its ( ), so the function itself became the key. It gives you the small word only when it is called."
      : has(got, "0") && forIn(m.wordCounts) ? "for...in hands out positions: 0, 1, 2. To get the words themselves, write of in place of in."
      : Number.isNaN(got.jelly) ? "NaN comes from undefined + 1: when a word appears for the first time, it has no count yet. Start it at 0."
      : typeof got.jelly === "string" ? "The counts are texts, and + joins texts. Start a new word at the number 0, without quotes."
      : Object.keys(got).length === 1 && has(got, "jelly") ? (/\bfor *\([^)]*\) *\{[^}]*= *\{ *\}/.test(code) ? "The object is made anew on every lap, and the counts in it are gone each time. Make it once, before the loop." : "Only one word was counted. Does the return stand inside the loop? It ends the function at once.")
      : Object.keys(got).length === 1 ? `With a dot, counts.${key(got)} always means the property with the name ${key(got)}. To use the word that a variable holds, write square brackets: counts[key].`
      : got.jelly === 1 && /(\?\?|\|\|) *0 *\+ *1/.test(code) ? "JavaScript works out 0 + 1 first and does the rest after it, so a word that has a count already keeps it. Put round brackets around the part that finds the count so far."
      : got.jelly === 1 ? "Every count is 1: add 1 to the count the word already has."
      : got.jelly === 2 && got.cookie === 0 ? "One too few each time: a word that comes for the first time has come once, not 0 times."
      : got.jelly === 2 ? "The count is read under one key and stored under another. Make the small word once, and use it in both places." : "");
    if (cases(task, m, "wordCounts", [[[["jelly", "Cookie", "JELLY", "jelly"]], { jelly: 3, cookie: 1 }, tip], [[[]], {}, tip], [[["Neon", "lanes", "neon"]], { neon: 2, lanes: 1 }]])) pass(task);
  } },
  common_items: { chapter: "08-objects-and-sets", file: "10-counting/counting.js", run(task, m) {
    const samePlaces = /a\[(\w+)\] *===? *b\[\1\]|b\[(\w+)\] *===? *a\[\2\]/.test(String(m.commonItems));
    const tip = (x, y) => (got) => (got instanceof Set ? "A Set is not an array yet: [...] around it makes one."
      : typeof got === "string" ? "That is one text. Give back the array itself, with every item on its own."
      : !Array.isArray(got) ? "" : got.some((item) => !x.includes(item) || !y.includes(item)) ? "Something in there is not in both lists."
      : new Set(got).size !== got.length ? "Each item once: a Set removes the repeats." : got.length === 2 ? "The items are right, but they are not in the order of the alphabet yet."
      : samePlaces ? "An item counts wherever it stands in the other list. Your code compares only two items that have the same position."
      : got.length === 1 && x.length > 1 ? "Only the first one was found. Go on to the end of the list: find stops at its first hit, and so does a return inside the loop." : "");
    const list = [[["toast", "cookie", "mint"], ["mint", "toast", "jelly"], ["mint", "toast"]], [["b", "a", "b"], ["b", "b", "a"], ["a", "b"]], [[], ["jelly"], []]];
    if (cases(task, m, "commonItems", list.map(([x, y, want]) => [[x, y], want, tip(x, y)]))) pass(task);
  } },

  // Chapter 11
  passing: { chapter: "09-array-methods", file: "11-array-methods/marks.js", run(task, m) {
    const code = String(m.passing);
    const tip = (marks) => (got) => {
      const right = marks.filter((x) => x >= 40);
      if (typeof got === "boolean") return "some and every answer one question about the whole array. filter keeps the marks themselves.";
      if (typeof got === "string") return "That is one text. The task wants an array with the marks in it, so leave out join.";
      if (typeof got === "number" && got === marks.find((x) => x >= 40)) return "find stops at the first mark that fits. filter keeps every one.";
      if (typeof got === "number") return "That is how many have passed. The task wants the marks themselves, in an array.";
      if (!Array.isArray(got)) return "";
      if (forIn(m.passing)) return "for...in hands out the positions 0, 1, 2 as texts. To get the marks themselves, write of in place of in.";
      if (typeof got[0] === "boolean") return "Those are the answers to your question, one for each mark. filter keeps the marks themselves.";
      if (got.includes(undefined)) return "map keeps a place for every mark, and where your function gives nothing back, undefined stands in it. filter leaves those marks out.";
      if (got.length && got.every((x) => typeof x === "string")) return "Those are texts. Keep the marks as the numbers that they are.";
      if (!got.length && /filter\(\( *\w+ *, *(\w+) *\) *=> *\1\b/.test(code)) return "The first name in the brackets of the arrow is the mark, and the second one is its position. Your question asks about the position.";
      if (!got.length) return "Nothing was kept. An arrow function with { } needs a return; without the { } it gives its answer back by itself.";
      if (same(got, marks.filter((x) => x > 40)) && !same(got, right)) return "40 itself passes too: 40 or more is >= 40.";
      if (same(got, marks.filter((x) => x < 40)) || same(got, marks.filter((x) => x <= 40))) return "Those are the marks below the line. filter keeps the ones for which the answer is true, so turn the question round.";
      if (got.length === right.length && got.every((x) => right.includes(x))) return "Keep the marks in the order they came in, without sorting.";
      if (same(got, [...new Set(right)])) return "A mark that comes twice belongs in the answer twice. A Set keeps only one of the two.";
      if (got.some((x) => x > 39 && x < 40)) return "Marks can have decimals, and 39.5 is below 40. Ask for 40 or more, and not for more than 39.";
      if (/\.splice\(/.test(code)) return "When splice takes a mark out, the next one moves into its place, and the loop steps over it. Building a new array is easier.";
      if (got.length === 1 && got[0] === right[0]) return "Only the first mark came back. Is the return inside the loop? It ends the function at once.";
      return got.every((x) => right.includes(x)) && got.length < right.length ? "Some marks are missing. Everybody with 40 or more has passed, so the question is >= 40." : same(got, marks) ? "" : "The answer has to come from the marks that the function is given.";
    };
    const lists = [[72, 30, 90, 40, 39], [], [55, 55, 12, 8, 61], [39.5, 40.5, 100]];
    if (cases(task, m, "passing", lists.map((marks) => [[marks], marks.filter((x) => x >= 40), tip(marks)]))) pass(task);
  } },
  sort_by_length: { chapter: "09-array-methods", file: "11-array-methods/marks.js", run(task, m) {
    const words = ["banana", "fig", "apple", "kiwi", "date"], code = String(m.sortByLength);
    const tip = (given) => (got) => {
      if (typeof got === "string") return "That is one text. The task wants an array with the words in it, so leave out join.";
      if (!Array.isArray(got)) return "";
      if (Array.isArray(got[0])) return "That is your array inside another one. The three dots are missing: [...words] is a copy of its items.";
      if (got.every((x) => typeof x === "number") && got.length) return "Those are the lengths. The words themselves come back, only in another order.";
      if (/\.(lenght|lengh|legnth|lentgh|Length|size)\b/.test(code)) return "Look at how length is spelled. A property that does not exist is undefined, and undefined - undefined is NaN: that decides nothing.";
      if (/\(\( *(\w+) *, *(\w+) *\) *=> *\1 *- *\2 *\)/.test(code)) return "a - b is for numbers. Words cannot be subtracted: that makes NaN, and sort leaves everything as it was. Subtract their lengths.";
      if (same(got, given) && /\breturn words;/.test(code) && /\.sort\(/.test(code)) return "Your function gives back words, the array that came in. The sorted copy has a name of its own: give that one back.";
      if (got.length === given.length && same(got.map((x) => String(x).toLowerCase()), [...given].sort((x, y) => x.length - y.length || x.localeCompare(y)).map((x) => x.toLowerCase()))) return "The order is right, and the words have changed. Give them back just as they came in, capital letters too.";
      if (got.length < given.length && got.length === new Set(given).size) return "A word that comes twice belongs in the answer twice. A Set keeps only one of the two.";
      if (/\.sort\([^]*\.sort\(/.test(code) && same(got, [...given].sort())) return "Of two sorts, the last one wins. Sort by the alphabet first and by the length after it, or put both rules into one compare function.";
      if (/length *&& */.test(code)) return "&& goes on to the second rule only when the lengths differ. || goes on when the first rule says 0, and that is a tie.";
      if (/\.length *, *\( *\w+ *, *\w+ *\) *=>/.test(code)) return "sort takes one function, and it never looks at a second one. Both rules belong into the same function, with || between them.";
      if (/\b(\w+)\.length *- *(\w+)\.length *\|\| *\2\.localeCompare\( *\1 *\)/.test(code) && got.every((x, i) => i === 0 || String(got[i - 1]).length <= String(x).length)) return "b.localeCompare(a) sorts from Z to A. For A to Z, a stands first: a.localeCompare(b).";
      if (same(got, ["fig", "kiwi", "date", "apple", "banana"])) return "kiwi and date are equally long, so the alphabet decides: when the lengths are equal, compare the words (localeCompare).";
      if (same(got, [...given].sort())) return "That is alphabetical order. The length comes first; the alphabet only decides between words of the same length.";
      if (same([...got].sort(), [...given].sort()) && given.length === 3) return "plum and pear begin with the same letter: compare the whole words, not only their first letters.";
      if (same([...got].sort(), [...given].sort())) return "Shortest first: the compare function gives a number below 0 when a is shorter than b.";
      return "The answer has to be made from the words that the function is given.";
    };
    const lists = [words, ["plum", "fig", "pear"], ["Plum", "fig", "fig", "Neon"], []];
    if (!cases(task, m, "sortByLength", lists.map((given) => [[given], [...given].sort((x, y) => x.length - y.length || (x < y ? -1 : x > y ? 1 : 0)), tip(given)]))) return;
    const mine = [...words];
    m.sortByLength(mine);
    const alias = /\b(?:const|let|var) (\w+) = words;/.exec(code)?.[1];
    if (!same(mine, words)) return fail(task, `the answer is right, but sortByLength changed the array it was given. ${alias ? `${alias} = words makes no copy, only a second name for the same array. ` : ""}sort works on the array itself, so sort a copy: [...words].`, `after the call, still ${show(words)}`, `after the call, ${show(mine)}`);
    pass(task);
  } },
  top_artists: { chapter: "09-array-methods", file: "11-array-methods/year.js", run(task, m) {
    const code = String(m.topArtists);
    const played = (...list) => list.map(([artist, title, seconds]) => ({ artist, title, seconds }));
    // Every known slip gives another answer here: by plays, by a single play, by the alphabet, as they came in, the shortest first.
    const year = played(["Wild Geese", "Low Tide", 150], ["Tin Drum", "The Long Road", 400], ["Red Kites", "Up There", 120], ["Red Kites", "Up There", 125], ["Wild Geese", "Low Tide", 140], ["Red Kites", "One More Hill", 115]);
    const tie = played(["Wild Geese", "Low Tide", 200], ["Tin Drum", "Tick", 50], ["Red Kites", "Up There", 120], ["Red Kites", "Home", 80]);
    const two = played(["Tin Drum", "Tick", 95], ["Red Kites", "Up There", 300]);
    const totals = (plays) => {
      const time = new Map();
      for (const { artist, seconds } of plays) time.set(artist, (time.get(artist) ?? 0) + seconds);
      return [...time].sort((x, y) => y[1] - x[1] || (x[0] < y[0] ? -1 : 1));
    };
    const onPlays = (plays, n) => `topArtists(plays, ${n}), on plays of ${[...new Set(plays.map((p) => p.artist))].map((artist) => `${artist} (${plays.filter((p) => p.artist === artist).map((p) => p.seconds).join(" + ")} seconds)`).join(", ")},`;
    const tip = (plays, n) => (got) => {
      const ranking = totals(plays), names = ranking.map(([artist]) => artist);
      if (typeof got === "string") return "That is one text. The task wants an array with the names in it, so leave out join.";
      if (typeof got === "number") return "The task wants the names of the artists, in an array.";
      if (isObject(got) && !Array.isArray(got)) return "That is your tally, every artist with a time. The task wants only the names, in an array, the longest time first.";
      if (!Array.isArray(got)) return "";
      if (!got.length) return `An empty array is the answer only when nothing was played. Here ${n} names are wanted, the ones with the most time.`;
      if (got.some((x) => Array.isArray(x))) return "Those are pairs, a name and its time. The task wants the names alone: take only the name out of every pair.";
      if (got.some((x) => isObject(x))) return "Those are whole objects. The task wants only the names of the artists.";
      if (got.some((x) => typeof x === "number")) return "Those are the times. The task wants the names that belong to them.";
      if (n > names.length && got.includes(undefined)) return `There are only ${names.length} artists here, fewer than n. Behind the last one stands nothing, and reading it gives undefined. Stop when no artist is left.`;
      if (got.includes(undefined) || got.includes("undefined")) return "undefined stands in the answer: something was read that is not there. Every play has the properties artist, title and seconds, all in small letters.";
      if (got.some((x) => plays.some((p) => p.title === x))) return "title is the name of the song. The task asks for the artists.";
      if (got.includes("artist") || got.includes("play.artist")) return "With a dot, the property is always called artist. To use the name that a variable holds, write square brackets, as in counts[key] (chapter 10).";
      const twice = got.find((x, i) => got.indexOf(x) !== i);
      if (twice) return `${twice} stands there twice, because every play was ranked on its own. Give each artist one total first, and compare those.`;
      const strange = got.find((x) => !names.includes(x));
      if (strange !== undefined) return "The names have to come from the plays that the function is given.";
      if (got.length > n && same(got.slice(0, n), names.slice(0, n))) return "The order is right. n says how many of them to give back: keep only the first ones.";
      if (got.length === 1 && got[0] === plays[0].artist) return "Only the first play was looked at. Is there a return inside the loop? It ends the function at once.";
      if (got.length !== Math.min(n, names.length)) return n > names.length ? "There are fewer artists than n here, and then all of them belong in the answer." : `${n} names are wanted here, the ones with the most time.`;
      if (plays === tie && same([...got].sort(), names.slice(0, n).sort())) return `${names[0]} and ${names[1]} have the same time, 200 seconds, so the alphabet decides, and ${names[0]} stands first. ${/\|\| *\(? *[\w.[\]]+ *[<>] *[\w.[\]]+ *\)?(?! *\?)/.test(code) ? "< and > give only true or false, and a compare function has to give back a number. localeCompare gives you one." : /localeCompare/.test(code) ? "Your code does compare the names, but from Z to A: turn the two round." : "That rule has to stand in your code, too."}`;
      if (/(\w+\[[\w.]+\]) *(\+=|= *\1 *\+)/.test(code) && !/\?\?|\|\| *0|\bif\b|\?/.test(code)) return "When an artist comes up for the first time, there is no total yet. undefined + a number makes NaN, and NaN cannot be put in order. Start every artist at 0.";
      const count = (artist) => plays.filter((p) => p.artist === artist).length;
      if (plays === year && same(got, [...names].sort((x, y) => count(y) - count(x)).slice(0, n))) return "That ranks them by how often they were played. The task asks for the time: a long song counts for more than a short one.";
      const asText = [...ranking].sort((x, y) => (String(x[1]) < String(y[1]) ? 1 : String(x[1]) > String(y[1]) ? -1 : 0));
      if (plays !== year && asText[0][0] !== names[0] && got[0] === asText[0][0]) return `Here ${asText[0][0]} stands at the top with only ${asText[0][1]} seconds. That happens when the times are compared as texts: "${asText[0][1]}" comes after "${ranking[0][1]}", as b comes after a. Compare them as numbers.`;
      if (same(got, [...names].reverse().slice(0, n))) return "The shortest time comes first there. The longest belongs at the top, so the comparison has to be turned round.";
      return `Added up, the times are ${ranking.map(([artist, time]) => `${artist} ${time}`).join(", ")}. ${plays === year && got[1] === "Wild Geese" ? "So all the plays of an artist belong together, not only one of them." : "The longest comes first."}`;
    };
    const none = (got) => (got === undefined || (Array.isArray(got) && !got.length) ? "" : "Nothing was played, so there is no artist to name: [].");
    if (!cases(task, m, "topArtists", [...[[year, 2], [tie, 2], [two, 5]].map(([plays, n]) => [[plays, n], totals(plays).slice(0, n).map(([artist]) => artist), tip(plays, n), onPlays(plays, n)]),
      [[[], 3], [], none, undefined, "A year without a single play gives an empty array."]])) return;
    const mine = structuredClone(year);
    m.topArtists(mine, 2);
    if (!same(mine, year)) {
      const how = mine.length !== year.length ? "there are fewer plays in it" : same(mine.map((p) => p.title), year.map((p) => p.title)) ? "the plays hold other seconds" : "the plays stand in another order";
      return fail(task, `the answer is right, but topArtists changed the array it was given, and the app still needs it. ${/order/.test(how) ? "sort works on the array itself, so sort an array of your own." : "Keep your totals in an object or an array of your own, and leave the plays alone."}`, "after the call, the array is as it was", `after the call, ${how}`);
    }
    pass(task);
  } },

  // Chapter 12
  same_tracks: { chapter: "closures", file: "12-closures/tracks.js", run(task, m) {
    const A = ["Neon Lanes", "Slow Sunday"], code = String(m.sameTracks);
    const looks = /\[\w+\]|\bfor\b|\.(every|some|includes|join|toString|sort|toSorted|at|has|entries)\b|JSON|String\(/.test(code);
    const lengths = "The two playlists have different lengths, so they cannot be the same. Compare the lengths first: walking through one of them does not notice that the other one is longer.";
    const equal = /\breturn *!\(/.test(code) ? "The ! in front of the brackets turns every answer round: true becomes false."
      : /=>\s*\(?a *===? *b\b/.test(code) ? "Inside the small function you compare the two arrays once more. Compare this track with the one at the same position in b."
      : "They hold the same tracks in the same order. === on two arrays only asks whether they are one and the same array: compare them track by track.";
    const order = !looks ? "The lengths are the same, and nothing has looked at the tracks yet. Compare them position by position." : "The same tracks in another order are another playlist. Compare position by position, without sorting.";
    const second = /\.some\(/.test(code) ? "some is content when one track fits. every wants all of them to fit."
      : /\bfor\b|\bwhile\b/.test(code) ? "The second track is different. Is there a return inside the loop that already answers after the first track?"
      : "The second track is different, and your code never looks at it. every goes through all the positions.";
    const glue = /\.join\(\s*(["'`])([^]*?)\1\s*\)/.exec(code)?.[2] ?? ",";
    const list = [
      [A, [...A], true, equal],
      [A, ["Slow Sunday", "Neon Lanes"], false, order],
      [A, ["Neon Lanes", "Paper Boats"], false, second],
      [A, ["Paper Boats", "Slow Sunday"], false, "The first track is different. Does every lap write over the answer of the lap before it? Then only the last track counts."],
      [[...A, "Paper Boats"], ["Neon Lanes", "Rain Intro", "Paper Boats"], false, "The track in the middle is different. Every position has to be compared, not only the first and the last."],
      [["Neon Lanes"], A, false, lengths], [A, ["Neon Lanes"], false, lengths],
      [["Rain,Rain"], ["Rain", "Rain"], false, "One track called \"Rain,Rain\" is not two tracks called \"Rain\": joined with commas they only look alike. Compare the tracks themselves, not text made from them."],
      [[`Rain${glue}Sun`, "Moon"], ["Rain", `Sun${glue}Moon`], false, "The tracks are different, and only the two joined texts look alike. Compare the tracks themselves, not text made from them."],
      [[], [], true, "Two empty playlists hold the same tracks: none."],
    ];
    if (!cases(task, m, "sameTracks", list.map(([x, y, want, tip]) => [[x, y], want, (got) => (typeof got === "boolean" ? tip : "")]))) return;
    const x = ["Neon Lanes"];
    if (m.sameTracks(x, x) !== true) return fail(task, "sameTracks(x, x), the very same array twice, should be true.", "true", show(m.sameTracks(x, x)));
    pass(task);
  } },
  id_maker: { chapter: "closures", file: "12-closures/tracks.js", run(task, m) {
    if (typeof m.makeIdMaker !== "function") return notExported(task, "makeIdMaker");
    const code = String(m.makeIdMaker).replace(/\/\/.*|\/\*[^]*?\*\//g, ""), slip = silentSlip(m.makeIdMaker);
    const next = m.makeIdMaker("track");
    if (typeof next !== "function") {
      const long = show(next), short = long.length > 60 ? `${long.slice(0, 57)}...` : long;
      const inner = /\bconst (\w+) = (?:function|\()|\bfunction (\w+)\(/.exec(code.replace(/^[^{]*\{/, "")), called = inner?.[1] ?? inner?.[2];
      const why = isObject(next) && !Array.isArray(next) ? "That is an object with a function inside it. Give back the function itself."
        : Array.isArray(next) ? "The list ends somewhere, and a maker never runs out of ids. Give back a function that makes the next id each time it is called."
        : next === undefined && called ? `The inner function ${called} is made, and it never comes out. Give it back: return ${called}, without brackets behind it.`
        : typeof next === "string" && called && new RegExp(`\\breturn ${called}\\(`).test(code) ? `The brackets behind ${called} call it at once, and what comes out is its first id. Without the brackets you give back the function itself.`
        : "Give back a function (an arrow function works) that makes the next id each time it is called.";
      return fail(task, `makeIdMaker("track") gave ${short}, not a function. ${why}`, "a function", short);
    }
    const got = [next(), next(), next()], want = ["track-1", "track-2", "track-3"];
    if (!same(got, want)) {
      const kept = /\b(?:let|var) (\w+) = \d+;[^]*?(?:=>|\bfunction\b)[^]*\b\1 *\+ *1\b/.exec(code)?.[1]; // the count is outside the inner function, and + 1 stands there
      const all = (test) => got.every((x) => test(String(x)));
      const tip = slip ? slip : same(got, ["track-0", "track-1", "track-2"]) ? "The first id is track-0: n++ gives back the old value and then adds 1. Add 1 first, then build the id."
        : same(got, ["track-1", "track-1", "track-1"]) && kept ? `${kept} + 1 works out the next number, and ${kept} itself stays as it was. It has to be stored on every call: ${kept} = ${kept} + 1.`
        : same(got, ["track-1", "track-1", "track-1"]) ? "The count starts again at every call: its variable is made inside the inner function. Make it in makeIdMaker, outside the inner function."
        : same(got, [1, 2, 3]) ? "The counting works. Now build the text: the prefix, a dash and the number."
        : same(got, ["track", "track", "track"]) ? "The count is missing: keep a number in makeIdMaker and add 1 on each call."
        : got.includes(undefined) && /console\.log\(/.test(code) ? "console.log only shows the id to a person. The inner function has to hand it back, with return."
        : got.includes(undefined) ? "The inner function gives nothing back: does it have a return?"
        : all((x) => x.includes("${")) ? "In ordinary quotes, ${prefix} is only text. A template literal stands between backticks."
        : all((x) => x.startsWith("undefined")) ? "The inner function has a prefix of its own in its brackets, and nobody gives it a value. Leave its brackets empty: then it sees the prefix of makeIdMaker."
        : all((x) => x === "NaN") ? "prefix - n subtracts a number from a text, and that makes NaN. The dash is a text too, so it stands in quotes."
        : same(got, ["track-2", "track-4", "track-6"]) ? "The count goes up by two, so 1 is added twice in one call."
        : all((x) => /^track\W*\d$/.test(x) && !/^track-\d/.test(x)) ? "The counting works. Between the prefix and the number stands one dash, and nothing else: no space."
        : "The numbers go 1, 2, 3, one after the other: keep a count, and add 1 to it on every call.";
      return fail(task, `three calls gave ${show(got)}, but they should give ${show(want)}. ${tip}`, show(want), show(got));
    }
    const t = m.makeIdMaker("track"), mix = m.makeIdMaker("mix");
    const two = [t(), t(), mix(), t()], want2 = ["track-1", "track-2", "mix-1", "track-3"];
    if (!same(two, want2)) {
      const free = /^\s*(\w+) = \d+;/m.exec(code)?.[1];
      const why = String(two[2]).startsWith("track") ? "The second maker was made for mix, and its id begins with track. The id begins with the prefix that makeIdMaker was given, whatever it is."
        : `The two makers share one count, so its variable stands outside makeIdMaker.${free && !new RegExp(`\\b(let|var|const) ${free}\\b`).test(code) ? ` (${free} = 0 without let makes one variable for the whole program.)` : ""} Make it inside makeIdMaker: each call of makeIdMaker then gets a count of its own.`;
      return fail(task, `with two makers, t(), t(), mix(), t() gave ${show(two)}, but it should be ${show(want2)}. ${why}`, show(want2), show(two));
    }
    for (let i = 4; i <= 12; i++) {
      const id = t();
      if (id !== `track-${i}`) return fail(task, `call number ${i} of one maker gave ${show(id)}, but it should give ${show(`track-${i}`)}. The count goes on for as long as somebody calls.`, show(`track-${i}`), show(id));
    }
    pass(task);
  } },

  // Chapter 13
  save_playlist: { chapter: "modules-and-json", file: "13-modules-and-json/playlist.js", run(task, m, file) {
    if (typeof m.savePlaylist !== "function") return notExported(task, "savePlaylist");
    const two = [{ title: "Monsoon Drive", seconds: 245 }, { title: "Neon Lanes", seconds: 198 }], fn = m.savePlaylist, code = String(fn);
    const quoting = "A text with a quote in it needs a backslash there, or JSON takes the quote for the end of the text. JSON.stringify does that by itself: give it the whole object, and do not write JSON by hand.";
    for (const [title, songs] of [["Rainy day", two], ["Empty", []], ['My "best" songs', [{ title: 'The "Rain" Song', seconds: 61 }]]]) {
      const call = `savePlaylist(${show(title)}, ${songs.length === 2 ? "a list of two songs" : show(songs)})`;
      let got;
      try {
        got = m.savePlaylist(title, structuredClone(songs));
      } catch (e) {
        const why = /JSON\.parse\(/.test(code) ? "JSON.parse goes the other way: it makes an object from a text. Here an object becomes a text, and that is JSON.stringify." : errorTip(e, file) || (songs.length ? "" : "A playlist can be empty: it is saved with count 0.");
        return fail(task, `${call} stopped with ${thrown(e, file)}. ${why}`);
      }
      if (typeof got !== "string") {
        const why = got === undefined ? lostReturn(fn) || "Does every path end with a return?" : "JSON.stringify turns an object into JSON text.";
        return fail(task, `${call} gave ${isObject(got) ? "an object" : show(got)}, but it should give back text. ${why}`);
      }
      let parsed;
      try {
        parsed = JSON.parse(got);
      } catch {
        return fail(task, `${call} gave ${got === "" ? "empty text" : show(got)}, and that is not JSON. ${leftOver(fn, got) || (title.includes("\"") ? quoting : "Build an object first, then turn it into text with JSON.stringify.")}`);
      }
      const want = { name: title, count: songs.length, songs };
      if (typeof parsed === "string") {
        return fail(task, /^[[{]/.test(parsed) ? `${call} gave JSON text that holds another JSON text. JSON.stringify was used twice: once is enough.`
          : `${call} gave ${got}, the JSON text of one single text. JSON.stringify turns one value into text: put the name, the count and the songs into one object first.`);
      }
      const why = Array.isArray(parsed) ? " An array has no names for what is in it. Build an object with the three properties name, count and songs."
        : parsed?.count === undefined && /\bcount\b/.test(code) ? " If count does stand in your object, its value was undefined, and JSON leaves such a property out. Ask the array for its length."
        : typeof parsed?.songs === "string" ? " The songs were turned into text on their own, and then once more with the object. One JSON.stringify, around the whole object, is enough."
        : /length *[-+] *1/.test(code) ? " songs.length is the number of songs already: nothing has to be added or taken away."
        : parsed?.count === 1 && songs.length !== 1 ? " count comes from the songs that the function is given: how many are there?" : "";
      if (!same(parsed, want)) return fail(task, `${call} gave JSON, but not the right object: ${difference(parsed, want)}.${why}`, box(want), box(parsed, want));
    }
    pass(task);
  } },
  load_playlist: { chapter: "modules-and-json", file: "13-modules-and-json/playlist.js", run(task, m) {
    const text = JSON.stringify({ name: "Rainy day", count: 2, songs: [{ title: "Neon Lanes", seconds: 198 }, { title: "Monsoon Drive", seconds: 245 }] });
    const spaced = JSON.stringify({ name: "Mix", songs: [{ title: 'The "Rain" Song', seconds: 61 }, { seconds: 312, title: "Slow Sunday" }] }, null, 2);
    const code = String(m.loadPlaylist);
    const tip = (got) => (typeof got === "string" ? "That is one text. The task wants an array with the titles in it, so leave out join."
      : typeof got === "number" ? "That is how many songs there are. The task wants their titles, in an array."
      : Array.isArray(got) && isObject(got[0]) ? "Those are the whole songs. Give back only their titles: map can do that."
      : isObject(got) && got.songs ? "That is the whole playlist. Give back only the titles of its songs."
      : same(got, []) ? "Turn the text into an object first, with JSON.parse. Then take the title of each song."
      : !Array.isArray(got) ? ""
      : got.includes(undefined) && forIn(m.loadPlaylist) ? "for...in hands out the positions 0 and 1. To get the songs themselves, write of in place of in."
      : got.includes(undefined) ? "undefined means that a song has no property with that name. It is called title."
      : same(got, ["Neon Lanes"]) ? (/\bfor\b/.test(code) ? "Only the first title came back. Is the return inside the loop? It ends the function at once." : "Only the first title came back. Go through all the songs: map makes a title out of each of them.")
      : got.length === 3 ? "The name of the playlist is not one of its songs. Give back the titles only."
      : same(got, ["Monsoon Drive", "Neon Lanes"]) ? "Those are the right titles, and their order has changed. Keep the songs in the order they stand in."
      : "The titles have to come from the text that the function is given.");
    const none = "This JSON has no songs at all, so songs is undefined there. ?? [] puts an empty array in its place, before anything asks for the songs one by one.";
    if (cases(task, m, "loadPlaylist", [[[text], ["Neon Lanes", "Monsoon Drive"], tip, "loadPlaylist, on the text of a playlist with two songs,"], [['{"name":"Quiet","songs":[]}'], []],
      [['{"name":"Old"}'], [], none],
      [[spaced], ['The "Rain" Song', "Slow Sunday"], "This JSON has line breaks and spaces in it, one title has quotes inside, and in the second song the seconds come first. That is all allowed, and JSON.parse knows it: do not search the text by hand.", "loadPlaylist, on the text of another playlist with two songs, written over several lines,"]])) pass(task);
  } },

  // Chapter 14
  parse_age: { chapter: "10-errors", file: "14-errors/ages.js", run(task, m) {
    if (!cases(task, m, "parseAge", [[["17"], 17], [[" 42 "], 42, "Spaces around the number are fine: trim() takes them off."], [["0"], 0, "0 is allowed: 0 to 150."], [["150"], 150, "150 is allowed: 0 to 150."]])) return;
    // "-1" may be read as "not digits only" (TypeError) or "a number out of range" (RangeError): both pass (28 November).
    for (const [bad, ...kinds] of [["abc", TypeError], ["12.5", TypeError], ["12 years", TypeError], ["", TypeError], ["   ", TypeError], ["-1", TypeError, RangeError], ["151", RangeError]]) {
      const want = kinds.map((k) => a(k.name)).join(" or ");
      let got, error, threw = false;
      try {
        got = m.parseAge(bad);
      } catch (e) {
        [error, threw] = [e, true];
      }
      if (!threw) {
        const code = String(m.parseAge), pattern = /\/(.*\\d.*)\/\.test\(/.exec(code)?.[1];
        const tip = bad.trim() === "" ? " Number() turns empty text into 0, so ask about empty text first." : got === 12 ? " parseInt stops reading at the first sign it cannot use. Number() looks at the whole text."
          : got instanceof Error ? " return hands the error over like any other value, and nothing stops. The word throw sends it off."
          : got === undefined && /\bthrow\b/.test(code) && /\bcatch\b/.test(code) ? " Your own catch takes the error away again, so whoever called parseAge never hears of it. This error has to leave the function."
          : got === undefined && /\bconsole\./.test(code) ? " console.log shows the problem to a person, and the program goes on as if all were well. The word throw stops it."
          : got === 12.5 && pattern && !/^\^.*\$$/.test(pattern) ? " Your pattern finds digits somewhere in the text. With ^ at its start and $ at its end, it has to fit the text from end to end."
          : got === 12.5 ? " 12.5 is a number, but not a whole one." : "";
        return fail(task, `parseAge(${show(bad)}) returned ${show(got)}; it should throw ${want}.${tip}`, `throws ${want}`, `gives back ${show(got)}`);
      }
      const what = thrownKind(error);
      if (!kinds.some((k) => error instanceof k)) return fail(task, `parseAge(${show(bad)}) threw ${what}; it should be ${want}.${typeof error === "string" ? " Behind throw belongs an error, made with new, and your text goes into its brackets." : ""}`, `throws ${want}`, `throws ${what}`);
      if (error.message.includes("${")) return fail(task, `parseAge(${show(bad)}) throws the right kind of error, but its message is ${show(error.message)}. The \${...} came out as it is: only backticks (\`) fill it in, ordinary quotes do not.`);
      if (!error.message.includes(bad.trim())) return fail(task, `parseAge(${show(bad)}) throws the right kind of error, but its message, ${show(error.message)}, does not name the value. Put the bad value into the message, so that people know which one was wrong.`);
    }
    pass(task);
  } },
  safe_sum: { chapter: "10-errors", file: "14-errors/ages.js", run(task, m) {
    const tip = (got) => (got === undefined ? "" : Array.isArray(got) ? "Square brackets make an array. The task wants an object with the names total and bad, and an object stands in curly braces."
      : !isObject(got) ? "Give back an object with total and bad." : !has(got, "total") || !has(got, "bad") ? "The object needs the two names of the task, total and bad."
      : Number.isNaN(got.total) ? "One NaN makes the whole sum NaN: keep the bad values out of the total."
      : typeof got.total === "string" ? (Number(got.total) === 12.5 ? "toFixed makes a text. Leave the total the number that it is." : "+ joined the texts. Turn each value into a number before you add it.")
      : !Array.isArray(got.bad) ? "bad is a list with the bad values themselves, not how many there are."
      : got.bad.some((x) => typeof x === "number") ? "The list holds what Number(...) made of the values. Put the values themselves into it, just as they came in, such as \"x\"."
      : got.total === 12.5 && same(got.bad, ["x"]) ? "The empty text is bad too, even though Number(\"\") gives 0. Ask for it before you add."
      : got.total === 10 && got.bad.length === 0 ? "Only the first value was looked at. Does the return stand inside the loop? It ends the function at once."
      : got.total === 10 && same(got.bad, ["x"]) ? "The loop stopped at the first bad value. Put it into the list, and go on with the next one."
      : got.total === 0 && got.bad.length === 4 ? "Every value comes in as text, the good ones too: \"10\", with quotes. Turn it into a number first, then ask whether that worked."
      : got.bad.includes("2.5") ? "\"2.5\" is a number too: decimals count like any other." : "");
    const more = new Set();
    if (cases(task, m, "safeSum", [[[["10", "x", "2.5", ""]], { total: 12.5, bad: ["x", ""] }, tip], [[["1", "2"]], { total: 3, bad: [] }, tip],
      [[["x", "5", "x"]], { total: 5, bad: ["x", "x"] }, "\"x\" came in twice, so it stands in the list twice."],
      [[["3 songs", "4"]], { total: 4, bad: ["3 songs"] }, "\"3 songs\" is not a number. parseFloat stops reading at the first sign it cannot use; Number() looks at the whole text."],
      [[["0", "-3", "5"]], { total: 2, bad: [] }, (got) => (!Array.isArray(got?.bad) ? tip(got) : got.bad.includes("-3") ? "Numbers below 0 are numbers too: -3 belongs in the total."
        : got.bad.includes("0") ? "0 is a number too. !n is true for 0 as well as for NaN, so ask Number.isNaN(n) instead." : tip(got))], [[[]], { total: 0, bad: [] }, tip]], more)) {
      pass(task, more.size ? `One thing to tidy up: your object also holds ${[...more].map(name).join(" and ")}. The task asks for total and bad.` : "");
    }
  } },

  // Chapter 15
  bank_account: { chapter: "11-classes", file: "15-classes/bank.js", run(task, m, file) {
    if (typeof m.BankAccount !== "function") return notExported(task, "BankAccount");
    const code = String(m.BankAccount).replace(/\/\/.*|\/\*[^]*?\*\//g, "");
    const slip = silentSlip(m.BankAccount) || (!/\bthrow\b/.test(code) && /RangeError|return false/.test(code) ? "To give something back or to print it is not enough: the word throw sends an error off."
      : /0 *&& *\w+ *> *this/.test(code) ? "No amount is below 0 and above the balance at the same time, so && is never true here. One of the two is enough: join them with ||." : "");
    const account = new m.BankAccount("Riya"), done = [];
    let right = 0;
    for (const [method, amount] of [["deposit", 500], ["withdraw", 200], ["deposit", 25000], ["deposit", 0.5], ["withdraw", 25000.5]]) {
      const call = `${method}(${amount})`, before = right;
      try {
        account[method](amount);
      } catch (e) {
        const why = !(e instanceof RangeError) ? errorTip(e, file) : silentSlip(m.BankAccount) || (amount === 0.5 || amount === 25000.5 ? "An amount can have paise. Only zero, and what is below it, is refused, and more than the balance."
          : amount === 25000 ? "There is no upper limit for a deposit. Only zero, and what is below it, is refused." : `${amount} is a good amount here. Look at the question in front of your throw: for which amounts is it true?`);
        return fail(task, `${call} should work${before ? ` with a balance of ${before}` : ""}, but it stopped with ${thrown(e, file)}. ${why}`);
      }
      done.push(call);
      right += method === "deposit" ? amount : -amount;
      if (account.balance === right) continue;
      const why = silentSlip(m.BankAccount) || (account.balance === before ? `${method} has to ${method === "deposit" ? "add its amount to" : "take its amount out of"} this.#balance.`
        : account.balance === amount ? "The new amount has taken the place of the old balance. Add it to what is there already."
        : method === "withdraw" && account.balance === before + amount ? "withdraw takes the amount out, so a minus stands there." : "");
      return fail(task, `after ${done.join(", then ")}, balance ${isBut(account.balance, right)}. ${why}`, right, show(account.balance));
    }
    for (const [method, amount] of [["deposit", 0], ["deposit", -5], ["withdraw", 1000], ["withdraw", 0], ["withdraw", -1]]) {
      let error, threw = false;
      try {
        account[method](amount);
      } catch (e) {
        [error, threw] = [e, true];
      }
      const what = !threw ? "nothing" : thrownKind(error);
      if (!(error instanceof RangeError)) return fail(task, `${method}(${amount}) should throw a RangeError, ${threw ? `not ${what}` : "but it threw nothing"}. ${slip}`, "throws a RangeError", `throws ${what}`);
      if (account.balance !== 300) return fail(task, `${method}(${amount}) throws the right error, but too late: the balance is already ${show(account.balance)}. A refused amount must leave it at 300, so check before you change anything.`, 300, show(account.balance));
    }
    const second = new m.BankAccount("Ravi");
    if (second.balance !== 0) return fail(task, `a second account, new BankAccount("Ravi"), starts with a balance of ${show(second.balance)}, and it should be 0. The two accounts share one balance, because it does not belong to the object: keep it in this.#balance, as the file had it.`, 0, show(second.balance));
    try {
      account.balance = 1000000;
    } catch { /* refused: just as it should be */ }
    if (account.balance !== 300) return fail(task, "the line account.balance = 1000000, written outside the class, has changed the balance. Keep the balance in the private field #balance, with the getter that the file had, so that only deposit and withdraw can change it.", 300, show(account.balance));
    try {
      account.withdraw(300);
    } catch (e) {
      return fail(task, `with a balance of 300, withdraw(300) should work and leave 0, but it stopped with ${thrown(e, file)}. Only more than the balance is refused.`);
    }
    if (account.balance !== 0) return fail(task, `with a balance of 300, withdraw(300) should leave 0, but balance is ${show(account.balance)}.`, 0, show(account.balance));
    pass(task);
  } },
  total_area: { chapter: "11-classes", file: "15-classes/bank.js", run(task, m) {
    const { Rect, Circle } = m;
    for (const shape of ["Rect", "Circle"]) if (typeof m[shape] !== "function") return notExported(task, shape);
    const code = String(m.totalArea), circle = String(Circle).replace(/\/\/.*|\/\*[^]*?\*\//g, "");
    if (typeof new Circle(2).area !== "function") {
      const other = /^\s*(\w*area\w*)\s*\(/im.exec(circle)?.[1];
      return fail(task, `Circle has no area() method yet. ${/\bget +area\b/.test(circle) ? "With get in front, area is read like a property, and it cannot be called. Leave the word get out." : other && other !== "area" ? `It has ${other}, and the method has to have the same name as the one of Rect.` : "Write it inside class Circle, the way Rect has one."}`);
    }
    if (typeof m.totalArea !== "function") return notExported(task, "totalArea");
    class Square {
      constructor(side) {
        this.side = side;
      }

      area() {
        return this.side ** 2;
      }
    }
    const nan = () => (/Math\.(pi|Pi)\b/.test(circle) ? "Math.pi does not exist, so it is undefined. The name is Math.PI, in capitals."
      : /\barea\( *\w+ *\)/.test(circle) ? "area gets nothing in its brackets, so its parameter is undefined. The radius belongs to the circle itself: this.radius."
      : new Circle(1).area() === undefined ? "Circle's area() gives nothing back: does it have a return?"
      : /\.reduce\((?![^]*, *0 *\))/.test(code) ? "Without a second value, reduce starts with the first shape itself, and a shape is no number. Give it 0 to start with, behind the function."
      : /\.area\b(?! *\()/.test(code) ? "area without ( ) is the method itself, not its answer. Call it."
      : "NaN means that something undefined was added. The shapes have no property with the area: each one works it out in its method area().");
    const tip = (got) => (typeof got === "string" ? "toFixed gives back text. Math.round, times and divided by 100, keeps a number."
      : Number.isNaN(got) ? nan()
      : got === 0 ? leftOver(m.totalArea, got) || "totalArea still gives back the 0 of the file. Add up the area() of every shape."
      : /this\.radius *\^/.test(circle) ? "^ is not a power in JavaScript. The radius squared is this.radius ** 2, or the radius times itself."
      : [18.28, 18.85].includes(got) ? "pi times the radius times 2 is the way around the circle. The area is pi times the radius squared."
      : got === 9.42 ? "pi times the radius is not the area yet: the radius is squared, which means times itself."
      : got === 12.79 ? "The radius was halved. It is the way from the middle to the edge already, so square it just as it is."
      : got === 21.87 ? "Only the radius is squared, not pi." : got === 12 ? "Only the first shape was counted. Is the return inside the loop?"
      : [15, 15.1].includes(got) ? "That is rounded too much. For two decimals, multiply by 100 before Math.round and divide by 100 after it."
      : /\b3\.14/.test(circle) ? "3.14 is only the beginning of pi. Math.PI holds many more digits, and with them the second decimal comes out right."
      : got === 12.56 && /Math\.floor|Math\.trunc/.test(code) ? "Math.floor cuts off the rest. Math.round goes to the nearest one."
      : got === 12.56 ? "Each area was rounded on its own, and the small differences added up. Add first, and round the total once, at the end." : "");
    // Not through cases(): it copies the arguments, and a copied object loses its class and its methods.
    for (const [shapes, want, call] of [[[new Rect(3, 4), new Circle(1)], 15.14, "new Rect(3, 4), new Circle(1)"], [[new Circle(3)], 28.27, "new Circle(3)"],
      [Array.from({ length: 4 }, () => new Circle(1)), 12.57, "new Circle(1), new Circle(1), new Circle(1), new Circle(1)"], [[], 0, ""], [[new Square(2), new Rect(3, 4)], 16, "new Square(2), new Rect(3, 4)"]]) {
      const got = m.totalArea(shapes);
      const own = want === 16 ? "Square is a shape that only the check knows, with an area() of its own. totalArea does not have to know which shapes there are: it calls area() on every one of them." : "";
      if (!same(got, want)) return fail(task, `totalArea([${call}]) ${isBut(got, want, "gave")}. ${silentSlip(m.totalArea) || own || tip(got) || anyTip(got, want)}`, show(want), show(got));
    }
    pass(task);
  } },

  // Chapter 16
  fetch_all: { chapter: "12-async", file: "16-async/prices.js", async run(task, m) {
    if (typeof m.fetchAll !== "function") return notExported(task, "fetchAll");
    let running = 0, most = 0, asked = 0;
    const fetchPrice = (item) => {
      asked++;
      running++;
      most = Math.max(most, running);
      return new Promise((resolve) => setTimeout(() => {
        running--;
        resolve(item.length * 5);
      }, 150 - item.length * 10));
    };
    const items = ["cookie", "bun", "samosa", "poha"], want = [30, 15, 30, 20];
    const started = Date.now();
    const got = await m.fetchAll(items, fetchPrice);
    const took = Date.now() - started;
    if (Array.isArray(got) && got.some((p) => p instanceof Promise)) return fail(task, "fetchAll gave back an array of promises (receipts), not prices. Promise.all waits for all of them.", show(want), show(got));
    if (!same(got, want)) {
      const bySize = (list) => [...list].sort((x, y) => x - y);
      const tip = silentSlip(m.fetchAll) || (got === undefined && lostReturn(m.fetchAll))
        || (/Promise\.(race|any)\(/.test(String(m.fetchAll)) ? "Promise.race and Promise.any give back the first one that is ready. Promise.all waits for every one of them."
        : typeof got === "number" ? "That is one price. Call fetchPrice once for every item, not for the whole list."
        : !Array.isArray(got) ? anyTip(got, want) : same(bySize(got), bySize(want)) ? "The prices are right, but not in the order of the items. Promise.all keeps that order for you."
        : got.length < 4 && asked < 4 ? `There are 4 items, and only ${asked} of them were asked about. The list can have any length: go through all of it.`
        : got.length < 4 ? "It gave its answer before every price had arrived: wait for all of them." : "");
      return fail(task, `fetchAll(${show(items)}, fetchPrice) gave ${show(got)}, but it should be ${show(want)}. ${tip}`, box(want), box(got));
    }
    if (asked === 0) return fail(task, "fetchPrice was never called. That a price is 5 times the length of a name is only true for the stand-in in this file: ask fetchPrice for the price of every item.", "4 calls of fetchPrice", "none");
    if (most < 4) return fail(task, `the prices are right, but ${most === 1 ? "each fetch waited for the one before it" : `only ${most} fetches ran at once`} (${took} ms in all). Start them all, then wait for them together.`, "4 fetches at once", most === 1 ? "one after the other" : `${most} at once`);
    pass(task);
  } },
  retry: { chapter: "12-async", file: "16-async/prices.js", async run(task, m) {
    if (typeof m.retry !== "function") return notExported(task, "retry");
    const tries = (n) => many(n, "try", "tries");
    let calls = 0, got, error, threw = false;
    const flaky = async () => {
      calls++;
      if (calls < 3) throw new Error(`try ${calls} failed`);
      return "ok";
    };
    const story = "retry(task, 5), with a task that fails twice and then gives \"ok\",";
    try {
      got = await m.retry(flaky, 5);
    } catch (e) {
      if (calls === 3) return fail(task, `${story} threw ${show(e?.message ?? e)}, although the third try had worked. Give back its value at once: a try that works makes every failure before it unimportant.`, "\"ok\" on the third try", "an error after 3 tries");
      return fail(task, `${story} gave up after ${tries(calls)} with ${show(e?.message ?? e)}. ${calls === 1 ? "The first failure must not end it: try, catch the error, and go round again. Is there an await in front of the task inside the try? Without it, the failure comes after the try block is over." : "It must go on until a try works or all 5 are used."}`, "\"ok\" on the third try", `an error after ${tries(calls)}`);
    }
    if (got !== "ok" || calls !== 3) return fail(task, `${story} gave ${show(got)} after ${tries(calls)}; it should give "ok" on the third try. ${got === "ok" ? "Stop as soon as a try works." : got === undefined ? "Give back the value of the try that worked." : calls === 0 ? "task is a function, and it does its work only when it is called: its round brackets are missing." : ""}`, "\"ok\" after 3 tries", `${show(got)} after ${tries(calls)}`);
    calls = 0;
    try {
      got = await m.retry(async () => {
        calls++;
        throw new Error(`fail ${calls}`);
      }, 2);
    } catch (e) {
      [error, threw] = [e, true];
    }
    if (calls !== 2) return fail(task, `retry(task, 2) tried ${many(calls, "time")}; it should try exactly 2.`, "2 tries", tries(calls));
    if (!threw) return fail(task, `when every try fails, retry should throw, but it gave back ${show(got)}. Keep the last error in a variable and throw it after the loop.`, "throws the last error, \"fail 2\"", `gives back ${show(got)}`);
    if (/^\w+ is not defined$/.test(error?.message)) return fail(task, `when every try fails, retry should throw the last error, "fail 2", but it stopped with ${thrown(error, "16-async/prices.js")}. The error of a catch block exists only inside that block: keep it in a variable that is made above the loop.`, "throws \"fail 2\"", `throws ${show(error.message)}`);
    if (error === "fail 2") return fail(task, "when every try fails, retry should throw the last error itself. It threw only the text of its message, and a text has no name and no stack trace: keep the error, not error.message.", "throws the error \"fail 2\"", "throws the text \"fail 2\"");
    if (error?.message !== "fail 2") return fail(task, `when every try fails, retry should throw the last error, "fail 2", but it threw ${show(error?.message ?? error)}.`, "throws \"fail 2\"", `throws ${show(error?.message ?? error)}`);
    calls = 0;
    threw = false;
    try {
      got = await m.retry(async () => {
        calls++;
        return 0;
      }, 3);
    } catch (e) {
      [got, threw] = [e, true];
    }
    if (threw || got !== 0 || calls !== 1) return fail(task, `a task that gives 0 on its first try has worked, but retry(task, 3) called it ${many(calls, "time")} and ${threw ? "threw" : "gave back"} ${show(got)}. A value may be 0, false or empty text: a try has failed only when it throws an error.`, "gives back 0 after 1 try", `${threw ? "throws" : "gives back"} ${show(got)} after ${tries(calls)}`);
    pass(task);
  } },

  // Chapter 17
  read_playlist: { chapter: "files-and-cli", file: "17-files-and-cli/library.js", run(task, m) {
    const good = [{ title: "Alpha", seconds: 100 }, { title: "Gamma", seconds: 215 }];
    const code = String(m.readPlaylist);
    const first = (got) => (!Array.isArray(got) ? "" : got.length === 0 && !/split\([^)]*\\n/.test(code) ? "The file is one long text at first. Cut it into lines, at every \\n, and then cut each line at its comma."
      : got.length === 0 ? "" : got[0].title === "title" ? "The first line is the header, not a song: skip it."
      : typeof got[0].seconds === "string" ? "The seconds are text here. Number(...) makes them a number."
      : got.length > 2 ? "The file ends with a line break, so split gives one more, empty line after the last song. Skip empty lines."
      : got.length === 1 && got[0].title === "Gamma" ? "The first song is lost. Only one line has to go at the top, and that is the header."
      : got.length === 1 && got[0].title === "Alpha" ? "Only the first song is there. Does the return stand inside the loop? It ends the function at once." : "");
    const goesOn = (tip) => (got) => (Array.isArray(got) && got.length === 1 && /\bbreak\b/.test(code) ? "break ends the whole loop, so every song below this line is lost. continue leaves out this one line and goes on." : tip);
    const between = (row, tip, crash = tip) => ({ rows: ["Alpha,100", row, "Gamma,215"], tip: goesOn(tip), crash });
    const lastPiece = "The file ends with a line break, so the last piece is an empty text. It has no comma, so its second value is undefined, and undefined has no methods. ?? \"\" gives you an empty text to work with.";
    const windows = csvFile("windows.csv", "title,seconds\r", ["Alpha,100\r", "Gamma,215\r"]), open = csvFile("open.csv", "title,seconds", []);
    fs.writeFileSync(open, "title,seconds\nAlpha,100\nGamma,215");
    const list = [{ rows: ["Alpha,100", "Gamma,215"], tip: first, crash: lastPiece }, between("", "Skip blank lines."), between("Beta,abc", "abc is not a number of seconds: skip that row."),
      between(",90", "A row with no title is not a song: skip it."), between("Delta,-5", "A song cannot last -5 seconds, and a whole number is written with digits only: skip that row."),
      between("Zeta,", "The row Zeta has no seconds, but Number(\"\") is 0, so it slipped through. Ask for at least one digit."), between("Eta,12.5", "12.5 is not a whole number: skip that row."),
      between("Theta", "The row Theta has no seconds at all: skip it.", "The row Theta has no comma, so its seconds are undefined, and undefined has no methods. ?? \"\" gives you an empty text to work with.")];
    const zero = ["Alpha,100", "Iota,0", "Gamma,215"], more = new Set();
    if (!cases(task, m, "readPlaylist", [...list.map(({ rows, tip, crash }, i) => [[csvFile(`mix${i + 1}.csv`, "title,seconds", rows)], good, tip, onRows("readPlaylist", rows), crash]),
      [[csvFile("zero.csv", "title,seconds", zero)], [good[0], { title: "Iota", seconds: 0 }, good[1]], "0 is a whole number too, so the row Iota stays. Questions such as !n and n > 0 send it away.", onRows("readPlaylist", zero)],
      [[windows], good, "On Windows, every line ends with one more invisible sign, \\r, and it stands right behind the seconds. trim() takes it off.", "readPlaylist, on a file from Windows with two songs, Alpha (100) and Gamma (215),"],
      [[open], good, "This file ends right behind its last song, without a line break. Its last piece is a song, so do not cut it off: where the last piece is empty, it falls out by itself, because it has no title.", "readPlaylist, on a file that ends right behind its second song, with no new line there,"]], more)) return;
    let got;
    try {
      got = m.readPlaylist("missing.csv");
    } catch {
      return pass(task, more.size ? `One thing to tidy up: your songs also hold ${[...more].map(name).join(" and ")}. The task asks for title and seconds.` : "");
    }
    fail(task, `a missing file should throw, but readPlaylist("missing.csv") gave ${show(got)}. readFileSync throws for you: do not catch its error inside readPlaylist.`, "throws an error (ENOENT)", `gives back ${show(got)}`);
  } },
  playlist_cli: { chapter: "files-and-cli", run(task) {
    const cli = path.join(W, "17-files-and-cli", "cli.js");
    if (!fs.existsSync(cli)) return fail(task, "17-files-and-cli/cli.js is missing from your workspace.");
    const crashed = (r) => /\n\s+at /.test(r.err); // Node's own report of an error, with its "at" lines
    const firstLine = (r) => show(crashed(r) && /^node:|^\//.test(r.err) ? firstError(r.err) : r.err.trim().split("\n")[0]);
    const source = fs.readFileSync(cli, "utf8");
    // The longest song in the middle and a total with seconds below ten, so that "the last song" and "5:5" are found out.
    const mix = csvFile("mix.csv", "title,seconds", ["Alpha,60", "Gamma,215", "Beta,30"]);
    const empty = csvFile("empty.csv", "title,seconds", []);
    let left = "";
    for (const [file, what, want] of [[mix, "a playlist of Alpha (60 s), Gamma (215 s) and Beta (30 s)", "3 songs, 5:05 in all\nLongest: Gamma"], [empty, "a playlist with no songs, only the header", "0 songs, 0:00 in all"]]) {
      const r = node([cli, file]);
      if (r.slow) return fail(task, `for ${what}, node cli.js did not finish. Is there a loop that never ends?`);
      if (r.code === 0 && seen(r.out) === want) {
        left ||= unseen(r.out);
        continue;
      }
      const noise = ownNoise("17-files-and-cli/library.js");
      if (noise) return fail(task, `cli.js loads library.js first, and ${noise}`);
      if (r.code !== 0 && !crashed(r) && seen(r.out) === want) return fail(task, `for ${what}, node cli.js printed the right lines, but then it ended with exit code ${r.code}, and only 0 means success. The other codes are for a missing file and for no file name.`, "exit code 0", `exit code ${r.code}`);
      if (r.code !== 0) return fail(task, `for ${what}, node cli.js stopped with exit code ${r.code}: ${(firstError(r.err) || "no message").replace(/\.$/, "")}${lineIn("cli.js", r.err)}.${crashed(r) ? (file === empty ? " With no songs there is no longest one: look for it only when there are songs." : "")
        : /file not found/i.test(r.err) ? " The file is there, so your program opened another one. Read the file whose name the user typed: process.argv[2]."
        : " A file name was typed. The first word of the user is process.argv[2]."}`);
      if (r.out.trim() === "") return fail(task, `for ${what}, node cli.js printed nothing yet. The answer goes to console.log.`, want, "(nothing)");
      let read = 0;
      try {
        read = require(path.join(W, "17-files-and-cli", "library.js")).readPlaylist(file).length;
      } catch {
        // then the first task is not done yet
      }
      const tip = r.out.includes("${") ? "The ${...} came out as it is: only backticks (`) fill it in, ordinary quotes do not."
        : file === empty ? "With no songs there is no longest one, so there is no second line."
        : r.out.startsWith("3 songs, 5:5 ") ? "5 minutes and 5 seconds is written 5:05: padStart (chapters 7 and 13) puts the zero in front."
        : /^\d+ songs/.test(r.out) && !r.out.startsWith("3 songs") ? (read !== 3 ? "The number of songs comes from readPlaylist in library.js: make that task pass first."
          : /argv\[1\]/.test(source) ? "process.argv[1] is the path of your own program. The first word of the user is process.argv[2]." : "readPlaylist does find 3 songs in this file. Give it the name that the user typed, and count what it gives back.")
        : /^3 songs, 5\.\d/.test(r.out) ? "Only whole minutes stand in front of the colon: Math.floor cuts off what is behind the point."
        : r.out.startsWith("3 songs, 305 ") ? "305 is the whole length in seconds. Make minutes and seconds of it."
        : r.out.startsWith("3 songs, 1003") ? "+ joined the seconds as texts. Start the total at the number 0, without quotes."
        : r.out.includes("[object Object]") ? "That is the whole song, an object. The line wants its title."
        : /Longest: Beta$/m.test(r.out) ? "Beta is the shortest of the three: turn the comparison round."
        : /Longest: Alpha$/m.test(r.out) ? "Gamma lasts 215 seconds, more than the other two. Compare the seconds of all the songs." : "";
      return fail(task, `for ${what}, ${lineDifference(r.out, want)} ${tip}`, want, r.out.replace(/\n$/, ""));
    }
    const none = node([cli]);
    const toLog = " console.log writes to the normal output. console.error writes to standard error, and there it has to be.";
    if (none.code !== 2 || none.err.trim() === "") {
      const why = crashed(none) && /exitCode/.test(source) ? " After the usage line your program goes on, without a file, and crashes. process.exitCode only notes the number: a return, or process.exit(2), ends the work there."
        : crashed(none) ? " Without a name, process.argv[2] is undefined. Ask about that before you read any file." : none.err.trim() === "" && none.out.trim() ? toLog : "";
      return fail(task, `with no file name, print a usage line with console.error and exit with code 2; got exit code ${none.code} and ${firstLine(none)}.${why}`, "exit code 2, and a usage line from console.error", `exit code ${none.code}, and ${firstLine(none)} from console.error`);
    }
    const gone = node([cli, "nope.csv"]);
    if (gone.code !== 1 || !gone.err.includes("File not found: nope.csv")) {
      const why = crashed(gone) ? " That is Node's own report of the error. Catch it, and print one friendly line in its place." : gone.out.includes("File not found: nope.csv") && gone.err.trim() === "" ? toLog
        : /[$][{]/.test(gone.err) ? " The ${...} came out as it is: only backticks (`) fill it in." : "";
      return fail(task, `for a missing file, console.error should say "File not found: nope.csv" and the exit code be 1; got exit code ${gone.code} and ${firstLine(gone)}.${why}`, "exit code 1, and \"File not found: nope.csv\" from console.error", `exit code ${gone.code}, and ${firstLine(gone)} from console.error`);
    }
    if (crashed(gone)) return fail(task, "for a missing file, show only the friendly message, not Node's own error with its \"at\" lines: catch the error whose code is \"ENOENT\".");
    if (/file not found/i.test(gone.out)) return fail(task, "for a missing file, the line comes from console.error, as it should, and a second time from console.log. Whoever saves the normal output with > out.txt would find it in there. Print it once, with console.error.", "nothing on the normal output", show(gone.out.trim().split("\n")[0]));
    fs.mkdirSync("songs");
    const wrong = node([cli, "songs"]);
    if (wrong.code === 0 || /file not found/i.test(wrong.err + wrong.out)) return fail(task, `with a folder in place of a file, node cli.js ${wrong.code === 0 ? "ends with exit code 0, as if all were well" : "says \"File not found\", but the folder is there"}. That error has another code, EISDIR. Say "File not found" only when error.code is "ENOENT", and throw every other error again.`);
    pass(task, left);
  } },

  // Chapter 18
  fix_skip: { chapter: "testing", file: "18-testing/skip.js", run(task, m) {
    const code = String(m.nextIndex);
    const on = (text) => (got) => (got === undefined ? "" : typeof got === "string" ? "That is a text, and a position is a number. Quotes and a template literal make a text of it."
      : /return +index *% *\w+ *;/.test(code) ? "index is the song that plays now. The next one is index + 1, and that is the number to bring back to 0." : text);
    const wrap = (count) => on(`After the last song comes position 0 again. ${/\+ *1 *%/.test(code) ? "% is worked out before +: put round brackets around the sum."
      : count !== 3 && /% *3\b|=== *2\b/.test(code) ? "Your code knows only playlists of three songs. How many there are, count says."
      : `Positions start at 0, so with ${many(count, "song")} the last one stands at ${count - 1}, one less than the count.`}`);
    if (cases(task, m, "nextIndex", [[[0, 3], 1, on("With 3 songs, Skip goes from position 0 to position 1.")], [[1, 3], 2, on("With 3 songs, position 2 is the last one: Skip still goes there.")], [[2, 3], 0, wrap(3)], [[4, 5], 0, wrap(5)], [[2, 5], 3, on("With 5 songs, position 2 is not the last one.")], [[0, 1], 0, wrap(1)]])) pass(task);
  } },
  test_duration: { chapter: "testing", run(task) {
    const test = path.join(W, "18-testing", "duration.test.js");
    if (!fs.existsSync(test)) return fail(task, "18-testing/duration.test.js is missing. Your tests for formatDuration go there.");
    const runWith = (variant) => {
      const dir = fs.mkdtempSync(path.join(os.tmpdir(), `check-${variant}-`));
      fs.copyFileSync(path.join(__dirname, "testing", variant, "duration.js"), path.join(dir, "duration.js"));
      fs.copyFileSync(test, path.join(dir, "duration.test.js"));
      const r = node(["--test", "--test-reporter=spec", "duration.test.js"], dir);
      return { ...r, out: r.out + r.err };
    };
    const good = runWith("good");
    if (good.slow) return fail(task, "your tests did not finish. Is there a loop that never ends?");
    if (good.code !== 0) {
      console.log(good.out);
      const find = (pattern) => pattern.exec(good.out)?.[1];
      const syntax = find(/^\s*(SyntaxError.*)$/m);
      if (syntax) return fail(task, `duration.test.js cannot run yet: ${syntax}${lineIn("duration.test.js", good.out)}. ${`${grammarTip(syntax.replace("SyntaxError: ", ""))} `.trimStart()}Run node --test in the terminal to see it.`);
      // An error in a line outside every test: Node names that line, Object.<anonymous>, or says that the error came from something left running.
      const stopped = good.out.match(/^\w*Error\b.*\n(?: +at .*\n)+/gm)?.find((s) => /at Object\.<anonymous> \(.*\/duration\.test\.js:/.test(s));
      const [, errorName, message] = /^(\w+)(?: \[.*?\])?: (.*)/.exec(stopped ?? "") ?? [];
      if (stopped) return fail(task, ownFault("18-testing/duration.test.js", Object.assign(new Error(message), { name: errorName, stack: stopped })));
      const left = find(/This activity created the error "(.*?)" which/);
      if (left) return fail(task, `duration.test.js leaves an error that nobody catches: ${left}. It comes from a line outside your tests: fix or remove it.`);
      // The report of the first failing test: its name, then its error, "RangeError [Error]: seconds cannot be negative: -1".
      const [, title, error] = /^test at .*\n✖ (.+?) \([\d.]+ms\)\n\s*(.*)$/m.exec(good.out) ?? [];
      const is = find(/^\s*actual: (.+?),?$/m), wanted = find(/^\s*expected: (.+?),?$/m);
      const why = !error ? "fails." : error.startsWith("RangeError") ? `stops with ${error.replace(" [Error]", "")}. That error is right, but nothing catches it: hand assert.throws an arrow function, so that it makes the call itself.`
        : /formatDuration is not defined/.test(error) ? "stops with ReferenceError: formatDuration is not defined. The line at the top that brings it in from ./duration.js, with require, is gone."
        : !error.startsWith("AssertionError") ? `stops with ${error.replace(" [Error]", "")}.`
        : is && wanted ? `expects ${wanted}, but the correct code gives ${is}. Work that answer out from the rules again.` : "expects something else than the correct code does. Work it out from the rules again.";
      return fail(task, `your tests fail on the correct formatDuration: ${title ? `"${title}"` : "one of them"} ${why}`);
    }
    // A test that only calls the function, or compares with === alone, can never fail. (A loop or a helper may hold the assert, so this is a question.)
    const source = fs.readFileSync(test, "utf8").replace(/\/\/.*/g, ""), tests = source.split(/^ *(?:test|it)\(/m).slice(1);
    const weak = !/\b(test|it)\w*[.(]/.test(source.replace(/require\([^)]*\)/g, "")) ? "There is no test in the file any more. Each one begins with test, its name and a small function."
      : /function formatDuration\b|\b(const|let|var) formatDuration *=(?! *require)/.test(source) ? "The file has a formatDuration of its own, so your tests look at that one, and never at the one in duration.js. Take it out, and bring the real one in with require."
      : /\b(test|it|describe)\.(skip|todo)\b/.test(source) ? "skip and todo leave a test out: it is counted, and it never runs."
      : /assert(\.ok)?\( *formatDuration\([^)]*\) *, *["'`]/.test(source) ? "The second value of assert.ok is only a note for the report, and nobody compares it. assert.equal compares two values."
      : /notEqual|notStrictEqual/.test(source) ? "assert.notEqual only says what the answer is not, and a wrong answer can be many things. Name the right one, with assert.equal."
      : /assert\.\w*[eE]qual\( *(formatDuration\([^)]*\)) *, *\1/.test(source) ? "One of your tests compares the answer with itself. The second value is the answer that you worked out by hand."
      : /typeof formatDuration\(/.test(source) ? "One of your tests asks only for the type of the answer. Compare the answer itself."
      : /\btry *\{[^}]*\bassert\b/.test(source) ? "In one of your tests, catch takes the error of the assert away, and then the test passes whatever happens. Leave the try out."
      : tests.some((x) => !/assert|throw|expect/.test(x)) ? "Does every test have an assert in it? A test without one can never fail." : "";
    const missed = (text) => fail(task, `your tests all pass even when ${text}${weak ? ` ${weak}` : ""}`);
    if (runWith("nopad").code === 0) return missed("formatDuration forgets the leading zero (245 seconds shown as 4:5). Test a song whose seconds are below ten.");
    if (runWith("nohours").code === 0) return missed("hours only start at two hours (3600 seconds shown as 0:00). Test exactly one hour.");
    if (runWith("negative").code === 0) return missed(`formatDuration quietly gives 0:00 for -1 instead of refusing it. Test that a negative number throws, with assert.throws.${/\bcatch\b/.test(source) ? " Where nothing is thrown, a catch never runs, and the assert inside it is never asked." : ""}`);
    pass(task);
  } },

  // Chapter 19. The three columns are a date, a category and a number, whatever the file is about.
  read_totals: { chapter: "13-capstone", file: "19-capstone/report.js", run(task, m) {
    const day = "2026-03-0", code = String(m.readTotals);
    const first = (got) => (got instanceof Map ? "The task wants a plain object. Object.fromEntries(...) makes one of a Map."
      : Array.isArray(got) ? "That is a list of pairs. The task wants the object itself, with a total for every category."
      : !isObject(got) ? "" : typeof got.category === "number" && !Number.isNaN(got.category) ? "With a dot, totals.category always means the property with the name category. To use the name that a variable holds, write square brackets."
      : has(got, "category") ? "The first line is the header: skip it."
      : Object.keys(got).length === 0 ? (/\.split\(/.test(code) ? "No row was kept. The columns are the date, the category and the minutes, in this order." : "")
      : Object.keys(got)[0].startsWith("2026") ? "The first column is the date. The category is the second one."
      : typeof got.songs === "string" ? (Number(got.songs) === 60 ? "toFixed makes a text of the number. Number(...) around it turns that back into one." : "+ joined the texts. Turn the minutes into a number before you add them.")
      : got.songs === 4020 ? "+ joined the texts 40 and 20. Turn the minutes into a number before you add them."
      : Number.isNaN(got.songs) ? "NaN comes from undefined + a number: a category that appears for the first time has no total yet. Start it at 0."
      : got.songs === 2 ? "Those are the numbers of rows. Add up the minutes in them."
      : got.songs === 20 ? "The 40 minutes of the first songs row are not in it. Does each row take the place of the total so far, or was the first row skipped together with the header?"
      : got.songs === 40 ? "Only the first row was read. Does the return stand inside the loop? It ends the function at once."
      : got.radio === 12 ? "parseInt cuts off what stands behind the point. Number(...) keeps it."
      : got.radio === 13 ? "Two decimals, and not a whole number: times 100, Math.round, divided by 100."
      : got.songs === 60 && !has(got, "radio") ? "12.5 is a number too. Minutes can have decimals, so a pattern for digits alone refuses good rows." : "");
    const bad = (tip) => (got) => (got?.songs === 40 ? "The reading stopped at the bad row, and the 20 minutes below it are lost. Leave out that one row and go on: continue does that, and break does not." : tip);
    const list = [
      [[`${day}1,songs,40`, `${day}1,radio,12.5`, `${day}2,songs,20`], { songs: 60, radio: 12.5 }, first],
      [[`${day}1,songs,40`, "", `${day}2,songs,20`], { songs: 60 }, bad("Skip blank lines.")],
      [[`${day}1,songs,40`, `${day}2,songs,unknown`, `${day}3,songs,20`], { songs: 60 }, bad("\"unknown\" is not a number: skip that row.")],
      [[`${day}1,songs,40`, `${day}2,songs,20 min`], { songs: 40 }, "\"20 min\" is not a number, although it starts with one: skip that row. parseFloat stops reading at the first sign it cannot use; Number(...) looks at the whole text."],
      [[`${day}1,songs,40`, `${day}2,,30`], { songs: 40 }, "A row with no category cannot be counted: skip it."],
      [[`${day}1,songs,40`, `${day}2,radio,`], { songs: 40 }, "The radio row has no minutes, but Number(\"\") is 0, so it slipped through. Empty text is not a number: skip that row."],
      [[`${day}1,songs,40`, `${day}2,radio`, `${day}3`, `${day}4,songs,20`], { songs: 60 }, bad("Two lines are cut short here, one behind the category and one behind the date. What is missing is undefined: such rows are skipped too."), "In a line that is cut short there is no third value. It is undefined, and undefined has no methods: ?? \"\" gives you an empty text to work with."],
      [[`${day}1,songs,38.9`, `${day}2,songs,32.8`, `${day}3,radio,12.25`, `${day}4,radio,3.1`], { songs: 71.7, radio: 15.35 }, (got) => (got?.songs === 71.7 ? "Round to two decimals, not to one: the 10 in the sum has to be 100." : "Sums of decimals can be a hair off in JavaScript, like 0.1 + 0.2 in chapter 3. Round each total to 2 decimals.")],
    ];
    if (cases(task, m, "readTotals", [...list.map(([rows, want, tip, crash], i) => [[csvFile(`march${i + 1}.csv`, "date,category,minutes", rows)], want, tip, onRows("readTotals", rows), crash]),
      [[noLastBreak(["date,category,minutes", `${day}1,songs,40`, `${day}2,songs,20`])], { songs: 60 }, LAST_PIECE, "readTotals, on a file that ends right behind its second row, with no new line there,"]])) pass(task);
  } },
  monthly_report: { chapter: "13-capstone", file: "19-capstone/report.js", run(task, m) {
    const day = "2026-03-0";
    const lines = (wrong, tip) => (got) => (isObject(got) && same(got.badLines, wrong) ? tip : "");
    const first = (got) => (!isObject(got) ? "" : typeof got.total === "string" ? "toFixed makes a text of the number. Number(...) around it turns that back into one."
      : got.count === 4 ? "Those are all the lines that split makes. Count the good rows." : same(got.badLines, [1]) ? "The header is no data at all, so it is no bad line either: skip it."
      : typeof got.badLines === "number" ? "badLines is a list with the line numbers. Without bad rows it is empty: []." : Array.isArray(got.perCategory) ? "perCategory is an object: each category with its minutes." : "");
    const two = (got) => (!isObject(got) ? "" : got.total === 90 && Array.isArray(got.badLines) && !got.badLines.includes(3) ? "Line 3 has no category, so it is a bad row, and its 30 minutes do not count."
      : Number.isNaN(got.total) || got.total === 90 ? "A bad row was added as well. When its line number is noted, the work for that line is over: continue in a loop, or return in forEach, goes on with the next one."
      : same(got.badLines, [2, 3]) ? "The header is line 1 of the file, so the first row under it is line 2."
      : same(got.badLines, [4, 5]) ? "The index of a line starts at 0 and its number at 1: that makes 1 more, not 2."
      : got.average === 15 ? "The bad rows do not count: divide the total by the number of good rows."
      : got.total === 40 ? "The reading stopped at the first bad row. Note its line number, and go on with the next line."
      : Array.isArray(got.badLines) && got.badLines.some((x) => typeof x !== "number") ? "badLines holds the numbers of the lines, as numbers, so that somebody can find them in the file." : "");
    const list = [
      [[`${day}1,songs,40`, `${day}2,radio,20`], { total: 60, count: 2, average: 30, perCategory: { songs: 40, radio: 20 }, badLines: [] }, first],
      [[`${day}1,songs,40`, `${day}2,,30`, `${day}3,radio,unknown`, `${day}4,radio,20`], { total: 60, count: 2, average: 30, perCategory: { songs: 40, radio: 20 }, badLines: [3, 4] }, two],
      [[`${day}1,songs,40`, "", `${day}2,songs,unknown`], { total: 40, count: 1, average: 40, perCategory: { songs: 40 }, badLines: [4] },
        (got) => lines([3], "The blank line has a number too, so the bad row is line 4 of the file: number the lines before you leave any out.")(got) || lines([3, 4], "A blank line is skipped, but it is not a bad line.")(got)],
      [[`${day}1,songs,40`, `${day}2,radio,`], { total: 40, count: 1, average: 40, perCategory: { songs: 40 }, badLines: [3] }, "A row with no minutes is a bad line too, even though Number(\"\") gives 0 (chapter 14)."],
      [[`${day}1,songs,40`, `${day}2,songs,20 min`], { total: 40, count: 1, average: 40, perCategory: { songs: 40 }, badLines: [3] }, "\"20 min\" is not a number, although it starts with one. parseFloat stops reading at the first sign it cannot use; Number(...) looks at the whole text."],
      [[`${day}1,songs,40`, `${day}2,,`, `${day}3,radio`, `${day}4`], { total: 40, count: 1, average: 40, perCategory: { songs: 40 }, badLines: [3, 4, 5] },
        (got) => (Array.isArray(got?.badLines) && new Set(got.badLines).size < got.badLines.length ? "Line 3 has no category and no minutes, and still it is one bad row: note its number once." : "Lines 3, 4 and 5 all miss their minutes: line 3 has only its commas, and the other two are cut short. All three are bad lines."), "In a line that is cut short there is no third value. It is undefined, and undefined has no methods: ?? \"\" gives you an empty text to work with."],
      [[], { total: 0, count: 0, average: 0, perCategory: {}, badLines: [] }, (got) => (isObject(got) && Number.isNaN(got.average) ? "0 divided by 0 is NaN: with no good rows, the average is 0." : "With no good rows, the average is the number 0.")],
      [[`${day}1,songs,38.9`, `${day}2,songs,32.8`, `${day}3,radio,40.6`], { total: 112.3, count: 3, average: 37.43, perCategory: { songs: 71.7, radio: 40.6 }, badLines: [] }, "Every number of minutes in the report is rounded to 2 decimals: the total, the average and each category."],
    ];
    if (cases(task, m, "monthlyReport", [...list.map(([rows, want, tip, crash], i) => [[csvFile(`march${i + 1}.csv`, "date,category,minutes", rows)], want, tip, onRows("monthlyReport", rows), crash]),
      [[noLastBreak(["date,category,minutes", `${day}1,songs,40`, `${day}2,radio,20`])], { total: 60, count: 2, average: 30, perCategory: { songs: 40, radio: 20 }, badLines: [] }, LAST_PIECE, "monthlyReport, on a file that ends right behind its second row, with no new line there,"]])) pass(task);
  } },
};

// ---------- running them ----------

const startedBy = new AsyncLocalStorage(); // "file": a line of the learner's file itself; "check": a call of this check
const byCheck = (e) => String(e?.stack).split("\n").find((l) => /^ *at /.test(l))?.includes(__filename); // an error this check threw on purpose

/** node check.js <task id>: checks this one task. */
async function checkOne(task) {
  const { file, run } = TASKS[task];
  const short = file ? path.basename(file) : "your code";
  const { exit } = process;
  const loose = []; // errors that nobody caught: [{ e, by }]
  let result;
  send = (r) => { result = r; };

  /** Prints the result, unless an error that nobody caught says more, and ends, whatever the file left running. */
  const end = () => {
    const bug = file && loose.find(({ e, by }) => by === "check" && !byCheck(e));
    const left = file && loose.find(({ by }) => by === "file");
    if (bug) fail(task, `${short} stopped with ${thrown(bug.e, file)}, and nothing caught that error. ${errorTip(bug.e, file)}`);
    else if (left && (!result || result.passed)) fail(task, ownFault(file, left.e, true));
    else if (!result) fail(task, `${short} never gives an answer: it waits for a promise that is never settled. Does every new Promise call its resolve or reject?`);
    print(result);
    exit(0);
  };
  Error.stackTraceLimit = 50;
  for (const event of ["unhandledRejection", "uncaughtException"]) process.on(event, (e) => loose.push({ e, by: startedBy.getStore() }));
  process.on("beforeExit", end);
  process.exit = () => {
    const at = file && linesIn(file, new Error())[0];
    fail(task, `${short} calls process.exit()${at ? ` in line ${at.line}` : ""}. That ends everything at once, and Check with it. Take it out of this file: a function gives back a value, or throws an error.`);
    end();
  };

  let mod;
  if (file) {
    const full = path.join(W, file);
    if (!fs.existsSync(full)) {
      fail(task, `${file} is missing from your workspace.`);
      return end();
    }
    process.chdir(path.dirname(full)); // so that a line of the file finds playlist.csv, as it does in the terminal
    try {
      mod = startedBy.run("file", () => require(full));
    } catch (e) {
      fail(task, ownFault(file, e));
      return end();
    }
    await new Promise(setImmediate); // a promise that the file left behind may have failed by now
  }
  try {
    await startedBy.run("check", () => run(task, mod, file));
  } catch (e) {
    fail(task, `${short} stopped with ${thrown(e, file)}. ${errorTip(e, file)}`);
  }
  await new Promise(setImmediate); // an error in something that was not awaited may come only now
  // A try at the bottom of the file may still be waiting for something: give it a second, so that both tasks say the same.
  const waiting = () => process.getActiveResourcesInfo().some((r) => r === "Timeout" || r.startsWith("FSReq"));
  for (let i = 0; i < 20 && result?.passed && !loose.length && waiting(); i++) await new Promise((r) => setTimeout(r, 50));
  end();
}

/** node check.js: every task of the chapter (or of all chapters), each in a process of its own. */
function checkAll() {
  const only = process.env.LABBOX_CHAPTER;
  for (const [task, { chapter, file }] of Object.entries(TASKS)) {
    if (only && only !== chapter) continue;
    const r = spawnSync(process.execPath, [__filename, task], { encoding: "utf8", timeout: SECONDS_PER_TASK * 1000, killSignal: "SIGKILL" });
    process.stderr.write(r.stderr ?? "");
    process.stdout.write((r.stdout ?? "").replace(/([^\n])(@@RESULT )/g, "$1\n$2")); // a learner's own print may lack its line break
    if (r.stdout?.includes(`@@RESULT {"task":"${task}"`)) continue;
    const short = file ? path.basename(file) : "your code";
    if (r.error?.code === "ETIMEDOUT") fail(task, `${short} did not finish within ${SECONDS_PER_TASK} seconds. Is there a loop that never ends? Something in the loop has to move it towards its end on every lap.`);
    else fail(task, `${short} ended before it gave an answer. The usual reason is a loop that never ends and fills up the memory. Run the file in the terminal and read what it says last.`);
  }
}

if (process.argv[2]) checkOne(process.argv[2]);
else checkAll();

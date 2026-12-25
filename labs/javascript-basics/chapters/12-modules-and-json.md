:::step{type=story title="How does a playlist survive closing the app?"}
Everything Mixtape knows lives in memory, and memory is wiped the moment the program ends. To keep a playlist, or to
send it to a friend's phone, it has to leave memory and travel: into a file, across the internet, into a database.
And there is a catch. Files and networks know nothing about JavaScript objects. What they carry easily is **text**. Your
beautiful objects cannot travel as they are.

The answer is a text format so simple that it took over the world: **JSON**. Many of the apps you use send and receive
it all day. And a second idea comes with it: once a program grows, its code is split into **modules**, one
file for each job.

:::mission
Write `savePlaylist`, which turns a playlist into JSON text, and `loadPlaylist`, which reads it back.
:::
:::

:::step{type=try title="A module, and the file that uses it" file="12-modules-and-json/library.js" line="2-10"}
Open `library.js`, in the folder `12-modules-and-json`. (This is chapter 13, and the folder says 12. That is no mistake:
chapter 12 was added to the course later, and the folders after it kept their names, so that nobody's files had to move.
From here on, a folder's number is one lower than its chapter's.)

`library.js` is a **module**: a file that shares some of what it has.

```js
function formatLength(seconds) {
  const m = Math.floor(seconds / 60);
  const s = String(seconds % 60).padStart(2, "0");
  return `${m}:${s}`;
}

const secret = "only this file can see me";

module.exports = { formatLength };
```

`module.exports` lists what other files may use. Now open `app.js`, the file that uses it, and run it:

```js
const library = require("./library.js");

console.log(library.formatLength(245));
console.log(library.formatLength(62));
console.log(library.secret);
console.log(Object.keys(library));
```

```bash run
cd /workspace/12-modules-and-json && node app.js
```

```text
4:05
1:02
undefined
[ 'formatLength' ]
```

`require` loaded the module and gave back exactly what it exported: an object with one function. `formatLength` works
(`padStart(2, "0")` turned 2 seconds into `02`). But `library.secret` is `undefined`: it was never exported, so no
other file can see it. That privacy is the whole point. Nearly every task file in this course ends with
`module.exports`, and that is how LabBox's checks reach your functions.

And now the promise from chapter 2: the other line in your task files. `if (require.main === module) { ... }` asks
"was this file started with `node`, or loaded by someone else's `require`?" `require.main` is the file Node was
started with; `module` is this file. When you type `node playlist.js`, they are the same, so the block runs and prints
the examples. When the Check button `require`s your file, they are different, so the block is skipped and nothing is
printed in the middle of the check.

That is also why your own tries belong **inside** this block. A line outside it runs every time the file is loaded, also
when Check loads it. If such a line stops with an error, the whole file stops there, and Check cannot get to your
functions.
:::

:::step{type=concept title="import and export: the newer way" file="12-modules-and-json/format.mjs" line="2-10"}
JavaScript has two ways to share code between files, because modules arrived late. `require` and `module.exports` came
with Node in 2009; this style is called **CommonJS**. In 2015 the language itself got modules, **ES modules**, with
the words `export` and `import`. Browsers and most new projects use them. Open `format.mjs`, the same module in the
newer style:

```js
export function formatLength(seconds) {
  const m = Math.floor(seconds / 60);
  const s = String(seconds % 60).padStart(2, "0");
  return `${m}:${s}`;
}

export const appName = "Mixtape";

const secret = "only this file can see me";
```

There is no list at the end. The word `export` stands in front of each thing that other files may use. Now open
`show.mjs`, which takes two of them:

```js
import { appName, formatLength } from "./format.mjs";

console.log(`${appName}: ${formatLength(245)}`);
```

```bash run
cd /workspace/12-modules-and-json && node show.mjs
```

```text
Mixtape: 4:05
```

The braces name what you want. `./` means "in the same folder as this file", and the file name is written in full,
ending included. That ending, **`.mjs`**, tells Node that a file uses `import` and `export`.

Now ask for something that was not exported. Change line 2 of `show.mjs` to `import { secret } from "./format.mjs";`
and run the file again. It stops at once (we left out the stack trace):

```text
import { secret } from "./format.mjs";
         ^^^^^^
SyntaxError: The requested module './format.mjs' does not provide an export named 'secret'
```

`require` quietly gave you `undefined` for a missing name. `import` checks every name before the first line of the
program runs, and says what is wrong. The two styles side by side:

| Style | Share | Use |
|---|---|---|
| CommonJS (Node, since 2009) | `module.exports = { f };` | `const { f } = require("./file.js");` |
| ES modules (the language, since 2015) | `export function f() {}` | `import { f } from "./file.mjs";` |

In the first row, the braces take `f` out of everything the other file shares: `const { f } = require("./file.js");`
is short for `const f = require("./file.js").f;`. After it you write `f()` instead of `library.f()`. The next chapters
use this short form often.

This course stays with `require`, because a great deal of existing Node code is written that way, and you will read
much of it. The idea is the same in both styles: a file says what it shares, and another file asks for it.

Node also comes with built-in modules, named with `node:` in front: `require("node:fs")` reads and writes files
(chapter 17), and `require("node:test")` runs tests (chapter 18).
:::

:::step{type=concept title="npm: code that others wrote" file="12-modules-and-json/npm-demo/length.mjs" line="2-4"}
Mixtape would like to say "4 minutes 5 seconds" in words. You could write that function yourself. But somebody has
done it already, and thought of hours, days and "1 minute" without an s. Code that is shared like this is called a
**package**. More than three million packages stand in one public place on the internet, the **npm registry**. The
program that fetches them is called **npm** as well, and it was installed together with Node.

Open `length.mjs`, in the folder `npm-demo`. It uses a package called `pretty-ms`:

```js
import prettyMilliseconds from "pretty-ms";

console.log(prettyMilliseconds(245 * 1000, { verbose: true }));
```

There is no `./` this time. A name without a path means a package, not a file of yours. (There are no braces either.
This package shares one main thing, its **default export**, and you give it a name of your own.) Run it:

```bash run
cd /workspace/12-modules-and-json/npm-demo && node length.mjs
```

```text
Error [ERR_MODULE_NOT_FOUND]: Cannot find package 'pretty-ms' imported from /workspace/12-modules-and-json/npm-demo/length.mjs
```

That is the line that counts. Node looked for the package, and it is not there yet. So install it. Your lab machine
can reach the npm registry, though nothing else on the internet. On your own computer you use exactly the same two
commands:

```bash run
cd /workspace/12-modules-and-json/npm-demo && npm init -y && npm install pretty-ms
```

The first command writes a file, `package.json`, and shows it to you. The second one fetches the package. It prints a
few lines, and this is the one to look for:

```text
added 1 package, and audited 2 packages in 1s
```

(Your number of seconds can differ. So can the version of the package, once a newer one is out: npm takes the newest.)
Now the program finds it:

```bash run
cd /workspace/12-modules-and-json/npm-demo && node length.mjs
```

```text
4 minutes 5 seconds
```

Look into the folder. npm made three things:

| New | What it is |
|---|---|
| `package.json` | a JSON file about your project: its name, its version, and under `dependencies` the packages it needs. Here that is `"pretty-ms": "^10.0.0"`: version 10.0.0, or a newer one that still starts with 10 |
| `node_modules` | the folder with the packages themselves. You never change anything in it |
| `package-lock.json` | the **lock file**: the exact version of everything that was installed |

When you give your project to somebody, leave `node_modules` out. They type `npm install` in the project's folder, and
npm reads `package.json` and the lock file and fetches the same packages again.

One rule before you install anything: everybody may put a package on npm, careless and dishonest people too. Look at
its page on npmjs.com first. Is the name spelled exactly right? Do many people use it? When was it last changed?
:::

:::step{type=try title="An object becomes text, and back" file="12-modules-and-json/json.js" line="2-11"}
Open `json.js` and run it:

```js
const playlist = { name: "Rainy day", songs: [{ title: "Monsoon Drive", seconds: 245 }], shuffle: false };

const text = JSON.stringify(playlist);
console.log(text);
console.log(typeof text, text.length);

const back = JSON.parse(text);
console.log(back.songs[0].title, back === playlist);
console.log(JSON.stringify({ when: new Date(0), skip: undefined, play: () => 1 }));
console.log(JSON.stringify(playlist, null, 2));
```

```bash run
cd /workspace/12-modules-and-json && node json.js
```

```text
{"name":"Rainy day","songs":[{"title":"Monsoon Drive","seconds":245}],"shuffle":false}
string 86
Monsoon Drive false
{"when":"1970-01-01T00:00:00.000Z"}
{
  "name": "Rainy day",
  "songs": [
    {
      "title": "Monsoon Drive",
      "seconds": 245
    }
  ],
  "shuffle": false
}
```

- `JSON.stringify(playlist)` turned the object into **text**: 86 characters that can go anywhere text can go.
- `JSON.parse(text)` built a **new** object from that text. Same data, but `back === playlist` is `false`: it is a
  different object, like a photocopy.
- Line four is a warning. A `Date` became text, and `skip` (undefined) and `play` (a function) **vanished**. JSON
  only knows text, numbers, true and false, null, arrays and plain objects. (`new Date(0)` is the moment JavaScript
  counts time from, midnight on 1 January 1970 in UTC, the world's reference time; the `Z` at the end stands for UTC.)
- `JSON.stringify(playlist, null, 2)` indents it with 2 spaces, for people to read.
:::

:::step{type=concept title="JSON's strict rules"}
JSON looks like JavaScript, but it is stricter:

```json
{ "name": "Rainy day", "count": 1, "songs": [ { "title": "Monsoon Drive" } ] }
```

- Every key in **double quotes**: `{ name: 1 }` is fine JavaScript, but not JSON.
- Text in double quotes only; no single quotes, no trailing commas, no comments.

Break a rule, and `JSON.parse` refuses with a SyntaxError:

```text
SyntaxError: Expected property name or '}' in JSON at position 1 (line 1 column 2)
```

That was `JSON.parse("{name: 1}")`: at position 1, JSON expected a quoted property name. A trailing comma,
`JSON.parse('{"a": 1,}')`, gives `SyntaxError: Expected double-quoted property name in JSON at position 8 (line 1
column 9)` (we tried both). Chapter 14 shows how to catch that error instead of crashing.
:::

:::step{type=example title="Worked example: one song, saved and read back"}
First the way out, from an object to text:

```js
function saveSong(title, seconds) {
  return JSON.stringify({ title, seconds, minutes: Math.floor(seconds / 60) });
}

saveSong("Neon Lanes", 198)   // '{"title":"Neon Lanes","seconds":198,"minutes":3}'
```

1. Build the object you want to save. `{ title, seconds }` is short for `{ title: title, seconds: seconds }`.
2. Add anything worked out, like `minutes`.
3. `JSON.stringify` it, and give back the **text**.

Then the way back. A file saved last year may lack something that newer files have, here the artist:

```js
function artistOf(text) {
  const song = JSON.parse(text);
  return song.artist ?? "unknown";
}

artistOf('{"title":"Neon Lanes","artist":"The Lanes"}')   // "The Lanes"
artistOf('{"title":"Old demo"}')                          // "unknown"
```

1. `JSON.parse` first: text has no `.artist`, only the object made from it can have one.
2. A property that is missing in the text is `undefined` in the object, and `??` (chapter 4) puts a fallback in its
   place.

The two tasks of this chapter go the same two ways, with a whole playlist.
:::

:::step{type=task task=save_playlist title="Your turn: save a playlist"}
Open `playlist.js` and make `savePlaylist(name, songs)` give back **JSON text** of an object with three properties:
`name`, `count` (how many songs there are) and `songs`.

`savePlaylist("Rainy day", [{ title: "Monsoon Drive", seconds: 245 }])` gives
`'{"name":"Rainy day","count":1,"songs":[{"title":"Monsoon Drive","seconds":245}]}'`.

```bash run
cd /workspace/12-modules-and-json && node playlist.js
```

Before you start, the first line is empty: the placeholder gives back `""`. When your function works, the JSON text
stands there. The second line, `[] []`, belongs to the next task. Then press **Check**.

The usual slips, each one tried on a lab machine:

- Building the object and forgetting `JSON.stringify`. The function then gives back an object, not text (`typeof` says
  `"object"`), and the check says it should give back text.
- `JSON.stringify(name, songs)`. It turns only **one** value into text, the first one, so you get `"Rainy day"` and nothing
  else. Put everything into one object first.

And `count` has to come from the songs you were given: the check tries a playlist of two songs and an empty one. It also
tries a name with quotes in it, `My "best" songs`. JSON written by hand breaks there; `JSON.stringify` takes care of it.
:::

:::step{type=task task=load_playlist title="Your turn: load it back"}
In `playlist.js`, make `loadPlaylist(text)` read JSON text and give back the **titles** of its songs, as an array.
Saved files can be old or incomplete: when the JSON has no `songs` at all, give back `[]`.

`loadPlaylist('{"name":"Quiet","songs":[]}')` gives `[]`, and `loadPlaylist('{"name":"Old"}')` gives `[]` too.

The way back of the worked example fits here. And turning every song into its title is a job you know from chapter 11.

```bash run
cd /workspace/12-modules-and-json && node playlist.js
```

The second line of the output reads the playlist you saved, and then an old one without songs. When it works, it is
`[ 'Monsoon Drive' ] []`. Then press **Check**. It also reads a playlist that is written over several lines, the way
`JSON.stringify(playlist, null, 2)` does it.

The usual slip: no fallback for the missing songs. With `'{"name":"Old"}'` the function then crashes with `TypeError:
Cannot read properties of undefined (reading 'map')` (we tried it): there is no `songs`, so there is nothing to `map`.
:::

:::step{type=predict title="Quick check (1 of 3)"}
:::question
`library.js` has a `const secret` that is not in `module.exports`. What does `require("./library.js").secret` give?
:::
- [ ] The text of `secret`
- [ ] A ReferenceError: `secret` is not defined
- [x] `undefined`
:::explain
`require` gives back an object with what the module exported. `secret` is not in it, and a missing property is
`undefined`, not an error. Everything a module does not export stays private to its file.
:::
:::

:::step{type=predict title="Quick check (2 of 3)"}
:::question
Which of these is valid JSON?
:::
- [ ] `{ name: "Asha" }`
- [x] `{ "name": "Asha" }`
- [ ] `{ 'name': 'Asha' }`
:::explain
JSON needs double quotes around every key and every piece of text.
:::
:::

:::step{type=predict title="Quick check (3 of 3)"}
:::question
You send a project that uses a package to a friend. What can you leave out?
:::
- [ ] `package.json`
- [ ] `package-lock.json`
- [x] `node_modules`
:::explain
Your friend runs `npm install`, and npm fetches the packages again. It needs `package.json` to know which ones, and
the lock file to get exactly the same versions.
:::
:::

:::step{type=deep-dive title="Go deeper: JSON everywhere, and a function that calls itself" file="12-modules-and-json/folders.js" line="10-16"}
**JSON everywhere.** Web APIs answer in JSON (you will ask one in chapter 16), settings files are JSON, and databases
like MongoDB store documents that look just like it. Douglas Crockford named and described JSON in the early 2000s,
taking the idea straight from JavaScript's own object syntax.

**Folders inside folders.** JSON likes to nest. A folder of playlists holds songs and more folders, and those hold
songs and folders again. How many songs are there in all? One loop is not enough, because nobody knows how deep it
goes. A function that **calls itself** can do it. Open `folders.js`:

```js
function countSongs(folder) {
  let count = folder.songs.length;
  for (const inner of folder.folders) {
    count = count + countSongs(inner);
  }
  return count;
}
```

```bash run
cd /workspace/12-modules-and-json && node folders.js
```

```text
4 songs
```

This is called **recursion**. Each call counts the songs of one folder, and leaves every folder inside it to a new
call. A folder with no folders in it makes no more calls: that is where it ends. Every recursion needs such an end. A
function that calls itself without one stops with `RangeError: Maximum call stack size exceeded` (we tried it),
because each waiting call takes a little memory.

**`import` in a plain .js file.** The line `"type": "module"` in `package.json` turns on `import` for all `.js` files
of a project. And since version 22.7 Node looks inside a plain `.js` file too: when it finds `import` or `export`
there, it treats the file as an ES module, without any setup (we tried it). Its documentation still advises you to say
it clearly in `package.json`.
:::

:::step{type=recap title="What you can do now"}
You can now:

- Split code into modules: share with `module.exports`, use with `require`, and keep the rest private.
- Do the same with `export` and `import` in `.mjs` files, and load Node's built-in `node:` modules.
- Fetch a package with `npm install`, and say what `package.json` and `node_modules` are for.
- Turn objects into JSON text with `JSON.stringify` and back with `JSON.parse`.
- Follow JSON's strict rules, and know what it cannot carry: functions, `undefined`, real dates.

:::photo{src="/lesson-images/javascript/js-12-sketch.webp" alt="Sketchnote: Modules and JSON. A module shares only what it puts in module.exports; JSON turns data into text that can go into a file or across a network. Flow: an object in memory, JSON.stringify(), JSON text, JSON.parse(), a new object. Remember: require() gives back only what was exported; JSON needs double quotes on every key and every text; functions and undefined vanish, a Date becomes text; bad JSON makes JSON.parse throw a SyntaxError." ai="true"}
One page of notes for this chapter.
:::

That is the end of Part 2. Mixtape's data has shape now: strings, arrays, objects, sets, and JSON to save them. Next,
Part 3: real programs, starting with errors you can catch.
:::

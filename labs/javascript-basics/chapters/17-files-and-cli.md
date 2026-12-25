:::step{type=story title="Can JavaScript live outside the browser?"}
For most of its first fourteen years, JavaScript lived inside web browsers. (Netscape also sold a web server that could
run JavaScript, in the 1990s, but that never became common.) Inside a browser it could not simply open the files on your
computer, or run as a tool in a terminal: browsers forbid that, for good reason, or any website could read your files.

Then, in 2009, a programmer called **Ryan Dahl** took Chrome's JavaScript engine, V8 (released with Chrome a year
earlier), out of the browser and wrapped it in a program that could read files, talk to networks and run on servers.
He called it **Node.js**, and it is the `node` you have typed in every chapter of this course.

:::photo{src="/lesson-images/javascript/ryan-dahl.webp" alt="Ryan Dahl, the creator of Node.js, standing at a lectern and speaking at a conference" credit="David Calhoun" license="CC BY 2.0" source="https://commons.wikimedia.org/wiki/File:Ryan_Dahl.jpg"}
Ryan Dahl, who created Node.js in 2009, speaking in 2010.
:::

Today Mixtape uses that power: it reads a real playlist file from disk, and becomes a **command-line tool** people can
run with their own file, like `git` or `node` itself.

:::mission
Write `readPlaylist`, which reads songs from a messy CSV file, and `cli.js`, a tool that prints a playlist's summary,
with friendly messages when something is missing.
:::
:::

:::step{type=try title="Read a whole file" file="17-files-and-cli/readme-demo.js" line="2-7"}
Open `playlist.csv` first: a header line, then one song per line. Then open `readme-demo.js`:

```js
const fs = require("node:fs");

const text = fs.readFileSync("playlist.csv", "utf8");
const lines = text.split("\n");
console.log(lines.length, "lines");
console.log(lines.slice(0, 3));
```

```bash run
cd /workspace/17-files-and-cli && node readme-demo.js
```

```text
9 lines
[ 'title,seconds', 'Monsoon Drive,245', 'Neon Lanes,198' ]
```

- `node:fs` is Node's built-in **file system** module (chapter 13 told you about the `node:` modules).
- `readFileSync(path, "utf8")` reads the whole file as text. "Sync" means it waits for the file before going on;
  `fs.promises.readFile` is the version you can `await`, as in chapter 16.
- `split("\n")` cuts it into lines (`\n` is the invisible "new line" character at the end of each line). A bare file
  name means "in the folder I am running in".

Why 9 lines, when the file has 8? The last line of the file ends with a new line too, so `split` finds one more,
empty, piece after it. Every text file that ends properly has this, and your reader will need to skip it.

A missing file throws: `Error: ENOENT: no such file or directory, open 'nope.csv'`. ENOENT is the operating system's
old code for "Error, NO ENTry". You will catch it in a moment.
:::

:::step{type=concept title="CSV: one record per line"}
`playlist.csv` is real, which means it is messy. Scroll through it, and you will find a blank line, a song whose
seconds say `abc`, and a row with no title at all:

```text
title,seconds
Monsoon Drive,245
Paper Boats,abc
,180
```

The header is not a song. A blank line is not a song. `abc` is not a number of seconds. A good reader skips them all,
quietly, and keeps the good rows.

`const [title, seconds] = line.split(",");` cuts a row into its two values in one line: destructuring, as in the tally
loop of chapter 10.

This works because no title in our file has a comma in it. In a file from a bank or a spreadsheet, a value may hold a
comma, and then it stands in quotes: `"Rain, Rain",200`. A plain `split(",")` cuts that row into **three** pieces (we
tried it), and the song is lost without a word. For such files, use a package that knows all the rules of CSV, such as
`csv-parse`, instead of `split`. You know how to get one: `npm install csv-parse` (chapter 13).

:::picture{name="file-lines" concept="CSV: one record per line"}
A file is a ribbon of lines: the header first, then one record on each line.
:::
:::

:::step{type=example title="Worked example: listeners per city"}
Mixtape gets another file: how many people listened in each city yesterday. It is just as messy. (Only to read; it is
not in your project.)

```text
city,listeners
Pune,1200

Nagpur,none
,75
Kochi,830
```

How many listeners were there in all, counting only the good rows?

```js
const digitsOnly = /^\d+$/;

function totalListeners(path) {
  const lines = fs.readFileSync(path, "utf8").split("\n");
  let total = 0;
  for (const line of lines.slice(1)) {
    const [city, listeners] = line.split(",");
    const text = (listeners ?? "").trim();
    if (!city || !digitsOnly.test(text)) {
      continue;
    }
    total = total + Number(text);
  }
  return total;
}
```

We ran it on this file: `2030`, which is 1200 + 830.

1. `lines.slice(1)` skips the header.
2. A blank line splits into `[""]`: `city` is empty, so `!city` is true, and `continue` (chapter 5) jumps
   straight to the next lap. A row with no city goes the same way.
3. On a line with no comma at all there is no second value: `listeners` is `undefined`, and `undefined` has no `trim`.
   `?? ""` (chapter 4) puts an empty text in its place.
4. `trim()` removes spaces around the number, and also an invisible sign (`\r`) that files written on Windows have at
   the end of every line.
5. `digitsOnly` is a regular expression (chapter 7), read sign by sign: `^` is the start of the text, `\d` is one
   digit, `+` means one or more of them, and `$` is the end. So nothing but digits fits. `digitsOnly.test(text)` gives
   `true` or `false`: `"830"` fits; `"none"`, `"-5"`, `"1.5"` and `""` do not.
:::

:::step{type=task task=read_playlist title="Your turn: read the playlist"}
Open `library.js` and make `readPlaylist(path)` give back an array of `{ title, seconds }` objects, with `seconds` as
a **number**. Skip the header, blank lines, rows with no title, and rows whose seconds are missing or not a whole
number (digits only: `0` is one, `-5` and `12.5` are not). Every other row is a song and stays. A missing file throws,
and `readFileSync` already does that for you.

On `playlist.csv`, it gives four songs: Monsoon Drive (245), Neon Lanes (198), Slow Sunday (312) and Night Train
(301).

```bash run
cd /workspace/17-files-and-cli && node library.js
```

Before you start it prints `[]`. Then press **Check**. The check uses small files of its own, each with one bad row in
the middle: seconds like `-5` or `12.5`, seconds that are missing, a row with no comma at all. Two more files hold only
good songs: one was written on Windows, with the invisible `\r` at the end of every line, and one ends right behind its
last song, with no new line after it.

The usual slip, tried against the real check: testing the seconds with `Number.isNaN(Number(seconds))`. That refuses
`abc`, but it lets `-5` through as a song of minus five seconds, and a row with empty seconds through as `0` (chapter
3). The "only digits" pattern of the worked example refuses all of them.
:::

:::step{type=concept title="A program people can run" file="17-files-and-cli/args.js" line="2-7"}
The words typed after `node file.js` arrive in **`process.argv`**. Open `args.js` and try it:

```bash run
cd /workspace/17-files-and-cli && node args.js playlist.csv --longest
```

```text
4 items
[ 'playlist.csv', '--longest' ]
```

`process.argv` has 4 items: the path of `node`, the path of your file, and then the words you typed. So the user's
first word is always `process.argv[2]`. Now run it with no words, and ask the terminal how it ended:

```bash run
cd /workspace/17-files-and-cli && node args.js; echo "exit $?"
```

```text
2 items
[]
Usage: node args.js <words>
exit 2
```

Two habits of every real command-line tool:

- **Problems go to `console.error`**, which writes to "standard error". Both show in the terminal, but when someone
  saves the normal output to a file (`> out.txt`), errors still reach their screen. (We tried `node args.js > out.txt`:
  the two normal lines went into the file, and the usage line stayed on the screen.)
- **The exit code** says how it went: 0 means success, anything else means failure. `process.exitCode = 2` (or
  `process.exit(2)`, which stops at once) sets it, and `$?` in the terminal shows it. Scripts read it.
:::

:::step{type=predict title="Guess first"}
:::question
You run `node cli.js june.csv --top 3`. What is `process.argv[3]`?
:::
- [ ] `"june.csv"`
- [x] `"--top"`
- [ ] `3`, as a number
:::explain
Items 0 and 1 are node and the file; `argv[2]` is `june.csv`, `argv[3]` is `--top`. Every item is text.
:::
:::

:::step{type=task task=playlist_cli title="Your turn: the playlist tool"}
Now Mixtape gets a tool that anybody can use, without opening one of your files. When `cli.js` is finished, it behaves
like this:

| What people type | What they see | Exit code |
|---|---|---|
| `node cli.js playlist.csv` | two lines: how many songs, and how long they are together. Then the longest one | 0 |
| a playlist without a single song | only the first line, `0 songs, 0:00 in all` | 0 |
| `node cli.js`, and no file name | one line that says how to use the tool | 2 |
| `node cli.js missing.csv`, and there is no such file | `File not found: missing.csv`, and no stack trace | 1 |
| the name of a folder | Node's own error. The folder is there, so "File not found" would be a lie | not 0 |

This is the first row of the table, to the letter:

```bash run
cd /workspace/17-files-and-cli && node cli.js playlist.csv; echo "exit $?"
```

```text
4 songs, 17:36 in all
Longest: Slow Sunday
exit 0
```

The seconds always have two digits: three minutes and five seconds are `3:05`. And what a tool says about a problem goes
to standard error, and only there. The two rows with a problem look like this in the terminal:

```bash run
cd /workspace/17-files-and-cli && node cli.js missing.csv; echo "exit $?"; node cli.js; echo "exit $?"
```

```text
File not found: missing.csv
exit 1
Usage: node cli.js <playlist.csv>
exit 2
```

(The line about the use may have other words in yours.) For the last row, type `node cli.js .`: the dot stands for the
folder that you are in.

Your `readPlaylist` is in `cli.js` already. Everything below it is for you to decide, also the order in which you build
it. One row of the table after the other is a good way to go. When all five are right, press **Check**. It brings
playlists of its own.
:::

:::step{type=concept title="Ask the user, and wait for the answer" file="17-files-and-cli/ask.js" line="11-36"}
Your tool gets its words once, when it starts. Other programs ask while they run: your name, a number, "are you
sure?". Node has a module for that, `node:readline/promises`. Open `ask.js`. These are the lines that ask:

```js
  const terminal = readline.createInterface({ input: process.stdin, output: process.stdout });
  try {
    const name = await terminal.question("What is your name? ");
    let minutes = await terminal.question(`Hello, ${name}! How many minutes do you have? `);
    while (!digitsOnly.test(minutes.trim())) {
      minutes = await terminal.question("Please type a whole number, like 10: ");
    }
```

- `createInterface` connects the program with the terminal. `process.stdin` ("standard input") is what somebody types,
  and `process.stdout` ("standard output") is what the program prints.
- `question(text)` prints the text and gives you a promise. Nobody knows how long a person thinks, so you `await` it.
  It is fulfilled when the user presses Enter.
- The answer is **always text**, `"10"` and not `10`, like the words in `process.argv`. And people type all kinds of
  things. So test the answer before you use it, here with the "only digits" pattern. How often will somebody get it
  wrong? Nobody knows, and that is what `while` is for (chapter 5): it asks again until the answer fits.

After that, the program plays songs from its list, as many as fit into the time. Run it, and give your own answers.
Try a wrong one as well:

```bash run
cd /workspace/17-files-and-cli && node ask.js
```

```text
What is your name? Riya
Hello, Riya! How many minutes do you have? ten
Please type a whole number, like 10: 10
Playing Monsoon Drive
Playing Neon Lanes
157 seconds left. Goodbye, Riya!
```

**Leaving in the middle.** Run it once more, and press **Ctrl + C** at a question. The promise is rejected, so `await`
throws an error, and its `name` is `AbortError`. The `catch` in `ask.js` looks for that name and says goodbye:

```text
What is your name?
You left with Ctrl+C. Goodbye!
```

Without this `catch`, the user gets a long stack trace instead (we tried it). Any other error goes on with
`throw error;`, as chapter 14 advised.

`terminal.close();` stands in `finally`, so that it runs in every case. Without it, the program stays open after its
last line and waits for more typing (we tried that too).

In a web page, a form does this job, or `prompt("What is your name?")`, which opens a small window. Node has no
`prompt`.
:::

:::step{type=predict title="Quick check (1 of 3)"}
:::question
Why do error messages go to `console.error`?
:::
- [x] They stay visible when the output goes to a file
- [ ] `console.error` also ends the program with an exit code
- [ ] `console.log` cannot print the text of an error object
:::explain
`>` sends only the normal output to the file, so errors written to standard error still reach the screen.
`console.error` does not end the program and sets no exit code: that is your job. And `console.log` can print any
text.
:::
:::

:::step{type=predict title="Quick check (2 of 3)"}
:::question
What does exit code 0 mean?
:::
- [ ] The program printed nothing
- [ ] An error
- [x] Success
:::explain
0 is success; any other number tells a script that something went wrong.
:::
:::

:::step{type=predict title="Quick check (3 of 3)"}
:::question
What does `error.code === "ENOENT"` tell you?
:::
- [ ] The file is empty
- [x] The file does not exist
- [ ] The path is a folder, not a file
:::explain
ENOENT is the operating system's code for "no such file or directory". A folder in place of a file gives `EISDIR`, and
an empty file is no error at all.
:::
:::

:::step{type=deep-dive title="Go deeper: big files, writing files and npx"}
**Big files.** `readFileSync` loads the whole file into memory. For huge files, `fs.createReadStream` with the
`node:readline` module reads one line at a time. You walk through them with `for await (const line of lines)`: a loop
that awaits the next item on every lap.

**Writing.** `fs.writeFileSync("summary.txt", text)` writes a file in one line; `fs.appendFileSync` adds to the end.

**A real command.** Add `#!/usr/bin/env node` as the first line and a `bin` entry in `package.json`, and your tool
installs as a command: `mixtape playlist.csv`. `npx` runs such tools without installing them first.
:::

:::step{type=recap title="What you can do now"}
You can now:

- Read a text file with `fs.readFileSync`, split it into lines, and handle a missing file (`ENOENT`).
- Parse a messy CSV: skip the header and bad rows, destructure each row, check numbers with a pattern.
- Read the user's words from `process.argv`, starting at index 2.
- Write a command-line tool: errors to `console.error`, and a meaningful exit code.
- Ask the user a question with `readline`, test the answer, and let them leave with Ctrl + C.

:::photo{src="/lesson-images/javascript/js-16-sketch.webp" alt="Sketchnote: Files and the command line. Node can read files and run as a tool in the terminal; a good tool keeps the good rows, explains problems and reports how it ended. Flow: read the file's text, split into lines, skip header and bad rows, build the records, print the summary. Remember: the user's words start at process.argv index 2; ENOENT means no such file or directory; problems go to console.error, not console.log; exit code 0 means success, any other means failure." ai="true"}
One page of notes for this chapter.
:::

Next, chapter 18: tests with `node:test`, so Mixtape can prove it works every time anything changes.
:::

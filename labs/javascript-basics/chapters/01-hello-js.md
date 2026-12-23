:::step{type=story title="What can ten days of work become?"}
In May 1995, a programmer at Netscape, the company behind the most popular web browser of the time, was given about
ten days to make a small language for web pages. Ten days. He wrote it, it shipped in the Netscape browser, and today
it runs on almost every website, on servers, in phone apps, and in the code editor of this course. That language is
**JavaScript**, and you are going to write it today.

Your project for this whole course is **Mixtape**, a small playlist app: songs, their lengths, playlists read from
files, and at the end a report on a month of listening. Today Mixtape says its very first words.

:::mission
Make Mixtape introduce itself, then fix a program with two mistakes so that it runs.
:::
:::

:::step{type=history title="The story of JavaScript"}
This is **Brendan Eich**, who wrote the first version of JavaScript in ten days at Netscape.

:::photo{src="/lesson-images/javascript/brendan-eich.webp" alt="Brendan Eich, the creator of JavaScript: a smiling man with short grey hair and glasses, in a dark jacket and white shirt" credit="Darcy Padilla" license="CC BY-SA 3.0" source="https://commons.wikimedia.org/wiki/File:Brendan_Eich_Mozilla_Foundation_official_photo.jpg"}
Brendan Eich, creator of JavaScript.
:::

Before JavaScript, a web page was a printed sheet: text and pictures, nothing more. Even a form with a missing field
had to travel to the server (the computer that sends you the page) and back before you learned you had made a mistake.
JavaScript let the page itself react, straight away. It first shipped in this browser, **Netscape Navigator 2**, in
1995:

:::photo{src="/lesson-images/javascript/netscape-navigator-2.webp" alt="The about page of Netscape Navigator version 2.02 on Windows, with the big N logo and the toolbar buttons Back, Forward, Home, Reload, Images, Open, Print, Find and Stop" credit="Indolering" license="CC0" source="https://commons.wikimedia.org/wiki/File:Netscape_Navigator_2_Screenshot.png"}
Netscape Navigator 2: the first browser that ran JavaScript.
:::

:::timeline
- **1995** In May, Brendan Eich writes the first version in about ten days at Netscape; in December it is named
  JavaScript.
- **1997** The first ECMAScript standard: the official name of the language's rules.
- **2004 to 2005** Gmail (2004) and Google Maps (2005) show what JavaScript web apps can do: pages that update
  without reloading.
- **2009** Ryan Dahl creates **Node.js**: JavaScript outside the browser, on servers and laptops.
- **2015** A big update makes the language much nicer to write. This course uses what it brought from chapter 2 on.
:::

:::funfact
It was first called **Mocha**, then **LiveScript**. The name **JavaScript** was chosen for marketing, because Java was
popular in 1995. The two languages are about as related as "car" and "carpet".
:::
:::

:::step{type=concept title="Meet the terminal"}
You write a program in one place and run it in another. The place where you run it is the **terminal**: a window in
which you talk to a computer by typing instructions instead of clicking. The computer behind it is a real machine
made just for you. It runs **Linux**, an operating system like Windows or macOS that is used on a great many
servers, and nothing you do there can break your own computer.

Where is it? At the top of this page is a switch with two words:

- **Read** shows only the lesson. A course opens like this the first time, so you see no terminal yet.
- **Action** keeps the lesson on the left and adds your workplace on the right: your files, an editor to write in,
  and under the editor the terminal.

Choose **Action** now. Starting your machine takes some seconds. (On a phone the page only shows the lesson. For the
tasks, open it on a computer or a tablet.)

The terminal shows a **prompt** and waits:

```text
learner@javascript-basics:/workspace$
```

Read it from left to right: you are the user `learner`, on a machine called `javascript-basics`, in the folder
`/workspace`. A **folder** (also called a directory) is a box that holds files, exactly like the folders on your
own computer. The `$` means "your turn, type something".

Three commands are enough to find your way around:

- `pwd` prints the folder you are in ("print working directory").
- `ls` lists what is in it.
- `cd /workspace/01-hello-js` moves into that folder ("change directory"). `cd ..` goes back up one level.

A folder name that starts with `/`, like `/workspace/01-hello-js`, is a **full path**: the whole way to the folder,
from the very top. It works wherever you are. Every chapter of this course has its own folder in `/workspace`, and the
commands start with the full path to it, so you never have to remember which one it is.

Let's look inside the first one. Press **Run in terminal** on the box below (it types the command for you), then press
**Enter** in the terminal:

```bash run
cd /workspace/01-hello-js && ls
```

The `&&` between the two commands means "do the first one, and if it worked, do the second". You should see four
files:

```text
crash.js  first.js  fixme.js  mixtape.js
```

The `.js` at the end of a name says "this is a JavaScript file". It is still plain text: you could open it in any
text editor. The same files are in the file list next to the editor. A click on a name opens the file.
:::

:::step{type=try title="Run your first program" file="01-hello-js/first.js" line="2-5"}
Open `first.js` in the editor:

```js
console.log("Hello from Mixtape!");
console.log("Today's playlist has 3 songs.");
console.log(3 * 4, "minutes of music");
console.log("Done.");
```

`console.log` means "print this on the console", the text area of the terminal. To run the file you need **Node**, a
program that runs JavaScript outside a browser; it is already installed on your lab machine. In the terminal, type
this and press **Enter** (or let **Run in terminal** type it for you):

```bash run
cd /workspace/01-hello-js && node first.js
```

```text
Hello from Mixtape!
Today's playlist has 3 songs.
12 minutes of music
Done.
```

`cd /workspace/01-hello-js` moved the terminal into this chapter's folder (if you were there already, it does no
harm), and `node first.js` told Node to run the file. Node read it and ran the lines **from top to bottom**, one at a
time. Line 1 of the file starts with `//`: it is a **comment**, a note for people, and Node skips it. Look at line 4:
`3 * 4` has no quotes, so it is not text, it is maths (`*` means times), and Node worked it out first and printed
`12`. The comma puts a space between the two things it prints.
:::

:::step{type=concept title="What node does with your file"}
Typing `node first.js` starts a surprising little journey. Press Play:

:::diagram{name="node-runs-a-file"}
Node reads the whole file, checks its grammar, then runs it line by line; a problem while running stops it there.
:::

Two moments matter, and you will meet both today:

1. **Before anything runs**, Node reads the whole file and checks the grammar: every bracket closed, every quote
   ended. A grammar mistake is a **SyntaxError**, and not a single line runs.
2. **While it runs**, a line can still go wrong: using a name that does not exist, or asking for something that is not
   there. That stops the program **at that line**; the lines before it already ran.
:::

:::step{type=try title="A program that stops halfway" file="01-hello-js/crash.js" line="2-6"}
Open `crash.js`. No typos at all:

```js
const playlist = ["Monsoon Drive", "Neon Lanes"];
console.log("Songs:", playlist.length);
const next = playlist[5];
console.log("Next up:", next.toUpperCase());
console.log("This line never runs.");
```

Several things here are new. You do not have to learn them today, but you should know what you are looking at:

- `const playlist = ...` gives a name, `playlist`, to what stands after the `=`. From then on, the name stands for it
  (chapter 3).
- `["Monsoon Drive", "Neon Lanes"]`, with square brackets around it, is a **list** of two songs. JavaScript calls a
  list an **array** (chapter 8).
- `playlist.length` is how many things are in the list.
- `playlist[5]` asks for one thing from the list by its number. JavaScript counts from 0, so these two songs have the
  numbers 0 and 1.
- `next.toUpperCase()` gives back a text in capital letters: `"abc".toUpperCase()` is `"ABC"` (chapter 7).

Now run it:

```bash run
cd /workspace/01-hello-js && node crash.js
```

```text
Songs: 2
/workspace/01-hello-js/crash.js:5
console.log("Next up:", next.toUpperCase());
                             ^

TypeError: Cannot read properties of undefined (reading 'toUpperCase')
    at Object.<anonymous> (/workspace/01-hello-js/crash.js:5:30)
```

`Songs: 2` printed, so line 3 ran. Then line 5 crashed. The playlist only has song 0 and song 1, so there is no song 5:
`playlist[5]` gave `undefined`, JavaScript's word for "nothing here". Asking for it in line 4 did no harm yet. But you
cannot turn nothing into capital letters, and that is what line 5 tried.

Read the error like a detective: the **file and line** (`crash.js:5`), a little `^` under the exact spot, and the
**kind** of problem in one sentence. The `5:30` after the file name means line 5, character 30: right where the `^`
points.

Your terminal shows a little more than this page: seven more lines starting with `at`, then a last line with Node's
version, `Node.js v26.15.1`. Those `at` lines are Node's own steps inside its loader (their paths start with
`node:internal`), not your code, so this course cuts them from every output it shows. Only the first `at` line names
your file. Chapter 6 reads these lines properly.
:::

:::step{type=example title="Worked example: Mixtape counts down"}
Here is a tiny program, and exactly what it prints:

```js
console.log("Starting in...");
console.log(3);
console.log(2);
console.log(1);
console.log("Play!");
```

```text
Starting in...
3
2
1
Play!
```

1. Each `console.log` prints **one line**, in the order the lines are written.
2. Text goes inside quotes: `"Play!"`. Numbers do not need them.
3. Every line here ends with `;`. JavaScript can often guess where a line ends without it, but writing it makes your
   intention clear, and that is the habit in this course.
:::

:::step{type=task task=hello_mixtape title="Your turn: Mixtape says hello" file="01-hello-js/mixtape.js"}
Open `mixtape.js` and make it print exactly these two lines:

```text
Hello! I am Mixtape.
I will play your songs.
```

The file holds only comments now. Write your lines under them. The editor saves by itself, a moment after you stop
typing: under it stands **Saved ✓**. Then run the file:

```bash run
cd /workspace/01-hello-js && node mixtape.js
```

When it prints those two lines, press **Check**. Check runs your file on a fresh machine and tells you what it
found. You can press it as often as you like.

The usual slips, each one tried on a lab machine:

- Forgetting the quotes: `console.log(Hello! I am Mixtape.);` gives `SyntaxError: missing ) after argument list`.
  Without quotes, Node reads `Hello` as a name, then cannot make sense of the `!` after it.
- A capital C: `Console.log(...)` gives `ReferenceError: Console is not defined`. JavaScript treats capital and small
  letters as different letters, so `Console` and `console` are two different names.
- A word or full stop not quite right: the program runs, and the check shows what it expected next to what you printed.
  Compare them letter by letter.
:::

:::step{type=predict title="Guess first"}
:::question
A file has a missing `)` on line 3 of 4. What does `node` print from lines 1 and 2?
:::
- [ ] Both lines, then the SyntaxError
- [ ] Both lines, and line 4 after the SyntaxError
- [x] Nothing: only the SyntaxError
:::explain
Node checks the grammar of the whole file before running anything, so a SyntaxError means no line runs at all.
:::
:::

:::step{type=try title="Two mistakes, two different errors" file="01-hello-js/fixme.js" line="2-4"}
Open `fixme.js`. It has two mistakes. Run it:

```bash run
cd /workspace/01-hello-js && node fixme.js
```

```text
/workspace/01-hello-js/fixme.js:2
console.log("Mixtape is starting...";
            ^^^^^^^^^^^^^^^^^^^^^^^^

SyntaxError: missing ) after argument list
```

A grammar problem on line 2: the `(` was opened and never closed. Nothing ran. Fix only that, run it again, and the
second mistake shows itself:

```text
Mixtape is starting...
/workspace/01-hello-js/fixme.js:3
consol.log("Ready to play your songs.");
^

ReferenceError: consol is not defined
```

This time line 2 **did** print: the grammar was fine, so the program started, and stopped at line 3. A
**ReferenceError** means "I do not know that name": `consol` is not `console`. (Both outputs are cut after the error
line, as explained above.)
:::

:::step{type=task task=fix_first_errors title="Your turn: fix it until it runs" file="01-hello-js/fixme.js"}
Fix both mistakes in `fixme.js`, one at a time, running the file after each fix. When it works it prints:

```text
Mixtape is starting...
Ready to play your songs.
Songs in the playlist: 12
```

Then press **Check**.

The usual slip: putting the `)` after the semicolon, `console.log("Mixtape is starting...";)`. That gives the same
`SyntaxError: missing ) after argument list` (we tried it), because the `;` ends the line before the bracket is
closed. The `)` comes first, then the `;`.
:::

:::step{type=predict title="Quick check (1 of 3)"}
:::question
What does `console.log(2 + 3, "songs")` print?
:::
- [x] `5 songs`
- [ ] `2 + 3 songs`
- [ ] `5songs`
:::explain
`2 + 3` is maths, so it becomes `5`, and the comma prints a space between the two values.
:::
:::

:::step{type=predict title="Quick check (2 of 3)"}
:::question
Which error means "I do not know that name"?
:::
- [ ] SyntaxError
- [x] ReferenceError
- [ ] TypeError
:::explain
A ReferenceError names something that does not exist, like `consol`. A SyntaxError is broken grammar; a TypeError is
doing something a value cannot do, like making `undefined` upper case.
:::
:::

:::step{type=predict title="Quick check (3 of 3)"}
:::question
`node app.js` prints two lines, then a TypeError at line 9. What happened?
:::
- [ ] Node found the mistake before it ran anything
- [ ] Node skipped lines 1 to 8 because of the error
- [x] The program ran until line 9 went wrong
:::explain
Output before the error means that the grammar was fine and the program started. A SyntaxError is found before anything
runs, so nothing else is printed.
:::
:::

:::step{type=deep-dive title="Go deeper: the browser's console, Node, and the engine"}
**Your browser runs JavaScript too.** In Chrome, press F12 and open the **Console** tab: type `2 + 3` and press Enter.
Every website you visit runs its JavaScript right there.

**Node** took the JavaScript engine out of Chrome (it is called **V8**) and let it run files on any computer. That is
why the same language now builds web pages, servers and command-line tools.

**ECMAScript.** The official name of JavaScript's rules is ECMAScript, kept by a committee called TC39 with members
from Google, Apple, Microsoft and Mozilla. A new version has arrived every year since 2015, and code written years ago
almost always keeps working: the committee avoids changes that would break existing websites.
:::

:::step{type=recap title="What you can do now"}
You can now:

- Find your way in the terminal: `pwd`, `ls` and `cd`.
- Run a JavaScript file with `node file.js`, and print with `console.log`.
- Explain that Node checks the whole file's grammar first, then runs it top to bottom.
- Tell a SyntaxError (nothing runs) from errors while running, like a ReferenceError or a TypeError.
- Read an error's file, line and message, and fix one mistake at a time.

:::photo{src="/lesson-images/javascript/js-01-sketch.webp" alt="Sketchnote: Your first JavaScript program. Node runs JavaScript outside the browser; it checks the whole file's grammar first, then runs it from top to bottom. Flow: node file.js, check the grammar, run line by line, console.log prints, an error stops it there. Remember: SyntaxError, broken grammar, so nothing runs; ReferenceError, a name that does not exist; TypeError, a value cannot do what you asked; an error names the file and the line, fix one mistake at a time." ai="true"}
One page of notes for this chapter.
:::

Next, chapter 2: functions, so Mixtape can work things out for you.
:::

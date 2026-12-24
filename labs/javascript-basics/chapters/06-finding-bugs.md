:::step{type=story title="A program that runs is not a program that is right"}
On 9 September 1947, the team running the Harvard Mark II, a room-sized computer built from thousands of **relays**
(small switches that click open and shut), traced a problem to relay number 70. Inside it they found a real moth.
They taped it into the logbook with the note "First actual case of bug being found." Engineers had already called
faults "bugs" for decades (Thomas Edison wrote about them in the 1870s), which is exactly why a real one was funny
enough to keep.

:::photo{src="/lesson-images/python/first-computer-bug-1947.webp" alt="A page of the Harvard Mark II logbook from 9 September 1947, with a moth taped to it and the note First actual case of bug being found" credit="U.S. Naval History and Heritage Command" license="Public domain" source="https://commons.wikimedia.org/wiki/File:First_Computer_Bug,_1947.jpg"}
The real page, 9 September 1947: the moth is still taped to it.
:::

JavaScript makes bug hunting extra important. You saw it already: a missing argument gives `NaN`, not an error;
dividing by zero gives `Infinity`, not a crash. JavaScript keeps going whenever it can, so many bugs never announce
themselves. Mixtape's `totalLength` runs perfectly and says a playlist is 420 seconds long when it is 620. Today you
learn to hunt both kinds: the loud ones that crash, and the quiet ones that just lie.

:::mission
Read a real stack trace, then use labelled console.log lines and the Node REPL to find and fix two quiet bugs.
:::
:::

:::step{type=try title="A crash two functions deep" file="06-finding-bugs/report.js" line="2-17"}
Open `report.js`. It shouts the longest song title of each playlist. (`title.length` is the number of characters in a
title, and `toUpperCase()` gives the text back in capitals.)

```js
function longestTitle(titles) {
  let best = titles[0];
  for (const title of titles) {
    if (title.length > best.length) {
      best = title;
    }
  }
  return best;
}

function headline(name, titles) {
  return name + ": " + longestTitle(titles).toUpperCase();
}
```

```bash run
cd /workspace/06-finding-bugs && node report.js
```

```text
Morning: MONSOON DRIVE
/workspace/06-finding-bugs/report.js:13
  return name + ": " + longestTitle(titles).toUpperCase();
                                           ^

TypeError: Cannot read properties of undefined (reading 'toUpperCase')
    at headline (/workspace/06-finding-bugs/report.js:13:44)
    at Object.<anonymous> (/workspace/06-finding-bugs/report.js:17:13)
    at Module._compile (node:internal/modules/cjs/loader:1968:14)
```

The morning playlist worked. The evening one, with no songs at all, crashed. This is a **stack trace**: the list of
function calls that were waiting for an answer when things went wrong. (Your terminal shows six more lines from
Node itself after these, and the Node version; as in chapter 1, we cut them.)
:::

:::step{type=concept title="Read a stack trace from the top"}
Press Play and read this one the way JavaScript developers do:

:::diagram{name="js-stack-trace"}
The error line says what went wrong; the first at line says where; the lines below say how the program got there.
:::

Told in the order things happened: the top of the file (line 17, which Node calls `Object.<anonymous>`) called
`headline("Evening", [])`; `headline` (line 13) called `longestTitle([])`; with no titles, `best` was
`titles[0]`, which is `undefined`, and the loop never ran; so `longestTitle` gave back `undefined`, and line 13 asked
`undefined` to be upper case.

The lines starting `at Module._compile` and `node:internal` are Node's own machinery. Skip them: look for the **first
line that names your file**. That is where to start.

The fix is a decision about empty playlists. One `if` at the top of `longestTitle`:

```js
if (titles.length === 0) {
  return "nothing yet";
}
```

Try it and run the file again (we did):

```text
Morning: MONSOON DRIVE
Evening: NOTHING YET
```
:::

:::step{type=try title="Now the quiet kind" file="06-finding-bugs/playlist.js" line="3-18"}
Open `playlist.js`. Two short functions. Does anything look wrong to you?

```js
function totalLength(seconds) {
  let total = 0;
  for (let i = 1; i < seconds.length; i++) {
    total = total + seconds[i];
  }
  return total;
}

function canAdd(count, limit) {
  const room = limit - count;
  return room >= 0;
}
```

Now run it. The file asks for the total of three songs (200, 180 and 240 seconds), and then for `canAdd(10, 10)`:

```bash run
cd /workspace/06-finding-bugs && node playlist.js
```

```text
420
true
```

No error. But the songs are 200 + 180 + 240 = **620** seconds, not 420. And `canAdd(10, 10)` says `true`: a playlist
already holding 10 songs, with a limit of 10, has room for one more? That breaks Mixtape's own rule. Nothing crashed,
because nothing is wrong with the grammar or the types. The logic is wrong. Time for detective work.
:::

:::step{type=example title="Worked example: make the invisible visible"}
A bug lives in values you cannot see: the variables inside a function while it runs. The simplest debugging tool
is still `console.log`: print what you want to see, run, compare with what you expected, then remove it.

Suppose you doubt a loop that doubles every price. Add one line inside it:

```js
function doubledTotal(prices) {
  let total = 0;
  for (let i = 0; i < prices.length; i++) {
    console.log("i =", i, "price =", prices[i], "total so far =", total);
    total = total + prices[i] * 2;
  }
  return total;
}
```

With `[10, 20]`, it prints `i = 0 price = 10 total so far = 0`, then `i = 1 price = 20 total so far = 20`. Each line
is one lap. Compare them with what you expected, lap by lap; the first lap that differs points at the bug. Label your
values (`"i =", i`), or a screen full of bare numbers becomes a puzzle of its own.
:::

:::step{type=predict title="Guess first"}
:::question
You add a labelled `console.log` to a loop over a list of **four** songs. It prints `i = 0`, `i = 1`, `i = 2`, and
then the loop ends. What does that tell you?
:::
- [ ] All four songs are visited, so the loop is fine
- [ ] The first song is never visited
- [x] The last song is never visited
:::explain
Four songs stand at positions 0, 1, 2 and 3. Position 3 never shows up, so the loop ends one song too early. The printed
lines tell you which lap is missing, and that points at the line to look at.
:::
:::

:::step{type=task task=fix_total_length title="Your turn: the total that forgets a song"}
Fix `totalLength` in `playlist.js`, so that `totalLength([200, 180, 240])` gives `620`.

1. Prove it first. Add a labelled `console.log` inside the loop, as in the worked example: print the position and the
   song's seconds. Run `node playlist.js`. Which song never shows up?
2. The `for` line decides which positions are visited. Find the part that leaves this song out, and change it.
3. Remove your `console.log` and run it again: `620`.

An empty list must still give `0`. Then press **Check**.

The usual slip: changing `<` to `<=` as well. Then the loop visits position 3, which does not exist, adds `undefined`,
and the whole total becomes `NaN` (we tried it: even `[]` gives `NaN`). One part of the `for` line is wrong, not two.
:::

:::step{type=concept title="The REPL: ask a function a question"}
Editing the file and running everything takes time. Sometimes you just want to **ask one function one question**.
Type `node` with no file name, and you get the **REPL** (Read, Evaluate, Print, Loop): type a line, see its value.

```bash run
cd /workspace/06-finding-bugs && node
```

```text
Welcome to Node.js v26.15.1.
Type ".help" for more information.
> const p = require("./playlist.js")
undefined
> p.totalLength([200])
200
> p.canAdd(9, 10)
true
> p.canAdd(10, 10)
true
> p.canAdd(11, 10)
false
> .exit
```

The first question checks your repair: a single song of 200 seconds gives 200. Then three questions walk over the limit,
one song at a time: 9, 10 and 11 songs, with a limit of 10. The answer does change to `false`, but one song too late.
Small, sharp questions like these make a bug obvious, and each one takes two seconds.

The `undefined` after the first line is just the REPL saying "that line gave back nothing". `require` loads a file, and
chapter 13 explains it. To leave, press Ctrl + D or type `.exit`: the dot belongs to it (`exit` alone gives
`Uncaught ReferenceError: exit is not defined`; "uncaught" only means that nothing dealt with the error).

**The REPL does not see your next change.** It read `playlist.js` once, at the line with `require`, and keeps that version.
We repaired `canAdd` in the editor while the REPL was open, asked `p.canAdd(10, 10)` again, and still got `true`. So after
every change in the file: `.exit`, start `node` again, and `require` the file again. Otherwise you think that a good repair
did not work.
:::

:::step{type=task task=fix_can_add title="Your turn: at the limit means no more"}
Fix `canAdd` in `playlist.js`. A playlist may take another song while it has **fewer** songs than the limit; at the
limit, no more:

- `canAdd(9, 10)` gives `true` (room for one more),
- `canAdd(10, 10)` gives `false` (full),
- `canAdd(0, 0)` gives `false`.

1. Look inside: print `room` before the `return`, or try the values in the REPL.
2. What is `room` exactly at the limit? Is that enough room for another song?
3. Fix the comparison, remove your debugging line, and run `node playlist.js`: `620`, then `false`.

Then press **Check**.

There is more than one right answer: you can compare `room` with a number, or forget `room` and compare `count` with
`limit` directly. Take the one that reads most clearly to you. The usual slip is to turn the comparison round and keep
its edge: `count <= limit` is the same bug written the other way round, and `canAdd(10, 10)` stays `true` (we tried it).
:::

:::step{type=concept title="A debugger: stop the program and look inside" file="06-finding-bugs/report.js" line="2-10"}
With `console.log` you decide **before** the program runs what you want to see. A **debugger** stops the program in the
middle, at a line you choose, and then you can ask for any value. Node has one built in. Let us watch `longestTitle` in
`report.js` while it compares the titles. Put the word `inspect` between `node` and the file name:

```bash run
cd /workspace/06-finding-bugs && node inspect report.js
```

It prints a few lines about itself. Then it stops at the first line that does something, before that line runs, and
waits for you. The `>` marks this line:

```text
Break on start in report.js:16
 14 }
 15 
>16 console.log(headline("Morning", ["Neon Lanes", "Monsoon Drive"]));
 17 console.log(headline("Evening", []));
 18 
debug>
```

(Did you put the `if` for empty playlists into the file, a few steps ago? Then every line number here is 3 higher for
you: 19 instead of 16, and `sb(8)` instead of `sb(5)` below.)

Now type what stands behind `debug>` here, one line after the other. Node also shows a piece of the code at every stop.
That is left out here.

```text
debug> sb(5)
debug> c
break in report.js:5
debug> exec title
'Neon Lanes'
debug> exec best
'Neon Lanes'
debug> c
break in report.js:5
debug> exec title
'Monsoon Drive'
debug> exec best
'Neon Lanes'
debug> n
step in report.js:6
debug> .exit
```

| You type | What it does |
|---|---|
| `sb(5)` | "set breakpoint". A **breakpoint** is a line where the program stops, every time it gets there. This one is line 5, the `if` in the loop |
| `c` | "continue": run on, up to the next stop |
| `exec title` | show the value of `title` at this moment. A question works too: `exec title.length > best.length` |
| `n` | "next": run one line, and stop again |
| `.exit` | leave the debugger |

What did you see? In the first lap, `title` and `best` are the same song. In the second lap, `title` is Monsoon Drive,
and `best` is still Neon Lanes. The new title is longer, so line 6 has to come next, and `n` shows that it does. You
looked into a loop while it was running, and you did not change one character of the file.

**On your own computer**, an editor does this with the mouse. In Visual Studio Code, click in the margin to the left
of a line number: a red circle marks the breakpoint. Press **F5**, and choose Node.js if it asks. The program stops at
your line, a list shows the variables, and **F10** runs one line. The developer tools of a browser have a debugger as
well, for the code of a web page.

Which tool when? `console.log` is quick when you know what you want to see. Take the debugger when you do not know yet
where to look.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
In a Node stack trace, which line usually tells you where the problem is in **your** code?
:::
- [x] The first `at` line that names your own file
- [ ] The last `at` line, where the program was started
- [ ] The first `at` line with `node:internal` in it
:::explain
The `at` lines are listed newest first, so the first one in your own file is closest to the problem. Lines with
`node:internal` are Node's own machinery.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
A function runs without any error and returns a wrong number. What helps first?
:::
- [ ] Read the stack trace from the top, line by line
- [x] Print the values inside it, or try tiny inputs
- [ ] Change one line after another until the number is right
:::explain
There was no error, so there is no stack trace to read. And changing lines by luck often hides a bug instead of
repairing it. Make the hidden values visible, and test with tiny inputs where you know the answer.
:::
:::

:::step{type=deep-dive title="Go deeper: the debugger statement, console.table, and off-by-one"}
**The debugger statement.** You can also write `debugger;` on a line of the file. When a debugger is watching (or the
browser's developer tools are open), the program stops right there. In a normal run the line does nothing (we tried
both). Take it out again when you are done.

**console.table.** `console.table([{ title: "Neon Lanes", seconds: 198 }])` prints a neat table, with a column for
the position, `(index)`, and one for each field: perfect for lists of songs.

**Off-by-one.** Starting at 1 instead of 0, or `>=` instead of `>`: a loop or a limit that is wrong by exactly one step.
It is so common, in every language, that it has a name: an **off-by-one error**. You have now fixed two.
:::

:::step{type=recap title="What you can do now"}
You can now:

- Tell a loud bug (an error and a stack trace) from a quiet one (a wrong answer).
- Read a Node stack trace: what went wrong first, then the `at` lines, newest first; skip Node's own lines.
- Make hidden values visible with labelled `console.log` lines.
- Ask a function questions directly in the Node REPL, and leave with `.exit`.
- Stop a program at a line with a debugger, look at its values, and go on line by line.

:::photo{src="/lesson-images/javascript/js-06-sketch.webp" alt="Sketchnote: Finding bugs. A loud bug stops the program with an error and a stack trace; a quiet bug runs and gives a wrong answer. Flow: see the wrong result, make values visible, find the first difference, fix one thing, run it again. Remember: read the error line, then the first at line in your file; skip the node:internal lines, Node's own machinery; label every console.log, then remove it; node with no file opens the REPL, .exit leaves." ai="true"}
One page of notes for this chapter.
:::

That is the end of Part 1. Mixtape can talk, work things out, decide and loop, and you can fix it when it misbehaves.
Next, Part 2: working with data, starting with strings.
:::

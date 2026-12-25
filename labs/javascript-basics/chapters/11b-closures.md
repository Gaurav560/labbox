:::step{type=story title="Same songs, same order: equal?"}
Make two playlists with exactly the same songs, in the same order, and ask JavaScript if they are equal:

```js
["Neon Lanes", "Slow Sunday"] === ["Neon Lanes", "Slow Sunday"]
```

The answer is `false`. And here is a second puzzle: a function that remembers. Call it and it says 1. Call it again and
it says 2, although nobody gave it a number to keep.

Both puzzles are about variables: what a variable holds, and how long it lives. Today Mixtape needs both. It must tell
whether two playlists are the same, and give every new track an id that counts up: `track-1`, `track-2`, `track-3`.

:::mission
Write `sameTracks`, which compares two playlists track by track, and `makeIdMaker`, which makes id functions that
remember their own count.
:::
:::

:::step{type=try title="Equal, or the same?" file="11b-closures/remember.js" line="2-6"}
Open `remember.js`. It begins with two playlists that hold the same songs:

```js
const mine = ["Neon Lanes", "Slow Sunday"];
const yours = ["Neon Lanes", "Slow Sunday"];
const backup = mine;
console.log(mine === yours, mine === backup);
console.log(mine[0] === yours[0]);
```

```bash run
cd /workspace/11b-closures && node remember.js
```

```text
false true
true
1 2 3
1
```

Look at the first line. `mine` and `yours` hold the same two titles, but `mine === yours` is `false`. `backup` was
made with `const backup = mine;`, and `mine === backup` is `true`. The second line compares the first title of each,
`mine[0] === yours[0]`: `true`.

The last two lines are the second half of this chapter: a counter that remembers.
:::

:::step{type=concept title="=== on arrays compares addresses"}
In chapter 8 you saw that `const backup = playlist;` does not copy an array: it gives the same array a second name.
An array lives somewhere in the computer's memory, and a variable holds its **address**, a reference to where it is.

That explains the puzzle. For an array (or an object), `===` asks one question: **do these two variables hold the
same address?** It never looks inside.

- `mine === backup`: one array, two names, the same address. `true`.
- `mine === yours`: two arrays that happen to hold the same titles, at two addresses. `false`.

Think back to chapter 8's two envelopes: the same address leads to the same house. Two houses with the same furniture
are still two houses.

For strings and numbers, `===` compares the values themselves: `"Neon Lanes" === "Neon Lanes"` is `true`. That is why
`mine[0] === yours[0]` was `true`. So to ask "do these playlists hold the same tracks?", compare them **track by
track**, and that is your first task.

`==` does not help either: we tried `a == b` on the two playlists, and it is `false` too. With two arrays, `==` also
compares addresses.

Check yourself: `const a = [1]; const b = a;` then `a === b` is `true`, and `[1] === [1]` is `false`.
:::

:::step{type=example title="Worked example: is a song climbing?"}
Mixtape writes down how often a song was played each day. Did it get more plays **every single day**? To answer that,
each number has to be compared with the one before it. (Only to read; it is not in your project.)

```js
const climbing = (plays) => plays.every((n, day) => day === 0 || n > plays[day - 1]);

console.log(climbing([12, 15, 21]), climbing([12, 21, 15]), climbing([12]), climbing([]));
```

We ran it in the lab:

```text
true false true true
```

1. `plays.every(...)` (chapter 11's Go deeper) asks "is this true for **every** item?" and gives back `true` or `false`.
   It stops at the first item that fails.
2. Its function gets each item `n` **and its position**, here called `day`: a second value that `every` always passes,
   just like `map` in chapter 11.
3. With the position you can look at another place: `plays[day - 1]` is the number of the day before.
4. The first day has no day before it, so `day === 0 ||` lets it pass without a comparison.

The results: 12, 15, 21 climbs (`true`); 12, 21, 15 falls on the last day (`false`); a single day has nothing to be
compared with (`true`); and in an empty list no item fails, so `every` says `true`.

Your first task uses `every` with the position too, to look into a second list.
:::

:::step{type=task task=same_tracks title="Your turn: the same playlist?"}
Open `tracks.js`. Make `sameTracks(a, b)` give back `true` when the two playlists hold the same tracks in the same
order, and `false` otherwise. The starter's `return a === b;` is the puzzle from the start of the chapter.

```bash run
cd /workspace/11b-closures && node tracks.js
```

The first line shows three answers: for two playlists with the same tracks, for the same tracks in another order, and
for a playlist of one track against a longer one. It is `false false false` now, and `true false false` when your
function works. Then press **Check**. It also tries two empty playlists, and the same array passed twice.

The usual slips (each one is named by the check):

- forgetting that one playlist can be longer than the other: a one-track playlist "matches" a longer one, and the line
  reads `true false true`;
- sorting both playlists first: the same tracks in another order are a different playlist. The line reads
  `true true false`;
- `a.toString() === b.toString()`: it joins the tracks with commas, so a single track called `"Rain,Rain"` looks
  the same as the two tracks `"Rain"` and `"Rain"`. We tried it: `true`. With another sign between them, as in
  `a.join("|")`, the trouble is the same.
:::

:::step{type=concept title="Scope: where a name can be seen" file="11b-closures/scope.js" line="2-12"}
Before the second puzzle, a question that decides a lot in every program: which names can a line of code see? The
answer is called **scope**, and the rule is short. **From the inside you can look out. From the outside you cannot
look in.** Open `scope.js`:

```js
const app = "Mixtape";

function rainMix() {
  const mood = "rainy";
  for (const title of ["Monsoon Drive", "Paper Boats"]) {
    console.log(`${app}, for a ${mood} day: ${title}`);
  }
}

rainMix();
console.log(mood);
```

There are three places here, one inside the other:

| Name | Made in | Who can see it |
|---|---|---|
| `app` | the file, outside every function | every line of the file |
| `mood` | the function `rainMix` | every line of `rainMix` |
| `title` | the loop | only the lines of the loop |

The line in the loop stands innermost, so it can use all three. The last line of the file stands outside `rainMix`,
and asks for `mood`:

```bash run
cd /workspace/11b-closures && node scope.js
```

```text
Mixtape, for a rainy day: Monsoon Drive
Mixtape, for a rainy day: Paper Boats
/workspace/11b-closures/scope.js:12
console.log(mood);
            ^

ReferenceError: mood is not defined
```

(The stack trace below it is left out here.) The error is meant: outside the function, the name `mood` does not exist.

That is a help, not a nuisance. Each function can use simple names like `count` or `total` for its own work, and no
other function is disturbed, even if it uses the same names. When an inner and an outer place both have a `mood`, the
inner one wins. JavaScript looks for a name in the nearest place first and then goes outwards, one place at a time,
until it finds it.
:::

:::step{type=concept title="Why let and const, and never var" file="11b-closures/var.js" line="2-14"}
Until 2015, JavaScript had only one word for making a variable: `var`. It still works, and older code is full of it,
so you will meet it. Open `var.js`. It should print two albums with three songs each, and then the title of a song:

```bash run
cd /workspace/11b-closures && node var.js
```

```text
Album 1
  song 1
  song 2
  song 3
Now playing: undefined
```

Album 2 is missing, the song has no title, and there is no error anywhere.

**The first surprise: `var` does not care about blocks.** A name made with `let` belongs to its block, the nearest
`{ }`, or to its loop. A name made with `var` belongs to the **whole function**. So the two loops in this file count
with one and the same `i`:

```js
  for (var i = 1; i <= 2; i++) {
    console.log("Album", i);
    for (var i = 1; i <= 3; i++) {
      console.log("  song", i);
    }
  }
```

The inner loop ends when `i` is 4. Then the outer loop adds 1, asks `5 <= 2`, and stops after one album.

**The second surprise: a `var` exists before its own line.** These are lines 13 and 14:

```js
console.log("Now playing:", song);
var song = "Neon Lanes";
```

Before JavaScript runs a function or a file, it collects all the names that are made in it. This is called **hoisting**.
A `var` is there from the start, with the value `undefined`. So line 13 can print `song` one line too early, and all you
get is `undefined`.

Now change all three `var` in the file to `let`, and run it again:

```text
Album 1
  song 1
  song 2
  song 3
Album 2
  song 1
  song 2
  song 3
/workspace/11b-closures/var.js:13
console.log("Now playing:", song);
                            ^

ReferenceError: Cannot access 'song' before initialization
```

Each loop has an `i` of its own, and Album 2 is back. And the line that asks too early gets an error, with its line
number. JavaScript collects `let` and `const` names beforehand too, but locks them until their own line has run. That
is why this course uses `let` and `const`: they show you your mistake, and `var` hides it.

Functions are hoisted as well, and that is useful: `play(); function play() { console.log("playing"); }` prints
`playing`. You may call a function above the place where it is written.

**And if you forget the word altogether?** `total = 5;`, even inside a function, makes a variable that the whole
program can see and change, without a warning. The line `"use strict";` at the very top of a file turns on **strict
mode**, and then the same line stops with `ReferenceError: total is not defined` (we tried both). Classes (chapter 15)
and files with `import` (chapter 13) are always strict.
:::

:::step{type=concept title="Functions that remember: closures" file="11b-closures/remember.js" line="8-19"}
Now the second puzzle. Lines 8 to 14 of `remember.js`:

```js
function makeCounter() {
  let count = 0;
  return () => {
    count = count + 1;
    return count;
  };
}
```

`makeCounter` does not count anything itself. It makes a variable, `count`, then makes an arrow function and **gives
that function back**. Lines 16 to 19 use it:

```js
const plays = makeCounter();
const skips = makeCounter();
console.log(plays(), plays(), plays());   // 1 2 3
console.log(skips());                     // 1
```

Here is the surprise: by the time you call `plays()`, `makeCounter` has finished. Its variables should be gone. Yet
`plays()` finds `count`, adds 1, and remembers the result for the next call.

What happens: a function in JavaScript can look outwards, as you saw, and use the variables of the place where it was
**created**, not just its own. The arrow function was created inside `makeCounter`, next to `count`, so it can use
`count`. And as long as the arrow function exists, JavaScript keeps `count` alive for it. A function together with the
variables it can still see is called a **closure**. Press Play to watch it happen:

:::diagram{name="closure-steps"}
Each call of makeCounter makes a new count; the function it returns keeps that one.
:::

Notice `skips()` printed `1`, not `4`. Every call of `makeCounter` runs `let count = 0` again and makes a **new**
`count`. `plays` and `skips` each keep their own. And no other code can reach `count` at all: the only way to
change it is to call the function. That is how JavaScript programs keep a value private.

Closures are older than JavaScript. In 1975 Gerald Sussman and Guy Steele, at MIT, made a small language called
**Scheme** in which every function kept the variables of the place it was written: lexical scoping with closures.
Twenty years later Brendan Eich, who has written that Netscape recruited him with the promise of "doing Scheme" in
the browser, gave JavaScript functions the same power. And in 1997, when JavaScript became an official standard
(ECMAScript), its editor was Guy Steele.

:::photo{src="/lesson-images/javascript/guy-steele.webp" alt="Guy Steele, smiling, in a striped shirt with pens in the pocket, against a dark background" credit="George Ruban" license="CC BY-SA 4.0" source="https://commons.wikimedia.org/wiki/File:Guy_Steele.jpg"}
Guy Steele, co-creator of Scheme, where closures as JavaScript knows them come from, and editor of the first
JavaScript standard in 1997.
:::

Check yourself. A parameter is remembered in the same way:

```js
function makeGreeter(g) {
  return (name) => `${g}, ${name}!`;
}

const greet = makeGreeter("Namaste");
greet("Ravi")   // "Namaste, Ravi!"
```

`makeGreeter` has finished, and the arrow function still knows `g`. We ran it in the lab.
:::

:::step{type=concept title="Careful: where the variable lives"}
A closure keeps the variables of the place where the function was **made**. So where you write `let` decides what
gets remembered and what gets shared. We tried the three places a learner usually puts it, in an id maker:

| Where `let n = 0` is | Two calls of one maker | A second maker's first id |
|---|---|---|
| inside the arrow function | `track-1`, `track-1` | `mix-1` |
| in `makeIdMaker`, outside the arrow function | `track-1`, `track-2` | `mix-1` |
| at the top of the file, outside `makeIdMaker` | `track-1`, `track-2` | `mix-3` |

- **Inside the arrow function**, `n` is made again at every call, so the count starts over each time.
- **At the top of the file**, there is one `n` for the whole program, so every maker shares it: the mix maker's
  first id was `mix-3`.
- **In `makeIdMaker`**, each maker gets its own `n`, and it lasts between calls. That is the one you want.

One more slip: `` `${prefix}-${n++}` `` gives `track-0` first. `n++` gives back the **old** value of `n`, then
adds 1. Add first, then build the text.
:::

:::step{type=task task=id_maker title="Your turn: ids that count up"}
In `tracks.js`, make `makeIdMaker(prefix)` give back a **function**. Each call of that function gives the next id:
the prefix, a dash, and a number that starts at 1.

```js
const nextId = makeIdMaker("track");
nextId();   // "track-1"
nextId();   // "track-2"
```

Each maker counts on its own: a second maker, `makeIdMaker("mix")`, starts at `"mix-1"`, whatever the first one has
done.

```bash run
cd /workspace/11b-closures && node tracks.js
```

The file makes two makers, `nextId` for `"track"` and `nextMix` for `"mix"`, and calls them in turn. The second line is
`track track mix track` now, and `track-1 track-2 mix-1 track-3` when it works: the mix maker starts at 1, and does not
disturb the other one. Then press **Check**.

If the third id is `mix-3`, both makers share one number; if every id ends in `-1`, the number is made again at each
call. The table in the step before this one shows where that comes from.

If you return the id itself instead of a function, `node tracks.js` stops with `TypeError: nextId is not a function`
(we tried it): `nextId` holds the text `"track-1"`, and text cannot be called. The check names this slip too.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
`const a = ["x"]; const b = [...a];` What is `a === b`?
:::
- [x] `false`
- [ ] `true`: both hold the same item
- [ ] `true`: `b` is a second name for `a`
:::explain
The spread makes a **new** array (chapter 8), at a new address. `===` compares addresses, so it is `false`, even
though both hold `"x"`.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
`const p = makeCounter(); const q = makeCounter();` then `p(); p(); q();`. What does that last `q()` give?
:::
- [ ] `3`
- [x] `1`
- [ ] `0`
:::explain
Each call of `makeCounter` makes its own `count`. `q` has never been called before, so its count goes from 0 to 1.
:::
:::

:::step{type=deep-dive title="Go deeper: deep equality, the loop trap, and closures in real code"}
**Comparing deeper things.** `sameTracks` compares strings, so `===` works on each item. Playlists of objects need a
deeper comparison. Node has one built in: `require("node:assert").deepStrictEqual(a, b)` throws if two values differ
anywhere inside. `JSON.stringify(a) === JSON.stringify(b)` is a popular shortcut, and it works for your playlists, but
it has holes: we ran `JSON.stringify([undefined]) === JSON.stringify([null])`, and it is `true`, because JSON has no
`undefined` and writes `null` for both.

**The loop trap.** One `var` for the whole function hurts most when functions remember it. We ran both:

```js
const fns = [];
for (var i = 0; i < 3; i++) fns.push(() => i);
fns.map((f) => f());     // [ 3, 3, 3 ]

const fns2 = [];
for (let j = 0; j < 3; j++) fns2.push(() => j);
fns2.map((f) => f());    // [ 0, 1, 2 ]
```

With `var`, all three functions close over the same `i`, which is 3 by the time they run. With `let`, every lap of the
loop gets a new `j`. Old code is full of fixes for this; with `let`, you will rarely meet it.

**Where you will meet closures.** Event handlers in a web page (a click handler remembers which song it belongs
to), timers, and the `async` code of chapter 16 all rely on closures. Many libraries keep private state exactly the
way `makeIdMaker` does.

**Memory.** A closure keeps its variables alive as long as the function exists. Usually that is what you want, but a
function kept forever (say, a handler that is never removed) also keeps everything it can see, which is a common
source of slowly growing memory in long-running programs.
:::

:::step{type=recap title="What you can do now"}
You can now:

- Explain why `===` on two arrays compares their addresses, not what they hold.
- Compare two arrays item by item: lengths first, then `every` with the index.
- Say where a name can be seen: the file, the function or the block it was made in, and the places inside.
- Explain the two surprises of `var`, and what hoisting and strict mode are.
- Write a function that returns a function, and say what a closure is: a function plus the variables it can still
  see.
- Choose where a variable lives: inside the inner function (made each call), in the outer function (one per maker),
  or at the top (shared by all).

Next, chapter 13: modules and JSON, so Mixtape can split into files and save its playlists.
:::

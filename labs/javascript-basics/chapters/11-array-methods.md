:::step{type=story title="Why does parseInt give 10, NaN, 2?"}
`parseInt` turns text into a whole number: `parseInt("10")` is `10`. And `map` does something to every item of an
array. So what could be simpler than this?

```js
["10", "10", "10"].map(parseInt)
```

```text
[ 10, NaN, 2 ]
```

Ten, not-a-number, two. From three identical strings. This is a famous JavaScript puzzle, and it has fooled experienced
developers too. By the end of this chapter you will solve it yourself.

On the way you meet the tools that make JavaScript code short and readable: **arrow functions**, and the array
methods `filter`, `map`, `reduce`, `find` and `sort`.

:::mission
Write `passing`, which keeps the marks of 40 or more in one line, and `sortByLength`, which sorts words with a tie rule
of its own. Then find your own way to a listener's artists of the year.
:::
:::

:::step{type=concept title="Arrow functions: small functions, written short"}
An **arrow function** is a function without the word `function`:

```js
function double(n) { return n * 2; }   // the long way
const double = (n) => n * 2;           // the same function, as an arrow
```

Read it as "n goes to n times 2". With one parameter, the brackets are optional: `n => n * 2`. With a single
**expression** after the arrow (a piece of code that has a value, like `n * 2`), that value is returned automatically:
no `return`, no braces.

The trap is the braces. Add them, and the automatic return is gone: `const f = (n) => { n + 1 };` works out 5 for
`f(4)` and gives back `undefined` (we tried it), chapter 2's missing-`return` bug in a new costume. With braces, write
`return` yourself: `(n) => { return n + 1; }`.

:::picture{name="rule-gate" concept="Arrow functions: small functions, written short"}
A small rule at a gate: each value walks in, an answer walks out.
:::
:::

:::step{type=try title="A playlist, filtered, mapped and added up" file="11-array-methods/songs.js" line="8-12"}
Open `songs.js`:

```js
const long = songs.filter((s) => s.seconds > 200);
console.log(long.map((s) => s.title));
console.log(songs.map((s) => s.seconds).reduce((sum, n) => sum + n, 0));
console.log(songs.find((s) => s.title.startsWith("N")));
console.log(songs.length);
```

```bash run
cd /workspace/11-array-methods && node songs.js
```

```text
[ 'Monsoon Drive', 'Slow Sunday' ]
755
{ title: 'Neon Lanes', seconds: 198 }
3
```

Each method takes a small arrow function and calls it **for every item**. `s` is just the name chosen for "the song
being looked at"; any name works. `startsWith("N")` asks whether the text begins with N. And the last line matters
most: `songs` still has 3 songs. These methods never change the array they are called on; they build something **new**.
:::

:::step{type=concept title="filter and map: a conveyor belt"}
Each method answers a different question:

| Method | The arrow function answers | You get back |
|---|---|---|
| `filter` | keep this one? (true or false) | a new array of the kept items |
| `map` | what does this item become? | a new array, the same length |
| `find` | is this the one? | the first match, or `undefined` |
| `reduce` | how does this item change the running total? | one single value |

`reduce((sum, n) => sum + n, 0)` is chapter 5's running total in one line: start at 0, and for each item, the new
total is the old total plus the item. The 0 is also the answer for an empty array. Leave it out, and an empty playlist
stops the program: `TypeError: Reduce of empty array with no initial value` (we tried it).

`map` can also turn each item into a new **object**, for example one that keeps only the title. Then put round brackets
around it: `songs.map((s) => ({ title: s.title }))`. Without them JavaScript takes the braces for the body of the function,
there is no `return`, and you get `[ undefined, undefined, undefined ]` (we tried both).

:::picture{name="conveyor-belt" concept="filter and map: a conveyor belt"}
Items ride the belt: one station keeps or drops them, the next turns each into something new.
:::
:::

:::step{type=example title="Worked example: titles of the short songs"}
```js
const titles = songs
  .filter((s) => s.seconds < 240)
  .map((s) => s.title.toUpperCase());
// ["NEON LANES"]
```

1. `filter` keeps the songs under 240 seconds: only Neon Lanes.
2. `map` turns each kept song into its title in capitals.
3. Chaining reads top to bottom like a sentence: take the songs, keep the short ones, turn each into a loud title.

Chaining methods works like Henry Ford's **assembly line** of 1913: each station does one small job and passes the
work on, and the finished result comes out at the end. Nobody at a station needs to know the whole car.

:::photo{src="/lesson-images/javascript/assembly-line.webp" alt="A black and white photo of workers standing along a moving assembly line at the Ford factory in 1913" credit="Ford Motor Company" license="Public domain" source="https://commons.wikimedia.org/wiki/File:Ford_assembly_line_-_1913.jpg"}
Ford's assembly line, 1913: one small job per station.
:::

:::

:::step{type=task task=passing title="Your turn: the passing marks"}
Open `marks.js` and make `passing(marks)` give back the marks of **40 or more**, in their original order. This is a job
for `filter`: one line can do it. (A loop with an `if` is a right answer too.)

`passing([72, 30, 90, 40, 39])` gives `[72, 90, 40]`.

```bash run
cd /workspace/11-array-methods && node marks.js
```

Before you start, both lines show the lists unchanged: the placeholders give back what they were given. When your
function works, the first line is `[ 72, 90, 40 ]`. Then press **Check**. It also tries marks with decimals (`39.5` is
still below 40), and a mark that comes twice, which belongs in the answer twice.

The usual slip: `> 40` instead of `>= 40`. That gives `[72, 90]` (we tried it): 40 itself is a pass and went missing.
The check notices and says so.
:::

:::step{type=try title="The puzzle, solved" file="11-array-methods/puzzle.js" line="2-4"}
Here is the secret: `map` calls your function with **three** values, not one: the item, its **position**, and the
whole array. An arrow function that only names one parameter simply ignores the other two. But `parseInt` has a
second parameter of its own: the **base** of the number (10 for normal numbers, 2 for binary).

So `map(parseInt)` really calls:

- `parseInt("10", 0)`: base 0 means "work it out", so 10.
- `parseInt("10", 1)`: base 1 does not exist, so `NaN`.
- `parseInt("10", 2)`: "10" in binary is **2**.

Run the fix. `puzzle.js` tries the puzzle first, and then two ways out:

```js
console.log(["10", "10", "10"].map(parseInt));
console.log(["10", "10", "10"].map((s) => parseInt(s)));
console.log(["10", "10", "10"].map(Number));
```

```bash run
cd /workspace/11-array-methods && node puzzle.js
```

```text
[ 10, NaN, 2 ]
[ 10, 10, 10 ]
[ 10, 10, 10 ]
```

Wrapping it in an arrow, `(s) => parseInt(s)`, passes only the item. `Number` takes just one parameter, so it is safe
too. (The three calls in the list above were each tried on their own: `10`, `NaN`, `2`. For fun, `parseInt("10", 36)`
is `36`: in base 36 the digits run 0 to 9 and then a to z.) The lesson: when you hand `map` a function written by
someone else, check what its extra parameters mean.
:::

:::step{type=concept title="Sorting by your own rule"}
`sort` takes a compare function (chapter 8). To sort by more than one rule, try the first, and fall back to the second
when the first says "equal" (0):

```js
people.sort((a, b) => a.age - b.age || a.name.localeCompare(b.name));
```

`||` uses the right side only when the left side is 0, a tie. `localeCompare` compares text the way a dictionary
does. And remember: `sort` changes the array, so sort a **copy**: `[...people].sort(...)`.

:::picture{name="line-up" concept="Sorting by your own rule"}
Line up by height; when two are the same height, by name.
:::
:::

:::step{type=predict title="Guess first"}
:::question
What does `[1, 2, 3].map((n) => n * 10).filter((n) => n > 15)` give?
:::
- [ ] `[10, 20, 30]`
- [x] `[20, 30]`
- [ ] `[2, 3]`
:::explain
`map` gives `[10, 20, 30]`, then `filter` keeps the ones over 15.
:::
:::

:::step{type=task task=sort_by_length title="Your turn: shortest first, ties alphabetical"}
In `marks.js`, make `sortByLength(words)` give back the words **shortest first**, and words of the same length in
**alphabetical** order, without changing the array it was given.

`sortByLength(["banana", "fig", "apple", "kiwi", "date"])` gives `["fig", "date", "kiwi", "apple", "banana"]`.

```bash run
cd /workspace/11-array-methods && node marks.js
```

The second line shows your answer and, after `from`, the array you were given: it should still start with `'banana'`.
Then press **Check**. It also tries a word that comes twice, and words with a capital letter: every word comes back just as
it was.

The usual slips, each one tried on a lab machine:

- No tie-break: sorting by length alone gives `['fig', 'kiwi', 'date', 'apple', 'banana']`. Kiwi and date are both
  4 letters long, and JavaScript's `sort` keeps equal items in the order they came in (it is **stable**, a promise
  since 2019), so kiwi stays first. Your compare function has a first rule, but no second one for a tie.
- Sorting `words` itself instead of a copy: the right answer, and the caller's array is now sorted too: after `from`,
  the line starts with `'fig'`. The check looks at the array afterwards.
:::

:::step{type=task task=top_artists title="Your turn: the artists of the year"}
In December, Mixtape has a small present for every listener: the names of the artists they spent the most time with. The
app has kept a record all year. Every time a song was played, it wrote down one object, such as
`{ artist: "The Lanes", title: "Neon Lanes", seconds: 198 }`.

Open `year.js` and make `topArtists(plays, n)` give back the names of the `n` artists with the most listening time, the
longest time first. At the bottom of the file stands a very short year, with six plays:

| Artist | What was played | Time |
|---|---|---|
| Blue Umbrella | Paper Boats twice, Rain Intro | 180 + 180 + 40 = 400 seconds |
| The Lanes | Neon Lanes, Slow Sunday | 198 + 312 = 510 seconds |
| Monsoon Club | Monsoon Drive | 245 seconds |

So the best two are `["The Lanes", "Blue Umbrella"]`. Blue Umbrella was played more often, but only the time counts.

And this is what happens in the special cases:

| Situation | The answer |
|---|---|
| two artists have the same time | the one that comes first in the alphabet stands first |
| there are fewer artists than `n` | all of them |
| nothing was played | `[]` |

The array `plays` belongs to the app. After the call, it is just as it was before.

This time you choose the way. Nobody tells you which method to take or where to begin, and there is more than one good
answer. You have learned everything that it takes, in this chapter and in the ones before it.

```bash run
cd /workspace/11-array-methods && node year.js
```

Before you start, it prints `[]`. When it prints `[ 'The Lanes', 'Blue Umbrella' ]`, press **Check**. It brings years of
its own, with other artists.
:::

:::step{type=predict title="Quick check (1 of 3)"}
:::question
Which method gives back a single value, not an array?
:::
- [ ] `filter`
- [ ] `map`
- [x] `reduce`
:::explain
`reduce` folds the whole array into one value, like a total.
:::
:::

:::step{type=predict title="Quick check (2 of 3)"}
:::question
What does `(n) => n + 1` give back, called with 4?
:::
- [x] `5`
- [ ] `undefined`, because there is no `return`
- [ ] A SyntaxError, because the braces are missing
:::explain
An arrow with a single expression after `=>` returns it automatically.
:::
:::

:::step{type=predict title="Quick check (3 of 3)"}
:::question
What does `find` give when nothing matches?
:::
- [ ] `[]`
- [x] `undefined`
- [ ] `-1`
:::explain
`find` gives the first match or `undefined`. `filter` would give an empty array, and `-1` is the answer of `indexOf`,
which looks for a position.
:::
:::

:::step{type=deep-dive title="Go deeper: some, every, flatMap and Object.groupBy"}
**some and every.** `marks.some((m) => m < 40)` asks "is any below 40?"; `every` asks "are all?".

**flatMap.** Like `map`, but each item may become several: `albums.flatMap((a) => a.songs)` gives one long list of
songs.

**Object.groupBy.** New in 2024: `Object.groupBy(songs, (s) => (s.seconds > 240 ? "long" : "short"))` sorts songs
into named groups in one line: `long` holds Monsoon Drive and Slow Sunday, `short` holds Neon Lanes (we tried it). Node
puts `[Object: null prototype]` in front when it prints the result: this object cannot reach the few built-in names that
other objects can (the trap of chapter 10).
:::

:::step{type=recap title="What you can do now"}
You can now:

- Write arrow functions, and know when they return automatically.
- Use `filter`, `map`, `find` and `reduce`, and chain them so code reads like a sentence.
- Sort by your own rule with a compare function and a tie-break, on a copy.
- Find your own way from a long list of records to a short answer.
- Explain why `map(parseInt)` gives `[10, NaN, 2]`, and fix it.

:::photo{src="/lesson-images/javascript/js-11-sketch.webp" alt="Sketchnote: Array methods and arrows. filter, map, find and reduce call a small arrow function for every item and build something new; they leave the original array as it was. Flow: the array, filter keeps this one, map says what it becomes, reduce makes one value, the result. Remember: an arrow like n goes to n times 2 returns by itself, with braces you need return; find gives the first match or undefined; map passes item, position and array to your function; sort changes the array, sort a copy and add a tie-break." ai="true"}
One page of notes for this chapter.
:::

Next, chapter 12: comparing arrays and closures, so Mixtape can tell two playlists apart and give every track an id.
:::

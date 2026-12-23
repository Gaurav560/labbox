:::step{type=story title="Is the number 1 the same key as the text 1?"}
Mixtape wants to know which song was played most. That means counting: one tally per song title. JavaScript objects
make a fine tally sheet, with the title as the label and the count as the value.

Counting things is one of the oldest jobs computers were built for. For the 1890 US census, Herman Hollerith's
**tabulating machine** counted nearly 63 million people from **punched cards** (stiff cards with holes in set places,
one card per person), with a dial for each category: a tally, one per key. The census of 1880, worked out by hand, had
taken more than eight years. With the machines, the count of 1890 was done in six months, and all its details in two
years (the numbers come from IBM's own history). His company merged with others in 1911 into a firm renamed IBM in 1924.

:::photo{src="/lesson-images/javascript/hollerith.webp" alt="A black and white photo of a man seated at a Hollerith tabulating machine, a desk with a wall of round counting dials" credit="U.S. Census Bureau" license="Public domain" source="https://commons.wikimedia.org/wiki/File:1902_Hollerith_electric_tabulating_machine.jpg"}
A Hollerith tabulating machine, 1902: a dial per category, counting.
:::

But objects have a secret. Store something under the number `1`, then store something else under the text `"1"`,
and ask how many entries there are. Two, surely: a number is not text. JavaScript says one. Today you find out why,
and meet the two tools JavaScript added for exactly these jobs: **Set** and **Map**.

:::mission
Write `wordCounts`, which counts how often each word appears, and `commonItems`, which finds what two lists share.
:::
:::

:::step{type=concept title="An object as a dictionary"}
An object can be used as a **dictionary**: look a value up by its key. To count, read the count so far, add one,
and store it back:

```js
const counts = {};
counts[key] = (counts[key] ?? 0) + 1;
```

`counts[key] ?? 0` means "the count so far, or 0 if this key has never been seen" (chapter 4's `??`). The square
brackets are needed because the key is in a variable. Leave out the `?? 0` and the first count is `undefined + 1`,
which is `NaN`: two plays of the same title gave `{ jelly: NaN }` when we tried it.

:::picture{name="phone-book" code='counts[key]' concept="An object as a dictionary"}
Look a value up by its name, like a number in a phone book.
:::
:::

:::step{type=try title="Which song was played most?" file="10-counting/plays.js" line="2-22"}
Open `plays.js` and run it:

```bash run
cd /workspace/10-counting && node plays.js
```

```text
{ 'Neon Lanes': 3, 'Monsoon Drive': 1 }
Set(2) { 'Neon Lanes', 'Monsoon Drive' } 2 false
Neon Lanes 3
```

The first line is the tally: Neon Lanes was played 3 times. Its two keys stand in quotes, because these titles have a
space in them; Node prints a key that is one plain word, like `jelly`, without quotes. With quotes or without, every key
of an object is **text**. Keep that in mind; it is the answer to the puzzle.

The second line is a **Set**, made from the same list of plays: `new Set(plays)`. A Set keeps **each value once**,
so four plays became two titles. `size` counts them, and `has` asks "is this one in there?" in an instant.

The third line answers Mixtape's question: the song played most, and how often. The next step shows how the program
found it.
:::

:::step{type=example title="Worked example: the winner of the tally" file="10-counting/plays.js" line="13-22"}
The tally is made. Now the program has to look at every entry and find the biggest count:

```js
let best = "";
let most = 0;
for (const [title, count] of Object.entries(counts)) {
  if (count > most) {
    best = title;
    most = count;
  }
}
console.log(best, most);   // Neon Lanes 3
```

1. A `for...of` loop cannot walk through an object itself. `Object.entries(counts)` turns it into a list of pairs, a key
   and its value: `[["Neon Lanes", 3], ["Monsoon Drive", 1]]`.
2. `const [title, count]` takes each pair apart: the first item gets the name `title`, the second one the name `count`.
   Taking a list apart in this way is called **destructuring**.
3. `best` and `most` hold the winner **so far**. When an entry beats it, both change. This is the idea of `longestTitle`
   from chapter 6, with a count in place of a length.

:::trace{title="the winner of the tally"}
| title | count | count > most? | best, most after |
|---|---|---|---|
| Neon Lanes | 3 | 3 > 0, yes | Neon Lanes, 3 |
| Monsoon Drive | 1 | 1 > 3, no | Neon Lanes, 3 |
:::

What happens in a tie? With `>`, the title that comes first keeps its place; with `>=`, the last one wins (we tried
both, with two plays of each song).
:::

:::step{type=example title="Worked example: count the letters"}
```js
function letterCounts(word) {
  const counts = {};
  for (const ch of word.toLowerCase()) {
    counts[ch] = (counts[ch] ?? 0) + 1;
  }
  return counts;
}

letterCounts("Noon")   // { n: 2, o: 2 }
```

:::trace{title="letterCounts with Noon"}
| ch | counts[ch] ?? 0 | counts after |
|---|---|---|
| n | 0 | { n: 1 } |
| o | 0 | { n: 1, o: 1 } |
| o | 1 | { n: 1, o: 2 } |
| n | 1 | { n: 2, o: 2 } |
:::

1. Lower-case first, so `N` and `n` count as the same letter.
2. Read, add one, store back: the same line every counting problem uses.
:::

:::step{type=task task=word_counts title="Your turn: count each word"}
Open `counting.js` and make `wordCounts(words)` give back an object of each word, in **lower case**, to how many times
it appears. Capitals should not matter.

`wordCounts(["jelly", "Cookie", "JELLY", "jelly"])` gives `{ jelly: 3, cookie: 1 }`, and no words give `{}`.

```bash run
cd /workspace/10-counting && node counting.js
```

Before you start it prints `{}` and `[]`: the placeholders. Then press **Check**.

The usual slip: counting without lower-casing. That gives `{ jelly: 2, Cookie: 1, JELLY: 1 }` (we tried it): three
keys where there should be two. The check spots the `JELLY` key and tells you.
:::

:::step{type=try title="A number key and a text key" file="10-counting/keys.js" line="2-10"}
Now the puzzle. Open `keys.js`:

```js
const box = {};
box[1] = "the number one";
box["1"] = "the text one";
console.log(box, Object.keys(box));

const map = new Map();
map.set(1, "the number one");
map.set("1", "the text one");
console.log(map.size, map.get(1), map.get("1"));
```

```bash run
cd /workspace/10-counting && node keys.js
```

```text
{ '1': 'the text one' } [ '1' ]
2 the number one the text one
```

An object turns **every number you use as a key into text**. `box[1]` quietly became `box["1"]`, so the second line
overwrote the first: one entry. A **Map** keeps keys exactly as they are, numbers as numbers and text as text: two
entries. Use a Map when your keys are not text, or when you add and remove keys all the time. The next step does both.
:::

:::step{type=try title="A Map at work: who is listening?" file="10-counting/listeners.js" line="2-14"}
Mixtape wants to know who is listening to what right now. Every listener has a number, people come and go, and songs
change. Open `listeners.js`:

```js
const playing = new Map();
playing.set(7, "Neon Lanes");
playing.set(12, "Slow Sunday");
playing.set(7, "Monsoon Drive");
console.log(playing.size, playing.get(7));

playing.delete(12);
console.log(playing.has(12), playing.get(12));

playing.set(3, "Rainy Evening");
for (const [listener, title] of playing) {
  console.log(listener, title);
}
```

```bash run
cd /workspace/10-counting && node listeners.js
```

```text
2 Monsoon Drive
false undefined
7 Monsoon Drive
3 Rainy Evening
```

- `set(key, value)` stores an entry. A second `set` with the same key replaces the value: listener 7 went on to another
  song, and the size is still 2.
- `delete(key)` removes an entry: listener 12 closed the app. After that, `has` says `false`, and `get` gives
  `undefined`, as for a missing property.
- A `for...of` loop can walk through a Map as it is, without `Object.entries`. Each lap gives a pair, a key and its
  value, in the order in which the keys were added: 7 before 3. (An object would print 3 first: it puts keys that are
  whole numbers in order of size.)

The same jobs, side by side:

| Job | Object | Map |
|---|---|---|
| keys | always text | anything, kept as it is |
| store and read | `o[key] = value`, `o[key]` | `map.set(key, value)`, `map.get(key)` |
| remove an entry | `delete o[key]` | `map.delete(key)` |
| how many entries | `Object.keys(o).length` | `map.size` |
| walk through them | `Object.entries(o)` | the Map itself |

One slip to know: square brackets on a Map make no entry. After `playing[5] = "Neon Lanes"`, the size is the same as
before, and `playing.get(5)` is `undefined` (we tried it). A Map is filled with `set` only.
:::

:::step{type=concept title="A Set: each value once"}
A **Set** is a collection that never holds the same value twice:

```js
const guests = new Set(["Asha", "Riya", "Asha"]);
guests.size           // 2
guests.has("Riya")    // true
guests.add("Kabir");
[...guests]           // ["Asha", "Riya", "Kabir"]: back to an array
```

`has` stays fast however big the Set grows, which makes Sets perfect for "is it in there?" questions. We measured
it on the lab machine with a million numbers, looking for the last one: the array's `includes` took about 1.5 ms per
question, because it walks the whole list; the Set's `has` took well under a thousandth of a millisecond, because a
Set finds a value from the value itself, without walking. (Your numbers will differ; the gap will not.)

:::picture{name="guest-list" concept="A Set: each value once"}
Each guest is on the list once, however many times their name is written down.
:::
:::

:::step{type=predict title="Guess first"}
:::question
What is `new Set([3, 1, 3, 3, 1]).size`?
:::
- [x] `2`
- [ ] `5`
- [ ] `3`
:::explain
A Set keeps each value once: only 3 and 1 are left.
:::
:::

:::step{type=task task=common_items title="Your turn: what two lists share"}
In `counting.js`, make `commonItems(a, b)` give back the items that are in **both** arrays, each once, sorted.

`commonItems(["toast", "cookie", "mint"], ["mint", "toast", "jelly"])` gives `["mint", "toast"]`.

You ask the same question for every item of `a`: is it in `b` too? That is the question a Set answers. And an item that
stands in `a` twice still belongs in the answer once.

```bash run
cd /workspace/10-counting && node counting.js
```

Then press **Check**.

The usual slips, each one tried on a lab machine: forgetting to sort, which gives `['toast', 'mint']`, the order of
the first list; and forgetting "each once". The check also tries `["b", "a", "b"]` and `["b", "b", "a"]`, where
keeping every shared item of the first list gives `['b', 'a', 'b']`. The right answer there is `['a', 'b']`.
:::

:::step{type=predict title="Quick check (1 of 4)"}
:::question
What does `(counts.x ?? 0) + 1` give when `counts` has no `x`?
:::
- [ ] `NaN`
- [x] `1`
- [ ] `0`
:::explain
The missing key is `undefined`, `??` replaces it with 0, and 0 + 1 is 1.
:::
:::

:::step{type=predict title="Quick check (2 of 4)"}
:::question
In an object, are `o[2]` and `o["2"]` the same entry?
:::
- [ ] No: one key is a number, the other is text
- [ ] No: `o[2]` is the third entry, as in an array
- [x] Yes: both keys are the text `"2"`
:::explain
The number is turned into the text `"2"`, so both lines use one entry. A Map would keep them apart. And an object has no
numbered slots: `o[2]` looks for a key, not for a place.
:::
:::

:::step{type=predict title="Quick check (3 of 4)"}
:::question
`const m = new Map(); m.set("a", 1); m.delete("a");` What does `m.get("a")` give now?
:::
- [x] `undefined`
- [ ] `1`
- [ ] An error: there is no `a`
:::explain
`delete` took the entry out. A Map that does not have the key answers `undefined`, just like an object without the
property. It is not an error.
:::
:::

:::step{type=predict title="Quick check (4 of 4)"}
:::question
How do you turn a Set back into an array?
:::
- [x] `[...set]`
- [ ] `set.toArray()`
- [ ] `Array(set)`
:::explain
The spread walks the Set and puts each value into a new array. A Set has no `toArray`, and `Array(set)` makes an array
with one item: the whole Set (we tried both).
:::
:::

:::step{type=deep-dive title="Go deeper: more about Maps and Sets, a trap in objects, and WeakMap"}
**From an object to a Map, and back.** `new Map(Object.entries(counts))` makes a Map with the same entries, and
`Object.fromEntries(map)` makes an object again. You need the second one before you save a Map as JSON (chapter 13):
`JSON.stringify` turns a Map itself into `{}`, with nothing in it.

**More Map tools.** `map.keys()` and `map.values()` walk through only the keys or only the values, and `map.clear()`
removes everything.

**Objects as keys.** A key of a Map can be an object too, such as a whole listener record. The Map then finds the value
only for that very object. A second object that looks the same is another key, and `get` gives `undefined`.

**Sets can be compared.** `new Set([1, 2, 3]).intersection(new Set([2, 3, 4]))` gives a new Set with what both have, 2
and 3. In the same way, `union` gives everything from both, 1 to 4, and `difference` what only the first one has, 1. (We
ran every line of these four paragraphs.)

**A trap in plain objects.** An object made with `{}` can also reach a few built-in names, such as `constructor`, which
`Object.keys` does not show. So the count of the word "constructor" does not start at 0: counting it twice gave a
strange long text instead of 2 (we tried it). A Map starts truly empty and gave 2. When the keys can be any text a
stranger types, count with a Map.

**WeakMap.** A Map that takes objects as keys, not text or numbers, and lets those objects be cleaned out of memory when
nothing else uses them. Libraries use it to attach extra data to objects they do not own.
:::

:::step{type=recap title="What you can do now"}
You can now:

- Count anything with an object: `counts[key] = (counts[key] ?? 0) + 1`.
- Explain that object keys are always text, so `1` and `"1"` collide.
- Use a Set to keep each value once and answer "is it in there?" quickly.
- Walk through a tally with `Object.entries` and find its biggest count.
- Use a Map when keys are not text, or come and go: `set`, `get`, `has`, `delete`, `size`, and a loop over its entries.

:::photo{src="/lesson-images/javascript/js-10-sketch.webp" alt="Sketchnote: Counting with objects, Sets and Maps. To count, read the count so far (or 0), add one, and store it back under the key. Flow: take the next item, make the key the same case, counts of key or 0, add 1 and store it, next item. Remember: object keys are always text, 1 and the text 1 are one key; a Map keeps keys as they are, numbers as numbers; a Set keeps each value once, has() stays fast; spreading a Set into square brackets turns it back into an array." ai="true"}
One page of notes for this chapter.
:::

Next, chapter 11: array methods and arrow functions, and a famous JavaScript puzzle.
:::

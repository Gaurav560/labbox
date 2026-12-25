:::step{type=story title="How can a const change?"}
In chapter 3 you learned that a `const` name always points at the same value. So what do you think happens here?

```js
const song = { title: "Monsoon Drive", liked: false };
song.liked = true;
```

No error. The song is now liked. A `const` that changed? (We ran it: no error at all.) By the end of this chapter you
will see that nothing broke the rule, and you will understand one of the most important ideas in JavaScript: names point
at things.

A song is more than a title. It has a length, a like, a count of plays. An **object** keeps all of that together,
each value with a label.

:::mission
Write `cartTotal`, which adds up a shopping cart of objects, and `withDiscount`, which makes a new, cheaper item
without touching the original.
:::
:::

:::step{type=concept title="An object is a record with labels"}
An **object** holds named values, called **properties**:

```js
const song = { title: "Monsoon Drive", seconds: 245, liked: false };
song.title          // "Monsoon Drive"
song["seconds"]     // 245: the same thing, with the name as text
song.liked = true;  // change a property
song.plays = 1;     // add a new one
```

The braces `{ }` hold the properties, each written `name: value`, with commas between them. Use the dot when you
know the name while writing the code; use `["..."]` when the name is in a variable: with `const key = "seconds";`,
`song[key]` is `245`.

There is also a short way to take several properties out at once: `const { title, seconds } = song;` makes two
variables, `title` and `seconds`, with the values of the two properties. It is called **destructuring**. Real code is
full of it, and you will use it from chapter 13 on.

:::picture{name="form-card" concept="An object is a record with labels"}
An object is a filled-in form: every value sits next to its label.
:::
:::

:::step{type=try title="One song, as an object" file="09-objects/song.js" line="2-8"}
Open `song.js`. It begins like this:

```js
const song = { title: "Monsoon Drive", seconds: 245, liked: false };
console.log(song.title, song["seconds"]);

song.liked = true;
song.plays = 1;
console.log(song);
console.log(song.artist);
```

```bash run
cd /workspace/09-objects && node song.js
```

```text
Monsoon Drive 245
{ title: 'Monsoon Drive', seconds: 245, liked: true, plays: 1 }
undefined
99
99 0
```

Line two shows the song after the changes: `liked` is now `true`, and `plays`, which was not there at the start, was
added just by giving it a value. Line three asked for `song.artist`, which was never set: `undefined`, not an error.
Typos in property names fail just as quietly: `song.tilte` is `undefined` too.
:::

:::step{type=concept title="Copy, then change" file="09-objects/song.js" line="10-15"}
Now the last two lines of the output, and the answer to the puzzle:

```js
const same = song;
same.plays = 99;
console.log(song.plays);       // 99

const copy = { ...song, plays: 0 };
console.log(song.plays, copy.plays);   // 99 0
```

A variable does not **contain** an object; it **points at** it, like the address of a house. `const` fixes the
address: `song` will always point at this one object. But you can still move the furniture around inside. That is why
`song.liked = true` is allowed, and `song = {}` is not.

And it explains `same`: `const same = song` copied the address, not the house, so `same.plays = 99` changed the one
and only song (the same idea as arrays in chapter 8). To get a real copy, spread it: `{ ...song, plays: 0 }` builds
a **new** object with every property of `song`, then sets `plays` to 0 on the new one only. The order counts, because
the last one wins: `{ plays: 0, ...song }` writes the 0 first and then copies the old 99 over it (we tried it).

:::picture{name="photocopy" concept="Copy, then change"}
Change the photocopy, and the original page stays as it was.
:::
:::

:::step{type=concept title="Arrays of objects"}
Most real data is a list of records: an array of objects.

```js
const cart = [
  { name: "earphones", price: 799, qty: 1 },
  { name: "cable", price: 150, qty: 2 },
];
for (const line of cart) {
  console.log(line.qty, "x", line.name);
}
```

It prints `1 x earphones` and `2 x cable` (we ran it). On every lap, `line` is one whole record, and the dot reads the
property you need. Shopping carts, playlists and invoices usually look like this.

:::picture{name="cart-shelves" concept="Arrays of objects"}
Each shelf in the cart holds one record with the same labels.
:::
:::

:::step{type=example title="Worked example: the titles of the songs you like"}
```js
function likedTitles(songs) {
  const titles = [];
  for (const song of songs) {
    if (song.liked) {
      titles.push(song.title);
    }
  }
  return titles;
}

likedTitles([
  { title: "Monsoon Drive", liked: true },
  { title: "Neon Lanes", liked: false },
  { title: "Paper Boats", liked: true },
])   // ["Monsoon Drive", "Paper Boats"]
```

1. On every lap, `song` is one whole object, with everything that belongs to it.
2. One property decides: `song.liked` is `true` or `false` already, so it can stand in the `if` alone.
3. Another property is what you want to keep: `song.title` goes into the new array (chapter 8). The rest of the object
   stays where it was.
4. An empty playlist gives `[]`, because the loop never runs.

Your first task goes through a list of objects as well. There, each object holds two numbers, and in the end you want
only one.
:::

:::step{type=task task=cart_total title="Your turn: the cart total"}
Open `cart.js` and make `cartTotal(cart)` add up `price * qty` for every line of the cart.

`cartTotal([{ price: 20, qty: 2 }, { price: 15, qty: 1 }])` gives `55`, and `cartTotal([])` gives `0`.

```bash run
cd /workspace/09-objects && node cart.js
```

Before you start, the first line is `0`; when your function works, it is `55`. The second line belongs to the next
task. Then press **Check**.

The usual slip: adding the prices and forgetting `qty`. That gives `35` for the cart above, and the check notices
that exact number and tells you to multiply first. The check also tries a decimal price, 12.5 times 3.
:::

:::step{type=predict title="Guess first"}
:::question
`const a = { n: 1 }; const b = a; b.n = 2;` What is `a.n`?
:::
- [ ] `1`
- [ ] An error, because `a` is const
- [x] `2`
:::explain
`a` and `b` point at the same object. `const` stops `a` pointing elsewhere; it does not freeze the object.
:::
:::

:::step{type=task task=with_discount title="Your turn: a cheaper copy"}
In `cart.js`, make `withDiscount(item, percent)` give back a **new** item with the price lowered by `percent`, rounded
to two decimals. The item it was given must not change.

`withDiscount({ name: "jelly", price: 20 }, 10)` gives `{ name: "jelly", price: 18 }`, and the original still costs 20.
Lowering a price by 10 percent means keeping 90 of every 100. Work that out from `percent` first, then round to two
decimals the way chapter 3 rounded to one, with 100 in place of 10: 19.99 with 10 percent off is `17.991` before
rounding, `17.99` after (we tried it).

```bash run
cd /workspace/09-objects && node cart.js
```

The second line shows your answer and, after `from`, the item you were given. When your function works, it reads
`{ name: 'jelly', price: 18 } from { name: 'jelly', price: 20 }`. Then press **Check**.

The usual slips, each one tried on a lab machine:

- Changing the item and returning it: `item.price = ...; return item;` gives the right answer, `{ name: 'jelly',
  price: 18 }`, but the item after `from` now says 18 too. The check looks at the original afterwards.
- A new object without `...item`: `{ price: 18 }` has lost its name, and the check tells you to keep every other
  field.
- Subtracting the percent as if it were rupees: `price - percent` gives 10 for the jelly and 949 for a 999 bag at 50
  percent off. Percent means "out of each hundred".
:::

:::step{type=predict title="Quick check (1 of 3)"}
:::question
What does `song.artist` give when the object has no `artist`?
:::
- [x] `undefined`
- [ ] `null`
- [ ] A TypeError
:::explain
A missing property is `undefined`. That is also why typos in property names are hard to spot.
:::
:::

:::step{type=predict title="Quick check (2 of 3)"}
:::question
Which line makes a real copy of `song`?
:::
- [ ] `const c = song;`
- [x] `const c = { ...song };`
- [ ] `const c = { song };`
:::explain
The spread builds a new object with every property of `song`. Plain `=` copies only the address. And `{ song }` is an
object with a single property, called `song`, that points at the same song.
:::
:::

:::step{type=predict title="Quick check (3 of 3)"}
:::question
`const p = { x: 1 };` Which line is an error?
:::
- [ ] `p.x = 2;`
- [ ] `p.y = 3;`
- [x] `p = { x: 2 };`
:::explain
`const` stops the name pointing at a different object: `p = { x: 2 }` fails with `TypeError: Assignment to constant
variable.` (we tried it). Changing the object's own properties is allowed.
:::
:::

:::step{type=deep-dive title="Go deeper: shallow copies, Object.freeze and destructuring"}
**Shallow copies.** `{ ...song }` copies one level. If a property is itself an object (say `song.album`), the copy
and the original still share that inner object: changing `copy.album.name` changed `song.album.name` too (we tried
it). `structuredClone(song)` copies the data on every level, all the way down.

**Object.freeze.** `Object.freeze(song)` really does stop changes. Normally an assignment to a frozen object is
silently ignored. In **strict mode** (a stricter set of rules a file turns on with the line `"use strict";` at its
top), it is an error instead: `TypeError: Cannot assign to read only property 'x' of object '#<Object>'` (we tried
both).

**Destructuring with a new name, and with the rest.** `const { title: name } = song;` takes `title` and calls it `name`.
`const { title, ...others } = song;` puts all the other properties into a new object, `others`. The array version takes
items by their position: `const [first, second] = playlist;` (chapter 10).
:::

:::step{type=recap title="What you can do now"}
You can now:

- Build objects with labelled properties, and read, change and add them with `.` or `["..."]`.
- Loop over an array of objects, the shape of most real data.
- Explain that variables point at objects, so `const` does not freeze an object.
- Copy with `{ ...item }` before changing something that belongs to someone else.

:::photo{src="/lesson-images/javascript/js-09-sketch.webp" alt="Sketchnote: Objects. An object keeps named values, called properties, together; a variable does not hold the object, it points at it. Flow: read with a dot or square brackets, change or add a property, loop over an array of objects, copy with spread, change only the copy. Remember: a missing property is undefined, not an error; const fixes where the name points, not what is inside; equals gives a second name to the same object; spread copies one level deep, structuredClone copies all." ai="true"}
One page of notes for this chapter.
:::

Next, chapter 10: counting with objects, sets and maps, and why the number 1 and the text "1" are the same key.
:::

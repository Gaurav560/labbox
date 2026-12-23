:::step{type=story title="Is 0.1 + 0.2 equal to 0.3?"}
Ask any person, and they say yes. Ask JavaScript:

```text
0.30000000000000004
```

Does a tiny leftover like that ever matter? On 25 February 1991, at Dhahran in Saudi Arabia, a **Patriot**
air-defence system was protecting the area. It counted time in tenths of a second, and stored one tenth in a box of
24 **binary** digits (binary: only 0s and 1s, the way computers store everything). A tenth cannot be written exactly
in binary, so every tick lost a tiny sliver. After about 100 hours switched on, its clock was off by about a third of
a second (0.34 s). For a missile moving that fast, a third of a second meant looking in the wrong part of the sky. It
lost track of an incoming Scud missile, which hit an army barracks; 28 soldiers died. Small errors add up.

:::photo{src="/lesson-images/javascript/patriot.webp" alt="A Patriot missile launcher, a large angled box of missile tubes on a vehicle, in the desert during the Gulf War" credit="U.S. Army" license="Public domain" source="https://commons.wikimedia.org/wiki/File:Patriot_missile_launcher_during_the_Gulf_War.jpg"}
A Patriot launcher, 1991: a tiny error in storing one tenth, after 100 hours, became a third of a second.
:::

The Patriot's numbers were not the same kind as JavaScript's, but the root is the same: a tenth has no exact binary
form. And `0.30000000000000004` is not a bug in JavaScript: Python and Java print exactly the same, because they all
use the same standard way of storing decimals (called IEEE 754). But JavaScript has a few more
surprises of its own, and they all come from one question: what **type** of value is this? A number? Text? Nothing at
all? By the end of this chapter, five very strange lines will make complete sense.

:::mission
Write `percent`, a safe percentage that never divides by zero, and `formatRupees`, which shows an amount of money
exactly right.
:::
:::

:::step{type=concept title="Variables: names for values"}
A **variable** is a name for a value, so you can use it later:

```js
const title = "Monsoon Drive";   // text, called a string
const seconds = 245;             // a number
let playing = true;              // a boolean: true or false
playing = false;                 // let can change later
```

- `const` means the name always points at the same value. Use it by default.
- `let` is for values that will change, like a counter or a running total.

What happens when you change a `const` anyway? We tried it: after `const seconds = 245;`, the line `seconds = 250;`
stopped the program with `TypeError: Assignment to constant variable.` When you meet that message, make the name with
`let` if its value has to change.

:::picture{name="labelled-jars" concept="Variables: names for values"}
The labels are the names. The picture sorts whole numbers and decimals into different jars; JavaScript calls both
17 and 12.50 type `number`.
:::
:::

:::step{type=try title="Five lines, five surprises" file="03-values-and-types/surprises.js" line="2-6"}
Open `surprises.js` and run it:

```js
console.log(0.1 + 0.2);
console.log("5" + 5, "5" * 2);
console.log(typeof 42, typeof "42", typeof null);
console.log(5 == "5", 5 === "5");
console.log(10 / 0, "abc" * 2);
```

```bash run
cd /workspace/03-values-and-types && node surprises.js
```

```text
0.30000000000000004
55 10
number string object
true false
Infinity NaN
```

Every line looks wrong. Every line has a reason. Let's take them one at a time.
:::

:::step{type=concept title="typeof, and the + trap"}
`typeof` tells you a value's type: `typeof 42` is `"number"`, `typeof "42"` is `"string"`.

Now line 2. `+` does two jobs: it **adds** numbers and **joins** text. When one side is text, joining wins, so
`"5" + 5` turns the 5 into text and gives `"55"`. But `*` only means multiply, so `"5" * 2` turns the text into a
number and gives `10`.

What a person types into a form, or what you read from a text file, arrives as **text**, even when it looks like a
number. Turn it into a number before doing sums: `Number("5") + 3` is `8`. There are functions for every direction (we
ran each line):

| Code | Gives | Good to know |
|---|---|---|
| `Number("245")` | `245` | the whole text has to be a number |
| `Number("245 seconds")` | `NaN` | "Not a Number": there is more about it in the next step |
| `Number("")` | `0` | not `NaN`: an empty form field quietly becomes zero |
| `parseInt("245 seconds")` | `245` | reads the whole number at the start and ignores the rest |
| `String(245)` | `"245"` | the other way: a number becomes text |
| `Boolean(245)`, `Boolean(0)` | `true`, `false` | chapter 4 shows which values count as true |

:::picture{name="glue-vs-add" concept="typeof, and the + trap"}
Two number blocks add up, while two text tiles fit together end to end.
:::
:::

:::step{type=concept title="The other three surprises"}
**`typeof null` is `"object"`.** `null` means "deliberately nothing". Calling it an object is a mistake from the very
first version of JavaScript, in 1995. A proposal to fix it was turned down, because existing websites depend on it,
so it stays.

**`5 == "5"` is `true`, `5 === "5"` is `false`.** The double `==` converts types before comparing, so text and a
number can be "equal". The triple `===` compares type **and** value. Always use `===`; chapter 4 shows why.

**`10 / 0` is `Infinity`, and `"abc" * 2` is `NaN`.** JavaScript does not crash on bad maths: it gives special number
values instead (`-10 / 0` is `-Infinity`). `NaN` (Not a Number) is so strange that it is not even equal to itself:
`NaN === NaN` is `false`. So `x === NaN` can never find it. Ask `Number.isNaN(x)` instead: `Number.isNaN("abc" * 2)` is
`true`.

And the first line: computers store decimals in binary, where 0.1 cannot be written exactly, just as 1/3 cannot be
written exactly in decimals (0.3333...). The tiny leftover shows up.
:::

:::step{type=example title="Worked example: an average, rounded"}
JavaScript has one number type for whole numbers and decimals. To round to one decimal:

```js
function average(a, b, c) {
  const exact = (a + b + c) / 3;
  return Math.round(exact * 10) / 10;
}

average(7, 8, 8)   // 7.7
```

1. Work out the exact value: `23 / 3` is `7.666...`.
2. Multiply by 10 (`76.66...`), round with `Math.round`, which gives the nearest whole number (`77`), then divide by
   10: `7.7`.
3. The same trick with 100 gives two decimals.
:::

:::step{type=example title="Worked example: a question before the division"}
Mixtape has 12 songs in the queue and 5 listeners. How many songs may each of them choose? That is a division, and a
division needs care: with no listeners it would be `12 / 0`, which is `Infinity`. JavaScript reports no error, so the
function has to ask first:

```js
function songsEach(songs, listeners) {
  if (listeners === 0) {
    return "nobody is listening";
  }
  return Math.floor(songs / listeners);
}

songsEach(12, 5)   // 2
songsEach(12, 0)   // "nobody is listening"
```

`if` is new here. It runs the lines between its `{` and `}` only when the question in its round brackets is `true`.

1. `listeners === 0` is the question: is the number of listeners 0? Three equals signs **compare**. A single `=` would
   store 0 in `listeners`, and that is something else.
2. With 0 listeners the answer is `true`, so the block runs. Its `return` gives the text back and **ends the function
   right there**. The division on the last line is never reached.
3. With 5 listeners the answer is `false`. JavaScript skips the block and goes on below it: `12 / 5` is `2.4`, and
   `Math.floor` rounds it down to 2 (chapter 2).

A question like this at the top of a function is called a **guard**: it deals with the special case first, and the rest
of the function no longer has to think about it. Chapter 4 is all about `if`. For your first task, this much is enough.
:::

:::step{type=predict title="Guess first"}
:::question
What does `0 / 0` give in JavaScript?
:::
- [ ] `0`
- [ ] `Infinity`
- [x] `NaN`
:::explain
Zero divided by zero has no answer, and JavaScript says so with `NaN` instead of stopping. A number above 0 divided by
zero gives `Infinity`, and a number below 0 gives `-Infinity`.
:::
:::

:::step{type=task task=percent title="Your turn: a safe percentage"}
Open `numbers.js` and make `percent(scored, total)` give back `scored` as a percentage of `total`, rounded to one
decimal. When `total` is `0`, give back `0`.

`percent(45, 50)` gives `90`, `percent(1, 3)` gives `33.3`, and `percent(7, 0)` gives `0`.

```bash run
cd /workspace/03-values-and-types && node numbers.js
```

Before you start, it prints `-1 -1 -1` and an empty line: the placeholders. Then press **Check**.

The usual slips, each one tried on a lab machine:

- `Math.round(scored / total * 100)` rounds to a whole number: `percent(1, 3)` gives `33`, not `33.3`. Multiply by 10
  before rounding and divide by 10 after, as in the worked example.
- `(scored / total * 100).toFixed(1)` looks right, `33.3`, but `toFixed` (the next step explains it) gives back
  **text**, `"33.3"`, and the check wants a number.
- No guard for a total of 0: `percent(7, 0)` gives `Infinity`.
- One `=` in the guard's question instead of three. It does not ask, it **stores**: `total` becomes 0, and now even
  `percent(45, 50)` gives `Infinity`.
:::

:::step{type=concept title="Money: whole paise, shown as rupees"}
Because decimals are not exact, programs that handle money often count it in **whole paise** (or cents), and only turn
it into rupees for display:

```js
const paise = 1999;             // the amount you calculate with: a whole number
const rupees = paise / 100;     // 19.99, only for showing
```

A price needs two decimals every time, also when they are zeros. `toFixed(2)` does that. It is called on a number and
gives back **text** with exactly two decimals:

```js
const price = 7;
price.toFixed(2)    // "7.00"
(2.5).toFixed(2)    // "2.50"
```

When you write the number itself in front of the dot, put round brackets around it, as in the last line. Without them,
`7.toFixed(2)` is a SyntaxError (we tried it): JavaScript takes the first dot for a decimal point.

:::picture{name="coin-jar" concept="Money: whole paise, shown as rupees"}
Keep 1,999 whole paise in the calculation and write ₹19.99 on the price label.
:::
:::

:::step{type=task task=format_rupees title="Your turn: show an amount in rupees"}
In `numbers.js`, make `formatRupees(paise)` return the amount as text with the ₹ sign and two decimals:
`formatRupees(1250)` gives `"₹12.50"`, and `formatRupees(5)` gives `"₹0.05"`. Big amounts get no commas:
`formatRupees(120000)` gives `"₹1200.00"`.

The ₹ sign may be missing on your keyboard: copy it from this page. It is a character like any letter, so it can stand
in your text, inside quotes or backticks.

```bash run
cd /workspace/03-values-and-types && node numbers.js
```

Then press **Check**.

The usual slip: `"₹" + paise / 100` with no `toFixed`. It gives `"₹12.5"` (we tried it): a plain number drops the
last zero. `toFixed(2)` is what keeps it.
:::

:::step{type=predict title="Quick check (1 of 3)"}
:::question
What does `"5" + 3` give?
:::
- [ ] `8`
- [x] `"53"`
- [ ] `NaN`
:::explain
With text on one side, `+` joins, so the 3 becomes text.
:::
:::

:::step{type=predict title="Quick check (2 of 3)"}
:::question
Which comparison is `false`?
:::
- [x] `5 === "5"`
- [ ] `5 == "5"`
- [ ] `5 === 5`
:::explain
`===` checks the type too: a number is never the same as a string.
:::
:::

:::step{type=predict title="Quick check (3 of 3)"}
:::question
Why keep money as whole paise?
:::
- [ ] Whole numbers take up much less memory than decimals
- [ ] `toFixed(2)` works only on whole numbers
- [x] Decimal maths is not exact, so totals would drift
:::explain
`0.1 + 0.2` is not exactly `0.3`, and in a long sum such errors add up. Whole numbers stay exact. They are the same
type, `number`, so they take no less memory, and `toFixed` works on any number.
:::
:::

:::step{type=deep-dive title="Go deeper: seven types, undefined versus null, and BigInt"}
JavaScript has seven simple ("primitive") types: `number`, `string`, `boolean`, `undefined`, `null`, `bigint` and
`symbol`. Everything else (arrays, objects, functions) is an **object**.

**undefined versus null.** `undefined` means "nobody set this yet", which is what JavaScript gives you. `null` means
"deliberately empty", which is what people write.

**BigInt.** Whole numbers are exact only up to 9,007,199,254,740,991 (`Number.MAX_SAFE_INTEGER`). Just past it,
things slip: `console.log(9007199254740993)` prints `9007199254740992` (we tried it). Write `9007199254740993n`, with
an `n`, and you get a **BigInt**, which keeps huge whole numbers exact.
:::

:::step{type=recap title="What you can do now"}
You can now:

- Name values with `const` and `let`, and check a type with `typeof`.
- Explain the + trap: one side text, and `+` joins instead of adding.
- Turn text into a number with `Number` or `parseInt`, and a number into text with `String`.
- Explain `0.1 + 0.2`, `typeof null`, `NaN` and `Infinity`.
- Round with `Math.round`, and show money with `toFixed(2)`.
- Put a guard in front of a division: an `if` with a question, and an early `return`.

:::photo{src="/lesson-images/javascript/js-03-sketch.webp" alt="Sketchnote: Values and types. Every value has a type: number, string, boolean, undefined, null and more; the type decides what plus and triple equals do. Flow: text arrives, Number() turns it into a number, do the maths, round it, toFixed() shows it. Remember: with text on one side, plus joins instead of adding; triple equals checks type and value, double equals converts first; decimals are not exact, keep money in whole paise; bad maths gives NaN or Infinity, not an error." ai="true"}
One page of notes for this chapter.
:::

Next, chapter 4: decisions, so Mixtape can choose what to do.
:::

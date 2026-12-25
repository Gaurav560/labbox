:::step{type=story title="Is an empty list true or false?"}
Every program decides things. Is this song too long for the playlist? Is the listener old enough for this concert?
JavaScript decides with `if`, and `if` needs a yes or a no.

But here is the curious part. You can give `if` **anything**: a number, some text, an empty list. JavaScript turns it
into a yes or a no by its own rules, and some of those rules surprise even experienced developers. Is `"0"` true? Is
an empty list? You will find out by running it.

:::mission
Write `grade`, which turns marks into a grade (and refuses impossible marks), and `isLeapYear`, which follows the real
calendar rule.
:::
:::

:::step{type=concept title="if and else"}
In chapter 3 you used a small `if` as a guard. Here is the whole tool. `if` asks a yes-or-no question. When the answer
is `true`, its block runs; otherwise the `else` block runs:

```js
if (seconds > 300) {
  console.log("A long one!");
} else {
  console.log("A short one.");
}
```

Comparisons give `true` or `false`, a **boolean** (the type with only those two values): `>` (more than), `>=` (more
than or equal), `<`, `<=`, `===` (equal) and `!==` (not equal). The `else` part is optional: an `if` on its own simply
does nothing when the answer is `false`.

:::picture{name="fork-in-road" concept="if and else"}
One question, and the answer picks the road.
:::
:::

:::step{type=try title="A ticket price, one question at a time" file="04-decisions/ticket.js" line="2-12"}
Open `ticket.js`. A concert ticket costs nothing under 5, ₹250 under 18, and ₹500 for adults:

```js
function ticketPrice(age) {
  if (age < 0) {
    return "Invalid";
  } else if (age < 5) {
    return 0;
  } else if (age < 18) {
    return 250;
  } else {
    return 500;
  }
}
```

```bash run
cd /workspace/04-decisions && node ticket.js
```

```text
0 250 250 500 Invalid
```

JavaScript asks the questions **from the top**, and the first `true` wins: for age 17, `age < 0` is false, `age < 5`
is false, `age < 18` is true, so it returns 250 and never looks further. Notice the edges: 5 is not under 5, so it
costs 250; 18 is not under 18, so it costs 500. Edges are where bugs live.
:::

:::step{type=concept title="Always ===, never =="}
JavaScript has two kinds of "equal":

```js
5 === 5      // true
5 === "5"    // false: a number is not a string
5 == "5"     // true: == quietly converts the types first
0 == ""      // true, surprisingly
```

`==` tries to be helpful and converts values before comparing, which gives strange results (we ran all four lines
above). **Always use `===` and `!==`**: they compare without converting.

A single `=` is not a comparison at all: it **stores** a value. `if (x = 5)` sets `x` to 5, and the `if` sees the 5,
which counts as true, so its block always runs. With `if (x = 0)` it is the other way round: the block never runs, and
`x` has quietly become 0 (we tried it).

:::picture{name="number-vs-text" concept="Always ===, never =="}
The printed symbols match, but the coin holds a number and the tag holds text.
:::
:::

:::step{type=example title="Worked example: impossible values first"}
A star rating from 1 to 5, as words:

```js
function stars(n) {
  if (n < 1 || n > 5) {
    return "Invalid";
  } else if (n >= 4) {
    return "Loved it";
  } else if (n >= 2) {
    return "It was fine";
  } else {
    return "Not for me";
  }
}
```

1. Impossible values first, so they can never sneak into a real answer. The two bars, `||`, mean **or**: the question is
   `true` when `n` is below 1 **or** above 5. (`||` gets a step of its own a little later.)
2. Then the ranges **from the top down**: once `n >= 4` has been ruled out, `n >= 2` only catches 2 and 3.
3. `stars(4)` is "Loved it", `stars(2)` is "It was fine", `stars(9)` is "Invalid".

Your first task needs the same two ideas.
:::

:::step{type=task task=grade title="Your turn: a grade from marks"}
Open `decisions.js` and make `grade(marks)` give back `"A"` for 80 and up, `"B"` for 60 and up, `"C"` for 40 and up,
and `"F"` below that. Marks below 0 or above 100 give `"Invalid"`.

`grade(80)` gives `"A"`, `grade(79)` gives `"B"`, `grade(39)` gives `"F"`, and `grade(101)` gives `"Invalid"`. Marks can
have decimals too: 79.5 is still below 80, so `grade(79.5)` gives `"B"`.

```bash run
cd /workspace/04-decisions && node decisions.js
```

Before you start, it prints a line of empty answers and `false false false`: the placeholders. Then press **Check**.

The usual slips, each one tried on a lab machine:

- The ranges in the wrong order: asking `marks >= 40` first catches everything from 40 up, so `grade(80)` and
  `grade(95)` both give `"C"`. Ask from the top down.
- No impossible-values test: `grade(101)` gives `"A"` and `grade(-5)` gives `"F"`. Put the test first.
- `marks => 80` in place of `marks >= 80`. There is no error, and `grade(79)` gives `"A"`. The sign `=>` does not compare:
  it makes a small function (chapter 11), and a function always counts as true.

These are the first blocks inside a block that you write, and sooner or later a bracket is missing. Node then refuses
the whole file with a **SyntaxError** (chapter 1), in words that are hard to read the first time. This is what they
meant when we tried it in `decisions.js`:

| Node says | What was wrong |
|---|---|
| `Unexpected end of input` | one `}` too few. Node notices it only at the end, so it names the **last** line of the file; the place is further up |
| `Unexpected token '}'` | one `}` too many |
| `Unexpected token '{'` | `elseif` in one word, or a plain `else` with a question behind it |
| `Unexpected identifier 'marks'` | no round brackets around the question: `else if marks >= 60 {` |
:::

:::step{type=try title="Truthy and falsy" file="04-decisions/truthy.js" line="2-9"}
Now the question from the start. Open `truthy.js`: it puts six values into an `if`. Two new things appear here, and
both get their own chapter later: `[0, "", ...]` is a **list** of values in square brackets (chapter 8), and
`for (const value of values)` runs the block once for each value in the list, calling it `value` each time (chapter 5).
`JSON.stringify(value)` shows a value with its quotes, so you can see the difference between `""` and `"0"`
(chapter 13):

```js
const values = [0, "", "0", [], null, "hello"];
for (const value of values) {
  if (value) {
    console.log(JSON.stringify(value), "is truthy");
  } else {
    console.log(JSON.stringify(value), "is falsy");
  }
}
```

```bash run
cd /workspace/04-decisions && node truthy.js
```

```text
0 is falsy
"" is falsy
"0" is truthy
[] is truthy
null is falsy
"hello" is truthy
```

JavaScript has a short list of **falsy** values: `false`, `0`, `""` (empty text), `null`, `undefined` and `NaN` (and
`0n`, the zero of BigInt from chapter 3's Go deeper). **All other values you will meet in this course are truthy**,
including the text `"0"` and an empty list `[]`. So `if (playlist)` does not check whether the playlist has songs: an
empty one is still truthy. Check `playlist.length > 0` instead.
:::

:::step{type=concept title="Combining conditions: && and ||"}
Some decisions need more than one test:

- `a && b` ("and") is true only when **both** are true.
- `a || b` ("or") is true when **at least one** is true.
- `!a` ("not") flips true and false.

When both stand in one condition, `&&` goes first, as `*` goes before `+`: `true && false || true` is `true`, because
`false || true` is what remains. Brackets make your meaning clear to every reader, and they can change it:
`false && true || true` is `true`, and `false && (true || true)` is `false` (we ran all three).

The remainder operator `%` tests "divisible by": `2024 % 4 === 0` is `true`, because 2024 divides by 4 with nothing
left over.

The answer to a question, `true` or `false`, is a value like any other. You can keep it under a name:

```js
const weekend = day === "Sat" || day === "Sun";
const canSing = age >= 18 && hasTicket;
```

On a Sunday, `weekend` is `true`. A function can also give such an answer straight back, without any `if`:
`return day === "Sat" || day === "Sun";`.

Two lines look right, run without an error, and are wrong (we tried both):

- `if (day === "Sat" || "Sun")` runs its block on a Monday too. JavaScript sees two questions here. Is `day` equal to
  `"Sat"`? And is `"Sun"` true? A text that is not empty counts as true, so the second answer is always yes. Write the
  whole question on both sides.
- `60 <= marks < 80`, the way you write it in maths, is `true` for 95 too. JavaScript works out `60 <= marks` first, and
  gets `true`. Then it compares that `true` with 80. There, `true` counts as 1, and 1 is less than 80. Ask two questions:
  `marks >= 60 && marks < 80`.

:::picture{name="two-switches" concept="Combining conditions: && and ||"}
A circuit in series needs both switches closed. Parallel paths can light the bulb through either switch.
:::
:::

:::step{type=concept title="A rule from 1582"}
A year, from one spring to the next, lasts about 365.2422 days, not 365. The old Julian calendar, from Julius Caesar's
time, added one extra day every 4 years, the **leap day**. (A year that has one is a **leap year**.) That makes 365.25
days a year: slightly too long. The extra 11 minutes a year added up, and by 1582 the spring equinox (the day of equal
day and night) came about ten days earlier on the calendar than it had centuries before. Pope Gregory XIII fixed it with
the rule we still use: skip the leap day in years divisible by 100, but keep it in years divisible by 400. That averages
365.2425 days a year, close enough to drift only about one day in 3,000 years.

:::photo{src="/lesson-images/python/pope-gregory-xiii.webp" alt="A portrait of Pope Gregory XIII in red robes" credit="Unknown artist" license="Public domain" source="https://commons.wikimedia.org/wiki/File:Pope_Gregory_XIII_portrait.jpg"}
Pope Gregory XIII, whose calendar we still use.
:::
:::

:::step{type=task task=leap_year title="Your turn: is it a leap year?"}
In `decisions.js`, make `isLeapYear(year)` follow it:

1. a year divisible by 4 is a leap year,
2. **except** years divisible by 100,
3. **except** years divisible by 400, which are leap years again.

`isLeapYear(2024)` is `true`, `isLeapYear(1900)` is `false`, and `isLeapYear(2000)` is `true`.

```bash run
cd /workspace/04-decisions && node decisions.js
```

Then press **Check**. It also tries years that are not named here, such as 1996 and 2400 (leap years), and 1800 (not one).

The usual slip: writing only the first two rules, `year % 4 === 0 && year % 100 !== 0`. That gives `true false false`
(we tried it): right for 2024 and 1900, wrong for 2000, because the 400 rule is missing. The year 2000 is exactly the
case people forget.

And if you write one `=` in place of three, `year % 4 = 0`, Node refuses the file with `SyntaxError: Invalid left-hand side
in assignment`. "Assignment" is the word for storing a value. Node wants to store the 0, and what stands to the left of the
`=` is a sum, not a name that could hold it.
:::

:::step{type=concept title="switch: one value, several fixed answers" file="04-decisions/switch.js" line="2-12"}
Mixtape plays the Party mix on Fridays, the Weekend mix on Saturdays and Sundays, and the Focus mix on all other days.
With `if` and `else if` you would write `day === "Fri"`, `day === "Sat"` and `day === "Sun"`, and name `day` every
time. When **one value** is compared with several **fixed answers**, there is `switch`. Open `switch.js`:

```js
function mixFor(day) {
  switch (day) {
    case "Fri":
      return "Party mix";
    case "Sat":
    case "Sun":
      return "Weekend mix";
    default:
      return "Focus mix";
  }
}
```

```bash run
cd /workspace/04-decisions && node switch.js
```

```text
Party mix / Weekend mix / Focus mix
Playing the Party mix
Playing the Weekend mix
```

JavaScript compares `day` with each `case` from the top, the same way as `===`, and starts running at the first one
that is equal. `case "Sat":` has no lines of its own, so Saturday runs on into Sunday's line: two cases share one
answer. `default` is the `else` of a `switch`. It runs when no case fits.

Now look at the last two lines of the output. The second half of the file plays **two** mixes on one Friday. Why?
JavaScript starts at the case that fits, and then runs on, into the next cases as well, until something stops it. In
`mixFor`, `return` stops it. The second `switch` stands outside a function, so there is nothing to return from, and
each case needs its own **`break`** at the end. Here one is missing:

```js
  case "Fri":
    console.log("Playing the Party mix");
  case "Sat":
```

Put `break;` on a new line after line 20 and run the file again. Now only the Party mix plays. JavaScript gives no
error for a forgotten `break`, so look for it yourself whenever a `switch` does too much.

For questions like `seconds > 300`, stay with `if`: a `case` only asks "is it equal?".
:::

:::step{type=concept title="Two short forms: the ternary, and ??" file="04-decisions/short.js" line="2-13"}
Mixtape writes `12 songs` under a playlist. A playlist with one song should say `1 song`, without the s. You cannot
put an `if` in the middle of a template literal: an `if` runs lines, it does not give back a value. For a choice
**between two values** there is the **ternary**. Open `short.js`:

```js
function countText(songs) {
  return `${songs} ${songs === 1 ? "song" : "songs"}`;
}
```

Read it as a question. Is `songs` equal to 1? Then `"song"`, otherwise `"songs"`. The question stands before the `?`,
the value for yes after it, and the value for no after the `:`.

```bash run
cd /workspace/04-decisions && node short.js
```

```text
1 song / 12 songs
80 50 50
```

Use it for one short question. A ternary inside another ternary is hard to read; `else if` is clearer there.

The second line of the output is about another small choice: this value, or a **fallback** when there is none. Mixtape
remembers the volume each listener chose, from 0 to 100. A new listener has not chosen one yet, so the value is
`undefined`, and Mixtape starts at 50:

```js
function startVolume(saved) {
  return saved || 50;
}
```

`||` gives back its left side when that is truthy, and otherwise its right side. So 80 stays 80, and `undefined`
becomes 50. But look at the third number. That listener had turned the sound **off**, volume 0, and Mixtape starts at
50, perhaps in the middle of the night. 0 is falsy, so `||` takes it for "nothing there".

**`??`** asks a better question. It uses the right side only when the left one is `null` or `undefined`. Change `||`
to `??` in line 10 and run the file again: `80 50 0`. The quiet listener stays quiet. Use `??` whenever 0 or an empty
text is a real answer.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
`if (x = 5)` is written by mistake. What happens?
:::
- [ ] It compares `x` with 5, and the block runs when they are equal
- [ ] A SyntaxError: a single `=` is not allowed inside an `if`
- [x] It stores 5 in `x`, and the block always runs
:::explain
One `=` stores a value. The `if` then looks at that value, 5, which is truthy. Comparisons are written `===`.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
`const label = seconds > 300 ? "long" : "short";` What is `label` for a song of exactly 300 seconds?
:::
- [ ] `"long"`
- [x] `"short"`
- [ ] `undefined`
:::explain
300 is not more than 300, so the answer to the question is no, and the value after the `:` counts. A ternary always
gives one of its two values. And edges are where bugs live: a rule "300 and up is long" would need `>=`.
:::
:::

:::step{type=recap title="What you can do now"}
You can now:

- Decide with `if`, `else if` and `else`, asking from the top down, impossible values first.
- Compare with `===` and `!==`, never `==`, and never confuse `=` with a comparison.
- Combine conditions with `&&`, `||` and `!`, and test "divisible by" with `%`.
- Choose between fixed answers with `switch`, and end each case with `return` or `break`.
- Pick one of two values with the ternary `? :`, and give a fallback with `??`.
- List the falsy values, and know that `"0"` and `[]` are truthy.

:::photo{src="/lesson-images/javascript/js-04-sketch.webp" alt="Sketchnote: Decisions. if runs its block when the condition is true; with else if, JavaScript asks from the top and the first true answer wins. Flow: impossible values first, then the biggest range, then the next one down, else catches the rest. Remember: compare with triple equals and not-equals, never double equals; one equals sign stores a value, it does not compare; and needs both, or needs at least one, not flips; falsy values are false, 0, empty text, null, undefined and NaN, all else is truthy." ai="true"}
One page of notes for this chapter.
:::

Next, chapter 5: loops, so Mixtape can go through a whole playlist.
:::

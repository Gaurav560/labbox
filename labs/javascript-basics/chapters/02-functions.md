:::step{type=story title="What if you could teach JavaScript a new word?"}
JavaScript knows `console.log`. It does not know how long a playlist is, or how to greet a Mixtape listener. But you
can teach it: give a few steps a **name**, and from then on that name does all of them, every time you say it.

That is a **function**, and every program you will ever read is built out of them. Today you write your first two,
and you discover something JavaScript does that most languages would never allow.

:::mission
Write `greet`, which builds a welcome message, and `totalMinutes`, which turns hours and minutes into minutes.
:::
:::

:::step{type=concept title="Why functions exist"}
Imagine Mixtape greeting every listener with the same three steps, copied into twenty places. Then the greeting
changes. You would hunt down twenty copies, and miss one.

A **function** fixes that. Write the steps **once**, give them a name, and call the name wherever you need them.
Change the function, and every place that uses it changes too.

:::picture{name="recipe-card" concept="Why functions exist"}
A function is a recipe card: name, inputs, steps, result.
:::
:::

:::step{type=concept title="A function, part by part" file="02-functions/duration.js" line="2-4"}
Open `duration.js`. Its first function:

```js
function minutesOf(seconds) {
  return Math.floor(seconds / 60);
}
```

- `function` says "here comes a function", and `minutesOf` is its **name**.
- `(seconds)` is its **parameter**: inside the function, the value it was given is called `seconds`.
- The part between `{` and `}` is the function's **body**: the steps it runs.
- `return` sends the answer back to whoever **called** it.
- `Math` is JavaScript's built-in toolbox for maths, and `Math.floor` rounds a number **down** to a whole number.

Writing the function only teaches JavaScript the word; nothing runs yet. It runs when you **call** it: its name and
brackets with a value inside, `minutesOf(245)`. The value you pass in is called an **argument**; inside the function
it arrives as the parameter `seconds`. Here is that call, step by step (we ran each line):

| Step | What happens | Value |
|---|---|---|
| 1 | the call `minutesOf(245)` starts the body | `seconds` is `245` |
| 2 | `seconds / 60` divides | `4.083333333333333` |
| 3 | `Math.floor(...)` rounds down | `4` |
| 4 | `return` hands it back to the caller | the call is worth `4` |
:::

:::step{type=example title="Worked example: a function that builds text"}
A function that gives back text, with a **template literal**:

```js
function welcome(city) {
  return `Welcome to ${city}!`;
}

welcome("Pune")   // "Welcome to Pune!"
```

1. A template literal is text between **backticks**, not between quotes. On many keyboards the backtick is the key above
   Tab. If you cannot find it on yours, copy one from this page the first time.
2. `${city}` puts the value of `city` into the text, right there. Between the `{` and the `}` can stand anything that
   has a value: a name, a sum like `2 + 3`, even a call of another function.
3. `return` hands the finished text back to the caller.
4. The last line calls the function. What stands after `//` is a comment: it shows what the call gives back.
:::

:::step{type=try title="Run it, and forget an argument" file="02-functions/duration.js" line="6-12"}
Back to `duration.js`. Its second function calls the first one, right inside a template literal:

```js
function describe(title, seconds) {
  return `${title} (${minutesOf(seconds)} min)`;
}

console.log(describe("Monsoon Drive", 245));
console.log(minutesOf(59));
console.log(describe("Neon Lanes"));
```

```bash run
cd /workspace/02-functions && node duration.js
```

```text
Monsoon Drive (4 min)
0
Neon Lanes (NaN min)
```

The second line is `0` because 59 seconds is less than a minute: `59 / 60` is `0.9833...`, and `Math.floor` rounds it
down to `0`.

Now look at the last line. `describe` wants two arguments and got only one. Many languages, Java among them, would
refuse to run this at all; JavaScript just shrugs, sets the missing `seconds` to `undefined`, and carries on.
`undefined / 60` is `NaN`: **Not a Number**. No error, just a strange answer. That is JavaScript's personality: it
tries hard to keep going, so **you** have to watch what goes in.

A function can also say what to use when an argument is missing. Change line 6 to
`function describe(title, seconds = 0) {` and run the file again. The last line is now `Neon Lanes (0 min)`. `= 0` is
a **default value**. It counts only when the caller gives nothing for `seconds`. It suits a case where one value is
nearly always right, such as volume 50 when nobody has chosen one. Here it is no real help: `NaN` is gone, but a song
of 0 minutes is not true either. The honest repair is to give the length.
:::

:::step{type=task task=greet title="Your turn: greet someone"}
Open `hello.js` and make `greet(name)` return `"Hello, <name>!"`: `greet("Asha")` gives `"Hello, Asha!"`. Mind the
comma, the space and the exclamation mark: the check compares the text exactly.

```bash run
cd /workspace/02-functions && node hello.js
```

Before you change anything, it prints an empty line and `0`: `greet` gives back empty text and `totalMinutes` gives
back `0`, the placeholders in the file. The last lines of `hello.js` (`if (require.main === module)` and
`module.exports`) let you run the file yourself and let the **Check** button load your two functions; leave them as
they are. Chapter 13 explains them.

Do you want to try a name of your own? Add another `console.log` line **inside** that `if` block, between its `{` and
its `}`. It runs when you run the file, and Check skips it. Nearly every task file of this course has such a block for
your tries.

Then press **Check**.

The usual slips, each one tried on a lab machine:

- Ordinary quotes instead of backticks: `return "Hello, ${name}!";` gives back the text `Hello, ${name}!`, dollar sign
  and all. Only backticks fill in `${...}`.
- Forgetting `return`: the function builds the text and throws it away, so the call gives `undefined`, and the check
  says the function has no return.
:::

:::step{type=try title="The function that forgot to answer" file="02-functions/noreturn.js" line="2-6"}
Open `noreturn.js`:

```js
function double(n) {
  n * 2;
}

console.log(double(21));
```

Before you run it: surely `42`?

```bash run
cd /workspace/02-functions && node noreturn.js
```

```text
undefined
```

The function **worked out** `42`, and then threw it away, because nothing said `return`. A function without
`return` gives back `undefined`. This is one of the most common bugs in JavaScript, and now you will spot it on sight.
:::

:::step{type=concept title="Numbers and arithmetic"}
Functions often calculate. JavaScript does arithmetic like school maths:

```js
2 + 3 * 4     // 14: * before +
(2 + 3) * 4   // 20: brackets first
10 / 4        // 2.5
7 % 3         // 1: the remainder
```

A function can take **two** parameters, separated by a comma: `function add(a, b) { return a + b; }`.

:::picture{name="remainder-bowls" concept="Numbers and arithmetic"}
Seven counters fill two groups of three, with one counter left over.
:::
:::

:::step{type=predict title="Guess first"}
:::question
`function twice(n) { return n * 2; }` What does `twice("7")` give back?
:::
- [x] `14`
- [ ] `"77"`
- [ ] `NaN`
:::explain
`*` only works on numbers, so JavaScript quietly turns the text `"7"` into the number 7. (`+` would have joined text
instead: chapter 3 shows that trap.)
:::
:::

:::step{type=task task=total_minutes title="Your turn: hours and minutes"}
In `hello.js`, make `totalMinutes(hours, minutes)` return the total number of minutes: `totalMinutes(2, 15)` gives
`135`, and `totalMinutes(0, 45)` gives `45`.

```bash run
cd /workspace/02-functions && node hello.js
```

Then press **Check**.

The usual slip: multiplying the wrong one. `hours + minutes * 60` is valid JavaScript, so nothing complains, but
`totalMinutes(2, 15)` gives `902` (we tried it): 15 minutes became 900, and 2 hours stayed 2. Hours are the ones that
need `* 60`.
:::

:::step{type=predict title="Quick check (1 of 3)"}
:::question
What does a function without `return` give back?
:::
- [ ] An error
- [ ] The value of its last line
- [x] `undefined`
:::explain
Without `return`, the caller gets `undefined`, whatever the function worked out inside.
:::
:::

:::step{type=predict title="Quick check (2 of 3)"}
:::question
What does `` `Hi, ${"Riya"}!` `` give?
:::
- [ ] `"Hi, ${Riya}!"`
- [x] `"Hi, Riya!"`
- [ ] `"Hi, "Riya"!"`
:::explain
Inside backticks, `${...}` is replaced by its value. The quotes around `"Riya"` only say that it is text; they are not
part of the value.
:::
:::

:::step{type=predict title="Quick check (3 of 3)"}
:::question
A function `f(a, b)` is called as `f(1)`. What is `b` inside it?
:::
- [x] `undefined`
- [ ] `0`
- [ ] Nothing: JavaScript refuses the call
:::explain
JavaScript runs it anyway, and a parameter with no value is `undefined`.
:::
:::

:::step{type=deep-dive title="Go deeper: arrow functions and scope"}
**Arrow functions.** A shorter way to write a function: `const double = (n) => n * 2;`. Chapter 11 uses them all the
time.

**Scope.** A variable made inside a function exists only inside it. Two functions can each have their own `total`
without disturbing each other. Chapter 12 looks at this closely.
:::

:::step{type=recap title="What you can do now"}
You can now:

- Write a function with parameters, and give back a value with `return`.
- Call one function from another, and build text with template literals.
- Explain why a missing argument gives `undefined` (and `NaN` in maths), not an error, and give a parameter a default
  value.
- Spot the missing-`return` bug: the function works, and gives back `undefined`.

:::photo{src="/lesson-images/javascript/js-02-sketch.webp" alt="Sketchnote: Functions. A function is steps written once and given a name; call it with arguments, return hands the answer back. Flow: call it with arguments, parameters get the values, the body runs, return gives the answer, the caller uses it. Remember: no return means the call gives undefined; a missing argument is undefined, not an error; backticks with a dollar sign and braces put values into text; times and divide go before plus and minus, brackets first." ai="true"}
One page of notes for this chapter.
:::

Next, chapter 3: values and types, and the five strangest lines in JavaScript.
:::

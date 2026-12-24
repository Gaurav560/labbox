:::step{type=story title="A number that refuses to change"}
Windwatch needs to remember things: how many turbines are online, how much each one can make, the wind speed the last
reading said. In most languages a variable is a box you can put a new value into whenever you like. In Rust, a
variable **cannot change** unless you say, when you create it, that it may.

That sounds like a nuisance until you have chased a bug where some far-away line of code changed a value you were
relying on. In Rust, when you read `let online = 40;`, you know `online` is 40 for the rest of that block, everywhere.
And when something does need to change, the word `mut` warns every reader.

:::mission
Use a constant to compute the farm's capacity, then turn the wind speed text an anemometer (the instrument that
measures wind) writes into a number, reusing one name with shadowing.
:::
:::

:::step{type=concept title="let, mut and const" file="02-variables/examples/immutable.rs" line="3-7"}
```rust
let online = 40;          // fixed: online is 40 from here on
let mut online = 40;      // may change: mut says so
online -= 3;              // three turbines stopped for maintenance
const RATED_POWER_KW: u32 = 2_500;   // a constant: fixed forever, known when compiling
```

`online -= 3` is short for `online = online - 3`. `mut` is short for **mutable**, which means "may change". The `u32` in
the last line is the constant's type, a whole number. The next step reads it with you.

| | `let` | `let mut` | `const` |
|---|---|---|---|
| can change? | no | yes | never |
| type written? | optional | optional | required |
| where? | inside functions | inside functions | anywhere, even outside functions |
| naming | `snake_case` | `snake_case` | `SCREAMING_SNAKE_CASE` |

Underscores in numbers are only for reading: `2_500` is 2500, `1_000_000` is a million.

What happens when you try to change a plain `let`? This small program does it, on purpose:

```bash run
cd /workspace/02-variables && cargo run -q --example immutable
```

```text
error[E0384]: cannot assign twice to immutable variable `online`
 --> 02-variables/examples/immutable.rs:5:5
  |
4 |     let online = 40;
  |         ------ first assignment to `online`
5 |     online -= 3; // three turbines stopped for maintenance
  |     ^^^^^^^^^^^ cannot assign twice to immutable variable
  |
help: consider making this binding mutable
  |
4 |     let mut online = 40;
  |         +++

For more information about this error, try `rustc --explain E0384`.
error: could not compile `ch02-variables` (example "immutable") due to 1 previous error
```

**Immutable** means "cannot change", and a **binding** is a name with its value. The compiler tells you the repair, too:
add `mut`. Do it in `examples/immutable.rs` and run it again: it prints `Online now: 37`.
:::

:::step{type=concept title="A constant at work, in whole numbers" file="02-variables/examples/hours.rs" line="3-12"}
A turbine writes one reading every ten minutes. How many hours do 144 readings cover? The numbers 10 and 60 never
change, so they get names:

```rust
const MINUTES_PER_READING: u32 = 10;
const MINUTES_PER_HOUR: u32 = 60;

fn hours_covered(readings: u32) -> u32 {
    readings * MINUTES_PER_READING / MINUTES_PER_HOUR
}
```

Read the first line of the function like this:

- `fn hours_covered` starts a function with that name.
- `(readings: u32)` is its input: a value we call `readings`, of the type `u32`. That is a whole number that cannot be
  below zero. Chapter 3 explains the number types.
- `-> u32` says what it gives back, or **returns**: again a whole number.

The body is one calculation, with **no semicolon** at the end. In Rust the last expression without a semicolon is what
a function returns. Chapter 4 explains why.

```bash run
cd /workspace/02-variables && cargo run -q --example hours
```

```text
144 readings cover 24 hours
```

The order matters. `u32` holds whole numbers, and in whole numbers a division drops the rest. `144 * 10 / 60` is
`1440 / 60`, which is 24. Dividing first, `144 / 60 * 10`, is `2 * 10`, which is only 20. So with whole numbers:
multiply first, divide last.
:::

:::step{type=task task=capacity_mw title="Your turn: the farm's capacity" file="02-variables/src/lib.rs" line="6-11"}
Finish the function `capacity_mw(turbines)`. It gets a number of turbines and returns how much they can make together,
in whole megawatts (MW).

- Every turbine is rated at 2,500 kilowatts (kW). That number already has a name in this file: `RATED_POWER_KW`. Use the
  name, not the number.
- One megawatt is 1,000 kilowatts.
- For 40 turbines the answer is 100, for 10 turbines 25, for none 0. For one turbine it is 2: whole numbers drop the
  half.

The functions you finish in this course live in `src/lib.rs`, the package's **library**. `src/main.rs` is a small
program that uses them, so you can see them work. The word `pub` (public) in front of `fn` lets `main.rs` use the
function.

`todo!("...")` in the body is a placeholder. A program that reaches it stops with the words "not yet implemented".
Delete that line and write your calculation in its place. Then run the program:

```bash run
cd /workspace/02-variables && cargo run -q
```

You should see the capacity for 1, 10 and 40 turbines. (You may add a line of your own to `main` in `src/main.rs`, to try
another number. Check does not mind what `main` prints, as long as it compiles.) After that the program still stops, at the
`todo!` of the next task:

```
One turbine: 2500 kW
1 turbines: 2 MW
10 turbines: 25 MW
40 turbines: 100 MW
Online now: 37, 92 MW

thread 'main' (978) panicked at 02-variables/src/lib.rs:18:5:
not yet implemented: the number in "12.5 m/s"
note: run with `RUST_BACKTRACE=1` environment variable to display a backtrace
```

A **panic** is Rust's word for a program that stops because something went wrong. Here it says which line it reached:
line 18 of `src/lib.rs`. That is fine for now. (The number in brackets after `main` is a different one each time.)

The usual slip: dividing first. For 40 turbines, `40 / 1_000` is already 0 in whole numbers, so everything after it is
0 too.

Press **Check**.
:::

:::step{type=history title="Immutable by default"}
:::before{title="Everything can change, anywhere"}
In C, Java and Python a variable can be changed by any line that can see it. In big programs that makes bugs where a
value changes "by itself" (really, somewhere far away) some of the hardest to find.
:::

Languages from the **functional programming** family made values unchangeable by default: **ML** (**1973**) and
**Haskell** (**1990**). Rust's first compiler was written in **OCaml**, an ML language, and Rust took the idea from
there, but kept `mut` for the places where changing a value in place is simply the fastest thing to do.

It did not start that way. In Rust 0.1, of January 2012, a plain `let` could still be changed. Two months later the
release notes of Rust 0.2 listed a new rule: "Required mutable-local qualifier: `let mut ...`". Since then you have to
say it.

:::solved
**Changes you can see.** Every value that can change is marked `mut` where it is born, so readers, and the compiler,
know exactly what may move.
:::

:::timeline
- **1973** ML: values do not change.
- **1990** Haskell.
- **2012** Rust 0.2: a plain `let` cannot change, `let mut` can.
:::
:::

:::step{type=concept title="Shadowing: the same name, a new value" file="02-variables/examples/rotor.rs" line="3-12"}
A new `let` with a name already in use **shadows** the old one: from that line on, the name means the new value.
Unlike `mut`, the new value may even have a different **type**.

That is handy for tidying text. Each turbine also writes how fast its rotor turns, as text with a unit and stray
spaces: `"  14 rpm "` (rpm means turns per minute). Here is how the number comes out of it:

```rust
let rotor = "  14 rpm ";               // text, with spaces around it
let rotor = rotor.trim();              // "14 rpm": the outer spaces are gone
let rotor = rotor.trim_end_matches("rpm");   // "14 ": the unit is gone, one space is left
let rotor = rotor.trim();              // "14"
let rotor: u32 = rotor.parse().unwrap();     // 14, a number now
```

The new pieces, one by one:

- `trim()` gives the text without spaces at both ends.
- `trim_end_matches("rpm")` gives the text without `rpm` at its end. What stood before the unit stays, a space too.
- `parse()` turns text into a value of the type you ask for. Here the `: u32` after the name asks for a whole number.
  For a decimal number you would ask for `f64`.
- `unwrap()` says "I am sure this worked; stop the program if it did not". Chapter 15 replaces that promise with proper
  error handling.

The example prints `rotor` after each of these lines, with `{rotor:?}`. The `:?` puts a text in quotes, so that you can
see its spaces:

```bash run
cd /workspace/02-variables && cargo run -q --example rotor
```

```text
"  14 rpm "
"14 rpm"
"14 "
"14"
14
```

Five lines, and each time the name was `rotor`. The last line has no quotes: that `rotor` is a number, and you can
calculate with it.

You can write two of these calls in one line, one behind the other: `rotor.trim_end_matches("rpm").trim()`.

This is how Rust code tidies a value step by step without inventing names like `rotor_text`, `rotor_clean` and
`rotor_number`.
:::

:::step{type=task task=wind_speed title="Your turn: a wind speed from text" file="02-variables/src/lib.rs" line="13-19"}
Finish `wind_speed(text)`. It gets a wind speed the way the anemometer writes it, and returns the number, an `f64`. (The
input has the type `&str`. That is Rust's type for a piece of text; chapter 8 is about it.)

| The text | The number |
|---|---|
| `"12.5 m/s"` | 12.5 |
| `"  3.2m/s "` | 3.2 |
| `"25 m/s"` | 25.0 |

The second text has spaces around it, but none before the unit. The first line of the function is written already: it
removes the outer spaces. Go on from there, with the name `speed` each time, until `speed` is the number. The last line
of the function gives `speed` back, without a semicolon.

```bash run
cd /workspace/02-variables && cargo run -q
```

Now the program runs to its end. The last three lines show the three texts of the table with their numbers.

The usual slip, tried on this lab's machine: turning the text into a number while the unit is still on it. `parse()`
cannot read `12.5 m/s` as a number, so `unwrap()` stops the program:

```
called `Result::unwrap()` on an `Err` value: ParseFloatError { kind: Invalid }
```

"Invalid" means: this text is not a number. Clean it first, then parse it.

Press **Check**.
:::

:::step{type=try title="A capacity that lost half a megawatt"}
```bash run
cd /workspace/02-variables && cargo run -q
```

```text
One turbine: 2500 kW
1 turbines: 2 MW
10 turbines: 25 MW
40 turbines: 100 MW
Online now: 37, 92 MW
"12.5 m/s" -> 12.5
"  3.2m/s " -> 3.2
"25 m/s" -> 25
```

The constant, the `mut` counter and the shadows all did their jobs. (`{text:?}` in `main.rs` prints the text in quotes,
like in the rotor example.) This is what happened to one of the texts:

:::diagram{name="rs-shadowing"}
One name, and a new value each time, made from the one before; the old ones are simply no longer reachable.
:::

Now read the second line of the output. One turbine of 2,500 kW is **2.5** MW, and Windwatch says **2**. So is 37
turbines: 92.5 MW became 92. Nothing crashed and nothing warned. The calculation works on **whole numbers**, and
whole-number division throws the remainder away. For 40 turbines it happens to come out even. The next chapter is about
exactly this: Rust's number types, and choosing the right one.
:::

:::step{type=predict title="Guess first"}
:::question
`let total = 10; let total = total * 2;` Does this compile, and what is `total` at the end?
:::
- [x] It compiles, and `total` is 20
- [ ] It does not compile, because `total` is not `mut`
- [ ] It compiles, but `total` is still 10 at the end
:::explain
The second `let` makes a new variable that shadows the first one. Nothing is changed in place, so no `mut` is needed.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
When should a variable be `mut`?
:::
- [ ] Always, so that you never have to come back and add it later
- [ ] Never in finished code: `mut` is only for trying things out
- [x] Only when its value really has to change after it is created
:::explain
Fewer `mut`s means fewer places a value can change, which is less to think about. Rust even warns you about a `mut`
that is not needed.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
What does `unwrap()` do if `parse()` fails, for example on `"windy"`?
:::
- [ ] It gives back 0 and the program goes on
- [x] It stops the program with a message, a panic
- [ ] It skips the line and prints a warning
:::explain
`unwrap` is a promise that nothing went wrong. Chapter 15 shows how to handle bad input without stopping.
:::
:::

:::step{type=deep-dive title="Go deeper: variables in practice"}
**Unused variables.** Rust warns about a variable you never use. Start its name with `_` (`_spare`) to say "on purpose".

**Blocks.** A variable lives until the end of the `{ }` block it was made in. Shadowing inside a block ends with the
block, and the outer value is visible again.

**Constants versus statics.** `const` values are copied into every place they are used; `static` makes one fixed place
in memory. Use `const` unless you know you need `static`.
:::

:::step{type=recap}
You can now:

- create variables with `let`, and make them changeable with `mut` only when needed;
- name a fixed value with `const`;
- shadow a name to tidy a value step by step, even into another type;
- spot whole-number division quietly losing a fraction.

Next, chapter 3: Rust's types, so 2.5 MW stays 2.5.

:::photo{src="/lesson-images/rust/rs-02-notes.webp" alt="Handwritten notes about variables: let = cannot change; let mut = may change; const NAME: u32 = 2_500;; Shadowing: same name, new value; Whole numbers: 2500 / 1000 = 2" ai="true"}
One page of notes for this chapter.
:::
:::

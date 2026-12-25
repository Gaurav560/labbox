:::step{type=story title="The storm reading nobody tested"}
In chapter 20 a rule called a turbine "low power" while it was stopped for a storm, and nobody noticed until the
output was read by eye. A one-character change, `>=` to `>` in the power curve, would make Windwatch expect full
power at exactly 25 m/s, the wind speed where a real turbine has just shut itself down. Nothing would crash. The
numbers would simply be wrong, every stormy night.

**Tests** are small programs that run your code on known inputs and check the answers, every time anything changes.
Rust builds them in: `cargo test` finds every function marked `#[test]`, runs them, several at the same time, and reports
which failed and why. In this chapter you write the tests, and the checks judge them by doing what the story describes:
they plant exactly that kind of bug and see whether your tests notice.

:::mission
Write a test for the edges of the power curve and a test for the answers of the parser, both strong enough to fail when a
bug is planted.
:::
:::

:::step{type=concept title="Tests in Rust" file="22-testing/src/lib.rs" line="32-40"}
Two places for tests:

| Where | Looks like | Tests |
|---|---|---|
| inside `src/lib.rs` | `#[cfg(test)] mod tests { use super::*; #[test] fn ...() }` | private functions too: **unit tests** |
| in `tests/*.rs` | each file a separate crate, using the library like any user | the public API: **integration tests** |

This chapter's library, `src/lib.rs`, has two functions you know: the power curve and a parser for log lines. It has one
unit test already:

```rust
#[test]
fn full_power_from_12_ms() {
    assert_eq!(power_curve(12.0), 2_500.0);
}
```

Read it in the file (lines 32 to 40), line by line:

- `#[cfg(test)]`: the module below exists only when you run `cargo test`, so tests add nothing to the real program.
- `mod tests {`: a small module named `tests` inside the library. The name is a habit, not a rule.
- `use super::*;`: `super` is the module one level up (the library itself), and `*` brings in everything from it,
  so `power_curve` can be called by its short name, private or not.
- `#[test]`: marks the next function as a test. It takes no arguments and returns nothing.
- `assert_eq!(power_curve(12.0), 2_500.0);`: at 12 m/s the turbine must give its full 2,500 kW.

`assert_eq!` is one of three macros you use all the time:

| Macro | Checks |
|---|---|
| `assert!(cond)` | the condition is true |
| `assert_eq!(left, right)` | they are equal, and prints both if not |
| `assert_ne!(left, right)` | they differ, and prints both if not |

An assert that does not hold **panics**, and the test runner reports that test as failed. Run the unit test alone. `--lib`
means "only the tests inside `src/lib.rs`", and `-q` (quiet) prints one dot for each test that passed:

```bash run
cd /workspace/22-testing && cargo test -q --lib
```

```text
running 1 test
.
test result: ok. 1 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.00s
```

A file in `tests/` is different: Cargo builds it as its own small program that uses the library from outside, so it
starts with `use ch22_testing::{parse, power_curve};` (the package `ch22-testing`, with `-` written as `_` in code)
and can call only what is `pub`. Your tests go there.
:::

:::step{type=example title="Test where the answer changes" file="22-testing/examples/duration.rs" line="3-33"}
Here is another small function. It turns minutes into a text, and it refuses more than a day:

```rust
fn duration(minutes: u32) -> Result<String, String> {
    if minutes > 1_440 {
        return Err(format!("{minutes} minutes are more than a day"));
    }
    Ok(format!("{} h {:02} min", minutes / 60, minutes % 60))
}
```

`{:02}` prints a number with at least two digits, so 5 minutes become `05`. And this is its first test:

```rust
#[test]
fn duration_edges() {
    assert_eq!(duration(0), Ok("0 h 00 min".to_string()));
    assert_eq!(duration(59), Ok("0 h 59 min".to_string())); // just below an hour
    assert_eq!(duration(60), Ok("1 h 00 min".to_string())); // exactly an hour
    assert_eq!(duration(1_440), Ok("24 h 00 min".to_string())); // exactly a day is allowed
}
```

These four inputs were not picked at random. The answer changes its form at certain inputs: at 60 minutes the hours go
up, at 1,440 the answer is still a time, and one minute later it is an error. Such inputs are called **edges**, and
most mistakes sit there: a `<` where `<=` belongs, or a limit that is one too small. An input far from every edge, such as
125 minutes, gives the right answer even with those mistakes in the code. So test the edge itself, and a value just
beside it.

**Decimals need one more tool.** A decimal result can be off by a tiny amount, because the computer stores decimals in
binary. `0.1 + 0.2` is the famous case:

```rust
let sum = 0.1 + 0.2;
assert!(sum != 0.3); // it is 0.30000000000000004
assert!((sum - 0.3_f64).abs() < 0.001); // but it is closer than a thousandth
```

`(sum - 0.3_f64).abs()` is the distance between the two numbers: `abs`, the absolute value, drops a minus sign. The
assert asks for a small distance instead of an exact match. (`0.3_f64` says "this number is an `f64`". Two bare numbers do
not tell the compiler which decimal type you mean. The result of a function has its type already, so there you leave
`_f64` out.)

An example file can hold tests too, and `--example` runs them:

```bash run
cd /workspace/22-testing && cargo test -q --example duration
```

```text
running 3 tests
...
test result: ok. 3 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.00s
```

Three dots, three tests. Your own two tests in `tests/windwatch.rs` are not written yet. This is what a failing test looks
like:

```bash run
cd /workspace/22-testing && cargo test -q --test windwatch
```

```text
...
---- power_curve_edges stdout ----

thread 'power_curve_edges' (10584) panicked at 22-testing/tests/windwatch.rs:7:5:
not yet implemented: check values like 0
...
test result: FAILED. 0 passed; 2 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.00s

error: test failed, to rerun pass `--test windwatch`
```

(Shortened with "...".) For each failed test you get its name, the file and line where it stopped, and the message. The
number after the name belongs to the thread that ran the test and changes every time.
:::

:::step{type=task task=test_curve title="Your turn: the edges of the power curve" file="22-testing/tests/windwatch.rs" line="4-8"}
Fill `power_curve_edges` in `tests/windwatch.rs`. The function under test is `power_curve`, and the comment above it in
`src/lib.rs` is its promise: nothing below 3 m/s, a cube from there up to 12 m/s, 2,500 kW from 12 m/s, and nothing again
from 25 m/s. Write asserts for these four places:

| Place | What must be true there |
|---|---|
| just below 3 m/s | still no power |
| between 3 and 12 m/s | the cube, worked out by hand |
| just below 25 m/s | still full power |
| exactly 25 m/s | no power: the storm stop |

12 m/s is covered already, by the unit test in `src/lib.rs`.

For the place in the middle, take a wind speed that is easy on paper: 7.5 m/s is halfway from 3 to 12, so the cube is 0.5 ×
0.5 × 0.5, and the turbine gives that share of 2,500 kW. Work the number out yourself. A number copied from the output of
the function would only prove that the function does what it does. Then compare with a small distance, as the example
does; closer than 0.01 kW is plenty here.

At the other three places the function calculates nothing. It gives back the `0.0` or the `2_500.0` that stands in its code, so
there `assert_eq!` is right.

Delete the `todo!()` when your asserts are in, and run this one test. A word after the command is a filter: only tests with
that text in their name run.

```bash run
cd /workspace/22-testing && cargo test -q --test windwatch power_curve
```

```text
running 1 test
.
test result: ok. 1 passed; 0 failed; 0 ignored; 0 measured; 1 filtered out; finished in 0.00s
```

The usual slips, tried on this lab's machine:

- **Only the easy values.** With asserts at 7.5 and 12 m/s alone the test passes, and Check answers: "it still passes when
  the storm stop starts above 25 m/s instead of at 25".
- **A wrong expected value**, such as full power at exactly 25 m/s. Then your test fails on correct code. The message says
  `left: 0.0` (what the function gave) and `right: 2500.0` (what you wrote). An `assert!` shows no values. It prints only the
  condition that did not hold.

Press **Check**. It runs your test on the correct library, where it must pass. Then it plants five bugs, one at a time:
the storm stop a little too late, the storm stop too early, a start at 2 m/s, and a cube that gives too much or too little.
Your test must fail each time. Check uses its own copy of `src/lib.rs`, so a change in yours neither helps nor harms.
:::

:::step{type=history title="Testing built into the language"}
:::before{title="Testing as an extra"}
For a long time testing meant a separate framework to install, configure and learn, so many projects had none.
:::

Kent Beck's **SUnit** (**1994**) and **JUnit** (**1997**) made automated tests ordinary in Smalltalk and Java. Python
put `unittest` in its standard library (**2001**) and Go shipped `go test` with the language (**2012**). Rust went
further: `#[test]` is part of the language, `cargo test` comes with every installation, and examples in documentation
comments (`///`) are compiled and run as **doc tests**, so an example in the documentation cannot quietly stop working. In **1971**
Richard Lipton proposed **mutation testing**: change the program slightly, and a good test suite must notice. This
chapter's checks do exactly that to your tests.

:::solved
**Tests from the first day.** No setup, no framework choice: every Rust crate can be tested with one command.
:::

:::timeline
- **1971** Mutation testing proposed.
- **1997** JUnit.
- **2015** Rust 1.0, with `#[test]` and `cargo test` built in.
:::

Kent Beck, who wrote SUnit and, with Erich Gamma, JUnit, and made tests that run in a second an everyday habit.

:::photo{src="/lesson-images/rust/kent-beck.webp" alt="Kent Beck speaking at a conference in 2005, gesturing with one hand" credit="Barry Mulling" license="CC BY-SA 2.0" source="https://commons.wikimedia.org/wiki/File%3AKent_Beck_tells_it_like_it_is%2C_2005.jpg"}
Kent Beck in 2005.
:::
:::

:::step{type=concept title="Testing a Result" file="22-testing/examples/duration.rs" line="22-26"}
`duration` returns a `Result`, and its second test looks at the errors:

```rust
#[test]
fn duration_refuses_more_than_a_day() {
    assert!(duration(5_000).is_err());
    assert_eq!(duration(1_441), Err("1441 minutes are more than a day".to_string()));
}
```

- **`is_err()`** is true for every `Err`, whatever its message says. It is enough when only the refusal matters.
- **Comparing with `Err(...)`** checks the message as well. The function gives a `String` and text in quotes is a `&str`, so
  the expected text needs `.to_string()`.

When does the message matter? When a person will act on it. A parser that says "bad wind" although the power is broken still
returns an error, so `is_err()` is content, and somebody searches in the wrong field.

Two details of writing expected values:

```rust
let best: Result<(String, u32), String> = Ok(("North".to_string(), 3));
assert_eq!(best, Ok(("North".to_string(), 3)));

let missing: Result<u32, String> = Err(format!("no crew called {:?}", "West"));
assert_eq!(missing, Err("no crew called \"West\"".to_string()));
```

- When the value inside `Ok` is a tuple, the tuple's own brackets stand inside those of `Ok`.
- `{:?}` prints a text with quotes around it, so the message contains quotes. Inside a string you write a quote as `\"`.

:::diagram{name="rs-test-mutation"}
How Check judges a test: on the correct code it must pass, and with one planted mistake it must fail.
:::
:::

:::step{type=task task=test_parse title="Your turn: broken lines, tested" file="22-testing/tests/windwatch.rs" line="10-14"}
Fill `parse_rejects_broken_lines`. `parse` takes one log line and gives the turbine, the wind and the power as a tuple,
`Ok((turbine, wind, power))`, or an error message. Write one assert for each of these lines:

| Line | What `parse` must give |
|---|---|
| `T07,10:10,12.4,2100` | the good answer: `T07`, 12.4 and 2100.0 |
| `T07,10:20,12.9` | an error, because a field is missing |
| `T07,10:50,13.4,22O0` | an error with exactly the message `bad power "22O0"` |

Look closely at the last line: the power is `22O0`, with a capital letter O where a zero should be.

For the good line an exact comparison is right, although wind and power are decimals. Nothing is calculated here: the text
`12.4` in the line and the number `12.4` in your test become the same `f64`.

```bash run
cd /workspace/22-testing && cargo test -q --test windwatch parse
```

```text
running 1 test
.
test result: ok. 1 passed; 0 failed; 0 ignored; 0 measured; 1 filtered out; finished in 0.00s
```

The usual slips, tried on this lab's machine:

- **The turbine as plain text in quotes.** The test does not compile: ``expected `Result<(String, f64, f64), String>`, found
  `Result<(&str, {float}, {float}), _>` ``. Compare the first type inside the brackets: `parse` gives a `String`.
- **`is_err()` for the last line too.** The test passes, and Check answers: "it still passes when the error for a bad power
  shows the text of the wind instead". Only the full message notices that.

Press **Check**. This time it plants three bugs: the error for the power shows the text of the wind, a short line is not
refused, and wind and power are mixed up in a good answer.
:::

:::step{type=try title="Plant the bug yourself" file="22-testing/src/lib.rs" line="3-12"}
With both tests written, run everything:

```bash run
cd /workspace/22-testing && cargo test -q
```

```text
running 1 test
.
test result: ok. 1 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.00s


running 2 tests
..
test result: ok. 2 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.00s


running 1 test
.
test result: ok. 1 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.00s

all doctests ran in 0.32s; merged doctests compilation took 0.31s
```

Three groups: the unit test inside `lib.rs`, your two integration tests, and one that you have not met yet, a **doc test**. It
stands in the comment above `parse`:

```rust
/// "T07,time,wind,kW" as (turbine, wind, power), or an error message.
///
/// ```
/// let (turbine, wind, power) = ch22_testing::parse("T07,10:10,12.4,2100").unwrap();
/// assert_eq!(turbine, "T07");
/// assert_eq!(wind, 12.4);
/// assert_eq!(power, 2100.0);
/// ```
pub fn parse(line: &str) -> Result<(String, f64, f64), String> {
```

A comment with three slashes is the documentation of the function. The code between the two lines with three backticks is an
example for the reader. And `cargo test` takes it out, makes a small program of it, and runs it. So the example cannot become
wrong without anybody noticing. (`cargo doc` makes web pages from these comments. The documentation of every crate on
crates.io is made in this way.)

Now plant the one-character bug from the story in your own `src/lib.rs`: `wind_ms >= 25.0` becomes `wind_ms > 25.0`. You can
change it in the editor, or let `sed` do it. `sed -i 's/old/new/' file` replaces a text inside a file:

```bash run
cd /workspace/22-testing && sed -i 's/wind_ms >= 25.0/wind_ms > 25.0/' src/lib.rs && cargo test -q
```

```text
...
running 2 tests
. 1/2
power_curve_edges --- FAILED

failures:

---- power_curve_edges stdout ----

thread 'power_curve_edges' (11135) panicked at 22-testing/tests/windwatch.rs:10:5:
assertion `left == right` failed
  left: 2500.0
 right: 0.0
...
test result: FAILED. 1 passed; 1 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.00s

error: test failed, to rerun pass `--test windwatch`
```

(Shortened with "...". The line number is the line of the assert in our file, so yours may differ.) The edge test caught the
bug at once and shows both values: `left` is what the function gave, 2,500 kW at exactly 25 m/s, and `right` is what you
wrote, 0. The unit test for 12 m/s and the parser test still pass, because they look at other places. That is why edges get
their own asserts.

Put the code right again, and everything is green:

```bash run
cd /workspace/22-testing && sed -i 's/wind_ms > 25.0/wind_ms >= 25.0/' src/lib.rs && cargo test -q 2>&1 | grep "test result"
```

```text
test result: ok. 1 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.00s
test result: ok. 2 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.00s
test result: ok. 1 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.00s
```
:::

:::step{type=predict title="Guess first"}
:::question
Your curve test only checks 7.5 m/s and 12 m/s. A change moves the start of the turbine from 3 m/s to 2 m/s. Does your
test fail?
:::
- [ ] Yes: the function has changed, so its tests fail
- [x] No: both values are far from the edge that moved
- [ ] Yes, but only when `cargo test` runs without `-q`
:::explain
A test sees only the inputs that you give it. Bugs sit at the edges, here 3, 12 and 25 m/s, so test each edge and a value
just beside it.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
What is the difference between a test in `src/lib.rs` and one in `tests/`?
:::
- [ ] Tests in `src/lib.rs` run at every start of the program, tests in `tests/` only on demand
- [ ] Tests in `src/lib.rs` run one after another, tests in `tests/` at the same time
- [x] Tests in `src/lib.rs` can call private functions, tests in `tests/` only `pub` ones
:::explain
Both run with `cargo test` and never in the finished program. A file in `tests/` is a crate of its own, so it sees the library
exactly as any other user does.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Your parser test has one assert for a line with a broken power: `assert!(parse(line).is_err())`. It passes. What can still
be wrong?
:::
- [x] The message can blame the wrong field
- [ ] The parser can accept the line with a power of 0
- [ ] Nothing: a refused line is all that a test can see
:::explain
`is_err()` looks at the kind of answer, not at its text. If the parser accepted the line, the answer would be `Ok` and the
assert would fail. For the text, compare with the full `Err(...)`.
:::
:::

:::step{type=deep-dive title="Go deeper: testing in practice"}
**Expected panics.** `#[should_panic(expected = "overflow")]` above a test means: this test passes only if it panics, with a
message that contains "overflow".

**Printing in a test.** What a passing test prints is hidden. `cargo test -- --nocapture` shows it.

**Property tests.** The `proptest` crate (an add-on library) generates hundreds of random inputs for a rule such as
"any wind from 12 up to 25 gives 2,500", and when one fails it keeps trying simpler inputs until it finds the smallest
one that still fails, which is the easiest to read.
:::

:::step{type=recap}
You can now:

- write unit tests in `#[cfg(test)]` modules, integration tests in `tests/`, and an example in a `///` comment that is tested too;
- use `assert!`, `assert_eq!` and `assert_ne!`, and read a failure;
- test edges and error messages, not just happy paths;
- judge a test by whether it catches a planted bug.

That ends Part 5. Next, chapter 23: a real command-line tool.

:::photo{src="/lesson-images/rust/rs-22-notes.webp" alt="Handwritten notes about writing tests: #[test] + cargo test; assert_eq!(left, right); Unit tests and tests/ files; Test the edges: 3, 12, 25; Plant a bug: does it fail?" ai="true"}
One page of notes for this chapter.
:::
:::

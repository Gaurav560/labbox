:::step{type=story title="Lend it, don't give it away"}
To work out a turbine's average power, a function only needs to **read** the log. To clean up a meter glitch, a
function needs to **change** some readings. Neither should take the log away from its owner, as chapter 6's moves did.

In daily life you lend things: a book to a friend who reads it and gives it back; a pen to someone who writes with it.
Rust's word for lending is **borrowing**, and its symbol is `&`. A borrowed value has rules, and the compiler enforces
them so strictly that one of Rust's most famous error messages comes from here. Those rules are also why a Rust program
cannot read a list while another part of it is changing that list.

:::mission
Average a log by borrowing it to read, then cap glitched readings (bring them down to a highest value) by borrowing
the log to change it, in place.
:::
:::

:::step{type=concept title="References: & and &mut" file="07-borrowing/examples/lend.rs" line="2-19"}
A **reference** points at a value without owning it. You make one by writing `&` in front of a value. Here a function
borrows a list of wind speeds, to read it:

```rust
fn percent_above(winds: &Vec<f64>, limit: f64) -> f64 {
    let mut above = 0.0;
    for wind in winds {
        if *wind > limit {
            above += 1.0;
        }
    }
    above / winds.len() as f64 * 100.0
}
```

- `winds: &Vec<f64>` says: lend me a vector. The caller writes `percent_above(&winds, 12.0)` and still owns its list
  afterwards.
- `for wind in winds` goes over a borrowed list, so each `wind` is a reference too: it points at one number in the list.
- `*wind` is the number itself. Read the star as "the value it points at". For adding, as in `total += wind`, Rust
  follows the reference without a star. For comparing with `>`, you write it.
- `winds.len()` is the number of values in the list. It is a `usize` (a whole number, chapter 3), so it needs `as f64`
  before you divide by it.

And here a function borrows the same list to **change** it:

```rust
fn correct(winds: &mut Vec<f64>, offset: f64) {
    for wind in winds.iter_mut() {
        *wind += offset;
    }
}
```

- `&mut` lends the list for changing. The caller writes `correct(&mut winds, 0.5)`, and its own variable must be `mut`.
- `iter_mut()` goes over the list and gives a reference you may change through. `*wind += offset` changes the number in
  the caller's list. The function returns nothing: there is no `->`.

```bash run
cd /workspace/07-borrowing && cargo run -q --example lend
```

```text
above 12 m/s: 50 %
corrected: [12.1, 13.0, 13.5, 9.5]
above 12 m/s: 75 %
```

The list was lent three times, and `main` still owns it at the end.
:::

:::step{type=task task=average_power title="Your turn: an average, on loan" file="07-borrowing/src/lib.rs" line="3-10"}
Finish `average_power(log)`. It borrows a log of power readings in kW and returns their average: the sum of all readings,
divided by how many there are. The log `[2100.0, 2250.0, 1950.0]` has the average 2100.0.

The first lines of the function are written already. They deal with an empty log: dividing by a length of 0 would give
`NaN`, which means "not a number", so an empty log returns 0.0 early. You write the rest.

```bash run
cd /workspace/07-borrowing && cargo run -q
```

The first line should end with `average 4082 kW`. The program then stops at the `todo!` of the next task.

The usual slip, tried on this lab's machine: dividing by the length as it is. The compiler answers "cannot divide `f64`
by `usize`", and then lists what it could divide instead. The first line is the one to read.

Press **Check**.
:::

:::step{type=concept title="The borrowing rules" file="07-borrowing/examples/conflict.rs" line="3-9"}
At any moment, a value can have **either**:

- any number of **shared** references (`&`), all only reading, **or**
- exactly **one** **mutable** reference (`&mut`), and nothing else.

And no reference may live longer than the value it points at. Break either rule, and the program does not compile.

Here, `first` reads the vector while `push` tries to change it:

```bash run
cd /workspace/07-borrowing && cargo run -q --example conflict
```

```text
error[E0502]: cannot borrow `log` as mutable because it is also borrowed as immutable
 --> 07-borrowing/examples/conflict.rs:6:5
  |
5 |     let first = &log[0];
  |                  --- immutable borrow occurs here
6 |     log.push(1980.0);
  |     ^^^^^^^^^^^^^^^^ mutable borrow occurs here
7 |     println!("first reading: {first}");
  |                               ----- immutable borrow later used here

For more information about this error, try `rustc --explain E0502`.
error: could not compile `ch07-borrowing` (example "conflict") due to 1 previous error
```

This is not pickiness. `push` may need more room, and then all the numbers move to a new block of memory. `first`
would point at the old block, already given back: in C this is a real, common crash. Rust refuses to build it.

A function cannot return a reference to something it owns, either, because the owner is dropped when the function
ends. `examples/dangling.rs` tries:

```bash run
cd /workspace/07-borrowing && cargo run -q --example dangling
```

```text
error[E0106]: missing lifetime specifier
 --> 07-borrowing/examples/dangling.rs:3:16
  |
3 | fn latest() -> &Vec<f64> {
  |                ^ expected named lifetime parameter
  |
  = help: this function's return type contains a borrowed value, but there is no value for it to be borrowed from
...
help: instead, you are more likely to want to return an owned value
  |
3 - fn latest() -> &Vec<f64> {
3 + fn latest() -> Vec<f64> {
  |

For more information about this error, try `rustc --explain E0106`.
error: could not compile `ch07-borrowing` (example "dangling") due to 1 previous error
```

(The part left out, "...", suggests the `'static` lifetime, which the compiler itself calls uncommon.) "There is no value
for it to be borrowed from": return the vector itself, not a reference to it. Chapter 19 explains lifetimes, the
compiler's word for "how long a reference is valid".

:::diagram{name="rs-borrow"}
Many readers, or one writer: why push is refused while a reference into the vector is still in use.
:::
:::

:::step{type=history title="Readers, writers and a rule from 1971"}
:::before{title="Two hands on one list"}
When one part of a program changes data that another part is reading, the reader sees half-changed data, or memory
that has moved away. In programs with threads this is a data race, among the hardest bugs to find.
:::

In **1971** Courtois, Heymans and Parnas described the **readers-writers** problem: many readers may share data at
once, but a writer needs it alone. Databases and operating systems enforce that rule at run time, with locks. Rust's
borrow checker enforces the same rule ("many readers, or one writer") when compiling, inside a single thread too.
In chapter 25 the same rule is what lets Windwatch check 40 turbines on 40 threads without a data race.

:::solved
**No reading while changing.** Whole families of bugs (reading a list that has moved, using memory after it was given
back, data races) are refused when you compile, as long as nobody writes `unsafe`.
:::

:::timeline
- **1971** The readers-writers problem.
- **2015** Rust: the rule checked when compiling.
- **2018** Smarter borrow checking (non-lexical lifetimes).
:::
:::

:::step{type=task task=cap_readings title="Your turn: cap the glitches, in place" file="07-borrowing/src/lib.rs" line="12-16"}
A meter glitch sometimes reports 9,999 kW from a turbine that can make 2,500. Finish `cap_readings(log, max_kw)`: every
reading **above** `max_kw` becomes exactly `max_kw`, and all others stay as they are.

| The log before | `max_kw` | The same log afterwards |
|---|---|---|
| `[2100.0, 9999.0, 2500.0, 3100.5]` | 2500.0 | `[2100.0, 2500.0, 2500.0, 2500.0]` |
| `[1500.0, 2100.0]` | 2000.0 | `[1500.0, 2000.0]` |

The function returns nothing. It borrows the caller's log for changing, and changes it where it is.

```bash run
cd /workspace/07-borrowing && cargo run -q
```

The second line should say `average 2208 kW`. Press **Check**.

The usual slip, tried on this lab's machine: forgetting the stars. Inside the loop your variable is a reference, not a
number, so the compiler answers "mismatched types: expected `&mut f64`, found `f64`". You cannot compare a reference
with a number, or store a number in a reference. With a star in front you reach the reading itself.
:::

:::step{type=try title="One glitch, and a wrong average"}
```bash run
cd /workspace/07-borrowing && cargo run -q
```

```text
T07: [2100.0, 2250.0, 9999.0, 1980.0], average 4082 kW
capped: [2100.0, 2250.0, 2500.0, 1980.0], average 2208 kW
first 2100 kW, last 1980 kW, still 4 readings
```

One impossible reading pushed T07's average to **4,082 kW**, more than the turbine's whole rating. After capping, the
average is a believable **2,208 kW**. Both functions borrowed the same vector (`&log`, then `&mut log`, then `&log`
again), one at a time, and `main` still owns it at the end: "still 4 readings".

The last line takes two shared references at once (`first` and `last`): any number of readers is fine.

Capping is a choice, not the only answer: a careful monitor might drop the glitch, or flag it for a person. Chapter 15
shows how to report bad readings as errors.
:::

:::step{type=predict title="Guess first"}
:::question
`let r1 = &mut log; let r2 = &mut log; r1.push(1.0);` Does it compile?
:::
- [ ] Yes: both references point at the same log, so nothing can go wrong
- [ ] Yes, because `r2` is never used after it is made
- [x] No: there would be two writers at the same time
:::explain
One writer at a time. Stop using `r1` before you make `r2`, and it compiles.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why does `average_power` take `&Vec<f64>` instead of `Vec<f64>`?
:::
- [x] It only reads the log, so the caller should keep it
- [ ] A vector is too large to be handed to a function
- [ ] With `&`, the function works on its own private copy
:::explain
Taking `Vec<f64>` would move the log into the function, and the caller could not use it again.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
In the function `correct`, what does `*wind += offset;` change?
:::
- [ ] The reference `wind`, which now points at the next number
- [x] The number in the caller's own list that `wind` points at right now
- [ ] A copy of the number, which is thrown away after the loop
:::explain
`*` reaches through the reference to the value it points at.
:::
:::

:::step{type=deep-dive title="Go deeper: borrowing in practice"}
**Non-lexical lifetimes.** Since 2018 a borrow ends at its **last use**, not at the end of the block. In
`examples/conflict.rs`, move the line that prints the first reading **above** the `push`, and it compiles: it prints
2100, then the vector with three readings. The reference was finished with before anything changed. (Copying the number
out, `let first = log[0];` without `&`, also works: then there is no reference at all.)

**Methods borrow too.** `log.len()` borrows `log` to read it; `log.push(x)` borrows it mutably. The `.` does the `&` for
you.

**When the borrow checker says no.** Usually the fix is to finish reading before you change (copy the value out, or
restructure), not to fight it.
:::

:::step{type=recap}
You can now:

- lend a value with `&` to read it, and with `&mut` to change it;
- state the rules: many readers or one writer, and no reference outlives its value;
- read E0502 and E0106 and know why they protect you;
- change values in place through `iter_mut()` and `*`.

Next, chapter 8: slices and strings, borrowed views of part of a value.

:::photo{src="/lesson-images/rust/rs-07-notes.webp" alt="Handwritten notes about borrowing: &x = borrow to read; &mut x = borrow to change; Many readers OR one writer; No reference outlives its value; *r = the value behind r" ai="true"}
One page of notes for this chapter.
:::
:::

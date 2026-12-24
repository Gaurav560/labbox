:::step{type=story title="One line of the log, and the part you need"}
Every ten minutes each turbine writes one line to Windwatch's log:

```text
T07,2026-11-24 10:10,12.4,2100
```

Turbine, time, wind speed in m/s, power in kW. Often Windwatch needs only a **part** of something: the turbine id at
the start of the line, or the last hour of a day's readings. Copying that part into a new string or a new vector every
time would be slow with millions of lines. What Windwatch needs is a way to **point at part** of a value it does not own
and does not copy. That is a **slice**: a borrowed view of a piece of a list or a text.

Text in Rust also comes in two types, `String` and `&str`, which confuses almost every newcomer. By the end of this
chapter the difference will be obvious.

:::mission
Return the turbine id as a slice of the line, without copying it, then return the last hour of readings as a slice of
the day.
:::
:::

:::step{type=concept title="String and &str" file="08-slices-and-strings/src/main.rs" line="18-23"}
| | `String` | `&str` |
|---|---|---|
| what | owns its text, on the heap | borrows some text that lives somewhere else |
| can grow? | yes: `push_str`, `+` | no |
| made by | `String::from("..")`, `format!`, `.to_string()` | `"literal"`, or slicing a `String`: `&site[..11]` |
| use for | text you build or keep | parameters that only read text |

Here is one of each, from this chapter's `main.rs`:

```rust
let site = String::from("Kutch Coast Wind Farm"); // a String: owns its text, can grow
let short: &str = &site[..11]; // a &str: borrows part of it
println!("{short} ({} bytes of {})", short.len(), site.len());
```

- `site` is a `String`. It owns a text of 21 bytes on the heap. It may grow, and when `site` goes out of scope, the text goes
  too (chapter 6).
- `short` is a `&str`. It owns nothing. It only says where a piece of text begins and how long it is. Here that is the first
  11 bytes of the text that `site` owns. (The next step is about the square brackets, and later in this chapter you see why
  it counts in bytes.)
- The last line prints `Kutch Coast (11 bytes of 21)`. There is still only one text in memory. `short` is a view of its
  beginning.

So the question to ask is: who owns the text? A `String` does. A `&str` looks at text that belongs to somebody else. For a
text literal like `"T07"`, that somebody is the program itself (that is the `&'static str` of chapter 5).

You often need to go from one to the other:

- From a `String` to a `&str`: lend it, with `&` in front. `&line` works wherever a `&str` is wanted, and copies nothing.
- From a `&str` to a `String`: `.to_string()` makes a new text of its own. That is a copy.

A function that only reads text should therefore take `&str`. It then accepts both, a literal and a borrowed `String`
(`turbine_id(&line)` works when `line` is a `String`).
:::

:::step{type=concept title="Slicing with ranges" file="08-slices-and-strings/examples/parts.rs" line="2-14"}
`&value[start..end]` borrows the part from `start` up to, not including, `end`. Either side may be left out. Positions
start at 0:

```rust
let wind = "12.4 m/s";
let space = wind.find(' ').unwrap();   // 4: the position of the first space
let number = &wind[..space];           // "12.4": positions 0 to 3
let unit = &wind[space + 1..];         // "m/s": everything after the space
```

`number` and `unit` are views into `wind`, not copies. The compiler makes sure they cannot outlive `wind`.

`find` cannot promise to find something. It returns `Some(position)`, or `None` when the text has no such character. A
real function has to answer for both cases. That is what `match` is for:

```rust
fn unit(text: &str) -> &str {
    match text.find(' ') {
        Some(space) => &text[space + 1..],
        None => "",
    }
}
```

Read it as: look at what `find` gives. If it is `Some`, call the position inside it `space`, and return the part after
it. If it is `None`, return an empty text. Each case ends with a comma. Chapter 11 is all about `match`.

A list has slices too. This function leaves out the first hour of a day, which is six readings:

```rust
fn after_first_hour(readings: &[f64]) -> &[f64] {
    let start = readings.len().min(6);
    &readings[start..]
}
```

`&[f64]` is the type of a slice of `f64` values. `.min(6)` gives the smaller of two numbers: 6, or the length of the
list when it has fewer than six readings. Then `start` is never past the end.

```bash run
cd /workspace/08-slices-and-strings && cargo run -q --example parts
```

```text
"m/s" "kW" ""
[175.0, 200.0]
[]
```

The last line is a day with only four readings: nothing is left after the first hour, and nothing breaks.
:::

:::step{type=task task=turbine_id title="Your turn: the turbine id, without copying" file="08-slices-and-strings/src/lib.rs" line="3-9"}
Finish `turbine_id(line)`. It returns the part of a log line **before** its first comma.

| The line | Return |
|---|---|
| `"T07,2026-11-24 10:10,12.4,2100"` | `"T07"` |
| `"T12"` (no comma) | `"T12"`, the whole line |
| `",empty"` (starts with a comma) | `""` |

Return a slice of the line itself, not a new `String`. Check looks at that, too.

```bash run
cd /workspace/08-slices-and-strings && cargo run -q
```

The first three lines should start with T07, T12 and T31. Then the program stops at the `todo!` of the next task.

The function's type, `fn turbine_id(line: &str) -> &str`, already promises that it returns a view into `line`: the
compiler links the two, so the id can never outlive the line. That is chapter 19's lifetimes, done for you.

Press **Check**.
:::

:::step{type=concept title="Slices of lists, and bytes of text" file="08-slices-and-strings/examples/boundary.rs" line="2-5"}
A slice `&[f64]` accepts a borrowed `Vec<f64>`, an array, or part of either. That is why functions that read a list
take `&[f64]`, not `&Vec<f64>`.

Asking for a position past the end does not read some other memory, as C would: it stops the program. For text there
is one more rule. Rust strings are **UTF-8**, a code in which an English letter is one byte, `₹` is three bytes, and a
Hindi letter is three. Positions in a slice are **byte** positions, and a slice must not cut a character in half.

`examples/boundary.rs` takes `&price[..1]` of `"₹4.20"`: one byte, a third of the rupee sign.

```bash run
cd /workspace/08-slices-and-strings && cargo run -q --example boundary
```

```text
thread 'main' (2490) panicked at 08-slices-and-strings/examples/boundary.rs:4:26:
end byte index 1 is not a char boundary; it is inside '₹' (bytes 0..3 of string)
note: run with `RUST_BACKTRACE=1` environment variable to display a backtrace
```

Find positions with `find`, `split` or `char_indices`, never by counting letters yourself.

:::diagram{name="rs-slice"}
A slice is a pointer and a length into data someone else owns: no copy, and checked against the end.
:::
:::

:::step{type=history title="Reading past the end, and a code for every alphabet"}
:::before{title="Lengths nobody checked"}
In C a list is just a place in memory; nothing stops a program from reading past its end into whatever lies there.
:::

**OpenSSL** is the code that encrypted a large part of the web. In **April 2014** a bug in it became public: **Heartbleed**.
A server trusted a length sent by the other side and copied that many bytes back, up to 64 KB of whatever was in memory
next: passwords, private keys. A Rust slice always carries its length and checks every position against it.

Text had its own past: each country's old encoding could not show another's letters. In **September 1992** Ken Thompson
and Rob Pike designed **UTF-8** one evening in a New Jersey diner, sketching it on a placemat: every character in the
world, with English text unchanged. Today almost the whole web uses it, and every Rust string is UTF-8.

:::solved
**Views that cannot run off the end**, and text that holds any language, checked so that no character is ever cut in
half.
:::

:::timeline
- **1992** UTF-8, on a placemat.
- **2014** Heartbleed: a read past the end.
- **2015** Rust: slices carry their length.
:::

The Heartbleed bug was one of the first security bugs with its own name and logo. It came from one missing length check.

:::photo{src="/lesson-images/rust/heartbleed.webp" alt="A white heart with a thick red outline, red drops dripping from its bottom, on a black background" credit="Leena Kurjenniska / Codenomicon" license="CC0" source="https://commons.wikimedia.org/wiki/File:Heartbleed.svg"}
The Heartbleed logo, 2014.
:::
:::

:::step{type=task task=last_hour title="Your turn: the last hour of readings" file="08-slices-and-strings/src/lib.rs" line="11-16"}
Finish `last_hour(readings)`. A turbine sends a reading every ten minutes, so the last hour is the **last six** readings.
Return them as a slice. If there are fewer than six, return all of them.

| The readings | Return |
|---|---|
| ten: 1.0 to 10.0 | the six from 5.0 to 10.0 |
| three: 1.0, 2.0, 3.0 | all three |
| none | an empty slice |

You need the position where the last six start. Think about both cases: with ten readings it is 4, with three it is 0.

One tool helps here. `a.saturating_sub(b)` subtracts, but stops at 0 instead of going below it: `10_usize.saturating_sub(4)`
is 6, and `4_usize.saturating_sub(10)` is 0.

```bash run
cd /workspace/08-slices-and-strings && cargo run -q
```

Now the program runs to its end. It shows the last hour of ten readings, and of three. Press **Check**.

The usual slip, tried on this lab's machine: a plain minus. With ten readings it works. With three, the result would be
below zero, which a `usize` cannot hold, and the program stops: "attempt to subtract with overflow". That is chapter 3's
overflow, in a debug build.
:::

:::step{type=try title="Ids, the last hour, and a rupee of three bytes"}
```bash run
cd /workspace/08-slices-and-strings && cargo run -q
```

```text
T07 at 12.4 m/s
T12 at 3.1 m/s
T31 at 25.6 m/s
last hour: [2050.0, 2100.0, 2150.0, 2200.0, 2250.0, 2300.0]
last hour of 3: [1850.0, 1900.0, 1950.0]
Kutch Coast (11 bytes of 21)
14 characters, 16 bytes
```

The ids and wind speeds came straight out of the lines: `turbine_id` copied nothing. `last_hour` returned the last six
of ten readings, and with only three it returned all three instead of stopping the program.

The last line is worth a second look: `"₹4.20 per unit"` has **14** characters but takes **16** bytes, because `₹` is
three bytes. `.len()` counts bytes; `.chars().count()` counts characters. For Windwatch's log (plain letters and
digits) they agree; for a citizen's name in Gujarati, they would not.
:::

:::step{type=predict title="Guess first"}
:::question
`let v = vec![1.0, 2.0]; let s = &v[5..];` What happens?
:::
- [x] The program stops with a panic, because 5 is past the end
- [ ] `s` is an empty slice, because there is nothing at 5
- [ ] `s` shows whatever lies in memory after the vector
:::explain
Rust checks the range. Use `v.get(5..)` to get `None` instead of a panic.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Which parameter type should a function that only reads text take?
:::
- [ ] `String`
- [ ] `&String`
- [x] `&str`
:::explain
`&str` accepts literals and borrowed `String`s alike, and takes nothing away from the caller.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
What does `"₹5".len()` return?
:::
- [ ] 2, because it is two characters long
- [x] 4, because `₹` alone takes three bytes
- [ ] 8, because every character takes four bytes
:::explain
`len` counts bytes, and in UTF-8 `5` is one byte. `"₹5".chars().count()` is 2.
:::
:::

:::step{type=deep-dive title="Go deeper: text in practice"}
**Splitting.** `line.split(',')` gives each field as a `&str` slice of the line, without copying. The function `wind_of`
in `lib.rs` uses `.split(',').nth(2)`, the third field: counting starts at 0.

**Building text.** `let mut s = String::new(); s.push_str("T07"); s += ",12.4";` or simply `format!`.

**Bytes.** `line.as_bytes()` gives a `&[u8]`, the fastest way to scan plain ASCII logs, and how fast parsers work.
:::

:::step{type=recap}
You can now:

- tell `String` (owns, can grow) from `&str` (borrows), and choose `&str` for parameters;
- slice text and lists with ranges, without copying;
- return a slice of a parameter, safely;
- explain bytes versus characters in UTF-8, and avoid cutting a character in half.

That ends Part 2. Next, chapter 9: structs, so a reading becomes one value with named fields.

:::photo{src="/lesson-images/rust/rs-08-notes.webp" alt="Handwritten notes about slices and strings: String owns, &str borrows; &text[..3] = a slice, no copy; Read-only params: &str, &[T]; Out of range = panic; len() counts bytes, not chars" ai="true"}
One page of notes for this chapter.
:::
:::

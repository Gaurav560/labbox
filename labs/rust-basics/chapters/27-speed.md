:::step{type=story title="A quarter of a year, before the meeting starts"}
Each quarter the farm's owners ask for the energy each turbine produced. The log for one quarter is 40 turbines × 90
days × 144 readings a day: **518,400 lines**, 16 MB of text. The old script, written in Python, reads it and totals it.
It works, and it is not slow for one farm.

The company now runs twelve farms and wants the numbers every hour rather than every quarter, from a server it pays for
by the CPU-hour. Now "fast enough" has a price. This chapter measures Rust against the Python script on the same file,
and shows where Rust's speed comes from: not cleverness, but **not copying**.

:::mission
Parse a log line by slicing it instead of splitting it into new strings, then total the energy in a `HashMap` whose keys
borrow from the text.
:::
:::

:::step{type=concept title="Slicing, not splitting" file="27-speed/examples/settings.rs" line="2-17"}
The usual way to read a line is to split it into a list of fields:

```rust
let line = "T07,2026-11-24 10:10,12.4,2100";
let fields: Vec<String> = line.split(',').map(|field| field.to_string()).collect();
```

For this one line, the program asks for five new pieces of memory on the heap (chapter 6): one for the `Vec` and one for each of
the four `String`s. (We counted them.) Each such request is an **allocation**. One is cheap. Half a million lines make more than
two and a half million of them, only to read two fields of each line.

There is a way without any. Two methods cut a text in two, and both give back slices (chapter 8), so nothing is copied. A slice
is only a start and a length. Here is the first one, on a line of a settings file:

```rust
/// A line of a settings file: "low_kw = 200" gives Some(("low_kw", 200)). The name is a slice of the line.
fn setting(line: &str) -> Option<(&str, u32)> {
    let (name, value) = line.split_once('=')?;
    let value = value.trim().parse().ok()?;
    Some((name.trim(), value))
}
```

- `line.split_once('=')` looks for the **first** `=`. It gives `Some` with the text before it and the text after it, or `None`
  if there is none. The `?` hands the `None` on (chapter 17).
- `value.trim().parse()` gives a `Result`. `.ok()` turns a `Result` into an `Option`: the number stays, an error becomes `None`.
  So the same `?` works again. The compiler knows from the return type that a `u32` is wanted.
- The return type says `Option<(&str, u32)>`: the name points into the line. Its lifetime is connected to the line by itself
  (chapter 19).

The second method, `rsplit_once`, comes from the **right** and cuts at the **last** place. With a path you see the difference:

```rust
let path = "data/2026/t07.log";
println!("from the left:  {:?}", path.split_once('/'));
println!("from the right: {:?}", path.rsplit_once('/'));
```

```bash run
cd /workspace/27-speed && cargo run -q --example settings
```

```text
Some(("low_kw", 200))
None
None
from the left:  Some(("data", "2026/t07.log"))
from the right: Some(("data/2026", "t07.log"))
```

The two `None` lines are the settings `low_kw = many`, whose value is no number, and `low_kw`, which has no `=`.
:::

:::step{type=task task=fast_parse title="Your turn: parse by slicing" file="27-speed/src/lib.rs" line="4-9"}
Finish `turbine_and_power(line)`. A log line has four fields, but the total needs only the first and the last: the turbine, and
the power as a number.

| The line | Return |
|---|---|
| `T07,2026-11-24 10:10,12.4,2100` | `Some(("T07", 2100.0))` |
| `T07,2026-11-24 10:10,12.4, 2100 ` with spaces around the power | the same |
| `T07,x,1,22O0`: the power has a letter O in it | `None` |
| `T07`: no comma | `None` |

The turbine has to be a slice of the line, not a copy. Think about the commas: one of the two fields ends at the first comma, and
the other one begins after the last. You do not need what is in between; `_` is the name for something you throw away.

```bash run
cd /workspace/27-speed && cargo run -q --release
```

The first line should be `one line: Some(("T07", 2100.0))`. Then the program writes its test file, which takes a moment, and
stops at the next task's `todo!`.

The usual slip, tried on this lab's machine: `split_once` for both cuts. The second one then stops at the first comma that is
left, so the "power" still has commas in it and is no number. Every line gives `None`, and Check asks from which side you cut.

Press **Check**.
:::

:::step{type=history title="What speed is worth"}
:::before{title="Fast or safe, pick one"}
For decades the choice for a busy server was C or C++, fast but open to memory bugs, or a language with a garbage
collector, safe but heavier and with pauses while the collector runs.
:::

Companies started publishing what Rust changed for them. **Discord** (**2020**) moved a service from Go to Rust because
Go's garbage collector paused it every two minutes, and the latency spikes disappeared. **Cloudflare** replaced its
nginx-based proxy with **Pingora** (**2022**), written in Rust, and reported about **70% less CPU and 67% less memory**
for the same traffic, across a network that handles a large share of the web's requests. **AWS** built **Firecracker**
(**2018**), the small virtual machines under AWS Lambda, in Rust. Python is not left out. **Polars**, a Python library for big
tables, and **Ruff**, a tool that checks Python code, are written in Rust. That is how a lot of Rust reaches people who never
write it.

:::solved
**Speed you can bill.** On rented servers, CPU time and memory are money. A program that needs a sixth of the CPU gets by
with about a sixth of the servers.
:::

:::timeline
- **2018** Firecracker, under AWS Lambda.
- **2020** Discord moves a service from Go to Rust.
- **2022** Cloudflare's Pingora: 70% less CPU.
:::

Where the bill comes from: rows of server racks, each drawing power and cooling around the clock.

:::photo{src="/lesson-images/rust/datacenter.webp" alt="A long, brightly lit aisle between rows of white server racks with perforated doors" credit="PiDatacenters" license="CC BY-SA 4.0" source="https://commons.wikimedia.org/wiki/File%3ARacks_Amravati_Data_Center.jpg"}
Server racks in a data centre in Amaravati, India.
:::
:::

:::step{type=concept title="Keys that borrow" file="27-speed/examples/parts.rs" line="2-18"}
The energy has to be added up for each turbine, so you need a `HashMap` (chapter 14). There, the keys were `String`s. They do not
have to be. This function counts the words of a text, and its keys are slices of that text:

```rust
use std::collections::HashMap;

/// How often each word stands in a text. The keys are slices of the text, so no word is copied.
fn count_words(text: &str) -> HashMap<&str, u32> {
    let mut counts = HashMap::new();
    for word in text.split_whitespace() {
        *counts.entry(word).or_insert(0) += 1;
    }
    counts
}
```

`split_whitespace` hands out the words, each one a `&str`. The first time a word comes, `entry(word).or_insert(0)` puts it into the
map, with a count of 0. Every later time it finds the same key again, because `&str` keys are compared by their text.

```bash run
cd /workspace/27-speed && cargo run -q --example parts
```

```text
3 kinds of parts
bolt: 3, fuse: 2, cable: 1
```

Six words, three keys, and no `String` anywhere. The return type, `HashMap<&str, u32>`, tells every caller what this costs: the map
points into `text`, so it may not live longer than `text`. The compiler sees to it.

For the log it is the same picture, only bigger: 518,400 lines, 40 turbines, and 40 keys that point into the text of the file.

:::diagram{name="rs-speed"}
One 16 MB string; every key in the map is a slice pointing into it, so totalling half a million lines copies nothing.
:::
:::

:::step{type=task task=borrowed_keys title="Your turn: total by turbine" file="27-speed/src/lib.rs" line="11-16"}
Finish `energy_by_turbine(text)`. `text` is a whole log file, with one reading on each line. Return a map from each turbine to its
energy in kWh.

| The text | The map |
|---|---|
| two lines of T07 with 2100 and 2400 kW | T07: 750.0 |
| T07 with 2100, T12 with 140, T07 with 2180 | T07: 713.3, T12: 23.3 |
| a line that `turbine_and_power` cannot read | nothing is added for it, and the lines after it count as always |

A reading stands for ten minutes, a sixth of an hour. So 2,100 kW is 350 kWh, as in chapter 14. Your function from the first task
reads the lines for you, and `text.lines()` hands them out, each one a slice of `text`. The keys of the map are the slices that you
get, without a copy.

```bash run
cd /workspace/27-speed && cargo run -q --release
```

You should see 518,400 lines, 40 turbines, and `T07: 2696858 kWh`.

The usual slip, tried on this lab's machine: turning the key into a `String` first, as chapter 14 did. That is a copy for every
line, and it does not fit the return type. The compiler says "expected `HashMap<&str, f64>`, found `HashMap<String, f64>`".

Press **Check**. It also looks whether the keys point into the text.
:::

:::step{type=try title="The race" file="27-speed/examples/copying.rs" line="7-25"}
Four versions do the same job on the same file: read 16 MB, and add up the energy of each turbine. (The first run of your program
wrote the file, `data/quarter.log`. Writing it is not part of the measured time.)

Yours, with slices:

```bash run
cd /workspace/27-speed && cargo run -q --release
```

```text
one line: Some(("T07", 2100.0))
518400 lines, 16 MB, 40 turbines
T07: 2696858 kWh
read and totalled in 26.5 ms
```

The same in Rust, but with a `Vec<String>` for every line and a `String` for every key. Open the file and compare it with yours:

```bash run
cd /workspace/27-speed && cargo run -q --release --example copying
```

```text
T07: 2696858 kWh
read and totalled in 72.3 ms
```

The old script in Python:

```bash run
cd /workspace/27-speed && python3 compare.py
```

```text
T07: 2696858 kWh
read and totalled in 186.0 ms
```

And yours again, but as a debug build, without `--release`:

```bash run
cd /workspace/27-speed && cargo run -q
```

```text
one line: Some(("T07", 2100.0))
518400 lines, 16 MB, 40 turbines
T07: 2696858 kWh
read and totalled in 187.2 ms
```

Your times will differ, because the server also works for others. So we ran each version 24 times in a lab machine and took the
**fastest** run of each, the one that was disturbed least:

| Version | Fastest of 24 runs | Against your version |
|---|---|---|
| Rust, `--release`, slices | 25 ms | 1 × |
| Rust, `--release`, copying every field | 68 ms | 2.7 × |
| Python 3.12 | 176 ms | 7 × |
| Rust, debug build, slices | 187 ms | 7.4 × |

The answer is the same every time: 2,696,858 kWh for T07. Three things to take away:

- Rust is about **seven times** as fast as Python here. For simple work on text that is a usual result. Calculations in plain Python
  loops often show a bigger gap.
- Copying alone cost 43 ms, although both Rust programs do the same work. That is more than half of the slower program's time.
- A debug build is as slow as Python. Always measure with `--release` (chapter 21).

For one file, the difference is a fraction of a second. For a server that does this work all day, it is the difference
between one machine and seven.
:::

:::step{type=predict title="Guess first"}
:::question
Could `energy_by_turbine` return its map, and the caller drop the text and keep the map?
:::
- [ ] Yes, because the map owns its keys and its values
- [x] No, because the keys are slices of the text
- [ ] Yes, but only in a release build, where the text stays in memory
:::explain
`HashMap<&str, f64>` borrows from `text`, and the compiler refuses to drop the text first. If the map must live longer, make a
`String` once for each of the 40 turbines at the end, and not for each line.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Where does the copying version lose its time?
:::
- [ ] It reads the file twice, once for each kind of field
- [ ] It turns all four fields of a line into numbers
- [x] It asks for new memory several times for every line
:::explain
Six allocations for each of half a million lines: a `Vec`, four `String`s, and one more `String` for the key. Each of them also has
to be given back.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why should you never judge the speed of a program by its debug build?
:::
- [x] It is built to be debugged, without the compiler's optimisations
- [ ] It rounds the measured times to whole milliseconds
- [ ] It leaves out the checks for overflow, so it looks too fast
:::explain
The table shows it: the same code took 25 ms and 187 ms. (The last answer has it the wrong way round: overflow is checked in the
debug build, chapter 3.) What your users run is the release build, so measure that one.
:::
:::

:::step{type=deep-dive title="Go deeper: making Rust fast"}
**Measure first.** `cargo bench` with the `criterion` crate times a function many times and reports the spread;
`perf` and `cargo flamegraph` show which lines take the time.

**Bigger than memory.** `BufReader::new(file).lines()` reads a line at a time (each line a new `String`, but memory
stays small); `memmap2` maps a huge file into memory without reading it.

**More CPUs.** The log could be split into 16 parts, one thread each (chapter 25), and the maps merged at the end.

**Release settings.** In `Cargo.toml`, `[profile.release] lto = true` and `codegen-units = 1` let the optimiser see the
whole program at once, for a few more percent.
:::

:::step{type=recap}
You can now:

- parse text with `split_once` and `rsplit_once`, returning slices instead of new strings;
- build a `HashMap` whose keys borrow from the text, and read what its type promises;
- measure honestly: the same data, release builds, more than one run;
- explain where Rust's speed comes from, and what it is worth on a server bill.

Next, chapter 28, the last: Windwatch as a web service.

:::photo{src="/lesson-images/rust/rs-27-notes.webp" alt="Handwritten notes about speed: split_once: a slice, no copy; HashMap of &str keys borrows; 27 ms Rust, 182 ms Python; Copying cost 2x; Measure with --release" ai="true"}
One page of notes for this chapter. The times on it come from an earlier run; the table in "The race" is newer.
:::
:::

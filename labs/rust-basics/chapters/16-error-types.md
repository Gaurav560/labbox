:::step{type=story title="9,999 kW from a 2,500 kW turbine"}
Turbine T12's log says it made **9,999 kW** at 10:30. A turbine rated at 2,500 kW cannot do that: it is the meter
glitch from chapter 7, and this time Windwatch should refuse the line with a clear reason, not cap it silently.

Error messages in `String`s worked in chapter 15, but a program cannot do much with a string except print it. Code
that wants to **react** (skip glitches but stop on a missing file, count each kind of problem, retry only network
errors) needs errors it can match on. Rust's answer is an **enum of errors**, one variant per kind of problem, each
with its data and its message. The **thiserror** crate writes the repetitive code for such an enum.

The program at the top (`main`) has a different need: collect any error, add **where** it happened ("data/t12.log,
line 3") and print it. The **anyhow** crate does exactly that. Library code uses thiserror; application code uses
anyhow. This is how most real Rust programs are written.

:::mission
Add a "too much power" variant to Windwatch's error enum and return it, then load a log file with anyhow, adding the
file and line to every error.
:::
:::

:::step{type=concept title="Crates from crates.io" file="16-error-types/Cargo.toml" line="6-8"}
This chapter's `Cargo.toml` names two libraries that other people wrote:

```toml
[dependencies]
anyhow = "=1.0.105"
thiserror = "=2.0.24"
```

Cargo downloads such a library (and the ones it needs itself) from **crates.io**, Rust's public collection, compiles it
once, and links it into your program. Here they are already downloaded and compiled for you, because this lab has no
internet.

The number is a version. `"=1.0.105"` means exactly this one, so that every learner builds the same thing. In your own
projects you will mostly see `"1.0.105"`, without the `=`. That means "1.0.105, or a newer 1.x": the maker of a crate
promises not to break your code within the same first number. Which version was really used is written down in the file
`Cargo.lock`, so your colleagues get the same one.
:::

:::step{type=try title="A crate for your own project: cargo add"}
You do not have to type those lines yourself. **`cargo add`** and a name does it. Make a new project in your home folder,
as in chapter 1:

```bash run
cargo new ~/ice-watch
```

```text
    Creating binary (application) `ice-watch` package
note: see more `Cargo.toml` keys and their definitions at https://doc.rust-lang.org/cargo/reference/manifest.html
```

Now add anyhow to it, and look at its `Cargo.toml`:

```bash run
cd ~/ice-watch && cargo add anyhow && cat Cargo.toml
```

```text
      Adding anyhow v1.0.105 to dependencies
             Features:
             + std
             - backtrace
     Locking 1 package to highest Rust 1.100.1 compatible version
[package]
name = "ice-watch"
version = "0.1.0"
edition = "2024"

[dependencies]
anyhow = "1.0.105"
```

Cargo looked up the newest version and wrote the last line for you. From now on, `use anyhow::Context;` works in this
project. The opposite command is `cargo remove anyhow`.

**Features** are parts of a crate that you can switch on (`+`) or leave off (`-`). You ask for one by its name:
`cargo add serde --features derive`. In `Cargo.toml` that becomes `features = ["derive"]`, and you will see it there in
chapter 23.

**On your own computer** this works for every crate on crates.io, because Cargo downloads what is missing. In this lab
there is no internet, so you can add only the crates that this course uses, such as anyhow, axum, clap, csv, serde,
serde_json, thiserror and tokio. For any other, Cargo has to give up:

```bash run
cd ~/ice-watch && cargo add rand
```

```text
error: the crate `rand` could not be found in registry index.
```
:::

:::step{type=concept title="An error enum with thiserror" file="16-error-types/examples/order.rs" line="2-38"}
The farm's store has spare parts, and an order can go wrong in two ways. Each way becomes a variant of an enum, with the
data that belongs to it:

```rust
use thiserror::Error;

#[derive(Debug, Error, PartialEq)]
enum OrderError {
    #[error("there is no part called {name:?}")]
    UnknownPart { name: String },
    #[error("{wanted} pieces are too many, {left} are left")]
    NotEnough { wanted: u32, left: u32 },
}
```

- The line `#[error("...")]` stands directly **above** its variant. It is the message of that variant, and the names in
  curly brackets are the variant's own fields.
- `Error` in the `derive` list comes from thiserror. It does two things: it makes the messages printable with `{}`, and it
  gives the enum the trait `Error`. A **trait** is an ability with a name (chapter 18 is about them), and `Error` is the one
  that says "I am an error". Other crates, like anyhow, accept every type that has it.

The function returns `Err` with one of the two variants:

```rust
fn order(name: &str, wanted: u32) -> Result<u32, OrderError> {
    let left = match name {
        "fuse" => 12,
        "fan belt" => 2,
        _ => return Err(OrderError::UnknownPart { name: name.to_string() }),
    };
    if wanted > left {
        return Err(OrderError::NotEnough { wanted, left });
    }
    Ok(left - wanted)
}
```

A caller can print any of these errors. And, unlike with a `String`, it can also **react to one kind**:

```rust
if let Err(OrderError::NotEnough { wanted, left }) = order("fan belt", 3) {
    println!("ask the factory for {} more", wanted - left);
}
```

```bash run
cd /workspace/16-error-types && cargo run -q --example order
```

```text
fuse: done, 8 left
fan belt: 3 pieces are too many, 2 are left
rotor: there is no part called "rotor"
ask the factory for 1 more
```

In Windwatch's own enum you will see a field of type `&'static str`. It means "a text that is written in the program
itself", like `"power"`. The program always has it, so nobody needs to own it.
:::

:::step{type=task task=error_enum title="Your turn: a variant for glitches" file="16-error-types/src/lib.rs" line="11-35"}
`ReadingError` knows two kinds of trouble. Add a third one, for readings that no turbine can make, and use it:

- The variant is called `TooMuchPower`, and it carries the power in a field `kw`, an `f64`.
- Its message, for 9999 kW, is `power 9999 kW is more than the turbine's 2500 kW`. Only the first number comes from the
  field.
- `parse_reading` returns it when the power is **more than** 2,500 kW. Exactly 2,500 is fine: that is full power.

| The line | Return |
|---|---|
| `T12,10:30,8.1,9999` | `Err`, with `TooMuchPower` and 9999.0 in it |
| `T12,10:30,12.1,2500` | `Ok` with the reading |
| the other broken lines | the same errors as before |

You need the power as a number before you can judge it, so think about where in the function the test belongs.

This small program counts glitches and skips them, and stops at every other error:

```bash run
cd /workspace/16-error-types && cargo run -q --example glitches
```

Before your change it does not compile: "no variant named `TooMuchPower`". After it, it prints
`3 good readings, 1 glitch skipped`. Open the file `examples/glitches.rs` and look at its `match`: that is what an enum of
errors makes possible. (`other.into()` there turns our error into anyhow's, the type that `main` promises. `?` makes this
conversion by itself; with `return` you have to ask for it. Chapter 18 shows how such a conversion is written.)

The usual slip, tried on this lab's machine: a variant without its message above it. thiserror then says
"missing #[error("...")] display attribute".

Press **Check**.
:::

:::step{type=concept title="anyhow: any error, with context" file="16-error-types/examples/limit.rs" line="2-18"}
A program meets errors of many types: from the operating system, from `parse`, from our own enum. `anyhow::Result<T>` is a
`Result` whose error can be **any** of them. And anyhow adds a method to every `Result`: `with_context`. It puts a sentence
on top of the error, and keeps the error itself underneath.

This example reads a file that should hold one number:

```rust
use std::fs;

use anyhow::Context;

/// The power limit from a file that holds one number.
fn read_limit(path: &str) -> anyhow::Result<f64> {
    let text = fs::read_to_string(path).with_context(|| format!("no limit in {path}"))?;
    let limit = text.trim().parse::<f64>().with_context(|| format!("{path} should hold one number"))?;
    Ok(limit)
}
```

- The order is always the same: the call that can fail, then the context, then `?`.
- `|| format!(...)` is a small function without inputs (chapter 20 explains them). It is only called when there really is an
  error, so the message costs nothing when all goes well.
- `use anyhow::Context;` at the top is what brings `with_context` in.
- The two calls fail with two different error types, and one return type carries both.

The example's `main` reads `data/limit.txt`, and then, on purpose, a log file that does not hold one number:

```bash run
cd /workspace/16-error-types && cargo run -q --example limit
```

```text
2500 kW
Error: data/t07.log should hold one number

Caused by:
    invalid float literal
```

When `main` returns an anyhow error, Rust prints the context first and the original cause below it.

:::diagram{name="rs-error-chain"}
The low-level cause stays at the bottom; each layer adds where it happened on top, and main prints the whole chain.
:::
:::

:::step{type=history title="Error handling, as a community decision"}
:::before{title="Every crate its own way"}
In Rust's first years every library invented its own error handling, and programs had to convert between them by
hand.
:::

The Rust community tried several helper crates (`error-chain` in **2016**, `failure` in **2017**) before settling on two
small ones by David Tolnay in **2019**: **thiserror** for libraries (precise error enums) and **anyhow** for
applications (any error, with context). They are among the most downloaded crates on crates.io, and both work with
the standard `Error` trait, so they mix freely.

:::solved
**Precise errors inside, readable errors outside.** Libraries say exactly what went wrong; programs say where.
:::

:::timeline
- **2016** error-chain.
- **2017** failure.
- **2019** thiserror and anyhow.
:::
:::

:::step{type=task task=load_with_context title="Your turn: load a file, with context" file="16-error-types/src/lib.rs" line="37-42"}
Finish `load(path)`. It reads a log file and returns all its readings in order. It stops at the first problem, and the
error says **where** it was:

| The file | Return |
|---|---|
| `data/t07.log`, three good lines | `Ok` with three readings |
| `data/t12.log`, a glitch in the third line | an error with the context `data/t12.log, line 3` |
| `data/t99.log`, which does not exist | an error with the context `cannot read data/t99.log` |

Use these words, because the check looks for them. The cause below them comes by itself: from `parse_reading` or from the
operating system.

You have all the parts. Reading a file with context is in the example. `text.lines()` hands out the lines of a text one by
one, and `.enumerate()` (chapter 13) numbers them for you. It counts from 0, and people count lines from 1. At the top of
the file you need the same two `use` lines as the example: `std::fs` and `anyhow::Context`.

```bash run
cd /workspace/16-error-types && cargo run -q -- data/t12.log
```

(`--` passes what follows to your program instead of to Cargo.)

The usual slip, tried on this lab's machine: `?` without any context. It still compiles, because anyhow takes any error.
But the message then says only `power 9999 kW is more than the turbine's 2500 kW`, with no file and no line, and somebody
has to search for it.

Press **Check**. It loads a good file, a file whose line 2 is cut short, and a path that does not exist.
:::

:::step{type=try title="A good file, a glitch, and a file that is not there"}
`main` takes the file's name from the command line: `std::env::args()` are the words you typed, and `nth(1)` is the first
one after the program's own name. (Chapter 23 does this in a better way.)

```bash run
cd /workspace/16-error-types && cargo run -q -- data/t07.log
```

```text
data/t07.log: 3 readings, average 2173 kW
```

```bash run
cd /workspace/16-error-types && cargo run -q -- data/t12.log
```

```text
Error: data/t12.log, line 3

Caused by:
    power 9999 kW is more than the turbine's 2500 kW
```

```bash run
cd /workspace/16-error-types && cargo run -q -- data/t99.log
```

```text
Error: cannot read data/t99.log

Caused by:
    No such file or directory (os error 2)
```

The good file loaded. The glitch file stopped at **line 3**, and the message has two layers: where (the context that `load`
added) and why (the message of your variant). The missing file got the same treatment, with the operating system's reason
underneath. Nobody had to write a `match` in `main`: `?` and anyhow did it. Both failures end with exit code 1, so a script
can see them.

Should one glitch stop the whole load? That is a decision, and the enum leaves it to you. `load` stops. The small program
`glitches.rs` skips and counts.
:::

:::step{type=predict title="Guess first"}
:::question
`load` returns `anyhow::Result`, and `parse_reading` returns `Result<Reading, ReadingError>`. Why does `?` work between
them?
:::
- [x] `?` converts the error, and anyhow accepts every real error type
- [ ] Both types are called `Result`, so the compiler treats them as one
- [ ] `?` throws the old error away, and anyhow writes a new one
:::explain
When the two error types differ, `?` looks for a conversion from one to the other. anyhow has one for every type with the
trait `Error`, and thiserror's `derive` gave `ReadingError` that trait. Nothing is lost on the way.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why does the library use an enum (thiserror) instead of `String` errors?
:::
- [ ] An enum can print a better message than a `String` can
- [x] Callers can match on the kind of error and react to it
- [ ] A `String` is not allowed in the `Err` of a `Result`
:::explain
`String` errors can only be shown; enum errors can be handled. Chapter 15 used `String` errors, and they work well as long
as nobody has to react to one kind.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
What does `with_context` do to an error?
:::
- [ ] It replaces the error with a friendlier message
- [ ] It tries the failed call a second time
- [x] It puts a message on top and keeps the cause
:::explain
The message says where it happened, the cause below says why. Nothing is lost.
:::
:::

:::step{type=deep-dive title="Go deeper: errors in real programs"}
**`#[from]`.** A variant can wrap another error, and `?` then converts by itself:

```rust
#[derive(Debug, thiserror::Error)]
enum LoadError {
    #[error("cannot read the log")]
    Io(#[from] std::io::Error),
}
```

There is no `PartialEq` in this `derive` list, unlike in `ReadingError`. `std::io::Error` cannot be compared with `==`, so with
`PartialEq` in the list this enum does not compile.

**Back from anyhow to your enum.** An anyhow error remembers what it was made from. `downcast_ref` asks for it:

```rust
if let Err(error) = load("data/t12.log") {
    if let Some(ReadingError::TooMuchPower { kw }) = error.downcast_ref::<ReadingError>() {
        println!("stopped at a glitch of {kw} kW");
    }
}
```

**Exit codes.** When `main` returns `Err`, the process exits with code 1, so shell scripts and schedulers notice.

**Backtraces.** Set `RUST_BACKTRACE=1` to see where a panic happened, function by function.
:::

:::step{type=recap}
You can now:

- use crates from crates.io, pinned in `Cargo.toml`;
- define an error enum with thiserror, one variant and message per kind of problem;
- return any error from a program with anyhow, adding context at each layer;
- read a two-layer error message: where, and why.

That ends Part 4. Next, chapter 17: generics, code that works for many types.

:::photo{src="/lesson-images/rust/rs-16-notes.webp" alt="Handwritten notes about your own error types: Library: thiserror enum; #[error('...')] = the message; App: anyhow::Result; with_context = where; Caused by: = why" ai="true"}
One page of notes for this chapter.
:::
:::

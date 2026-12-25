:::step{type=story title="An elevator that crashed, and a language that would not let it"}
In 2006 a programmer named **Graydon Hoare** came home to his apartment building in Vancouver and found the elevator
broken, again. Its software had crashed. He lived on the 21st floor. Climbing the stairs, he thought about why
programs like that crash so often: most of them were written in C or C++, languages that let a program read memory it
no longer owns, or write past the end of a list, and nobody notices until the day it breaks.

That evening he started a small language of his own, with a strict idea: **the compiler should refuse to build a
program that could make those mistakes**. Not warn about them, refuse. (A **compiler** is the program that turns the
text you write into a program the computer can run.) He named it after the rust fungi, tough little organisms that are
hard to kill. That language is **Rust**.

In this course you will build **Windwatch**, the monitoring software of a wind farm on the Kutch coast in Gujarat:
40 turbines, each writing down its wind speed, rotor speed and power every few minutes. A monitor like that must never
crash on a bad line of data, must be fast with millions of readings, and must watch 40 turbines at once. Those are
exactly the things Rust is good at. Today, Windwatch says its first words.


Wind turbines along the Gujarat coast, where the wind off the Arabian Sea is strong and steady. Windwatch watches 40 of them.

:::photo{src="/lesson-images/rust/windfarm.webp" alt="A row of tall white wind turbines on a flat sandy shore behind rough blue sea and a rocky breakwater" credit="Priyaansh pandey" license="CC BY-SA 4.0" source="https://commons.wikimedia.org/wiki/File:Windmills_of_gujarat.jpg"}
Wind turbines on the coast of Gujarat.
:::
:::mission
Make Windwatch introduce itself, then fix a program that Rust refuses to build, with the compiler's help. At the end,
start a project of your own.
:::
:::

:::step{type=history title="From one programmer's evenings to the Linux kernel"}
:::before{title="Fast, or safe: pick one"}
For decades a team had to choose. C and C++ ran fast and controlled memory directly, and about **70%** of the serious
security bugs in Microsoft's and Google's software came from memory mistakes. Java, Python and Go were safe, but paid
for it with a garbage collector, a program that runs alongside yours and cleans up memory, using time and space.
:::

**Mozilla**, the makers of Firefox, began paying for Rust's development in **2009**, hoping to build a faster, safer
browser engine. Rust **1.0** came out on **15 May 2015**, with a promise that code written for 1.0 would keep
compiling. In **2021** Amazon, Google, Huawei, Microsoft and Mozilla founded the **Rust Foundation** to look after it.
In **December 2022** Linux 6.1 accepted Rust next to C for writing parts of the kernel, and in **December 2025** the
kernel's developers agreed that Rust there is no longer an experiment: it stays. Android, Windows and the servers of
most large cloud companies now have Rust inside.

Programmers like it, too. In Stack Overflow's yearly survey Rust was the most admired language every year from 2016 to
2025. In 2026 two tiny languages, with 17 and 34 users in the whole survey, stood above it. Among the languages in
wide use Rust was still first: two of three people who had used it wanted to keep using it.

:::solved
**Fast and safe at once.** Rust checks memory safety when it compiles, so the program needs no garbage collector and
runs about as fast as C.
:::

:::timeline
- **2006** Graydon Hoare starts Rust after an elevator crash.
- **2009** Mozilla sponsors Rust.
- **2015** Rust 1.0.
- **2021** The Rust Foundation.
- **2022** Rust in the Linux kernel, no longer an experiment since 2025.
:::

Rust programmers call themselves Rustaceans, and their unofficial mascot is Ferris the crab, drawn by Karen Rustad Tölva in 2015 and given to everyone with no rights reserved.

:::photo{src="/lesson-images/rust/ferris.webp" alt="Ferris, a cartoon orange crab with a spiky shell, big round eyes and raised claws" credit="Karen Rustad Tölva" license="CC0" source="https://commons.wikimedia.org/wiki/File:Rustacean-orig-noshadow.svg"}
Ferris, the unofficial mascot of Rust.
:::
:::

:::step{type=concept title="Cargo: your project's builder" file="01-why-rust/Cargo.toml" line="1-6"}
Rust comes with **Cargo**, a tool that builds your code, runs it, tests it and fetches libraries. Cargo works on
**packages**. A package is a folder with a `Cargo.toml` file that names it, and a `src` folder with the code:

```toml
[package]
name = "ch01-why-rust"
version.workspace = true
edition.workspace = true
```

What the compiler makes out of a package is called a **crate**: one program, or one library that other programs use.
Most packages hold a single crate, so many people use the two words for the same thing. The package of this chapter
holds two programs, so it has two crates. They are the two files in `src/bin/`.

In this course every chapter folder is its own package. The `Cargo.toml` at the top of your workspace joins them all
into one **workspace**, so they share settings and one build folder. That is what `version.workspace = true` says: take
the version from the file at the top. The `edition` (2024 here) is the version of the language's rules your code uses.

| Command | What it does |
|---|---|
| `cargo build` | compiles the package into a program |
| `cargo run` | builds it if anything changed, then runs it |
| `cargo run --bin name` | runs one of several programs in the package |
| `cargo run --example name` | runs a small extra program from the `examples` folder |
| `cargo test` | builds and runs the tests (chapter 22) |
| `cargo check` | only checks that the code compiles; fast |

A plain `cargo run` works where there is one program. This chapter has two, so Cargo asks which one you mean:

```text
error: `cargo run` could not determine which binary to run. Use the `--bin` option to specify a binary, or the `default-run` manifest key.
available binaries: fix_first_errors, hello_windwatch
```

A **binary** is the finished program, the file the computer runs. Most chapters after this one have a single program,
and there `cargo run` is enough.
:::

:::step{type=example title="Worked example: a program in Rust" file="01-why-rust/src/bin/hello_windwatch.rs" line="2-7"}
Here is the smallest Rust program, the one every new Cargo project starts with:

```rust
fn main() {
    println!("Hello, world!");
}
```

- `fn main()` is a **function** named `main`. Every Rust program starts running there.
- The curly brackets `{ }` hold what the function does.
- `println!` prints one line. The `!` means it is a **macro**, a piece of code that writes more code for you when the
  program is compiled. For now, think of it as "a function with an exclamation mark".
- The text to print stands in double quotes.
- Every statement ends with a **semicolon** `;`.

Run it, exactly as it is in your workspace now:

```bash run
cd /workspace/01-why-rust && cargo run --bin hello_windwatch
```

```text
   Compiling ch01-why-rust v0.1.0 (/workspace/01-why-rust)
    Finished `dev` profile [unoptimized + debuginfo] target(s) in 0.08s
     Running `/opt/rust-target/debug/hello_windwatch`
Hello, world!
```

The first three lines are Cargo telling you what it does (the time will differ). The last one is the program.
:::

:::step{type=task task=hello_windwatch title="Your turn: Windwatch says hello" file="01-why-rust/src/bin/hello_windwatch.rs" line="2-7"}
Make the program print exactly these two lines, with two `println!` calls:

```text
Windwatch 0.1
Kutch Coast Wind Farm: 40 turbines, 100 MW
```

Your steps, in words: replace the one line that prints the greeting with two lines, one for each line of text, in the
order shown. The comment lines starting with `//` are notes for you; leave them or delete them, Rust ignores them.

Save the file, then run the program again:

```bash run
cd /workspace/01-why-rust && cargo run --bin hello_windwatch
```

When you see your two lines, press **Check**.

The usual slip, tried on this lab's machine: forgetting the quotes, `println!(Windwatch 0.1);`. The compiler answers
with "error: expected `,`, found `0.1`", and points at the `0.1`. Without quotes, Rust tries to read `Windwatch` as a
name, and then cannot make sense of what follows. The text must be inside double quotes.
:::

:::step{type=try title="What cargo run did"}
Run it once more, this time with `-q` (quiet), which hides Cargo's own lines:

```bash run
cd /workspace/01-why-rust && cargo run -q --bin hello_windwatch
```

```text
Windwatch 0.1
Kutch Coast Wind Farm: 40 turbines, 100 MW
```

When nothing changed, Cargo does not compile again. It only checks that, and starts the program: we timed such a run
at 0.03 seconds.

When something did change, Cargo asks the Rust compiler, `rustc`, to turn your text into a real machine-code program,
saves it in the build folder, and runs it. Nothing interprets your code while it runs: what runs is the program the
compiler made, which is a big part of why Rust is fast.

:::diagram{name="rs-cargo-run"}
From the text you wrote to a running program: Cargo, the compiler, and the program it made.
:::
:::

:::step{type=concept title="A compiler that explains itself" file="01-why-rust/examples/wind.rs" line="3-6"}
Rust's compiler is strict, and it is also one of the most helpful you will meet. When it refuses your code, it says
what is wrong, where, and very often how to fix it. Look at this small program. It has one mistake, left in on purpose:

```rust
fn main() {
    let wind_ms = 12.4;
    println!("Wind: {} m/s", wind_sm);
}
```

Two new things first:

- `let wind_ms = 12.4;` gives the number 12.4 a **name**, `wind_ms`. Chapter 2 is all about `let`.
- `{}` inside the text is a gap. `println!` fills it with the value that comes after the comma. You can also write the
  name into the gap: `println!("Wind: {wind_ms} m/s")` prints the same.

Now ask Rust to build it:

```bash run
cd /workspace/01-why-rust && cargo run -q --example wind
```

```text
error[E0425]: cannot find value `wind_sm` in this scope
 --> 01-why-rust/examples/wind.rs:5:30
  |
5 |     println!("Wind: {} m/s", wind_sm);
  |                              ^^^^^^^ not found in this scope
  |
help: a local variable with a similar name exists
  |
5 -     println!("Wind: {} m/s", wind_sm);
5 +     println!("Wind: {} m/s", wind_ms);
  |

For more information about this error, try `rustc --explain E0425`.
error: could not compile `ch01-why-rust` (example "wind") due to 1 previous error
```

Read a message like this in three parts:

1. The **error** line says what is wrong. Rust knows no value named `wind_sm`.
2. The `-->` line says where: the file, line 5, column 30. The picture underneath points at the exact spot.
3. **help** suggests a repair. The line with `-` is what you have, the line with `+` is what would work.

The code in brackets, `E0425`, is the number of this kind of error. `rustc --explain E0425` prints a full explanation,
with examples.

One rule of Rust the compiler reports but does not repair for you: **a whole number and a decimal number do not mix in
arithmetic**. With `let days = 7;` and `let hours_a_day = 7.5;`, the calculation `days * hours_a_day` is refused:
"cannot multiply `{integer}` by `{float}`". An **integer** is a whole number, a **float** a decimal one. Turn the
whole number into a decimal first, with `as f64`:

```rust
let days = 7;
let hours_a_day = 7.5;
println!("Hours: {}", days as f64 * hours_a_day);
```

It prints `Hours: 52.5`. `f64` is the name of Rust's usual type for decimal numbers. Chapter 3 explains it.
:::

:::step{type=task task=fix_first_errors title="Your turn: three mistakes, fixed" file="01-why-rust/src/bin/fix_first_errors.rs" line="2-11"}
The second program of this chapter should print the number of turbines and the power of the whole farm. It has three
mistakes, so Rust refuses to build it. Find them with the compiler's help. When you are done, it prints:

```text
Turbines: 40
Capacity: 100 MW
```

Work like this: run it, read the **first** error only, repair that line, save, and run it again. Often one repair makes
the next message easier to read.

```bash run
cd /workspace/01-why-rust && cargo run --bin fix_first_errors
```

Keep the two numbers where they are, 40 in `turbines` and 2.5 in `rated_mw`, and let the program calculate the
capacity from them. Check also runs your program with two other numbers, 20 turbines of 3.5 MW each, and then it must
say 70 MW.

Press **Check**.

Why does it print `100` and not `100.0`? `{}` prints a decimal number as briefly as it can, so 40 times 2.5 shows as
`100`.

The usual slip, tried on this lab's machine: turning the wrong number, `rated_mw as i32`. That compiles, but `as i32`
makes the whole number 2 out of 2.5 (it drops the fraction), and the program prints `Capacity: 80 MW`. Turn the whole
number into a decimal, not the other way round.
:::

:::step{type=try title="A project of your own: cargo new"}
The packages of this course were made for you. Your own projects start with one command, **`cargo new`** and a name.
Try it in your home folder, which a terminal calls `~`:

```bash run
cd ~ && cargo new tide-table
```

```text
    Creating binary (application) `tide-table` package
note: see more `Cargo.toml` keys and their definitions at https://doc.rust-lang.org/cargo/reference/manifest.html
```

Cargo made a folder with a `Cargo.toml` and a `src/main.rs`, and the program in it already runs:

```bash run
cd ~/tide-table && cat Cargo.toml src/main.rs && cargo run -q
```

```text
[package]
name = "tide-table"
version = "0.1.0"
edition = "2024"

[dependencies]
fn main() {
    println!("Hello, world!");
}
Hello, world!
```

- `src/main.rs` is the place where Cargo looks for the program of a package.
- `[dependencies]` is empty. Libraries from other people are listed there. Chapter 16 adds one with `cargo add`.
- Run `cargo new tide-table` a second time and Cargo refuses: "destination `/home/learner/tide-table` already exists".
  It never writes over your work.

The editor of this lab shows only the course folder `/workspace`, so look at practice files with `cat`. Practise in
`~`, not in `/workspace`: inside the course folder, `cargo new` would add your project to the course's own list.

**On your own computer** you need Rust first. The page [rustup.rs](https://rustup.rs) has the installer, for Windows,
macOS and Linux. It brings `cargo` and `rustc`, and `rustup update` later fetches the newest version. After that,
`cargo new` and `cargo run` work there just as they do here. (On your computer the built program lands in a folder
named `target` inside the project. In this lab all packages share one build folder, `/opt/rust-target`.)
:::

:::step{type=predict title="Guess first"}
:::question
A Rust program compiles without errors. Can it still read memory it no longer owns, the bug behind so many crashes?
:::
- [ ] Yes, as in C: the compiler only checks the spelling and the types
- [ ] Yes, but only in a release build, where the safety checks are off
- [x] No, unless somebody wrote the word `unsafe` and took over that job
:::explain
The compiler refuses a program that could do that. That promise is Rust's whole point, and chapter 6 shows how the
compiler keeps it. The word `unsafe` marks the few places where a programmer checks memory by hand. This course never
needs it.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
What does the `!` in `println!` mean?
:::
- [x] `println!` is a macro: it writes code when you compile
- [ ] The line is urgent and is printed before all other output
- [ ] `println!` is a function that prints in bold letters
:::explain
You will use a few macros (`println!`, `format!`, `vec!`) long before you write one.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
You want to know whether your code compiles, as fast as possible, and you do not want to run it yet. Which command?
:::
- [ ] `cargo run --release`
- [x] `cargo check`
- [ ] `cargo new`
:::explain
`cargo check` looks for errors but does not make the program, so it answers in a moment. Many editors run it for you
each time you save a file.
:::
:::

:::step{type=deep-dive title="Go deeper: Rust's tools"}
**rustup** installs and updates Rust itself (here, Rust 1.100.1). A new Rust comes out every six weeks, and code keeps
compiling.

**rustfmt and Clippy.** Two helpers come with Rust, and both read your code. The program `examples/untidy.rs` is right, but it
looks like this:

```rust
fn main(){
let turbines=40;
    let all_running   = true;
  if all_running==true{ println!("All {turbines} turbines are running"); }
}
```

**rustfmt** puts it into the form that Rust programmers everywhere use. (`cargo fmt` does it for all files of a package.)

```bash run
cd /workspace/01-why-rust && rustfmt examples/untidy.rs && cat examples/untidy.rs
```

```text
// Chapter 1: this program is right, but untidy. rustfmt and Clippy will help.
fn main() {
    let turbines = 40;
    let all_running = true;
    if all_running == true {
        println!("All {turbines} turbines are running");
    }
}
```

**Clippy** knows hundreds of habits that make code slower or harder to read, and says what to write instead:

```bash run
cd /workspace/01-why-rust && cargo clippy -q --example untidy
```

```text
warning: equality checks against true are unnecessary
 --> 01-why-rust/examples/untidy.rs:5:8
  |
5 |     if all_running == true {
  |        ^^^^^^^^^^^^^^^^^^^ help: try: `all_running`
...
```

(Shortened with "...".) `if all_running` asks the question already. Try both on your own code, now and then, in any chapter.

**crates.io** is the registry of Rust libraries (crates). This lab has no internet, so the crates the course uses are
already downloaded for you.

**Error codes.** `rustc --explain E0277` prints a full explanation, with examples, of any error code.
:::

:::step{type=recap}
You can now:

- explain why Rust exists: fast like C, without C's memory crashes;
- build and run a package with Cargo, and start one of your own with `cargo new`;
- read a compiler error: what, where, and the suggested fix;
- write a `main` function that prints with `println!`.

Next, chapter 2: variables, and why they cannot change unless you say so.

:::photo{src="/lesson-images/rust/rs-01-notes.webp" alt="Handwritten notes about why Rust: Rust = fast AND memory safe; cargo run = build + run; fn main() starts the program; println! is a macro (the !); Read the error: what, where, help" ai="true"}
One page of notes for this chapter.
:::
:::

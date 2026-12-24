:::step{type=story title="A tool the night shift can run"}
Until now Windwatch has been code in chapters: functions, tests, a `main` that prints. The night shift at the Kutch
Coast Wind Farm needs a **program**: something they can type in a terminal, point at last night's log, and read.

```text
windwatch data/farm.csv --turbine T12 --low-kw 300
```

That one line holds a lot: a file name, two options with values, a default when an option is missing, a `--help`
page, and kind errors when someone types `--turbin` or names a file that does not exist. Writing all of that by hand
takes a lot of careful code. In Rust it is a struct with a few attributes, and three crates from the Rust ecosystem: **clap**
for the arguments, and **csv** with **serde** for the log.

:::mission
Turn `Args` into a real command line with `--turbine` and `--low-kw` options, then read the CSV log into typed
`Reading`s with errors that name the file and keep the cause.
:::
:::

:::step{type=concept title="Arguments as a struct" file="23-cli/examples/crew.rs" line="2-20"}
The words after a program's name are its **arguments**. clap reads a struct and writes the whole code that takes them
apart. Here is a small program about the crew list, `examples/crew.rs`:

```rust
use std::path::PathBuf;

use clap::Parser;

/// Show who works this week.
#[derive(Parser, Debug)]
#[command(name = "crew", version, about)]
struct CrewArgs {
    /// The crew list, a CSV file
    file: PathBuf,

    /// Only this person, like Asha
    #[arg(long)]
    name: Option<String>,

    /// The longest shift that is allowed, in hours
    #[arg(long, default_value_t = 9)]
    max_hours: u32,
}
```

| You write | clap gives you |
|---|---|
| a field without `#[arg(...)]` | a **positional** argument: its place on the line says what it is |
| `#[arg(long)]` | an **option** with the field's name: `name` becomes `--name`, `max_hours` becomes `--max-hours` |
| `Option<T>` | an argument that may be missing; then the field is `None` |
| `default_value_t = ...` | the value when it is missing, shown in `--help` |
| the type of a field (`u32`, `PathBuf`) | the text checked and converted, with an error if it does not fit |

Line by line, from the top:

- `/// Show who works this week.` The doc comment above the struct becomes the first line of the help page (clap drops the
  final full stop). The doc comments above the fields explain the arguments there.
- `#[derive(Parser, Debug)]`: `derive` asks the compiler to write code for us. `Parser` is clap's: it writes the function
  that turns the words from the terminal into a `CrewArgs`.
- `#[command(name = "crew", version, about)]`: the program's name in the help. `version` adds `--version`, with the number
  from `Cargo.toml`, and `about` takes the doc comment above.
- `PathBuf` is Rust's owned file path, like a `String` made for paths.

In `main`, `CrewArgs::parse()` reads the real command line. Run it with only a file, then with both options. Cargo passes
everything after `--` to your program:

```bash run
cd /workspace/23-cli && cargo run -q --example crew -- data/crew.csv
```

```text
file:      data/crew.csv
name:      None
max_hours: 9
```

```bash run
cd /workspace/23-cli && cargo run -q --example crew -- data/crew.csv --name Asha --max-hours 10
```

```text
file:      data/crew.csv
name:      Some("Asha")
max_hours: 10
```

And without any argument, clap explains what is missing. `main` does not even begin its work:

```bash run
cd /workspace/23-cli && cargo run -q --example crew
```

```text
error: the following required arguments were not provided:
  <FILE>

Usage: crew <FILE>

For more information, try '--help'.
```

:::diagram{name="rs-cli"}
The command line becomes an Args struct: clap matches names, fills defaults, converts types, or explains the mistake.
:::
:::

:::step{type=example title="Where Windwatch stands" file="23-cli/src/lib.rs" line="7-22"}
Windwatch has such a struct already, `Args` in `src/lib.rs`, with a file, a turbine and a limit. Ask it for its help page:

```bash run
cd /workspace/23-cli && cargo run -q -- --help
```

```text
...
Summarise a wind farm's turbine log

Usage: windwatch <FILE> [TURBINE] [LOW_KW]

Arguments:
  <FILE>     The log file: CSV with the header turbine,time,wind_ms,power_kw
  [TURBINE]  Only this turbine, like T07
  [LOW_KW]   Flag readings below this power (kW) while the wind is 6 m/s or more [default: 200]

Options:
  -h, --help     Print help
  -V, --version  Print version
```

(The yellow warning at the top, "unused dependency `csv`", is right: nothing uses the csv crate until this chapter's second
task. The warning proposes to remove it. Do not do that: leave the crate in `Cargo.toml`, you need it soon.)

Read the `Usage` line. `<FILE>` in angle brackets must be there, `[TURBINE]` in square brackets may be left out. But all
three are **positions**. To set a limit of 150 for the whole farm, you would have to name a turbine first, because the
limit is the third word. And the name of an option is refused:

```bash run
cd /workspace/23-cli && cargo run -q -- data/farm.csv --turbine T12
```

```text
...
error: unexpected argument '--turbine' found

  tip: to pass '--turbine' as a value, use '-- --turbine'

Usage: windwatch <FILE> [TURBINE] [LOW_KW]

For more information, try '--help'.
```
:::

:::step{type=task task=cli_args title="Your turn: options, not positions" file="23-cli/src/lib.rs" line="14-21"}
Make `turbine` and `low_kw` in `Args` options with names. The file stays a position. When you are done, these lines work:

| The night shift types | `turbine` | `low_kw` |
|---|---|---|
| `windwatch data/farm.csv` | `None` | 200.0 |
| `windwatch data/farm.csv --turbine T07` | `Some("T07")` | 200.0 |
| `windwatch data/farm.csv --turbine T07 --low-kw 150` | `Some("T07")` | 150.0 |
| `windwatch data/farm.csv T07` | refused: `T07` stands alone | |

The names and types of the fields stay as they are, and `low_kw` keeps its default. An attribute belongs to the field below
it, so it goes between the doc comment and the field.

Then look at the help page again. clap has rewritten it from your struct:

```bash run
cd /workspace/23-cli && cargo run -q -- --help
```

```text
Summarise a wind farm's turbine log

Usage: windwatch [OPTIONS] <FILE>

Arguments:
  <FILE>  The log file: CSV with the header turbine,time,wind_ms,power_kw

Options:
      --turbine <TURBINE>  Only this turbine, like T07
      --low-kw <LOW_KW>    Flag readings below this power (kW) while the wind is 6 m/s or more [default: 200]
  -h, --help               Print help
  -V, --version            Print version
```

The usual slip, tried on this lab's machine: only one of the two fields becomes an option. With `turbine` done and `low_kw`
left as it was, clap answers `error: unexpected argument '--low-kw' found`.

Press **Check**.
:::

:::step{type=history title="From getopt to clap"}
:::before{title="Every program parsed by hand"}
Early Unix programs read their arguments one character at a time, each in its own way: some took `-f file`, some
`-ffile`, some neither. Help pages, if any, were written separately and drifted out of date.
:::

**getopt** (Unix, early **1980s**) gave C programs one shared way to read short options like `-v`. The GNU project
added **long options** such as `--verbose` (**1990s**), the style almost every tool uses today. Comma-separated values
are older than both: spreadsheets and databases swapped CSV files for decades before **RFC 4180** (**2005**) wrote the
format down. In Rust, Kevin Knapp's **clap** (**2015**) and David Tolnay's work on **serde** (1.0 in **2017**) turned
both jobs into attributes on a struct. Command-line tools became one of the things Rust is best known for:
Andrew Gallant's **ripgrep** (**2016**), a search tool now built into VS Code, is the best-known example, and Gallant
also wrote the **csv** crate this chapter uses.

:::solved
**A full command line in a struct.** Options, defaults, types, help text and error messages all come from one
definition, so they cannot disagree.
:::

:::timeline
- **1980s** getopt: short options for C.
- **1990s** GNU long options: --verbose.
- **2005** RFC 4180 writes down CSV.
- **2015** clap for Rust.
- **2017** serde 1.0.
:::

Ken Thompson (right), who created Unix with Dennis Ritchie, interviewed by Brian Kernighan. Unix gave the world the small command-line tool that reads arguments and files.

:::photo{src="/lesson-images/rust/thompson-kernighan.webp" alt="Brian Kernighan and Ken Thompson sitting side by side at a table in front of a projection screen" credit="A.C.Diller" license="CC BY-SA 4.0" source="https://commons.wikimedia.org/wiki/File%3ABrian_Kernighan_and_Ken_Thompson.jpg"}
Brian Kernighan interviews Ken Thompson, 2019.
:::
:::

:::step{type=concept title="A CSV file, read into structs" file="23-cli/examples/crew_list.rs" line="2-23"}
A **CSV** file is a table written as text: one row on each line, commas between the values, and the names of the columns in
the first line, the **header**. This is `data/crew.csv`:

```text
name,day,hours
Asha,Monday,8
Ravi,Monday,10
Nila,Tuesday,7
```

`#[derive(Deserialize)]`, from the serde crate, lets a struct be filled from such a row. serde puts each column into the
field **of the same name** and converts the text: `10` becomes the `u32` 10. The program `examples/crew_list.rs` reads the
file row by row:

```rust
use anyhow::Context;
use serde::Deserialize;

#[derive(Debug, Deserialize)]
struct Shift {
    name: String,
    day: String,
    hours: u32,
}

fn main() -> anyhow::Result<()> {
    let path = "data/crew.csv";
    let mut reader = csv::Reader::from_path(path).with_context(|| format!("no crew list at {path}"))?;
    let mut total = 0;
    for row in reader.deserialize() {
        let shift: Shift = row.with_context(|| format!("a shift in {path} is broken"))?;
        println!("{} works {} hours on {}", shift.name, shift.hours, shift.day);
        total += shift.hours;
    }
    println!("{total} hours together");
    Ok(())
}
```

- `csv::Reader::from_path(path)` opens the file. That can fail, so it gives a `Result`.
- `reader.deserialize()` hands out one row after the other. Every row is a `Result` of its own: one broken row does not
  spoil the others, and you decide what happens then. Reading moves forward through the file, so `reader` is `mut`.
- `let shift: Shift = ...` tells serde which struct to build. Without the type, the compiler cannot know it. In this program it
  then says "type annotations needed", and proposes to give `shift` a type. In a program that uses no field of the row, the
  same mistake looks much worse. The message is long and begins with ``the trait bound `!: serde::de::DeserializeOwned` is not
  satisfied``. The cure is the same: write the type.
- `with_context` is anyhow's, from chapter 16. It puts a line on top that a person can act on and keeps the real cause
  below it. You need it twice, because two different things can go wrong: the file, and a row.

```bash run
cd /workspace/23-cli && cargo run -q --example crew_list
```

```text
Asha works 8 hours on Monday
Ravi works 10 hours on Monday
Nila works 7 hours on Tuesday
25 hours together
```
:::

:::step{type=task task=read_csv title="Your turn: read the log" file="23-cli/src/lib.rs" line="33-38"}
Finish `read_readings(path)`. It reads a CSV log and returns all its rows as `Reading`s, in the order of the file. It stops
at the first problem.

| The file | Return |
|---|---|
| `data/farm.csv` | `Ok` with 8 readings |
| `data/broken.csv`, where a power is no number | an error that begins with `bad row in data/broken.csv` |
| a file that does not exist | an error that begins with `cannot open` and the path |

Behind these words the real cause has to stay readable, from csv or from the operating system. The struct `Reading` is
finished; its field names are the column names of the log.

Two things differ from the example. You keep the readings instead of printing them, so they go into a vector (chapter 13)
that you return in `Ok`. And `path` is a `&Path` here, not a text. `format!` cannot print a path directly, because a file
name on Linux need not be valid text. `path.display()` gives it a printable form. At the top of the file you need
`anyhow::Context`, as in chapter 16.

```bash run
cd /workspace/23-cli && cargo run -q -- data/farm.csv
```

```text
8 readings
low: T12 at 2026-11-24 10:10: 140 kW in 7.5 m/s
low: T12 at 2026-11-24 10:20: 165 kW in 7.9 m/s
```

```bash run
cd /workspace/23-cli && cargo run -q -- data/broken.csv
```

```text
Error: bad row in data/broken.csv

Caused by:
    CSV deserialize error: record 2 (line: 3, byte: 61): field 3: invalid float literal
```

The usual slips, tried on this lab's machine:

- **A reader without `mut`.** The compiler says "cannot borrow `reader` as mutable, as it is not declared as mutable".
- **No `use` line for `Context`.** The compiler says "no method named `with_context` found", and its help line names what to
  bring in.

Press **Check**. It reads a good file, a file with a broken second row, and a path that does not exist.
:::

:::step{type=try title="The night shift's program"}
Your two pieces are now a real tool. Ask for one turbine, with a higher limit:

```bash run
cd /workspace/23-cli && cargo run -q -- data/farm.csv --turbine T12 --low-kw 300
```

```text
2 readings
low: T12 at 2026-11-24 10:10: 140 kW in 7.5 m/s
low: T12 at 2026-11-24 10:20: 165 kW in 7.9 m/s
```

Now three kinds of mistake. The first you have seen, the broken row. Its cause says exactly where to look, if you can read
it: `record 2 (line: 3, byte: 61): field 3`.

| Part | Meaning |
|---|---|
| `record 2` | the second row of data; csv counts the header as record 0 |
| `line: 3` | the third line of the file, as your editor counts |
| `byte: 61` | the row begins 61 bytes into the file: the header takes 30 with its line end, the first row 31 |
| `field 3` | the fourth column, because fields are counted from 0: `power_kw` |

In `broken.csv` the power in that line is `22O0`, with a letter O. The second mistake is a file that is not there:

```bash run
cd /workspace/23-cli && cargo run -q -- data/nothing.csv
```

```text
Error: cannot open data/nothing.csv

Caused by:
    No such file or directory (os error 2)
```

And the third is a typing mistake in an option:

```bash run
cd /workspace/23-cli && cargo run -q -- data/farm.csv --turbin T12
```

```text
error: unexpected argument '--turbin' found

  tip: a similar argument exists: '--turbine'

Usage: windwatch --turbine <TURBINE> <FILE>

For more information, try '--help'.
```

The first two errors come from your code: `main` returns `anyhow::Result`, and anyhow prints the message and the cause. The
third is clap's own, with a suggestion. None of them is a panic.

A program also tells the shell how it went, with a number called its **exit code**: 0 means success, everything else means
failure. `$?` holds the code of the last command:

```bash run
cd /workspace/23-cli && cargo run -q -- data/farm.csv > /dev/null; echo $?; cargo run -q -- data/nothing.csv 2> /dev/null; echo $?; cargo run -q -- --turbin 2> /dev/null; echo $?
```

```text
0
1
2
```

(`> /dev/null` and `2> /dev/null` throw away what the program prints, so only the codes are left.) An error from your code
gives 1, and a mistake in the arguments gives 2.
:::

:::step{type=predict title="Guess first"}
:::question
Someone runs `windwatch data/farm.csv --low-kw lots`. What happens?
:::
- [ ] The program runs with a limit of 0.0, because `lots` is no number
- [ ] The program starts, and panics when it compares a power with the text
- [x] clap refuses it before your code runs, and names the option
:::explain
The field is an `f64`, so clap tries to convert the text. We ran it: `error: invalid value 'lots' for '--low-kw <LOW_KW>':
invalid float literal`.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Where does the text of `--help` come from?
:::
- [x] From the struct: field names, defaults and the `///` comments
- [ ] From a file `help.txt`, which clap writes at the first run
- [ ] From the `//` comments in `main.rs`, which clap reads while the program runs
:::explain
Change a doc comment and the help changes with it, at the next build. So the help and the code cannot drift apart.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
How does serde know which CSV column goes into the field `wind_ms`?
:::
- [ ] By its place: the third column fills the third field
- [x] By its name: the header has a column called `wind_ms` too
- [ ] By its type: it is the first column with a decimal number
:::explain
We tried it. With the columns in another order the program prints the same. With the column renamed to `wind`, the first row
fails: "missing field `wind_ms`".
:::
:::

:::step{type=deep-dive title="Go deeper: tools people rely on"}
**Exit codes in scripts.** `&&` runs the next command only after a success. So in `windwatch log.csv && send-report`, with a
script `send-report` of your own, a report goes out only when the log could be read.

**Subcommands.** `#[derive(Subcommand)]` on an enum gives `windwatch summary ...` and `windwatch check ...`, like
`cargo build` and `cargo test`.

**Shipping it.** `cargo build --release` makes one file, `target/release/windwatch`, with everything inside: copy it to
another Linux machine and it runs, with no Rust installed there. (It still uses the machine's C library, glibc, so the
other machine needs the same or a newer version; most do.) At home, `cargo install --path .` puts it into
`~/.cargo/bin`, and from then on you can type `windwatch` in any folder.

**Big files.** `csv` reads row by row, so a 10 GB log never sits in memory at once if you process rows as they arrive
instead of collecting them.
:::

:::step{type=recap}
You can now:

- describe a command line as a struct and let clap parse it;
- choose between positional arguments, `--long` options, `Option` and defaults;
- read a CSV file into typed structs with csv and serde;
- give every error a context that names the file, and let anyhow print the chain.

Next, chapter 24: smart pointers, for data that does not fit in one owner.

:::photo{src="/lesson-images/rust/rs-23-notes.webp" alt="Handwritten notes about a command-line tool: #[derive(Parser)] struct Args; #[arg(long)] = --name; Option = may be missing; serde: header -> fields; with_context: say which file" ai="true"}
One page of notes for this chapter.
:::
:::

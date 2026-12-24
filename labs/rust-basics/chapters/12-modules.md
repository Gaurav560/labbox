:::step{type=story title="One file is getting crowded"}
Windwatch now has readings, statuses, parsing, power curves and summaries. Put all of that in one `lib.rs` and it
becomes a long scroll where everything can touch everything. A team at the wind farm needs borders: the parsing code
in one place, the reports in another, and only a few chosen functions open to the rest of the program.

Rust's borders are **modules**. A module groups related code, usually in its own file, and everything in it is
**private** unless marked `pub`. A whole library is a **crate**: this chapter's crate is `ch12_modules`, and its
modules are `reading` and `report`. The compiler checks every border, and its error when you cross one is the subject
of this chapter's first task.

:::mission
Open the farm summary to code outside its module with `pub`, then give it a short public path with `pub use`.
:::
:::

:::step{type=concept title="mod, files and paths" file="12-modules/src/lib.rs" line="1-12"}
This is the chapter's folder:

```text
12-modules/
  Cargo.toml          the package: its name is "ch12-modules"
  src/
    lib.rs            the library's first file:  pub mod reading;  pub mod report;
    reading.rs        the module reading
    report.rs         the module report
    main.rs           a program that uses the library
```

- `pub mod report;` in `lib.rs` tells the compiler "there is a module `report`, and its code is in `src/report.rs`". A
  file that no `mod` line names is simply not part of the library.
- **Inside** the library, a path starts at `crate`, which means "the top of this library": `crate::reading::parse_line`.
  `use` brings a name in, so that you can write just `parse_line`. The top of `report.rs` does this.
- **From outside**, the path starts with the library's name: `ch12_modules::reading::Reading`. `main.rs` counts as
  outside: it is a program of its own that uses the library.

Why the underscore? In Rust code a hyphen is a minus, so the package `ch12-modules` is called `ch12_modules` there. You
have used such a line since chapter 2: `use ch02_variables::...`.
:::

:::step{type=concept title="Private until pub" file="12-modules/src/reading.rs" line="3-13"}
Every function, struct, field and module is **private** by default: visible only inside its own module, and in the
modules inside that one. The word `pub` (for "public") opens it. Look at the top of `reading.rs`:

```rust
pub struct Reading {
    pub turbine: String,
    pub time: String,
    pub wind_ms: f64,
    pub power_kw: f64,
}
```

The struct is open, and each of its fields is open too: every border has its own `pub`. The function below it is open in
the same way, `pub fn parse_line`. That is why `main.rs` can call it.

The other file, `report.rs`, is not finished: a `pub` is missing there. Build the library and read what the compiler says:

```bash run
cd /workspace/12-modules && cargo build -q
```

```text
error[E0603]: function `farm_summary` is private
  --> 12-modules/src/lib.rs:10:21
   |
10 |     let s = report::farm_summary(lines);
   |                     ^^^^^^^^^^^^ private function
   |
note: the function `farm_summary` is defined here
  --> 12-modules/src/report.rs:15:1
   |
15 | fn farm_summary(lines: &[&str]) -> Summary {
   | ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

For more information about this error, try `rustc --explain E0603`.
error: could not compile `ch12-modules` (lib) due to 1 previous error
```

The first arrow shows who wanted to cross the border: `lib.rs`, line 10. The second shows the closed door: `report.rs`,
line 15. Even `lib.rs`, the parent of the module, may not call a private function inside it.

Private is the default because it is the safe one. You can change a private function freely, and you know that nothing
outside depends on it. Every `pub` is a promise to the code that uses it.
:::

:::step{type=task task=make_public title="Your turn: open the summary" file="12-modules/src/report.rs" line="13-15"}
Make `farm_summary` in `report.rs` callable from outside its module: from `lib.rs`, and from other programs by its full
path, `ch12_modules::report::farm_summary`. The function's body is finished; only the border is closed.

```bash run
cd /workspace/12-modules && cargo run -q
```

Before your change, this stops with the error above. After it, the program prints two lines, and the first is
`3 turbines, 4 readings (1 skipped), 0.72 MWh`.

The usual slip, tried on this lab's machine, comes from people who know Java or C#: they write `public`. The compiler
knows them too, and answers "write `pub` instead of `public` to make the item public".

Press **Check**. It calls the function from outside, with four lines of its own.
:::

:::step{type=history title="Information hiding"}
:::before{title="Everything visible to everything"}
In early large programs any part could read and change any other part's data. Changing one detail anywhere could
break code anywhere else.
:::

In **1972** David Parnas's paper **"On the Criteria To Be Used in Decomposing Systems into Modules"** argued that a
module should **hide** its design decisions behind a small interface. Niklaus Wirth's **Modula-2** (**1978**) made
modules with explicit exports part of the language. Rust's modules follow that line: private by default, `pub` for
the interface, and the compiler enforcing the border on every build.

:::solved
**Small public surfaces.** Each module decides what the rest of the program may touch, and can change everything else
freely.
:::

:::timeline
- **1972** Parnas: hide design decisions in modules.
- **1978** Modula-2: modules in the language.
- **2015** Rust: private by default, crates and modules.
:::

Niklaus Wirth, whose Modula-2 made modules with explicit exports part of the language. He also designed Pascal.

:::photo{src="/lesson-images/rust/wirth.webp" alt="Niklaus Wirth, an older man with a white beard in a blue jacket and patterned tie, seated on a panel" credit="orcmid" license="CC BY 2.0" source="https://commons.wikimedia.org/wiki/File%3A2012-06-16_Turing_100_Programming_Languages_Panel_-_Nikalus_Wirth.jpg"}
Niklaus Wirth at a programming languages panel, 2012.
:::
:::

:::step{type=concept title="pub use: a short public path" file="12-modules/examples/paths.rs" line="2-16"}
Users of a library should not need to know which file a function lives in. For that, a module can offer a name from
another module as its own. This is called a **re-export**, and it is written `pub use`. Here is an example that is small
enough for one file. A module can also be written in place, with its code between curly brackets:

```rust
mod crew {
    pub mod phone {
        /// The phone extension of the person on duty.
        pub fn extension(weekend: bool) -> u32 {
            if weekend { 207 } else { 204 }
        }
    }

    pub use phone::extension;
}

fn main() {
    println!("the long path: {}", crew::phone::extension(true));
    println!("the short path: {}", crew::extension(true));
}
```

The function lives in `phone`, a module inside `crew`. The line `pub use phone::extension;` gives it a second path:
`crew::extension`. It is not a copy. Both paths lead to the same function.

```bash run
cd /workspace/12-modules && cargo run -q --example paths
```

```text
the long path: 207
the short path: 207
```

The two words do two jobs. `use` brings the name into `crew`, as always. `pub` lets others use it from there.

Libraries do this all the time. You write `std::collections::HashMap`, while the type is defined deeper inside the
standard library, in modules you never see. The re-export is the library's front door; the rooms behind it can change.

:::diagram{name="rs-modules"}
The crate root names its modules; pub opens items at the border, and pub use gives them a short path from outside.
:::
:::

:::step{type=task task=re_export title="Your turn: a short path" file="12-modules/src/lib.rs" line="1-6"}
Give `farm_summary` a second, shorter path. Users of the library should be able to write `ch12_modules::farm_summary`,
without knowing about `report.rs`. The function stays in its file, and the long path keeps working. The place for your
line is `lib.rs`, the front door of this library.

There is a small program that uses the short path:

```bash run
cd /workspace/12-modules && cargo run -q --example short_path
```

Before your change it does not compile: "no `farm_summary` in the root". After it, it prints
`Summary { turbines: 1, readings: 2, skipped: 0, energy_mwh: 0.3983333333333333 }`.

The usual slip, tried on this lab's machine: bringing the name into `lib.rs` with a plain `use`. The compiler warns
"unused import", and the small program is refused with E0603 again: "function `farm_summary` is private". A plain `use` is
private, like everything else.

Press **Check**.
:::

:::step{type=try title="A summary from three files"}
```bash run
cd /workspace/12-modules && cargo run -q
```

```text
3 turbines, 4 readings (1 skipped), 0.72 MWh
first line: Some(Reading { turbine: "T07", time: "2026-11-24 10:10", wind_ms: 12.4, power_kw: 2100.0 })
```

`main.rs` called `summary_text` in `lib.rs`, which called `farm_summary` in `report.rs`, which called `parse_line` in
`reading.rs`: four files, each with one job, and the borders checked by the compiler. Five lines gave four readings
and one skip (`windy` again), from three turbines.

The energy is worth checking by hand once: the four readings are 2,100 + 2,180 + 60 + 0 = 4,340 kW, each held for ten
minutes, so 4,340 × 10 / 60 = 723 kWh, or **0.72 MWh**.
:::

:::step{type=predict title="Guess first"}
:::question
`pub struct Summary { turbines: usize }` (the field without `pub`). Can `main.rs` read `s.turbines`?
:::
- [ ] Yes: the struct is `pub`, and that opens its fields too
- [x] No: every field is private until it gets its own `pub`
- [ ] Only when `main.rs` brings the field in with `use`
:::explain
That is how a type can hide its inside and offer methods instead: `s.turbines()`.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
You add `src/alarms.rs` but no `mod alarms;` line. What does the compiler do with the file?
:::
- [x] It ignores the file
- [ ] It compiles the file as a module named `alarms`
- [ ] It stops: every file in `src` needs a `mod` line
:::explain
The compiler starts at `lib.rs` (or `main.rs`) and follows the `mod` lines. A file that no line names is never read, so
even a mistake in it goes unnoticed.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
What does `pub use report::farm_summary;` in `lib.rs` add?
:::
- [ ] A copy of the function at the top of the library
- [ ] A shorter name that only `lib.rs` itself can use
- [x] A second public path to the same function
:::explain
Re-exports shape a library's public face without moving code.
:::
:::

:::step{type=deep-dive title="Go deeper: modules and crates"}
**`pub(crate)`.** Visible everywhere inside this crate, but not to other crates: the common middle ground.

**Modules in folders.** `src/report/mod.rs` or `src/report.rs` plus `src/report/charts.rs` make nested modules.

**Packages and crates.** A **crate** is what the compiler builds in one go: a library or a program. A package can have one
library (`lib.rs`) and several programs (`main.rs`, `src/bin/*.rs`), so this chapter's package has two crates. Other
packages can use a library by naming it in their `Cargo.toml`. Later chapters use libraries from crates.io, Rust's public
collection, in exactly that way.
:::

:::step{type=recap}
You can now:

- split a crate into modules and files with `mod`;
- use paths with `crate::` inside and the crate's name outside;
- open items with `pub`, and read E0603;
- give a library a clean public face with `pub use`.

That ends Part 3. Next, chapter 13: vectors and strings in depth.

:::photo{src="/lesson-images/rust/rs-12-notes.webp" alt="Handwritten notes about modules: mod name; = src/name.rs; Private unless pub; crate::path inside; pub use = a short path; Small public surface" ai="true"}
One page of notes for this chapter.
:::
:::

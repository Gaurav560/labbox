:::step{type=story title="Which reading does the answer point to?"}
Windwatch compares two readings and returns the stronger one, without copying it: a reference to whichever is
larger. Simple, until the compiler refuses to build it. The answer is a reference into `a` **or** into `b`, decided
when the program runs. The compiler must make sure the answer is not used after its reading is gone, and from the
signature alone it cannot tell which reading that is.

The fix is a **lifetime**: a name, like `'a`, for "how long a reference is valid". Writing it does not change how long
anything lives; it tells the compiler how the inputs and the output are connected, so it can check every caller.

Lifetimes also allow one of Rust's best tricks: a struct that **borrows** from a log line instead of copying it,
splitting millions of lines without making a single new `String`.

:::mission
Add the lifetime that lets `stronger` compile, then parse a log line into a `LogLine` whose fields all borrow from the
line.
:::
:::

:::step{type=concept title="A question the compiler cannot answer" file="19-lifetimes/src/lib.rs" line="16-21"}
The body of `stronger` is written. Try to build this chapter's library:

```bash run
cd /workspace/19-lifetimes && cargo build -q
```

```text
error[E0106]: missing lifetime specifier
  --> 19-lifetimes/src/lib.rs:19:46
   |
19 | pub fn stronger(a: &Reading, b: &Reading) -> &Reading {
   |                    --------     --------     ^ expected named lifetime parameter
   |
   = help: this function's return type contains a borrowed value, but the signature does not say whether it is borrowed from `a` or `b`
...
error: could not compile `ch19-lifetimes` (lib) due to 1 previous error
```

(Where the "..." stands, your terminal shows a few more lines: the compiler proposes a repaired signature. The next step
explains it, so that you do not have to copy something you cannot read.)

The help line says what the problem is. The function returns a reference. A reference always points into something that
somebody else owns. Here that is `a` or `b`, and which one is decided when the program runs. But the compiler has to check
every caller **now**: may this answer still be used here, or is its reading already gone?
:::

:::step{type=concept title="Naming a lifetime" file="19-lifetimes/examples/longer.rs" line="2-12"}
Here is the same problem with two texts, already solved:

```rust
/// The longer of two names, or the first one when they are equally long.
fn longer<'a>(a: &'a str, b: &'a str) -> &'a str {
    if b.len() > a.len() { b } else { a }
}
```

New is `'a`, a **lifetime**. Read it as "some stretch of the program".

- `<'a>` after the function's name introduces it, in the same place as a type parameter (chapter 17). The name is free, but
  it starts with an apostrophe, and everybody begins with `'a`.
- `a: &'a str` says: the first input is valid for at least `'a`. The second one says the same.
- `-> &'a str` says: the answer is valid for `'a` too.

Together: **the answer may be used only as long as both inputs are there.** That is enough for the compiler to check each
caller, without looking into the function.

This chapter's library does not compile yet, so Cargo cannot run an example beside it. But the example is a single file
that needs no library. `rustc`, the compiler itself, can build it (`-o` names the program that comes out):

```bash run
cd /workspace/19-lifetimes && rustc --edition 2024 -o ~/longer examples/longer.rs && ~/longer
```

```text
the longer name is anemometer
```

**Most functions need no lifetimes at all.** `fn turbine_id(line: &str) -> &str` in chapter 8 had one reference going in and
one coming out, so the compiler connected them by itself. In a method with `&self` it connects the answer to `self`, even when
other references go in as well. These rules are called **elision** ("leaving out"). So you write a lifetime when a function has
more than one possible source, or when a method gives back something that does not come from `self`.
:::

:::step{type=task task=stronger title="Your turn: connect the inputs and the output" file="19-lifetimes/src/lib.rs" line="16-21"}
Make `stronger` compile. Its body is right: it gives back the reading with more power, and the first one when both make the
same. What is missing is in the first line, the signature. Say there that the answer lives no longer than both readings.

```bash run
cd /workspace/19-lifetimes && cargo run -q
```

The first line should be `stronger: T07`. Then the program stops at the next task's `todo!`.

You could also return a copy and avoid the question: `Reading` instead of `&Reading`. But then every call copies a reading
with its text, only to look at it. The check expects the reference.

Press **Check**. (Nothing in this chapter compiles before this task is done, so do it first.)
:::

:::step{type=example title="What the lifetime protects" file="19-lifetimes/examples/too_late.rs" line="7-14"}
This program is broken on purpose. It calls `longer` with two names, and one of them is gone before the answer is used:

```bash run
cd /workspace/19-lifetimes && cargo run -q --example too_late
```

```text
error[E0597]: `second` does not live long enough
  --> 19-lifetimes/examples/too_late.rs:11:33
   |
10 |         let second = String::from("vane");
   |             ------ binding `second` declared here
11 |         answer = longer(&first, &second);
   |                                 ^^^^^^^ borrowed value does not live long enough
12 |     }
   |     - `second` dropped here while still borrowed
13 |     println!("the longer name is {answer}");
   |                                   ------ borrow later used here

For more information about this error, try `rustc --explain E0597`.
error: could not compile `ch19-lifetimes` (example "too_late") due to 1 previous error
```

The message tells the whole story: where `second` was made, where it was borrowed, where it was dropped (at the end of its
block, chapter 6), and where the answer is used too late.

You may object: the longer name is `anemometer`, that is `first`, and `first` is still there. True, but the compiler looks
only at the signature. It says "as long as both inputs", and one of them is gone. That is the price for a check that needs
no knowledge of the function's inside.
:::

:::step{type=history title="Regions, from research to everyday code"}
:::before{title="Pointers with no expiry date"}
A pointer in C carries no information about how long the memory it points to stays valid. Using one too late is
a "dangling pointer", among the most common security bugs.
:::

In **1994** Mads Tofte and Jean-Pierre Talpin described **region-based memory management** for ML: the compiler works
out a region (a lifetime) for every value. **Cyclone** (**2002**), a safe dialect of C from AT&T and Cornell, gave
programmers region annotations on pointers. Rust's lifetimes descend from both. Early Rust made you write nearly all of
them. In **2014** came the elision rules you met above; a count over the standard library found that they save about 87%
of the annotations. Since **2018** a borrow also ends at its last use instead of at the closing brace ("non-lexical
lifetimes"), so the compiler refuses far less code that was right all along.

:::solved
**References that cannot dangle**, checked when compiling, with annotations only where the compiler needs a hint.
:::

:::timeline
- **1994** Region-based memory for ML.
- **2002** Cyclone: regions on pointers.
- **2014** Elision: most lifetimes need not be written.
- **2018** A borrow ends at its last use.
:::
:::

:::step{type=concept title="A struct that borrows" file="19-lifetimes/examples/blades.rs" line="8-27"}
A struct can hold references too. Then it needs a lifetime, because it must not outlive the thing it points into. This
example looks through a list of blades for the best one and the worst one, and hands back both, without copying a single blade:

```rust
struct Extremes<'a> {
    best: &'a Blade,
    worst: &'a Blade,
}

impl<'a> Extremes<'a> {
    fn find(blades: &'a [Blade]) -> Option<Extremes<'a>> {
        let mut best = blades.first()?;
        let mut worst = best;
        for blade in blades {
            if blade.cracks < best.cracks {
                best = blade;
            }
            if blade.cracks > worst.cracks {
                worst = blade;
            }
        }
        Some(Extremes { best, worst })
    }
}
```

- `Extremes<'a>` says: an `Extremes` is valid only as long as the list behind its fields.
- `impl<'a> Extremes<'a>` introduces the name first and then uses it, as `impl<T: Copy> Latest<T>` did in chapter 17.
- `find` connects both: from a list that is valid for `'a` comes an `Extremes` that is valid for `'a`.
- `blades.first()` gives an `Option`, because an empty list has no first blade. The `?` behind it turns this `None` into the answer of
  the whole function (chapter 15).

```bash run
cd /workspace/19-lifetimes && cargo run -q --example blades
```

```text
best: T07 B with 0, worst: T12 C with 5
of no blades at all: None
```
:::

:::step{type=example title="Longer than its line" file="19-lifetimes/examples/too_short.rs" line="2-11"}
Windwatch's own struct is called `LogLine<'a>`, with four fields. This program is broken on purpose: it keeps a `LogLine`
longer than the line it came from.

```bash run
cd /workspace/19-lifetimes && cargo run -q --example too_short
```

```text
error[E0597]: `line` does not live long enough
  --> 19-lifetimes/examples/too_short.rs:8:32
   |
 7 |         let line = String::from("T07,2026-11-24 10:10,12.4,2100");
   |             ---- binding `line` declared here
 8 |         first = LogLine::parse(&line);
   |                                ^^^^^ borrowed value does not live long enough
 9 |     }
   |     - `line` dropped here while still borrowed
10 |     println!("{first:?}");
   |                ----- borrow later used here

For more information about this error, try `rustc --explain E0597`.
error: could not compile `ch19-lifetimes` (example "too_short") due to 1 previous error
```

In C, this program would compile, and print whatever happened to be in that memory, or crash.

:::diagram{name="rs-lifetime"}
The LogLine's four fields point into the line; when the line is dropped, using the LogLine would read freed memory.
:::
:::

:::step{type=task task=zero_copy title="Your turn: parse without copying" file="19-lifetimes/src/lib.rs" line="23-38"}
Write `LogLine::parse(line)`. It takes a log line apart into its four fields. All of them stay texts here, and none is
copied: each one points into the line.

| The line | Return |
|---|---|
| `T07,2026-11-24 10:10,12.4,2100` | `Some(...)` with turbine, time, wind and power |
| `T07,2026-11-24 10:50,windy,22O0` | `Some(...)`: also four fields. What stands in them does not matter yet |
| `T07,2026-11-24 10:20,12.9` | `None`: three fields |
| `a,b,c,d,e` | `None`: five fields |
| `broken line` | `None`: one field |

```bash run
cd /workspace/19-lifetimes && cargo run -q
```

You should see two `LogLine`s and one `not a log line`.

The usual slip, tried on this lab's machine: four fields are there, and nobody looks for a fifth. Everything in this
program works, and a line with five fields quietly loses its last one. The check tries such a line.

Press **Check**.
:::

:::step{type=try title="Views into one string" file="19-lifetimes/examples/message.rs" line="2-17"}
```bash run
cd /workspace/19-lifetimes && cargo run -q
```

```text
stronger: T07
LogLine { turbine: "T07", time: "2026-11-24 10:10", wind: "12.4", power: "2100" }
LogLine { turbine: "T12", time: "2026-11-24 10:10", wind: "7.5", power: "140" }
not a log line: "broken line"
```

`stronger` returned a reference to T07's reading (2,100 against 140 kW). The two `LogLine`s are eight views into one
`String`, `log`: no field was copied. The check confirms that, too: it compares the address of `turbine` with the address of the line,
and they are the same.

**One piece at a time.** Did you gather the pieces in a `Vec` first? That is fine. The list is new, and the texts in it are not
copied. But you can do without the list. `split` gives an **iterator** (chapter 21), something that hands out one piece after the other.
`examples/message.rs` takes a crew message like `Asha: T07 needs oil` apart in this way:

```rust
fn read(line: &'a str) -> Option<Message<'a>> {
    let mut parts = line.split(": ");
    let from = parts.next()?;
    let text = parts.next()?;
    Some(Message { from, text })
}
```

Each `parts.next()` gives you `Some(piece)`, or `None` when nothing is left, and the `?` ends the function then. (`parts` has to be
`mut`, because every call changes what comes next.) The example's `main` reads a good message and a bad one, and then shows `next()` by
itself:

```bash run
cd /workspace/19-lifetimes && cargo run -q --example message
```

```text
Asha says: T07 needs oil
None
Some("T07"), Some("T12"), None
```
:::

:::step{type=predict title="Guess first"}
:::question
`fn first_field(line: &str) -> &str` (one reference in, one out). Does it need a lifetime annotation?
:::
- [x] No: the answer can only come from that one input
- [ ] Yes: every function that returns a reference needs one
- [ ] Only when it is `pub`, because then others call it
:::explain
That is the elision rule: the compiler connects the two by itself. Two reference inputs and a reference output is when you
must say which.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Does `'a` make a value live longer?
:::
- [ ] Yes: the value stays in memory until the last `'a` has ended
- [ ] Yes, but only for values in the fields of a struct
- [x] No: it only describes how references are connected
:::explain
The compiler uses that description to check your code. At run time nothing of it is left, so lifetimes cost nothing.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why is `LogLine<'a>` faster than a struct with four `String` fields?
:::
- [ ] A `&str` holds a shortened copy of the text
- [x] It allocates nothing: its fields point into the line
- [ ] The compiler checks a `LogLine` only once, and a `String` at each use
:::explain
For millions of lines, skipping four allocations per line is most of the work saved. Chapter 27 measures it.
:::
:::

:::step{type=deep-dive title="Go deeper: lifetimes in practice"}
**`'static`.** Text written in the program (`"storm stop"`) lives as long as the program: `&'static str`.

**Owned versus borrowed.** When a struct must outlive its source (stored in a list for later), give it owned `String`s;
borrow when the data is used and dropped while the source exists.

**Fighting the borrow checker.** If lifetime annotations spread everywhere, a value probably wants to own its data;
`.to_string()` or `.clone()` at the edge is often the simpler design.
:::

:::step{type=recap}
You can now:

- name a lifetime and connect a function's inputs to its output;
- recognise when elision makes annotations unnecessary;
- define a struct that borrows, for parsing without copying;
- read E0106 and E0597, and know what they prevent.

Next, chapter 20: closures, functions you can keep in a variable.

:::photo{src="/lesson-images/rust/rs-19-notes.webp" alt="Handwritten notes about lifetimes: Lifetime = how long a borrow lives; Two inputs, one output: name it; One input: no need; Structs can borrow too; No dangling references" ai="true"}
One page of notes for this chapter.
:::
:::

:::step{type=story title="Who cleans up the log?"}
Windwatch keeps a log of power readings for each turbine: thousands of numbers that grow every ten minutes. A list
like that lives in the computer's memory, and at some point it must be given back, or the program slowly eats all the
memory there is. But it must not be given back too early, while some other part of the program still reads it.

Languages have answered "who cleans up?" in two ways. In C, **you** do, by hand, and the mistakes (cleaning up twice,
too early, or never) are the crashes and security holes of chapter 1. In Java, Python and Go a **garbage collector**
does, a helper that runs alongside your program and costs time and memory. Rust has a third answer, checked entirely
when the program is compiled: **every value has exactly one owner**, and when the owner goes away, so does the value.

:::mission
Fix a function that uses a value after giving it away, then write one that takes a log, adds a reading, and gives the
log back.
:::
:::

:::step{type=concept title="The stack and the heap" file="06-ownership/src/main.rs" line="4-19"}
A running program keeps its data in two places:

| | Stack | Heap |
|---|---|---|
| holds | values of a fixed, known size: numbers, `bool`, tuples of them | data that can grow: a `Vec`, a `String` |
| speed | very fast: push on, pop off | slower: the program asks for a block of memory |
| cleaned up | automatically, when the function ends | by whoever owns it |

Two types from the right column appear all over this chapter:

- A **`Vec<f64>`** (say "vector") is a list of `f64` numbers that can grow. `vec![2100.0, 2250.0]` makes one. Chapter 13
  covers it fully.
- A **`String`** is a text that can grow. `String::from("Kutch Coast")` makes one. Chapter 8 covers it.

Both come in two parts. A small part is on the stack. It says where the data is, how much there is, and how much room there
is. The data itself is on the heap. What happens to the two parts when you give a `Vec` or a `String` to another variable?
The next step answers that.
:::

:::step{type=concept title="Three rules, and the move" file="06-ownership/examples/moved.rs" line="3-7"}
Rust's ownership rules are short:

1. Every value has one **owner** (a variable).
2. There is only ever **one** owner at a time.
3. When the owner goes out of scope (its `{ }` block ends), the value is **dropped**: its memory is given back.

So what does the second line here do?

```rust
let site = String::from("Kutch Coast");
let label = site;
println!("{site}: {label}");
```

It cannot make two owners. It **moves** the text: `label` now owns it, and `site` can no longer be used. The third line
uses it anyway, and the compiler explains:

```
error[E0382]: borrow of moved value: `site`
 --> 06-ownership/examples/moved.rs:6:16
  |
4 |     let site = String::from("Kutch Coast");
  |         ---- move occurs because `site` has type `String`, which does not implement the `Copy` trait
5 |     let label = site;
  |                 ---- value moved here
6 |     println!("{site}: {label}");
  |                ^^^^ value borrowed here after move
  |
help: consider cloning the value if the performance cost is acceptable
  |
5 |     let label = site.clone();
  |                     ++++++++
```

Read it from the top. Line 4: a `String` moves when you assign it. Line 5: here it moved. Line 6: here you used the old
name. The help offers a way out: **`.clone()`** makes a real second copy of the heap data. Then there are two texts, each
with its own owner, and both names work.

Without the rule, both names would point at one heap block, and at the end both would free it: a "double free", one of
C's classic crashes. This is what happens in memory, with a list of two readings:

:::diagram{name="rs-move"}
A move copies the small stack part and makes the old name unusable; the heap data is never copied and never freed twice.
:::

Small values of a fixed size (numbers, `bool`, `char`) are **Copy**: assigning them copies them, and nothing moves. After
`let also_rated = rated;` with a number, both names work.

(The program with `site` and `label` is `examples/moved.rs`. You can run it after the next task. Until then nothing in this
chapter builds, and you are about to see why.)
:::

:::step{type=task task=fix_moved_value title="Your turn: a backup that is really a copy" file="06-ownership/src/lib.rs" line="3-8"}
`with_backup` gets a log and should return it twice, as a tuple: one log to work with, and one as a backup. But the file
does not compile. Ask the compiler why:

```bash run
cd /workspace/06-ownership && cargo check
```

You get the same kind of error as in the last step, this time about your own code: "use of moved value: `log`". Find the
three places it points at: where `log` comes in, where it moved, and where it was used afterwards.

Repair the function so that it returns **two separate** logs with the same readings. Someone who changes the first one
must not change the backup. Check tries exactly that.

Run `cargo check` again until it reports no error. Then see your function at work:

```bash run
cd /workspace/06-ownership && cargo run -q
```

The first line should be `working: [], backup: [2100.0, 2250.0, 1980.0]`. The program empties the working log, and the backup
keeps its three readings. After that line it stops at the `todo!` of the next task.

Press **Check**. Do this task first: as long as this file does not compile, nothing else in the chapter runs.
:::

:::step{type=history title="malloc, garbage collectors, and a third way"}
:::before{title="Two answers, each with a price"}
Manual memory management was fast and dangerous; garbage collection was safe and cost time, memory, and pauses at
unpredictable moments.
:::

**C** (**1972**) left cleaning up to the programmer; by the late 1970s its library had the two functions everyone
used for it, `malloc` (ask for memory) and `free` (give it back). **John McCarthy** invented garbage collection for
**Lisp** in **1959**, and Java (1995), Python, C# and Go followed. C++ gave a middle way in the **1980s**: an object
cleans up its resources when its scope ends (Bjarne Stroustrup called it RAII), but nothing stopped a program from
keeping a pointer to an object that was gone. Research languages like **Cyclone** (**2002**) showed that a compiler
could track who owns memory and for how long. Rust made that tracking part of every program, and the compiler's
**borrow checker** became its most famous feature.

:::solved
**No garbage collector and no use-after-free.** Memory is given back at a point the compiler knows, and nothing can use
it afterwards.
:::

:::timeline
- **1959** Garbage collection in Lisp.
- **1972** C: memory by hand, later with malloc and free.
- **1980s** C++ cleans up at the end of a scope.
- **2002** Cyclone: the compiler tracks memory regions.
- **2015** Rust 1.0: ownership for everyone.
:::

John McCarthy, who invented Lisp and, for it, the garbage collector in 1959: a helper that finds memory nobody uses any more and gives it back.

:::photo{src="/lesson-images/rust/mccarthy.webp" alt="John McCarthy, an older man with white hair, a white beard and black glasses, in a checked shirt, outdoors" credit="null0" license="CC BY-SA 2.0" source="https://commons.wikimedia.org/wiki/File:John_McCarthy_Stanford.jpg"}
John McCarthy at Stanford.
:::
:::

:::step{type=concept title="Ownership into and out of functions" file="06-ownership/examples/give_back.rs" line="3-12"}
Passing a value to a function moves it into the function, exactly like `let`. Returning a value moves it out again. Here
a text goes in, gets a unit, and comes back:

```rust
fn with_unit(mut text: String) -> String {
    text.push_str(" kW");
    text
}

let power = String::from("2400");
let power = with_unit(power);
```

- `with_unit(power)` moves the text into the function. Its owner is now the parameter `text`.
- `text.push_str(" kW")` adds text at the end. A function that owns a value may change it, but its own variable has to
  say so, like any variable: that is the `mut` in front of `text`.
- The last line gives the text back. The caller shadows the old name with what comes back.

```bash run
cd /workspace/06-ownership && cargo run -q --example give_back
```

```text
2400 kW
```

A `String` grows with `push_str`. A `Vec` grows with **`push`**, which puts one value at the end of the list:
`speeds.push(12.4);`.

Moving everything in and out is clumsy, though. Chapter 7 shows the everyday way: lend the value instead.
:::

:::step{type=task task=add_reading title="Your turn: take, change, give back" file="06-ownership/src/lib.rs" line="10-14"}
Finish `add_reading(log, kw)`. It takes over a log, puts the new reading `kw` at its end, and gives the log back.

| The log | The new reading | What comes back |
|---|---|---|
| `[2100.0]` | 2400.0 | `[2100.0, 2400.0]` |
| empty | 5.0 | `[5.0]` |

One thing is missing in the first line of the function, and you will find it when you compile. This is what we got on
this lab's machine:

```
error[E0596]: cannot borrow `log` as mutable, as it is not declared as mutable
```

Look at the first line of `with_unit` again. Owning a value does not yet allow changing it.

```bash run
cd /workspace/06-ownership && cargo run -q
```

The line `T07 log:` should end with the new reading, 2400.0. Press **Check**.
:::

:::step{type=try title="Moves, a clone, and a copy"}
```bash run
cd /workspace/06-ownership && cargo run -q
```

```text
working: [], backup: [2100.0, 2250.0, 1980.0]
T07 log: [2100.0, 2250.0, 1980.0, 2400.0]
rated 2500, also 2500
site: Kutch Coast
```

Read it next to `main.rs`:

- `with_backup` copied the log: emptying the working copy left the backup untouched, so they really are two vectors.
- The backup moved into `add_reading` and came back with 2400 added.
- `rated` is a number, so `also_rated = rated` copied it, and both are still usable.
- `site` is a `String`, which lives on the heap like a `Vec`, so `name = site` moved it; `site` cannot be printed
  after that line.

The rules cost nothing when the program runs: every one of them was checked when it was compiled. Only the copy you asked
for, the clone, takes time.
:::

:::step{type=predict title="Guess first"}
:::question
`let a = String::from("T07"); let b = a; println!("{a}");` What happens?
:::
- [ ] It prints `T07`: `a` and `b` are two names for one text
- [x] It does not compile: the text has moved to `b`
- [ ] It prints an empty line: `a` is empty after the move
:::explain
A `String` owns heap memory, so assigning it moves it. `let b = a.clone();` keeps both.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
When is a `Vec`'s memory given back?
:::
- [ ] When the garbage collector finds it
- [ ] When the whole program ends
- [x] When its owner goes out of scope
:::explain
The compiler puts the clean-up at the end of the owner's block. There is no garbage collector.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why can `let y = x;` with `x: u32` leave `x` usable?
:::
- [x] A `u32` is Copy: it is small and has a fixed size, so it is copied
- [ ] Numbers have no owner, so the rules skip them
- [ ] The compiler quietly adds a `mut` to `x`
:::explain
Copying four bytes is cheap and safe; copying a heap block silently would be neither, so `Vec` and `String` move.
:::
:::

:::step{type=deep-dive title="Go deeper: ownership in practice"}
**Clone with care.** `.clone()` copies all the heap data. It is the right fix when you need two copies; when you only
need to read, borrow instead (chapter 7).

**Drop.** You can give a value back early with `drop(log)`. Types can run their own code when dropped (closing a file,
releasing a lock), which is how Rust closes files without `finally` blocks.

**Moves are cheap.** A move copies the small stack part (three numbers for a `Vec`), never the heap data.
:::

:::step{type=recap}
You can now:

- explain the stack and the heap, and why heap data needs an owner;
- state the three ownership rules, and recognise a move;
- fix "use of moved value" with `.clone()` when two copies are really needed;
- move values into and out of functions, and tell Copy types from moved ones.

Next, chapter 7: borrowing, so functions can use a value without taking it.

:::photo{src="/lesson-images/rust/rs-06-notes.webp" alt="Handwritten notes about ownership: One owner per value; Owner gone = value dropped; let b = a; moves a Vec; clone() = a real copy; Numbers are Copy" ai="true"}
One page of notes for this chapter.
:::
:::

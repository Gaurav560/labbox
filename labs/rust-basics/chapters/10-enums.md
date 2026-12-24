:::step{type=story title="Calm, generating, stopped, or broken"}
A turbine is always in exactly one of a few states. It is **calm** (waiting for wind), **generating** (and then it
matters how many kW), **stopped** for a storm, or in **fault**, and then it matters which fault code it reported. A
number or a piece of text cannot say that safely: someone will write `"generatng"`, or forget the fault code.

Rust's **enum** (short for "enumeration": to name all cases, one by one) lists the possible states, and each one can carry
its own data. The compiler then insists that every piece of code handling a status handles **every** state.

The same idea answers a much older question. What is the peak power of a log with no readings in it? Most languages
answer with **null**, a value that means "nothing" and crashes the program when someone forgets to check for it. Rust
has no null. It has an enum instead: `Option`.

:::mission
Classify a turbine into one of four statuses, carrying its power or its fault code, then return the peak of a log as
an Option that can say "there is none".
:::
:::

:::step{type=concept title="An enum whose variants carry data" file="10-enums/examples/signal.rs" line="2-27"}
Each turbine reports by radio. How well do we hear it? Not at all, weakly, or well:

```rust
enum Signal {
    Lost,                       // no data
    Weak { percent: u8 },       // named data, like a small struct
    Good(u8),                   // unnamed data: also the percent
}

let a = Signal::Weak { percent: 12 };
let b = Signal::Good(80);
```

The three possibilities are called **variants**. A `Signal` value is exactly one of them, never two, never none. You
write the enum's name, two colons, and the variant with its data.

To decide between cases, you **match**. This function gets the strength in percent. When nothing was heard at all, there
is no number, so the input is an `Option<u8>`: `Some(12)`, or `None`.

```rust
fn signal(strength: Option<u8>) -> Signal {
    match strength {
        None => Signal::Lost,
        Some(p) => {
            if p < 30 {
                Signal::Weak { percent: p }
            } else {
                Signal::Good(p)
            }
        }
    }
}
```

Each line of the match is an **arm**: a pattern, an arrow, and the value for that case.

- The arm `None => Signal::Lost` is one value, so it fits on one line and ends with a comma.
- The arm `Some(p)` takes the number out and calls it `p`. It has more to decide, so its right side is a block in curly
  brackets. The value of the `if` inside becomes the value of the arm.

```bash run
cd /workspace/10-enums && cargo run -q --example signal
```

```text
T07: Good(80)
T12: Weak { percent: 12 }
T19: Lost
```

Chapter 11 goes deep into patterns; this is all you need now.
:::

:::step{type=task task=classify title="Your turn: classify a turbine" file="10-enums/src/lib.rs" line="3-17"}
Finish `classify(wind_ms, power_kw, fault)`. It returns a `Status`, the enum at the top of the file. `fault` is an
`Option<u16>`: a fault code, or `None` when the turbine reported no fault.

| The turbine | Return |
|---|---|
| reported a fault code, for example 512 | the `Fault` variant with that code, whatever the wind |
| no fault, wind below 3 m/s | `Calm` |
| no fault, wind from 25 m/s | `StormStop` |
| no fault, any other wind | the `Generating` variant with its power |

Look at the enum to see which variants carry data, and whether the data has a name. The two edges are the same as in
chapter 5: exactly 3.0 generates, exactly 25.0 stops.

```bash run
cd /workspace/10-enums && cargo run -q
```

The first four lines should show one turbine in each of the four states. Then the program stops at the `todo!` of the
next task.

Press **Check**. It also tries a fault in calm wind and in a storm: the fault always wins. And it tries a turbine that makes 0 kW
in a good wind: without a fault, only the wind decides.
:::

:::step{type=history title="The billion-dollar mistake"}
:::before{title="Null everywhere"}
In C, Java, C#, Python and JavaScript any reference can be null. Forget to check once, and the program crashes:
`NullPointerException`, `NoneType has no attribute`, `undefined is not a function`.
:::

In **1965** Tony Hoare added the null reference to **ALGOL W** "because it was so easy to implement". In a talk in
**2009** he called it "my **billion-dollar mistake**", counting the crashes, bugs and security holes it caused over forty
years. Languages of the ML family had already shown another way: a type that is either "some value" or "none", which
the compiler forces you to check (ML's `option`, Haskell's `Maybe`, **1990**). Rust's `Option<T>` is that type, and
Rust references can never be null.

:::solved
**"Maybe nothing" in the type.** A function that might have no answer says so (`Option<f64>`), and the caller cannot
use the value without deciding what to do about `None`.
:::

:::timeline
- **1965** Null in ALGOL W.
- **1990** Haskell's Maybe.
- **2009** "My billion-dollar mistake".
- **2015** Rust: Option, and no null at all.
:::

Tony Hoare, who added null references to ALGOL W in 1965, and in 2009 called them his billion-dollar mistake. He also invented Quicksort.

:::photo{src="/lesson-images/rust/hoare.webp" alt="Tony Hoare, an older man with white hair, a white beard and glasses, smiling, in a beige jacket" credit="Rama" license="CC BY-SA 2.0 FR" source="https://commons.wikimedia.org/wiki/File:Sir_Tony_Hoare_IMG_5125.jpg"}
Sir Tony Hoare at EPFL, Lausanne, 2011.
:::
:::

:::step{type=concept title="Option: Some(value) or None" file="10-enums/examples/maybe.rs" line="2-27"}
`Option` is an ordinary enum from the standard library:

```rust
enum Option<T> {
    Some(T),
    None,
}
```

`T` stands for any type (chapter 17 explains generics): `Option<f64>` is "an f64, or nothing". Here are two functions
that may have no answer:

```rust
fn newest(log: &[f64]) -> Option<f64> {
    if log.is_empty() {
        return None;
    }
    Some(log[log.len() - 1])
}

fn first_above(log: &[f64], limit: f64) -> Option<f64> {
    for &kw in log {
        if kw > limit {
            return Some(kw);
        }
    }
    None
}
```

- `newest` leaves early with `None` when there is nothing to give. Without that line, `log.len() - 1` would go below
  zero.
- A real answer is wrapped: `Some(...)`. The function promises an `Option<f64>`, so a plain `f64` is not enough.
- `for &kw in log` takes each number out of the slice. The `&` in the pattern says "I want the number, not a reference
  to it", so `kw` is an `f64` and needs no star.

```bash run
cd /workspace/10-enums && cargo run -q --example maybe
```

```text
newest: Some(1990.0)
newest of nothing: None
first above 2000: Some(2120.0)
first above 2500: None
newest of nothing, or 0: 0
```

An `Option<f64>` is **not** an `f64`: you cannot add one to a number until you have said what happens with `None`:

| Way | What it does with `None` |
|---|---|
| `match` | you write both arms |
| `.unwrap_or(0.0)` | uses 0.0 instead |
| `.unwrap()` | panics: only when you are certain it is `Some` |
| `if let Some(kw) = peak { ... }` | does something only for `Some` (chapter 11) |
| `?` | passes `None` up to the caller (chapter 15) |

:::diagram{name="rs-option"}
A function that might have no answer returns Option; the caller must open it before using the number.
:::
:::

:::step{type=task task=peak_power title="Your turn: the peak, if there is one" file="10-enums/src/lib.rs" line="19-23"}
Finish `peak_power(log)`. It returns the largest reading of a log, or `None` when the log is empty.

| The log | Return |
|---|---|
| `[2100.0, 2400.0, 2250.0]` | `Some(2400.0)` |
| `[5.0]` | `Some(5.0)` |
| `[]` | `None` |
| `[-12.0, -8.0, -10.0]` | `Some(-8.0)` |

The last log comes from a turbine that stood still all day. It took a little power from the grid, so every reading is
below zero, and the largest is -8.

The idea: walk through the readings and remember the largest one you have seen so far. Begin with the first reading of
the log, not with 0. The last row of the table shows why.

```bash run
cd /workspace/10-enums && cargo run -q
```

Look for `Monday peak: Some(2400.0)` and `Tuesday peak: None`. Press **Check**.

The usual slip, tried on this lab's machine: forgetting about the empty log. The first reading of an empty log does not
exist, and the program stops: "index out of bounds: the len is 0 but the index is 0".
:::

:::step{type=try title="Four statuses and a day with no readings"}
```bash run
cd /workspace/10-enums && cargo run -q
```

```text
T07: Generating { kw: 2100.0 }
T12: Calm
T19: Fault(512)
T31: StormStop
Monday peak: Some(2400.0)
Tuesday peak: None
Tuesday peak, or 0: 0
is Generating { kw: 1800.0 } a fault? false
```

Each turbine got exactly one status. T19's fault came first, even though its wind (14 m/s) was fine: a turbine in fault
is in fault, whatever the wind. The generating one carries its power; the faulty one, its code 512.

Tuesday's log was empty, and `peak_power` said so: `None`, not a made-up 0. Printing "0" was a decision made at the
call, with `unwrap_or(0.0)`, where it is visible. A dashboard might prefer to print "no data".
:::

:::step{type=predict title="Guess first"}
:::question
`let total = peak_power(&log) + 100.0;` Does it compile?
:::
- [ ] Yes: Rust takes the number out of the `Some` by itself
- [x] No: an `Option<f64>` is not an `f64`
- [ ] Yes, but it panics when the log is empty
:::explain
We tried it: "cannot add `{float}` to `Option<f64>`". `peak_power(&log).unwrap_or(0.0) + 100.0` compiles, and makes
the choice visible.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why is the enum `Status` safer than a status kept as a `String`?
:::
- [ ] An enum always needs less memory than a text
- [ ] An enum value can never be changed once it is made
- [x] Only the listed variants exist, so a typo does not even compile
:::explain
A string could be any text, typos included. An enum is a closed list, and the compiler checks that every match handles
all of it.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Can a Rust `&Reading` ever be null?
:::
- [x] No, it always points at a real value
- [ ] Yes, after the reading was dropped
- [ ] Yes, but only in a release build
:::explain
"Maybe nothing" is `Option<&Reading>`. That is how Rust removed the billion-dollar mistake.
:::
:::

:::step{type=deep-dive title="Go deeper: enums in practice"}
**Methods on enums.** `impl Status { fn is_running(&self) -> bool { ... } }` works exactly as for structs.

**Size.** An enum is as big as its biggest variant plus a small tag; `Option<&T>` is the size of a plain reference,
because Rust uses the impossible "null" address to mean `None`.

**From state to state.** Many things go through stages: a repair is reported, then planned, then done. Give each stage a variant,
and let it hold only what is known by then. A method takes the state and gives back the next one:

```rust
enum Repair {
    Reported,
    Planned { day: u32 },
    Done { day: u32, hours: u32 },
}

impl Repair {
    fn next(self) -> Repair {
        match self {
            Repair::Reported => Repair::Planned { day: 3 },
            Repair::Planned { day } => Repair::Done { day, hours: 5 },
            Repair::Done { day, hours } => Repair::Done { day, hours },
        }
    }
}
```

`main` starts with a reported repair. Four times it prints the state, and then asks for the next one:

```bash run
cd /workspace/10-enums && cargo run -q --example repair
```

```text
Reported
Planned { day: 3 }
Done { day: 3, hours: 5 }
Done { day: 3, hours: 5 }
```

A repair that is only reported cannot have hours already: no variant can say that, so the mistake cannot even be written down. If
you add a fourth stage one day, the compiler shows you every `match` that has to know about it. In many other languages this
needs a class for each stage, the **state** pattern.

**Option methods.** `.map(|kw| kw / 1000.0)` converts the value inside, `.is_some()` and `.is_none()` ask, `.ok_or(..)`
turns it into a `Result` (chapter 15).
:::

:::step{type=recap}
You can now:

- define an enum whose variants carry different data;
- build values of each variant, and look inside with `match`;
- return `Option` when a function may have no answer, and handle `None` at the call;
- explain why Rust has no null.

Next, chapter 11: pattern matching in depth, and turning broken log lines into `None` instead of crashes.

:::photo{src="/lesson-images/rust/rs-10-notes.webp" alt="Handwritten notes about enums and Option: enum = one of a list; Variants can carry data; Option<T>: Some(x) or None; No null in Rust!; Open it: match / unwrap_or" ai="true"}
One page of notes for this chapter.
:::
:::

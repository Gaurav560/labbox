:::step{type=story title="Line 5 says 22O0"}
Real logs are messy. A radio link drops the last field of a line. A sensor writes `windy` where a number should be. A
technician types a capital letter **O** where a zero should be: `22O0` kW. Chapter 9's `from_line` calls `.unwrap()`,
which stops the whole program at the first bad line. A monitor that stops on line 5 of a million is no monitor.

Rust's tool for "it could be this, or this, or this" is **pattern matching**. `match` checks a value against patterns
one by one, and the compiler makes sure no case is forgotten. Patterns can take values apart, test ranges, and add
extra conditions. And `let else` says, in one line: "this must fit the pattern; if it does not, leave now".

:::mission
Describe every turbine status in words, with a guard and a range of urgent fault codes, then parse a log line into
`Some(reading)` or `None`, so broken lines are skipped instead of crashing Windwatch.
:::
:::

:::step{type=concept title="Patterns, guards and ranges" file="11-match/examples/alarm.rs" line="2-17"}
A turbine can raise three kinds of alarm: a door is open, there is ice on the blades (so many centimetres), or there is
smoke on one of the floors of its tower. This function says what to do:

```rust
enum Alarm {
    DoorOpen,
    Ice { cm: f64 },
    Smoke(u8),      // the floor
}

fn action(alarm: &Alarm) -> String {
    match alarm {
        Alarm::DoorOpen => "close the door at the next visit".to_string(),
        Alarm::Ice { cm } if *cm < 1.0 => "thin ice, keep watching".to_string(),
        Alarm::Ice { cm } => format!("{cm} cm of ice, stop the turbine"),
        Alarm::Smoke(floor @ 0..=2) => format!("smoke on floor {floor}, leave by the door"),
        Alarm::Smoke(floor) => format!("smoke on floor {floor}, leave by the rope"),
    }
}
```

| Pattern | Matches |
|---|---|
| `Alarm::DoorOpen` | exactly that variant |
| `Alarm::Ice { cm }` | that variant, and takes out its field `cm` |
| `Alarm::Ice { cm } if *cm < 1.0` | the same, but only when the condition is true too. The `if` part is called a **guard** |
| `Alarm::Smoke(0..=2)` | smoke on floor 0, 1 or 2: a **range**, with both ends inside |
| `Alarm::Smoke(floor @ 0..=2)` | the same, and calls the number `floor`. Read `@` as "which is one of" |
| `Alarm::Smoke(floor)` | smoke on any floor |
| `_` | anything at all |

Three things to know:

- **The arms are tried in order**, from top to bottom, and the first one that fits wins. So the special case (thin ice)
  stands above the general one (ice).
- **Why the star in `*cm`?** `alarm` is a `&Alarm`, a borrowed value. What you take out of a borrowed value is borrowed
  too, so `cm` is a `&f64`, and the star reaches the number (chapter 7). `format!` needs no star: it follows the reference
  by itself.
- **All arms return the same type**, here `String`. That is why the fixed texts end with `.to_string()`.

```bash run
cd /workspace/11-match && cargo run -q --example alarm
```

```text
close the door at the next visit
thin ice, keep watching
3.5 cm of ice, stop the turbine
smoke on floor 2, leave by the door
smoke on floor 3, leave by the rope
```
:::

:::step{type=example title="Forget a case, on purpose" file="11-match/examples/missing_arm.rs" line="8-13"}
Every possible value must be covered. This second program is broken on purpose: it has the same three alarms, and its
`match` says nothing about smoke.

```bash run
cd /workspace/11-match && cargo run -q --example missing_arm
```

```text
error[E0004]: non-exhaustive patterns: `&Alarm::Smoke(_)` not covered
  --> 11-match/examples/missing_arm.rs:9:11
   |
 9 |     match alarm {
   |           ^^^^^ pattern `&Alarm::Smoke(_)` not covered
   |
note: `Alarm` defined here
  --> 11-match/examples/missing_arm.rs:2:6
   |
 2 | enum Alarm {
   |      ^^^^^
...
 5 |     Smoke(u8),
   |     ----- not covered
   = note: the matched value is of type `&Alarm`
help: ensure that all possible cases are being handled by adding a match arm with a wildcard pattern or an explicit pattern as shown
   |
11 ~         Alarm::Ice { cm } => format!("{cm} cm of ice"),
12 ~         &Alarm::Smoke(_) => todo!(),
   |

For more information about this error, try `rustc --explain E0004`.
error: could not compile `ch11-match` (example "missing_arm") due to 1 previous error
```

"Non-exhaustive" means "not complete". The compiler names the missing case, shows where it is defined, and even writes the
arm you could add.

Now think of next year. Somebody adds a fourth alarm to the enum. Every `match` in the program that forgot it stops
compiling, with the exact line. That is a large part of why Rust code stays correct as it grows.
:::

:::step{type=task task=describe_status title="Your turn: a status in words" file="11-match/src/lib.rs" line="21-30"}
Finish `describe(status)`. It gets one of chapter 10's statuses and returns a sentence for the control room. The arms for
calm and for a storm are written. Replace the last arm with your own arms for the rest:

| The status | The sentence |
|---|---|
| generating 2,500 kW or more | `full power` |
| generating less | `generating 1312 kW`, with its own power, without decimals |
| a fault with a code from 500 to 599 | `fault 512: send the crew now`, with its own code |
| any other fault | `fault 204: check at the next visit`, with its own code |

You need four arms. Think about their order, and about the edges: 2,500 kW is full power already, and 500 and 599 are
both urgent. For "without decimals", chapter 3's format takes any number of digits after the point, zero too: `{x:.0}` prints
7.8 as `8`.

```bash run
cd /workspace/11-match && cargo run -q
```

The first six lines should show a sentence for every status. Then the program stops at the next task's `todo!`.

The usual slip, tried on this lab's machine: comparing the borrowed power with a number, without the star. The compiler
says "expected `&f64`, found floating-point number", and its help line shows where the star belongs.

Press **Check**.
:::

:::step{type=history title="Patterns from proofs to production"}
:::before{title="Chains of ifs"}
Taking a value apart and testing it was a chain of `if`s and type checks; forgetting a case was silent.
:::

Pattern matching grew up in Edinburgh. In Rod Burstall's small language **NPL** (**1977**) and in its successor **Hope**
(**1980**), a function could take a value apart by its cases. In **1983** the idea went into **Standard ML**, the new version
of a language that Robin Milner's group had made for LCF, their program for checking proofs. ML's compilers learned to warn
when a match missed a case, and Haskell, OCaml and Scala followed. Mainstream languages are catching up: Python 3.10 added
`match` in **2021**, Java 21 pattern matching for `switch` in **2023**. In Rust, a missing case is not a warning but an error.

:::solved
**Every case handled, checked by the compiler**, with values taken apart in the same step.
:::

:::timeline
- **1980** Hope: a function takes data apart by its cases.
- **1983** Standard ML takes the idea over.
- **2015** Rust: exhaustive match.
- **2021** Python's match; **2023** Java's.
:::
:::

:::step{type=concept title="if let and let else" file="11-match/examples/rotor.rs" line="2-22"}
When you care about **one** pattern only, a full `match` is long. There are two shorter forms. This example reads a rotor
speed from a text like `14.5 rpm`:

```rust
fn rotor_speed(text: &str) -> Option<f64> {
    let parts: Vec<&str> = text.split(' ').collect();
    let [number, "rpm"] = parts[..] else {
        return None;
    };
    let Ok(speed) = number.parse::<f64>() else {
        return None;
    };
    Some(speed)
}
```

The first line cuts the text at every space. `split(' ')` gives the parts one after the other, and **`collect()`** gathers
them into a list. Which kind of list? The one that you write in front: `Vec<&str>`, a vector of pieces of the text. For
`14.5 rpm` it holds two pieces, `14.5` and `rpm`.

**`let else`** means: the value on the right must fit the pattern on the left. If it fits, the names in the pattern are
yours from here on. If it does not fit, the `else` block runs, and that block must leave: with `return`, `break` or
`continue`.

- The first one uses a **slice pattern**. `parts[..]` is the whole list, and `[number, "rpm"]` fits only a list of exactly
  two parts, whose second part is the text `rpm`. The first part gets the name `number`.
- The second one tries to read the number. `.parse::<f64>()` means "read this text as an `f64`"; the type stands between
  `::<` and `>`. The answer is a `Result`, an enum with two variants: `Ok(number)` when it worked, `Err(why)` when not
  (chapter 15 is about it). The pattern `Ok(speed)` fits only the first.

After the two gates, `speed` is a plain `f64`. There is no nesting, and no `unwrap`.

**`if let`** means: run this block only when the value fits.

```rust
if let Some(speed) = rotor_speed("12 rpm") {
    println!("one turn takes {} seconds", 60.0 / speed);
}
```

```bash run
cd /workspace/11-match && cargo run -q --example rotor
```

```text
"14.5 rpm" -> Some(14.5)
"fast rpm" -> None
"14.5 kmh" -> None
"14.5" -> None
one turn takes 5 seconds
```

The second text stops at the second gate: `fast` is not a number. The last two stop at the first: a wrong unit, and one
part instead of two.

:::diagram{name="rs-let-else"}
Each let else is a gate: a line that does not fit any gate leaves with None, and only good lines reach Some(Reading).
:::
:::

:::step{type=task task=parse_line title="Your turn: broken lines become None" file="11-match/src/lib.rs" line="32-41"}
Finish `parse_line(line)`. A good line gives `Some` with the whole `Reading`; a broken line gives `None`. The function must
never panic.

| The line | Return |
|---|---|
| `T07,2026-11-24 10:10,12.4,2100` | `Some(...)` with turbine, time, wind and power |
| `T07,2026-11-24 10:20,12.9` | `None`: three fields |
| `T07,x,windy,2180` | `None`: the wind is not a number |
| `T07,x,13.4,22O0` | `None`: the power has a letter O in it |
| an empty line, or five fields | `None` |

The first gate is there: it lets only lines with four fields through, and gives you `turbine`, `time`, `wind` and `power`,
all four of them texts. Write the gates for wind and power. Both are decimal numbers, `f64`, so a power like `60.5` is a good
one. Then build the `Reading` as in chapter 9. A `Reading` owns its texts, so `turbine` and `time` have to become `String`s.

```bash run
cd /workspace/11-match && cargo run -q
```

You should see six log lines: three with a power, three skipped.

The usual slip, tried on this lab's machine: calling `.unwrap()` on the parsed number. Good lines still work, but at line 3
the whole program stops with "called `Result::unwrap()` on an `Err` value". That is exactly what this chapter removes.

Press **Check**.
:::

:::step{type=try title="Six lines, three broken"}
```bash run
cd /workspace/11-match && cargo run -q
```

```text
Calm -> waiting for wind
Generating { kw: 2500.0 } -> full power
Generating { kw: 1312.4 } -> generating 1312 kW
StormStop -> stopped for the storm
Fault(512) -> fault 512: send the crew now
Fault(204) -> fault 204: check at the next visit
line 1: 2100 kW at 2026-11-24 10:10
line 2: skipped: "T07,2026-11-24 10:20,12.9"
line 3: skipped: "T07,2026-11-24 10:30,windy,2180"
line 4: 2210 kW at 2026-11-24 10:40
line 5: skipped: "T07,2026-11-24 10:50,13.4,22O0"
line 6: 2190 kW at 2026-11-24 11:00
3 of 6 lines kept
T12 is at 3.1 m/s
```

The guard sent exactly 2,500 kW to "full power"; the range sent 512 to the crew today and 204 to the next visit.

Now the log. Line 2 has three fields, so it stopped at the first gate. Line 3 has `windy`, line 5 has `22O0` with a letter
O. Each became `None`, and Windwatch went on to the next line. Look closely at line 5 in the output: `22O0` and `2200` are
hard to tell apart for a person, and easy for the parser.

Skipping is right for a monitor, and it is also how data quietly goes missing. Half of this log was skipped. So a monitor
should count what it skips, and someone should look when that number grows. Chapter 12's summary counts it.
:::

:::step{type=predict title="Guess first"}
:::question
In `describe`, the plain `Status::Generating { kw }` arm is moved above the guarded one. What happens at 2,500 kW?
:::
- [x] "generating 2500 kW": the first arm that fits wins
- [ ] "full power": the arm with a guard is more exact, so it wins
- [ ] It does not compile: two arms fit the same value
:::explain
We tried it. The compiler printed `warning: unreachable pattern`, pointing at the guarded arm with "no value can reach
this", and the program printed `Generating { kw: 2500.0 } -> generating 2500 kW`. A warning, not an error: it is still
valid code, so read your warnings.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
What must the `else` block of a `let else` do?
:::
- [ ] Give the names in the pattern a default value
- [ ] Print a message about what did not fit
- [x] Leave: `return`, `break`, `continue` or a panic
:::explain
After the `let else`, the names are guaranteed to exist, so the `else` path cannot carry on. It may print something first,
but then it must go.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why is a `match` with a missing case an error, and not only a warning?
:::
- [ ] A match with a missing case would run more slowly than a full one
- [x] The missing case is a bug that waits for its value
- [ ] The compiler has only errors, it never prints warnings
:::explain
Refusing to compile finds the bug now, not on the day that value arrives. And when you add a variant, the errors show you
every place in the program that must decide what to do with it.
:::
:::

:::step{type=deep-dive title="Go deeper: patterns in practice"}
**`matches!`.** `matches!(status, Status::Fault(500..=599))` is `true` or `false`, handy in conditions.

**Destructuring anywhere.** `let Reading { turbine, wind_ms, .. } = r;` and `fn show(&(id, kw): &(u8, f64))` take values
apart in `let`s and parameters too.

**`while let`.** `while let Some(x) = stack.pop() { ... }` loops while the pattern fits.
:::

:::step{type=recap}
You can now:

- match on enums with patterns, guards, ranges and `@` bindings;
- rely on the compiler to catch a forgotten case;
- use `if let` for one pattern and `let else` for "it must fit, or leave";
- turn broken input into `None` instead of a panic.

Next, chapter 12: modules, so Windwatch's code is split into files with clear borders.

:::photo{src="/lesson-images/rust/rs-11-notes.webp" alt="Handwritten notes about pattern matching: match must cover every case; Arms run in order; Guards: if ... after a pattern; if let = one pattern; let else = fit, or leave" ai="true"}
One page of notes for this chapter.
:::
:::

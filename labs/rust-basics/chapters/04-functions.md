:::step{type=story title="How fast is the tip of a blade?"}
A turbine's blades are 50 metres long. At 12 turns a minute the rotor looks slow and calm, but the tip of each blade
is travelling around a circle 314 metres long, twelve times a minute. Engineers watch that **tip speed**: too fast, and
the blade edges wear out and the turbine gets loud.

Windwatch needs many small calculations like this, and each one should have a name, take what it needs, and give back
one answer: a **function**. Rust functions hide one surprise that every beginner meets once: a semicolon at the end of
the last line changes what the function returns.

:::mission
Write a function for a blade's tip speed, then a capacity factor that calls another function.
:::
:::

:::step{type=concept title="A function, from top to bottom" file="04-functions/examples/area.rs" line="4-12"}
A turbine catches the wind that blows through the circle its blades draw. The bigger the circle, the more power. Its
area is π times the radius, times the radius again. As a Rust function:

```rust
use std::f64::consts::PI;

fn swept_area(blade_m: f64) -> f64 {
    PI * blade_m * blade_m
}
```

| Part | Meaning |
|---|---|
| `use std::f64::consts::PI;` | brings the number π in, under the name `PI`, from Rust's **standard library**, the code that comes with Rust |
| `fn swept_area` | a function named `swept_area` |
| `(blade_m: f64)` | one **parameter**, its input. Every parameter's type must be written. Several are separated by commas |
| `-> f64` | it returns an `f64` |
| last line, **no semicolon** | the value the function returns |

In your project's library, `src/lib.rs`, the functions also have `pub` in front. That makes them public, so other files
such as `main.rs` may call them.

A function can call another one, and use what comes back in its own calculation:

```rust
fn farm_area(turbines: f64, blade_m: f64) -> f64 {
    turbines * swept_area(blade_m)
}
```

`farm_area` hands its own `blade_m` on to `swept_area`, gets an area back, and multiplies it. The formula for the
circle is written once, in one place.

```bash run
cd /workspace/04-functions && cargo run -q --example area
```

```text
one rotor with 50 m blades: 7854 square metres
40 such rotors: 314159 square metres
```

One rotor covers more than a football pitch.
:::

:::step{type=task task=tip_speed title="Your turn: how fast a blade tip moves" file="04-functions/src/lib.rs" line="4-9"}
Finish `tip_speed(rotor_rpm, blade_m)`. It gets the turns per minute and the length of a blade in metres. It returns how
fast the tip of the blade moves, in metres per **second**.

Think it through on paper first:

1. In one turn, the tip travels once around a circle. The blade is the radius of that circle.
2. The way around a circle is 2 times π times the radius. For a 50 m blade that is about 314 m.
3. The rotor makes `rotor_rpm` turns in a minute, and a minute has 60 seconds.

| Turns a minute | Blade | Tip speed |
|---|---|---|
| 12 | 50 m | about 62.8 m/s |
| 15.5 | 50 m | about 81.2 m/s |
| 8 | 40 m | about 33.5 m/s |

`PI` is ready to use: the `use` line stands at the top of the file. Do not round the answer. The table does that, and so does
the program when it prints. Then run the program:

```bash run
cd /workspace/04-functions && cargo run -q
```

It prints three tip speeds, and one line about the most energy a turbine can make. Then it stops at the `todo!` of the
next task, which is fine for now.

The usual slip, tried on this lab's machine: writing `2` where Rust needs `2.0`. The compiler answers "cannot multiply
`{integer}` by `f64`". Both sides must be decimal numbers, so give every number its point.

Press **Check**.
:::

:::step{type=concept title="Expressions and statements" file="04-functions/examples/semicolon.rs" line="5-7"}
Rust is an **expression** language: almost everything gives back a value, even a block:

```rust
let area = {
    let radius = 50.0;          // a statement: ends with ;
    PI * radius * radius        // an expression: no ; so it is the block's value
};
```

A **statement** does something and gives back nothing; in Rust "nothing" is a real value called the **unit**, written
`()`. Put a semicolon after the last line of a function, and that line becomes a statement, so the function returns
`()` instead of your number.

The compiler catches it, and points at the semicolon. `examples/semicolon.rs` has one semicolon too many, on purpose:

```bash run
cd /workspace/04-functions && cargo run -q --example semicolon
```

```text
error[E0308]: mismatched types
 --> 04-functions/examples/semicolon.rs:5:32
  |
5 | fn swept_area(blade_m: f64) -> f64 {
  |    ----------                  ^^^ expected `f64`, found `()`
  |    |
  |    implicitly returns `()` as its body has no tail or `return` expression
6 |     PI * blade_m * blade_m;
  |                           - help: remove this semicolon to return this value

For more information about this error, try `rustc --explain E0308`.
error: could not compile `ch04-functions` (example "semicolon") due to 1 previous error
```

"Mismatched types" means: the function promised one type and gave another. "Tail" means the last expression of the
body. Remove the semicolon in the file, run it again, and it prints the area.

`return value;` also works, and is used to leave a function early. At the end of a function, Rust style is the
expression without `return`.

:::diagram{name="rs-expression"}
The last expression of a block is its value; a semicolon turns it into a statement whose value is ().
:::
:::

:::step{type=history title="Functions that give back values"}
:::before{title="Jumping around"}
Early programs jumped from line to line with `GOTO`. A calculation used in three places was written three times, or
reached by jumps that were hard to follow.
:::

**FORTRAN** (**1957**) let programmers write formulas almost as in maths, and **FORTRAN II** (**1958**) added
`FUNCTION` and `SUBROUTINE`: name a calculation once, call it anywhere, get a value back. **ALGOL 60** gave blocks and
local variables. Languages from the **ML** family (Rust's ancestors, chapter 2) went further: everything is an
expression, so a block or an `if` gives back a value too. Rust kept that, which is why its last line needs no `return`.

:::solved
**Small named calculations.** Each one is easy to test on its own, and a formula is written once.
:::

:::timeline
- **1957** FORTRAN: formulas.
- **1958** FORTRAN II: functions.
- **1960** ALGOL 60: blocks.
- **1973** ML: everything is an expression.
:::

The IBM 704, the machine FORTRAN was written for. FORTRAN II gave it named functions in 1958.

:::photo{src="/lesson-images/rust/ibm704.webp" alt="A man and a woman at an IBM 704 computer in 1957: tall cabinets of tape drives, a control panel full of lights, and a console desk" credit="NASA" license="Public domain" source="https://commons.wikimedia.org/wiki/File%3AIBM_Electronic_Data_Processing_Machine_-_GPN-2000-001881.jpg"}
An IBM 704 at NACA's Langley laboratory, 1957.
:::
:::

:::step{type=task task=capacity_factor title="Your turn: the capacity factor" file="04-functions/src/lib.rs" line="11-21"}
A turbine never makes its full power all the time: the wind varies. The **capacity factor** compares the energy it made
with the energy it would have made at full power the whole time. It is a percentage: 100 would mean full power without
a break.

Finish `capacity_factor(energy_mwh, rated_kw, hours)`:

- `energy_mwh` is what the turbine really made, in megawatt-hours;
- `rated_kw` is its full power, in kilowatts;
- `hours` is how long it was watched.

You do not have to work out "the most it could have made" yourself. The function just above, `max_energy_mwh`, does
that already. Call it from yours, the way `farm_area` called `swept_area`.

| Made | Full power | Hours | Capacity factor |
|---|---|---|---|
| 612 MWh | 2500 kW | 720 (30 days) | 34.0 |
| 1080 MWh | 2500 kW | 720 | 60.0 |
| 1800 MWh | 2500 kW | 720 | 100.0 |
| 600 MWh | 2500 kW | 720 | 33.3333..., not rounded |

The caller also says how big the turbine is and how long it was watched, so use `rated_kw` and `hours`, not 2500 and 720.
Check asks about a bigger turbine, too.

```bash run
cd /workspace/04-functions && cargo run -q
```

The last three lines of the program are the first three rows of the table. Press **Check**.
:::

:::step{type=try title="Tips at highway speed"}
```bash run
cd /workspace/04-functions && cargo run -q
```

```text
8 rpm with 50 m blades: tip at 41.9 m/s (151 km/h)
12 rpm with 50 m blades: tip at 62.8 m/s (226 km/h)
15.5 rpm with 50 m blades: tip at 81.2 m/s (292 km/h)
Most one turbine can make in 30 days: 1800 MWh
612 MWh in 30 days: capacity factor 34.0%
1080 MWh in 30 days: capacity factor 60.0%
1800 MWh in 30 days: capacity factor 100.0%
```

At a calm-looking 12 turns a minute the tip moves at **226 km/h**, faster than a car on an expressway; at 15.5 rpm, 292
km/h. That is why turbines limit their rotor speed in strong wind.

`capacity_factor` called `max_energy_mwh`, which did one job (2,500 kW for 720 hours is 1,800 MWh). 34% is a typical
month for a wind turbine; 100% never happens in real life, and a reading that says so is a reason to check the meter.
:::

:::step{type=predict title="Guess first"}
:::question
`fn double(x: u32) -> u32 { x * 2; }` Look at the semicolon. What happens when you build it?
:::
- [x] The compiler refuses it: the body gives back `()`, not a `u32`
- [ ] It works: the semicolon makes no difference in the last line
- [ ] It builds, but every call returns 0
:::explain
Remove the semicolon, and `x * 2` is the function's value.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why must every parameter's type be written, when `let` can often leave it out?
:::
- [ ] Rust cannot work out types by itself, so it always needs them written down
- [ ] Only public functions need it, for the people who read the documentation
- [x] So that callers can rely on the first line without reading the body
:::explain
The first line of a function is a contract. Inside a function the compiler works types out; at its edges, you state
them.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
What does a block `{ let a = 2; a * 3 }` evaluate to?
:::
- [ ] 2
- [x] 6
- [ ] `()`
:::explain
The last expression, without a semicolon, is the block's value.
:::
:::

:::step{type=deep-dive title="Go deeper: functions in practice"}
**No default or named arguments.** Rust functions take exactly the parameters they list. To pass many options, Rust
code uses a struct (chapter 9), where every value has a name.

**Several values back.** Return a tuple: `fn min_max(...) -> (f64, f64)`, then `let (low, high) = min_max(...);`.

**Documentation.** `///` comments above a function become its documentation; `cargo doc --open` turns them into a
website, as for every crate on crates.io. Chapter 22 puts an example into such a comment, and `cargo test` runs it.
:::

:::step{type=recap}
You can now:

- write functions with typed parameters and a return type;
- return the last expression, and recognise the semicolon mistake from its error;
- use blocks as expressions;
- call one function from another, each doing one job.

Next, chapter 5: if, loops, and a day of wind.

:::photo{src="/lesson-images/rust/rs-04-notes.webp" alt="Handwritten notes about functions: fn name(x: f64) -> f64; Last line, no ; = the value; With ; it returns (); Blocks have values too; One job per function" ai="true"}
One page of notes for this chapter.
:::
:::

:::step{type=story title="A day of wind at turbine T12"}
A turbine does not simply spin whenever there is wind. Below about **3 m/s** there is too little wind to be worth
turning, so it waits. From **25 m/s**, a storm, it turns its blades out of the wind and stops, to protect itself.
In between, it generates.

Windwatch reads one wind speed an hour from each turbine: 24 numbers a day. From them it should say what each turbine
did, how many hours it made power, and when the first storm stop came. That is a program that **decides** (if this,
then that) and **repeats** (for every hour). Rust's `if` gives back a value, and it has three loops, each with its own
job.

:::mission
Decide a turbine's status from the wind with an if expression, then count a day's generating hours with a for loop.
:::
:::

:::step{type=concept title="if is an expression" file="05-control-flow/examples/shifts.rs" line="2-12"}
The wind farm has three crews. Which one is on duty at a given hour of the day?

```rust
fn crew_at(hour: u32) -> &'static str {
    if hour < 6 {
        "night crew"
    } else if hour < 14 {
        "morning crew"
    } else if hour < 22 {
        "evening crew"
    } else {
        "night crew"
    }
}
```

Rust tries the conditions from top to bottom and takes the first one that is true. The whole `if` is the function's
last expression, so the function returns the value of the branch that ran. Three things to notice:

- There are no brackets around the condition.
- There is no semicolon after the texts. Each one is a value, not a statement.
- Every branch must give the same type.

`&'static str` is the type of a fixed piece of text written in the program, like `"night crew"`. Chapter 8 explains
text types properly; for now, read it as "some fixed text".

```bash run
cd /workspace/05-control-flow && cargo run -q --example shifts
```

```text
 5:00  night crew
 6:00  morning crew
13:00  morning crew
14:00  evening crew
22:00  night crew
```

Look at the **edges**, the hours where the answer changes. `hour < 6` is no longer true for exactly 6, so 6 o'clock
belongs to the next branch. Most mistakes with `if` sit at an edge like that.

An `if` also works in a `let`: `let state = if running { "on" } else { "off" };`.
:::

:::step{type=task task=status title="Your turn: what the turbine does" file="05-control-flow/src/lib.rs" line="3-8"}
Finish `status(wind_ms)`. It gets a wind speed in m/s and returns one of three texts, spelled exactly like this:

| Wind | The turbine | Return |
|---|---|---|
| below 3 m/s | waits | `"too calm"` |
| from 3 m/s, below 25 m/s | makes power | `"generating"` |
| from 25 m/s | stops, to protect itself | `"storm stop"` |

Mind the two edges: exactly 3.0 is `"generating"`, and exactly 25.0 is `"storm stop"`. `wind_ms` is an `f64`, so
compare it with decimal numbers.

```bash run
cd /workspace/05-control-flow && cargo run -q
```

The first six lines show six wind speeds with their status. Then the program stops at the `todo!` of the next task.

The usual slip, tried on this lab's machine: a semicolon after one of the texts. That branch then gives back `()`, and
the compiler answers "mismatched types", with "help: remove this semicolon to return this value". It is the mistake
from chapter 4, one level deeper.

Press **Check**. It tries both edges.
:::

:::step{type=concept title="Three loops" file="05-control-flow/examples/loops.rs" line="2-31"}
| Loop | Runs | Use it for |
|---|---|---|
| `for x in things { }` | once for each value | arrays, ranges like `0..24`, lists |
| `while condition { }` | while the condition is true | when you don't know how many times |
| `loop { }` | for ever, until `break` | retrying; `break value` gives the loop a value |

`0..24` is a **range**: 0, 1, ... 23 (the end is left out). `0..=24` includes the end.

Counting is a job for `for`. These are the repairs of one week, in minutes. How many took more than an hour?

```rust
fn long_repairs(repairs: [u32; 5]) -> u32 {
    let mut long = 0;
    for minutes in repairs {
        if minutes > 60 {
            long += 1;
        }
    }
    long
}
```

- The counter `long` starts at 0. It has to change, so it is `mut`.
- `for minutes in repairs` runs the block once for each value. `minutes` is the next value each time.
- `long += 1` is short for `long = long + 1`.
- After the loop, the counter is the last expression, so it is what the function returns.

:::trace{title="for minutes in [12, 95, 40, 180, 75]"}
| Step | minutes | more than 60? | long |
|---|---|---|---|
| start | - | - | 0 |
| 1 | 12 | no | 0 |
| 2 | 95 | yes | 1 |
| 3 | 40 | no | 1 |
| 4 | 180 | yes | 2 |
| 5 | 75 | yes | 3 |
:::

The other two loops are in the same file. **`while`** repeats its block as long as a condition is true. A gearbox holds 100
litres of oil and loses 15 a day. After how many days are less than 40 left?

```rust
let mut oil = 100; // litres in a gearbox that loses 15 a day
let mut days = 0;
while oil >= 40 {
    oil -= 15;
    days += 1;
}
println!("less than 40 litres after {days} days");
```

Rust looks at the condition before each round. It is true for 100, 85, 70, 55 and 40 litres, so the block runs five times.
Then 25 litres are left, the condition is false, and the program goes on below the loop. Something in the block has to make
the condition false one day, here `oil -= 15`. Without that line the loop would never end.

**`loop`** has no condition at all. Only `break` leaves it, and `break` can take a value along:

```rust
let mut tries = 0;
let answer = loop {
    tries += 1;
    if tries == 3 {
        break "the turbine answered";
    }
};
println!("{answer} on try {tries}");
```

The whole `loop` stands on the right of `let answer =`, where you would expect a calculation. Its value is the one that
`break` brings out, so `answer` is the text. (This program only counts to 3. A real one would call the turbine there, and
break when it answers.)

```bash run
cd /workspace/05-control-flow && cargo run -q --example loops
```

```text
repairs of more than an hour: 3
less than 40 litres after 5 days
the turbine answered on try 3
```

To ask whether two values are equal, write `==`, with two equals signs. It works for numbers and for texts:
`crew_at(7) == "morning crew"` is true.
:::

:::step{type=task task=hours_generating title="Your turn: hours of power in a day" file="05-control-flow/src/lib.rs" line="10-14"}
Finish `hours_generating(winds)`. It gets one day of wind, 24 hourly speeds, and returns in how many of those hours the
turbine made power.

You already have a function that knows what the turbine does at a wind speed. Ask it about each hour, and count the hours
with the right answer.

`winds: [f64; 24]` is an array of exactly 24 decimal numbers (chapter 3), so a `for` loop over it runs 24 times.

| The day | Return |
|---|---|
| a steady 10 m/s | 24 |
| the same, but with hours of 1.0, 2.9 and 26.0 m/s | 21 |
| that day, and two more hours of exactly 3.0 m/s and one of exactly 25.0 m/s | 20 |
| Monday at T12, in `main.rs` | 18 |

```bash run
cd /workspace/05-control-flow && cargo run -q
```

Look for the line `Hours generating: 18`. Press **Check**.
:::

:::step{type=history title="Branches and loops, and the end of GOTO"}
:::before{title="Jumps everywhere"}
Early programs looped and branched with jumps to line numbers. Programs became tangles that nobody could follow.
:::

In **1966** Corrado Böhm and Giuseppe Jacopini proved that any program can be written with just three shapes:
**sequence**, **choice** and **loop**. In **1968** Edsger Dijkstra's letter "Go To Statement Considered Harmful" made
the case that programmers should. Rust has no `goto` at all.

Rust's `loop` can do one thing most loops cannot: `break value` leaves it and hands a value out. A loop is a block, and
a block can give back a value. That came a little later than Rust itself, with Rust 1.19 in July 2017.

:::solved
**Programs you can read from top to bottom.** Every choice and every loop has a clear start and end.
:::

:::timeline
- **1966** Böhm and Jacopini: three shapes are enough.
- **1968** "Go To Statement Considered Harmful".
- **2015** Rust 1.0: no goto.
- **2017** Rust 1.19: a `loop` can give back a value.
:::

Edsger Dijkstra, whose 1968 letter asked programmers to build programs only from sequence, choice and loop. Rust has no goto at all.

:::photo{src="/lesson-images/rust/dijkstra.webp" alt="Edsger Dijkstra, an older man with grey hair, a beard and glasses, in a checked shirt and an orange sweater vest" credit="Hamilton Richards" license="CC BY-SA 3.0" source="https://commons.wikimedia.org/wiki/File:Edsger_Wybe_Dijkstra.jpg"}
Edsger W. Dijkstra in 2002.
:::
:::

:::step{type=try title="Monday at T12: a calm night, a windy day, a storm"}
```bash run
cd /workspace/05-control-flow && cargo run -q
```

```text
 1.8 m/s: too calm
   3 m/s: generating
12.4 m/s: generating
24.9 m/s: generating
  25 m/s: storm stop
31.2 m/s: storm stop
Hours generating: 18
First storm stop at 18:00
T12 answered after 3 tries
```

The edges are right: exactly 3 m/s generates, exactly 25 m/s stops. (`{wind:>4}` lined the numbers up to the right,
in 4 characters.)

Monday had **18** generating hours: four calm hours in the night (1.5 to 2.4 m/s) and two storm hours in the evening (26.1
and 28.4 m/s) made nothing. `first_storm_hour`, the last function in `lib.rs`, used a `while` loop to find the first
storm at 18:00, and the last line came from a `loop` that broke out with a value on its third try.

`first_storm_hour` returns `Some(18)` or `None`: there may be no storm at all, and Rust has no "null" to stand for
"nothing". That type, `Option`, is chapter 10; `main.rs` already reads it with a `match`.

:::diagram{name="rs-day-loop"}
The for loop walks the 24 hours; each hour's status decides whether the counter moves.
:::
:::

:::step{type=predict title="Guess first"}
:::question
`let n = if wind > 25.0 { "stop" } else { 0 };` Does it compile?
:::
- [ ] Yes: `n` is a text in one case and a number in the other
- [ ] Yes, as long as `wind` really is above 25
- [x] No: both branches must have the same type
:::explain
`n` needs one type, known when compiling. Both branches must agree.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
How many times does `for h in 0..24 { }` run?
:::
- [ ] 23
- [x] 24
- [ ] 25
:::explain
It runs for 0 to 23, because the end of `0..24` is left out. `0..=23` says the same thing with the end included.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Which loop fits "try to reach the turbine until it answers"?
:::
- [x] A `loop` that a `break` leaves when the answer comes
- [ ] A `for` over the range `0..10`
- [ ] A `for` over the list of turbines
:::explain
You do not know how many tries it takes. `break` leaves when it answers, and can carry a value out.
:::
:::

:::step{type=deep-dive title="Go deeper: control flow in practice"}
**Labels.** `'outer: for t in turbines { for h in hours { break 'outer; } }` leaves both loops at once.

**Iterators instead of counters.** Rust can also filter and count in one line, without a counter variable. Chapter 21
shows how, and why it is just as fast as your loop.

**Floats and edges.** Comparing `wind < 3.0` is fine; comparing computed floats with `==` is not (chapter 3).
:::

:::step{type=recap}
You can now:

- choose between branches with `if`, `else if` and `else`, and use `if` as a value;
- loop with `for` over arrays and ranges, `while` with a condition, and `loop` with `break value`;
- count with a `mut` counter;
- recognise `Some` and `None` when you meet them; chapter 10 explains both.

That ends Part 1. Next, chapter 6: ownership, Rust's big idea.

:::photo{src="/lesson-images/rust/rs-05-notes.webp" alt="Handwritten notes about control flow: if is an expression; Both branches: same type; for x in list / 0..24; while, loop + break value; Under 3 calm, from 25 stop" ai="true"}
One page of notes for this chapter.
:::
:::

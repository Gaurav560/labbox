:::step{type=story title="A year of readings, in four milliseconds"}
A year of Windwatch data is 40 turbines × 6 readings an hour × 24 hours × 365 days: **2,102,400 readings**. The board
asks questions of it all the time: total energy, the turbines that are weak in strong wind, the worst hour of the month.

Each question can be a `for` loop with counters and `if`s, or a chain of small steps: take the readings, keep the
strong-wind ones, keep the weak ones, take their ids, collect. The chain reads like the question. The worry, in many
languages, is that each step costs: function calls, temporary lists. This chapter measures it.

:::mission
Total a log's energy with one iterator chain, list the turbines that are weak in strong wind with filter and map, then
time an iterator against a hand-written loop over a year of readings.
:::
:::

:::step{type=concept title="A chain: start, steps, end" file="21-iterators/examples/hours.rs" line="2-29"}
An **iterator** is something that hands out items one after another. You start it on a list, add steps that change what
comes through, and end with something that uses the items up. Take three shifts of the crew:

```rust
struct Shift {
    name: String,
    hours: u32,
    night: bool,
}

let shifts = [
    Shift { name: "Asha".to_string(), hours: 8, night: false },
    Shift { name: "Ravi".to_string(), hours: 10, night: true },
    Shift { name: "Nila".to_string(), hours: 7, night: true },
];

let total: u32 = shifts.iter().map(|s| s.hours).sum();
println!("{total} hours together");
```

Read the chain from left to right:

- `shifts.iter()` hands out each shift, as a reference.
- `.map(|s| s.hours)` turns each shift into something else, here its hours. The closure says how.
- `.sum()` adds up everything that arrives.

`sum` has to know which type of number to make. In the first line the variable says it: `total: u32`. In the middle of a
longer calculation there is no variable, so you write the type on `sum` itself:

```rust
let average = shifts.iter().map(|s| s.hours as f64).sum::<f64>() / shifts.len() as f64;
println!("{average:.1} hours on average");

let nights = shifts.iter().filter(|s| s.night).count();
println!("{nights} night shifts");
```

```bash run
cd /workspace/21-iterators && cargo run -q --example hours
```

```text
25 hours together
8.3 hours on average
2 night shifts
the first one is Ravi's
```

(The last line comes from `find`, which gives the first item that fits, as an `Option`.)

There are many such methods, and they come in three kinds:

| Kind | Examples | What it does |
|---|---|---|
| start | `.iter()`, `.iter_mut()`, `.into_iter()`, `0..24`, `.lines()`, `.chars()` | gives items one at a time |
| adapter | `.map()`, `.filter()`, `.enumerate()`, `.zip()`, `.take(n)`, `.skip(n)` | makes a new step; does **nothing yet** |
| consumer | `.sum()`, `.count()`, `.find()`, `.max_by()`, `.collect()`, `.any()`, `.for_each()` | runs the chain |
:::

:::step{type=task task=total_energy title="Your turn: total energy in one chain" file="21-iterators/src/lib.rs" line="16-20"}
Finish `total_energy_mwh(readings)`. It returns the energy of all readings together, in **MWh**. Each reading held for ten
minutes, so a reading of 2,100 kW is 2,100 × 10 / 60 = 350 kWh (chapter 14), and 1,000 kWh are one MWh.

| The readings | Return |
|---|---|
| 2100 kW and 1450 kW | about 0.5917 |
| 2100 kW | 0.35 |
| none | 0.0 |

Write it as one chain, without a counter variable. The last function in the same file does the same with a loop. It is
there for the speed test later; look at it to compare.

(If you print the answer for no readings, you may see `-0`. In Rust, the sum of no decimal numbers is `-0.0`. It is equal to
`0.0`, so there is nothing to repair.)

```bash run
cd /workspace/21-iterators && cargo run -q
```

The first line should be `energy: 1.008 MWh`. Then the program stops at the next task's `todo!`.

The usual slip: forgetting the step from kWh to MWh. The answer is then a thousand times too big, 591.7 instead of 0.5917.

Press **Check**. It looks at the numbers, and also at your code: a loop or a counter variable is not a chain.
:::

:::step{type=history title="Zero-cost abstractions"}
:::before{title="Convenience, or speed"}
High-level code used to mean slower code: each layer of abstraction added calls and temporary data that a hand-written
loop avoided.
:::

Barbara Liskov's **CLU** (**1975**) introduced iterators as a language feature. Bjarne Stroustrup stated the goal C++
aimed for as the **zero-overhead principle**: "what you don't use, you don't pay for, and what you do use, you couldn't
hand-code any better". Rust's iterators are built for that: each adapter is a small struct, the compiler knows the whole
chain's types (generics, chapter 17), and in an optimised build it merges the steps into one loop, the same machine
code you would have written by hand. Whether that is true here is what the try step measures.

:::solved
**Code that reads like the question, running like a hand-written loop.**
:::

:::timeline
- **1975** Iterators in CLU.
- **1990s** C++'s zero-overhead principle.
- **2015** Rust iterators: lazy, generic, inlined.
:::

Barbara Liskov, whose language CLU had iterators in 1975, decades before most languages did.

:::photo{src="/lesson-images/rust/liskov.webp" alt="Barbara Liskov, a woman with short curly hair in a light blue shirt with a flower pattern" credit="Kenneth C. Zirkel" license="CC BY-SA 3.0" source="https://commons.wikimedia.org/wiki/File:Barbara_Liskov_MIT_computer_scientist_2010.jpg"}
Barbara Liskov at MIT, 2010.
:::
:::

:::step{type=concept title="filter, map, collect" file="21-iterators/examples/urgent.rs" line="2-24"}
The most common chain in Rust programs answers the question "give me these parts of those items". Here: which turbines
have an urgent fault, with a code from 500 to 599?

```rust
struct Fault {
    turbine: String,
    code: u16,
}

/// The turbines with an urgent fault, in the order of the list.
fn urgent(faults: &[Fault]) -> Vec<&str> {
    faults
        .iter()
        .filter(|f| f.code >= 500 && f.code < 600)
        .map(|f| f.turbine.as_str())
        .collect()
}
```

- `.filter(...)` lets only those items through for which the closure says true.
- `.map(|f| f.turbine.as_str())` turns each fault into its turbine's name. `as_str()` looks at a `String` as a `&str`, so no
  text is copied.
- `.collect()` gathers what arrives into a collection. Which one? The one that the function promises: `Vec<&str>`.
- The whole chain is one expression without a semicolon, so it is the function's answer. A chain may stand on several
  lines, one step on each.

```bash run
cd /workspace/21-iterators && cargo run -q --example urgent
```

```text
["T07", "T31"]
```

**Adapters are lazy.** `filter` and `map` do not work through the list. They only make a new step. The work begins when a
consumer asks for items. Then each item goes through all the steps before the next one starts, so no list is made in
between.

:::diagram{name="rs-iterator-chain"}
Items flow one at a time through every step; nothing happens until collect asks, and no list is made in between.
:::
:::

:::step{type=task task=weak_turbines title="Your turn: weak in strong wind" file="21-iterators/src/lib.rs" line="22-26"}
Finish `weak_in_strong_wind(readings)`. It returns the turbine ids of all readings that show little power in strong wind, in
the order of the list. A turbine with two such readings stands there twice. Strong wind means from 12 m/s up to, but not
including, 25 m/s (from there on a turbine stops for the storm). Little power means less than 2,000 kW.

| The reading | In the answer? |
|---|---|
| T12, 1450 kW at 13 m/s | yes |
| T07, 2100 kW at 12.4 m/s | no: enough power |
| T19, 900 kW at 11.9 m/s | no: the wind is not strong |
| T31, 0 kW at 26 m/s | no: a storm |
| T44, 0 kW at 13 m/s | yes: nothing at all is little power, too |
| exactly 12 m/s | counts as strong wind |
| exactly 25 m/s, or exactly 2,000 kW | not in the answer |

Two conditions about the wind and one about the power: you can put them into one `filter`, or into two that stand one after
the other. Both are fine.

```bash run
cd /workspace/21-iterators && cargo run -q
```

The second line should be `weak in strong wind: ["T12"]`. The two lines after it come from the speed test of the next step.

Press **Check**. It tries all the edges of the table.
:::

:::step{type=try title="Iterator against loop, release against debug"}
`main.rs` builds a year of made-up readings (2,102,400 of them) and totals them 20 times with each version: your chain, and
the hand-written loop. (`black_box` in that file hides from the compiler that the 20 passes are all the same, so that it
cannot skip any.) First the optimised build:

```bash run
cd /workspace/21-iterators && cargo run -q --release
```

```text
energy: 1.008 MWh
weak in strong wind: ["T12"]
iterator: 595648.6 MWh, 3.91 ms a pass
    loop: 595648.6 MWh, 3.91 ms a pass
```

Then the debug build, the one you get without `--release`:

```bash run
cd /workspace/21-iterators && cargo run -q
```

```text
energy: 1.008 MWh
weak in strong wind: ["T12"]
iterator: 595648.6 MWh, 13.16 ms a pass
    loop: 595648.6 MWh, 11.66 ms a pass
```

Your times will be others: they depend on the machine and on what else it is doing.

In the **release** build, the iterator and the loop took the same time, about 4 ms to total two million readings: about
half a billion readings a second. We ran it again while the computer was busy with other work, and got 6.90 against 4.84 ms,
then 4.87 against 5.13, then 5.79 against 5.52. Sometimes the loop won, sometimes the iterator: that is what "the same" looks
like when you measure.

In the **debug** build, both are about three times slower, and the iterator is a little behind the loop. Debug builds keep
every step as a real function call, so that a debugger can stop in it. "Zero cost" is a promise about optimised code.
Measure in release, always.
:::

:::step{type=concept title="An iterator of your own" file="21-iterators/examples/waits.rs" line="2-22"}
A list is not the only thing that can hand out items. Say the radio of T31 does not answer, and Windwatch has to try again.
Asking every second would only keep a weak radio busier. So it waits 1 second, then 2, then 4, then 8, always twice as long,
but never longer than a minute. This plan is called **exponential backoff**, and many programs use it.

There is no list of these waits. Each one follows from the one before. That is what an iterator can be: a value that knows
where it stands, and a method that gives the next item.

```rust
struct Waits {
    next: u32,
    longest: u32,
}

impl Iterator for Waits {
    type Item = u32;

    fn next(&mut self) -> Option<u32> {
        let wait = self.next;
        self.next = (wait * 2).min(self.longest);
        Some(wait)
    }
}
```

- `Iterator` is a trait (chapter 18), and it asks for one method only, `next`. It takes `&mut self`, because after each item
  the iterator stands somewhere else.
- `type Item = u32;` says what comes out. It is an **associated type**, like `type Output` of `Add` in chapter 18.
- `next` returns an `Option`: `Some(item)`, or `None` when there is nothing left. A `for` loop does nothing else than call
  `next` until it gets `None`. `Waits` never gives `None`. It has no end.
- `.min(self.longest)` takes the smaller of the two numbers, so after 32 comes 60, and not 64.

`map`, `take`, `sum` and all the other methods are default methods of the trait. Your type has them now. And a function can
ask for "any iterator that hands out `u32` values, whoever wrote it":

```rust
fn as_text(seconds: impl Iterator<Item = u32>) -> String {
    let parts: Vec<String> = seconds.map(|s| format!("{s} s")).collect();
    parts.join(", ")
}
```

`main` calls `next` three times by hand, and then lets the chain do it. `as_text` takes the two numbers of an array just as
well. (`.into_iter()` hands out the numbers themselves, where `.iter()` would hand out references to them.)

```rust
let mut waits = Waits { next: 1, longest: 60 };
println!("{:?} {:?} {:?}", waits.next(), waits.next(), waits.next());

let nine = Waits { next: 1, longest: 60 }.take(9);
println!("{}", as_text(nine));
println!("{}", as_text([30, 60].into_iter()));

let together: u32 = Waits { next: 1, longest: 60 }.take(9).sum();
println!("nine waits together: {together} s");
```

```bash run
cd /workspace/21-iterators && cargo run -q --example waits
```

```text
Some(1) Some(2) Some(4)
1 s, 2 s, 4 s, 8 s, 16 s, 32 s, 60 s, 60 s, 60 s
30 s, 60 s
nine waits together: 243 s
```

An iterator without an end is no problem, because adapters are lazy. `take(9)` asks nine times and then says `None` itself.
Only a consumer without a limit, such as `Waits { .. }.count()`, would never come back.
:::

:::step{type=predict title="Guess first"}
:::question
`readings.iter().map(|r| { println!("seen"); r.power_kw });` The chain ends there. How many times is "seen" printed?
:::
- [x] Never: nobody asked the chain for an item
- [ ] Once for every reading, as in a `for` loop
- [ ] Once, so that the type of the items is known
:::explain
We tried it: nothing was printed, and the compiler warned about an "unused `Map` that must be used", with the note
"iterators are lazy and do nothing unless consumed".
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why was the iterator as fast as the loop in the release build?
:::
- [ ] The iterator ran on several CPU cores at the same time
- [x] The compiler merged the chain into one simple loop
- [ ] The answer of the first pass was kept and used again
:::explain
The compiler knows the type of every step (generics, chapter 17), so it sees the whole chain at once and can build one loop
from it, like the hand-written one.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Where should you measure the speed of a Rust program?
:::
- [ ] In a debug build, because it runs each step as you wrote it
- [ ] In either build: both do the same work in the same time
- [x] In a release build, with `--release`
:::explain
Debug builds trade speed for easy debugging; they can be several times slower, and not evenly for every kind of code.
:::
:::

:::step{type=deep-dive title="Go deeper: iterators in practice"}
**Ownership.** `.iter()` borrows items, `.iter_mut()` borrows them mutably, `.into_iter()` takes them (the `Vec` is used
up).

**`for` on your own collection.** `for x in farm` works when `farm` has the trait `IntoIterator`. Its one method,
`into_iter`, hands out an iterator. `Vec`, arrays and `HashMap` have it, and every iterator has it too.

**Parallel.** The `rayon` crate turns `.iter()` into `.par_iter()` and runs the same chain on all cores; chapter 25
does the threads by hand.
:::

:::step{type=recap}
You can now:

- build iterator chains from a start, adapters and a consumer;
- explain laziness, and why no temporary lists are made;
- total, filter, map and collect without counters;
- write an iterator of your own, with `type Item` and `next`, and use every adapter on it;
- measure in release, and show that the chain costs what the loop costs.

Next, chapter 22: tests you write yourself.

:::photo{src="/lesson-images/rust/rs-21-notes.webp" alt="Handwritten notes about iterators: iter() -> map / filter -> collect; Adapters are lazy; No lists in between; Release: as fast as a loop; Always measure with --release" ai="true"}
One page of notes for this chapter.
:::
:::

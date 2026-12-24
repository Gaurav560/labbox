:::step{type=story title="Rules the control room can change"}
The control room keeps changing its alarm rules. Today "low power" means under 200 kW; for the older turbines it should
be 150. Tomorrow someone adds "idle in good wind". If every rule is a hand-written function, every change is a new
release of Windwatch.

What the control room needs is rules as **values**: built from settings, kept in a list, passed to the code that checks
the readings. In Rust a function you can keep in a variable is a **closure**, written in place as `|r| r.power_kw < 200.0`.
You have used a few already (`sort_by(|a, b| ...)`, `with_context(|| ...)`); this chapter shows what they are, and the
one keyword, `move`, that makes a closure safe to keep.

:::mission
Write a function that returns a rule (a closure that remembers its limit), then run a list of named rules over the
readings and collect the alerts.
:::
:::

:::step{type=concept title="A closure, and what it captures" file="20-closures/examples/due.rs" line="2-16"}
A closure looks like this:

```rust
let hours = 10.0 / 60.0;
let energy = |kw: f64| kw * hours;
println!("ten minutes at 2100 kW: {} kWh", energy(2100.0));
```

Between the two bars stand the inputs, after them comes the body. A body with several lines gets curly brackets. You call
it like a function: `energy(2100.0)`.

What a function cannot do: the closure uses `hours`, a variable from the place where it was written. It **captures** it.

Closures get interesting when a function **returns** one. This function makes rules for check-ups:

```rust
/// A rule that is true when the last check-up was too many days ago.
fn due_after(limit_days: u32) -> impl Fn(u32) -> bool {
    move |days_ago: u32| days_ago >= limit_days
}
```

- `-> impl Fn(u32) -> bool` says "this function returns some closure that takes a `u32` and gives a `bool`". It is the
  `impl Trait` of chapter 18, this time for the answer instead of an input. Every closure has a type of its own without a
  name, so you describe what it can do: `Fn` is a trait, and closures have it.
- `move` says "take what you use with you". The next step shows what happens without it.

```rust
let turbine_is_due = due_after(180);
let boat_is_due = due_after(30);
println!("a turbine, last checked 45 days ago: {}", turbine_is_due(45));
println!("a boat, last checked 45 days ago: {}", boat_is_due(45));
```

```bash run
cd /workspace/20-closures && cargo run -q --example due
```

```text
ten minutes at 2100 kW: 350 kWh
a turbine, last checked 45 days ago: false
a boat, last checked 45 days ago: true
```

The same 45 days, and two answers. Each rule remembers its own limit.
:::

:::step{type=example title="Without move" file="20-closures/examples/no_move.rs" line="2-8"}
Normally a closure **borrows** what it captures. That is fine as long as it stays near. But a closure that leaves the
function would borrow a variable that is gone. This program is broken on purpose: it is `due_after` without `move`.

```bash run
cd /workspace/20-closures && cargo run -q --example no_move
```

```text
error[E0373]: closure may outlive the current function, but it borrows `limit_days`, which is owned by the current function
 --> 20-closures/examples/no_move.rs:3:5
  |
3 |     |days_ago: u32| days_ago >= limit_days
  |     ^^^^^^^^^^^^^^^             ---------- `limit_days` is borrowed here
  |     |
  |     may outlive borrowed value `limit_days`
  |
note: closure is returned here
 --> 20-closures/examples/no_move.rs:3:5
  |
3 |     |days_ago: u32| days_ago >= limit_days
  |     ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
help: to force the closure to take ownership of `limit_days` (and any other referenced variables), use the `move` keyword
  |
3 |     move |days_ago: u32| days_ago >= limit_days
  |     ++++

For more information about this error, try `rustc --explain E0373`.
error: could not compile `ch20-closures` (example "no_move") due to 1 previous error
```

"May outlive" means "may live longer than". `limit_days` ends with the function, and the closure goes on. With `move`, the
closure owns what it uses (for a number: its own copy), so it can go on without the function. (If the thing it uses is a
reference, it owns only the reference. What that points to must still be there, as in chapter 19.)
:::

:::step{type=task task=below title="Your turn: a rule that remembers its limit" file="20-closures/src/lib.rs" line="16-22"}
Finish `below(limit_kw)`. It returns a rule for readings: "the wind is good, and the power is below the limit". Good wind
means 6 m/s or more, because in weaker wind a low power is normal.

For the rule `below(200.0)`:

| The reading | The rule says |
|---|---|
| 140 kW at 7.5 m/s | true |
| 250 kW at 7.5 m/s | false: not below the limit |
| 50 kW at 5 m/s | false: the wind is too weak |
| 140 kW at exactly 6 m/s | true |
| exactly 200 kW at 7.5 m/s | false: not below the limit |

And `below(100.0)` says false for 140 kW, because each rule has its own limit.

The starter returns a closure of the right shape, one that takes a `&Reading`, so that the file compiles. Replace it with
the real rule, and remove the line `let _ = limit_kw;` above it. That line only says "I know that this is not used yet".

```bash run
cd /workspace/20-closures && cargo run -q
```

The first four lines should judge the four turbines, with `true` for T12 and T19. Then the program stops at the next
task's `todo!`.

The usual slip is the one from the last step: without `move`, the compiler refuses the closure as soon as it uses the
limit.

Press **Check**.
:::

:::step{type=concept title="Fn, FnMut, FnOnce, and boxes" file="20-closures/examples/kinds.rs" line="2-24"}
What a closure does with its captures decides how often you may call it. Rust has three traits for that:

| Trait | The closure... | Can be called |
|---|---|---|
| `Fn` | only reads what it captured | any number of times, even at once |
| `FnMut` | changes what it captured (a counter) | many times, one at a time |
| `FnOnce` | gives away what it captured | once |

You do not write these words on the closure. The compiler looks at the body and knows.

```rust
let limit = 200.0;
let low = |kw: f64| kw < limit; // Fn: it only reads what it captured
println!("140 is low: {}, 2100 is low: {}", low(140.0), low(2100.0));

let mut calls = 0;
let mut count = || calls += 1; // FnMut: it changes what it captured
count();
count();
println!("called {calls} times");

let name = String::from("T07");
let hand_over = || name; // FnOnce: it gives away what it captured
println!("handed over: {}", hand_over());
```

Now a list of closures. Each closure has a type of its own, and a `Vec` holds only one type. The way out is chapter 18's
trait object: `Box<dyn Fn(f64) -> f64>` means "a box with any closure that turns an `f64` into an `f64`". Here each one
stands in a pair with its name:

```rust
let conversions: Vec<(&str, Box<dyn Fn(f64) -> f64>)> = vec![
    ("MW", Box::new(|kw: f64| kw / 1000.0)),
    ("kWh in ten minutes", Box::new(|kw: f64| kw * 10.0 / 60.0)),
];
for (unit, convert) in &conversions {
    println!("2100 kW is {} {unit}", convert(2100.0));
}
```

The loop takes each pair apart into the text and the closure, and calls the closure like any other.

```bash run
cd /workspace/20-closures && cargo run -q --example kinds
```

```text
140 is low: true, 2100 is low: false
called 2 times
handed over: T07
2100 kW is 2.1 MW
2100 kW is 350 kWh in ten minutes
```

Windwatch keeps its alarm rules in such a list:

:::diagram{name="rs-closure"}
Each rule is a closure in a box; alerts calls every rule on every reading and collects the names that match.
:::
:::

:::step{type=history title="From lambda calculus to sort_by"}
:::before{title="Functions only at the top"}
In early languages a function was written once, by name, at the top of a program. You could not make a new one while
the program ran, or hand one to another function.
:::

In **1936** Alonzo Church's **lambda calculus** described computation with nothing but functions, written in place.
**Lisp** (**1958**) brought those "lambdas" into a language, and **Scheme** (**1975**, Sussman and Steele) made them
**closures** that capture their surroundings correctly. They reached the mainstream in JavaScript (**1995**), C#, and
Java 8's lambdas (**2014**). Rust's closures compile like ordinary functions: when the type is known (as in `impl Fn`
or a generic), calling one costs the same as calling a function. Often the compiler even puts the body straight into the
place of the call, and nothing is called at all.

:::solved
**Behaviour as a value.** Rules, sort orders and callbacks are passed around like numbers, at no run-time cost.
:::

:::timeline
- **1936** Lambda calculus.
- **1975** Scheme's closures.
- **2014** Lambdas in Java 8.
- **2015** Rust closures: Fn, FnMut, FnOnce.
:::

Guy Steele, who with Gerald Sussman created Scheme, the language that made closures work correctly.

:::photo{src="/lesson-images/rust/steele.webp" alt="Guy Steele, a smiling man with grey hair in a striped shirt with pens in the pocket" credit="George Ruban" license="CC BY-SA 4.0" source="https://commons.wikimedia.org/wiki/File%3AGuy_Steele.jpg"}
Guy Steele speaking at Google Boston.
:::
:::

:::step{type=task task=alerts title="Your turn: run the rules" file="20-closures/src/lib.rs" line="24-28"}
Finish `alerts(readings, rules)`. `rules` is a list of pairs: a name, and a boxed closure that takes a `&Reading` and says
true or false. Try every rule on every reading, and return one line for each rule that is true.

Take these two readings and these two rules:

- T07 makes 2,100 kW at 12.4 m/s; T12 makes 140 kW at 7.5 m/s.
- `low power` is true below 200 kW; `windy` is true above 7 m/s.

Then `alerts` returns, in this order:

```text
T07: windy
T12: low power
T12: windy
```

So all lines for one reading come together, before those of the next reading. Within one reading, they come in the order
of the rules. Think about which loop stands outside and which inside.

```bash run
cd /workspace/20-closures && cargo run -q
```

You should see four alerts, the first of them `T12: low power`.

The usual slip, tried on this lab's machine: the loops the other way round. The lines are the same, but sorted by rule and
not by turbine, and the check says so.

Press **Check**.
:::

:::step{type=try title="Four alerts, and two false alarms"}
```bash run
cd /workspace/20-closures && cargo run -q
```

```text
T07 at 12.4 m/s and 2100 kW is low: false
T12 at 7.5 m/s and 140 kW is low: true
T19 at 26 m/s and 0 kW is low: true
T31 at 2 m/s and 0 kW is low: false
T12: low power
T19: low power
T19: storm stop
T19: idle in good wind
by power: ["T07", "T12", "T19", "T31"]
2 running, 4 checks
```

Three rules: one made by `below(200.0)`, one capturing `storm_limit` with `move`, one capturing nothing. T12, making
140 kW in 7.5 m/s, is a real "low power" alert.

Now read T19's three alerts. T19 is at 26 m/s: it **stopped for the storm**, exactly as it should. "Low power" and
"idle in good wind" are both false alarms: each rule checked its own condition and knew nothing about storms. Rules that
are values are easy to add, and just as easy to get wrong together. The fix is in the rules (`wind_ms < 25.0` in both),
and a test with a storm reading (chapter 22) would have caught it.

The last line used an `FnMut` closure that counts every check it is asked to make: 4 checks, 2 turbines running.
:::

:::step{type=predict title="Guess first"}
:::question
`let rule = below(200.0);` The function has ended, and its `limit_kw` is long gone. Does `rule(&r)` still work?
:::
- [ ] No: the limit was dropped when the function ended
- [ ] Only the first time: after that, the limit is used up
- [x] Yes: `move` gave the closure its own copy of the limit
:::explain
Without `move` the compiler would refuse to build it (E0373), so it can never fail at run time.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why does a list of different rules need `Box<dyn Fn(...)>`?
:::
- [ ] A `Vec` can hold numbers, texts and structs, but no functions
- [x] Every closure has its own type, and a `Vec` holds only one
- [ ] A boxed closure can be called faster than a plain one
:::explain
The box gives all of them one common type. Rules that all come from one function, like `below(200.0)` and `below(100.0)`,
share a type already. A `Vec` takes them without a box.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
A closure adds 1 to a counter that it captured. Which trait describes what it does?
:::
- [x] `FnMut`: it changes a capture
- [ ] `Fn`: it can be called any number of times
- [ ] `FnOnce`: the counter is used up after one call
:::explain
Changing a capture needs `FnMut`; only reading is `Fn`. That is also why the variable that holds such a closure must be
`mut`.
:::
:::

:::step{type=deep-dive title="Go deeper: closures in practice"}
**Taking closures.** `fn apply(f: impl Fn(f64) -> f64)` is the simple way; a generic `F: Fn(f64) -> f64` is the same, as
with every trait (chapter 18); `&dyn Fn(f64) -> f64` avoids a copy of the function per closure type.

**Closures in the standard library.** `sort_by_key`, `retain`, `map`, `filter`, `unwrap_or_else` all take closures;
chapter 21 chains them.

**Capturing less.** In Rust 2021 and later, a closure captures only the fields it uses (`r.power_kw`), not the whole
variable.
:::

:::step{type=recap}
You can now:

- write closures, and know what they capture;
- return a closure with `move` and `impl Fn`, and read E0373;
- tell `Fn`, `FnMut` and `FnOnce` apart;
- keep different closures together with `Box<dyn Fn>`, and see how rules interact.

Next, chapter 21: iterators, and whether they cost anything.

:::photo{src="/lesson-images/rust/rs-20-notes.webp" alt="Handwritten notes about closures: |x| x + 1 is a closure; It can capture variables; move = own the captures; Fn, FnMut, FnOnce; Rules can clash: test them" ai="true"}
One page of notes for this chapter.
:::
:::

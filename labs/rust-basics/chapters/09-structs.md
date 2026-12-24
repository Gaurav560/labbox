:::step{type=story title="Four loose values, or one reading"}
So far Windwatch has passed a reading around as loose pieces: a turbine id here, a wind speed there, a power number in
a tuple whose fields are `.0`, `.1` and `.2`. That works until someone swaps two numbers and a wind speed of 2,100 m/s
goes through unnoticed.

A **struct** gives a group of values one name and names for each field: a `Reading` has a `turbine`, a `time`, a
`wind_ms` and a `power_kw`, and the compiler knows which is which. Functions that belong to a reading become its
**methods**: `reading.underperforming()` reads like a question you would ask an engineer.

That question is the reason Windwatch exists. A turbine at 7.5 m/s should make about 312 kW, according to its **power
curve**, the maker's promise of how much power each wind speed gives. If it makes 140, a blade may be iced, dirty or
damaged, and someone should go and look.

:::mission
Build a Reading from a log line, then give it a method that says whether the turbine makes much less than its power
curve promises.
:::
:::

:::step{type=concept title="A struct, and a value of it" file="09-structs/src/lib.rs" line="6-13"}
```rust
#[derive(Debug, Clone, PartialEq)]
pub struct Reading {
    pub turbine: String,
    pub time: String,
    pub wind_ms: f64,
    pub power_kw: f64,
}

let r = Reading { turbine: "T07".to_string(), time: "10:10".to_string(), wind_ms: 12.4, power_kw: 2100.0 };
println!("{} makes {} kW", r.turbine, r.power_kw);
```

- Each field has a name and a type; `pub` lets code outside this file read it.
- A value is made by naming **every** field: Rust has no half-made structs.
- `"T07".to_string()` makes a `String` out of the borrowed text, because the field wants a text it can own.
- `#[derive(Debug, Clone, PartialEq)]` asks the compiler to write three abilities for you: print it with `{:?}`
  (`{:#?}` prints it across lines), `.clone()` it, and compare two with `==`.
- The struct owns its fields: its two `String`s are dropped when the reading is.
:::

:::step{type=concept title="impl: functions that belong to a type" file="09-structs/examples/crew.rs" line="2-28"}
Functions that belong to a type go into an `impl` block, short for "implementation". Here is a repair crew. Its data
comes as a line of text, `"North, 4"`: the name, and the number of people.

```rust
#[derive(Debug, Clone, PartialEq)]
struct Crew {
    name: String,
    people: u32,
}

impl Crew {
    fn from_line(line: &str) -> Crew {
        let parts: Vec<&str> = line.split(',').collect();
        Crew {
            name: parts[0].to_string(),
            people: parts[1].trim().parse().unwrap(),
        }
    }

    fn turbines_a_day(&self) -> u32 {
        self.people / 2 * 3
    }

    fn too_small_for(&self, turbines: u32) -> bool {
        self.people > 0 && turbines > self.turbines_a_day()
    }
}
```

There are two kinds of functions in it.

**An associated function has no `self`.** `from_line` builds a new `Crew`. You call it on the type, with two colons:
`Crew::from_line("North, 4")`, just like `String::from`. Inside it, `split(',')` cuts the line at its commas and
`collect()` gathers the pieces into a vector, so `parts[0]` is the first piece. The two fields then need two different
things: `name` must own its text, so `.to_string()`; `people` is a number, so `.trim().parse().unwrap()`, as in chapter
2. `parse()` knows which number type to make, because the field says `u32`.

**A method starts with `&self`.** `&self` is the crew it is called on, borrowed. You call it on a value, with a dot:
`north.turbines_a_day()`. Inside, the fields are `self.people` and `self.name`, and one method can call another through
`self`, as `too_small_for` does. (`&mut self` borrows the value to change it; plain `self` takes it.)

`&&` means "and": the result is true only when both sides are true. `self.people > 0 && ...` makes sure that a crew with
nobody in it is not called "too small": there is nobody to judge.

```bash run
cd /workspace/09-structs && cargo run -q --example crew
```

```text
Crew { name: "North", people: 4 }
North checks 6 turbines a day
too small for 10 turbines? true
too small for 5 turbines? false
```
:::

:::step{type=task task=from_line title="Your turn: a Reading from a log line" file="09-structs/src/lib.rs" line="15-22"}
Finish `Reading::from_line(line)`. It gets one line of the log and returns a `Reading` with all four fields filled in.

| The line | turbine | time | wind_ms | power_kw |
|---|---|---|---|---|
| `T07,2026-11-24 10:10,12.4,2100` | `T07` | `2026-11-24 10:10` | 12.4 | 2100.0 |
| `T31,2026-11-24 10:10, 25.6 , 0` | `T31` | `2026-11-24 10:10` | 25.6 | 0.0 |

The first line of the function is written already: `parts` holds the pieces between the commas, as `&str`. Your part is
the `Reading` itself. Look at the types of its fields, at the top of the file, to see what each piece has to become.

Look at the second row, too. Some turbines put spaces around their numbers, and `parse()` cannot read a space. Without
cleaning, the program stops there with `ParseFloatError { kind: Invalid }`.

```bash run
cd /workspace/09-structs && cargo run -q
```

You should see your first reading, printed field by field. Then the program stops at the `todo!` of the next task.

Press **Check**.
:::

:::step{type=history title="Records, and data with its own functions"}
:::before{title="Parallel lists"}
Early programs kept related values in separate lists, one for names, one for amounts, and matched them up by
position. Insert one value in the wrong place and every later record was wrong.
:::

**COBOL** (**1959**), designed by a committee that built on Grace Hopper's FLOW-MATIC, grouped fields into **records**,
the way a business form groups them. C got its `struct` by early **1973**, just before the Unix kernel was rewritten in
C. **Simula 67** attached functions to records, which became the classes of object-oriented languages. Rust keeps the
data (`struct`) and the behaviour (`impl`) side by side, without class inheritance: shared behaviour comes from traits
(chapter 18).

:::solved
**One value, named parts.** The compiler checks every field's name and type, and methods sit next to the data they
work on.
:::

:::timeline
- **1959** COBOL records.
- **1967** Simula 67: records with functions.
- **1973** C structs.
- **2015** Rust: struct plus impl, no inheritance.
:::

Grace Hopper, whose FLOW-MATIC language of the 1950s showed that programs could describe business data in plain words. COBOL's records, the ancestors of structs, grew from it.

:::photo{src="/lesson-images/rust/hopper.webp" alt="Grace Hopper in her US Navy uniform and cap, wearing glasses, in front of a United States flag" credit="James S. Davis, US Navy" license="Public domain" source="https://commons.wikimedia.org/wiki/File:Commodore_Grace_M._Hopper,_USN_(covered).jpg"}
Commodore Grace M. Hopper, 1984.
:::
:::

:::step{type=concept title="The power curve" file="09-structs/src/lib.rs" line="24-33"}
`expected_kw` is already written. It is the turbine's **power curve**, simplified: nothing below 3 m/s or from 25 m/s,
full power (2,500 kW) from 12 m/s, and in between it grows with the **cube** of the wind:

| Wind | Expected power |
|---|---|
| 3 m/s | 0 kW |
| 7.5 m/s | 2,500 × (4.5 / 9)³ = 312.5 kW |
| 12 m/s and up | 2,500 kW |

The cube is real physics: the power the wind carries through the blades (the energy it brings each second) grows with
the cube of its speed, so twice the wind carries eight times the power. Real turbines catch only part of that (no
turbine can catch more than about 59%, a limit worked out by Albert Betz in 1919), but the shape of the curve holds.
In the code, `.powi(3)` raises a number to the power 3, and `||` means "or": true when at least one side is true.
:::

:::step{type=task task=underperforming title="Your turn: is this turbine underperforming?" file="09-structs/src/lib.rs" line="35-40"}
Finish the method `underperforming(&self)`. It returns `true` when the turbine makes **less than 80 percent** of what its
power curve expects at this wind speed, and `false` otherwise.

| Wind | Power | Expected | Return | Why |
|---|---|---|---|---|
| 7.5 m/s | 140 kW | 312.5 kW | `true` | far too little |
| 7.5 m/s | 305 kW | 312.5 kW | `false` | close to the curve |
| 7.5 m/s | 250 kW | 312.5 kW | `false` | exactly 80 percent is still fine |
| 2 m/s | -5 kW | 0 kW | `false` | nothing is expected in a calm |

The last row is real: a turbine that stands still takes a little power from the grid for its own electronics, so its
meter can show a number below zero. Only judge a turbine when something is expected of it.

`expected_kw`, just above, tells you what is expected. Call it on the same reading, the way `too_small_for` called
`turbines_a_day`.

```bash run
cd /workspace/09-structs && cargo run -q
```

One of the four turbines should be marked "check this turbine". Press **Check**.
:::

:::step{type=try title="Two turbines, the same wind, half the power"}
```bash run
cd /workspace/09-structs && cargo run -q
```

```text
Reading {
    turbine: "T07",
    time: "2026-11-24 10:10",
    wind_ms: 12.4,
    power_kw: 2100.0,
}
T07 at 12.4 m/s:   2100 kW of   2500 expected
T12 at  7.5 m/s:    140 kW of    312 expected  <- check this turbine
T19 at  7.5 m/s:    305 kW of    312 expected
T31 at 25.6 m/s:      0 kW of      0 expected
```

`{:#?}` printed the whole Reading, field by field, thanks to `derive(Debug)`.

T12 and T19 feel the same wind, 7.5 m/s. T19 makes 305 kW, close to its curve. T12 makes **140**, less than half of
what it should: Windwatch flags it. T07 at 2,100 of 2,500 is fine (84%, above the 80% line). T31 makes nothing, but
nothing is expected in a storm.

Is the test for "something is expected" really needed? For 0 kW of 0 expected it changes nothing: 0 is not less than 80
percent of 0. It matters for the idle turbine whose meter shows -5 kW. -5 is less than 0, so without the test Windwatch
would send a crew to a healthy turbine on every calm night.
:::

:::step{type=predict title="Guess first"}
:::question
`let r = Reading { turbine: "T07".to_string(), wind_ms: 12.4, power_kw: 2100.0 };` There is no `time`. What happens?
:::
- [ ] `time` becomes an empty text
- [ ] `time` is null until somebody sets it
- [x] It does not compile: a field is missing
:::explain
Rust has no half-built values and no null. Every field always has a real value.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
What is the difference between `Reading::from_line(...)` and `r.expected_kw()`?
:::
- [x] The first makes a new reading; the second asks a question of the reading `r`
- [ ] The first can be called only once, the second as often as you like
- [ ] There is none: `::` and `.` are two ways to write the same call
:::explain
`from_line` has no `self`: it is an associated function, here a constructor. `expected_kw` starts with `&self`: it is a
method and borrows `r`.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why do the struct's text fields use `String`, not `&str`?
:::
- [ ] Only a `String` can be compared with `==`
- [x] The reading may live longer than the line it came from
- [ ] A struct can never hold a reference
:::explain
With `String`, the reading owns its text. Structs can hold references too, but then they need lifetimes (chapter 19).
Owning is simpler.
:::
:::

:::step{type=deep-dive title="Go deeper: structs in practice"}
**Tuple structs.** `struct Kw(f64);` gives a plain number its own type, so a `Kw` can never be passed where an `Ms` (wind
speed) is expected: a cheap guard against swapped arguments.

**Shorthand.** When a variable has the name of the field, you write it once: `Reading { turbine, time, wind_ms,
power_kw }`. And `Reading { wind_ms: 13.0, ..old }` takes every field you did not name from another reading, `old`.

**Default.** `#[derive(Default)]` gives a value with every field zero or empty: `Reading::default()`.
:::

:::step{type=recap}
You can now:

- define a struct with named, typed fields, and make values of it;
- add associated functions and methods in an `impl` block, with `&self`;
- derive `Debug`, `Clone` and `PartialEq`;
- spot a turbine making far less than its power curve promises.

Next, chapter 10: enums, for values that can be one of several things, and Option, Rust's answer to null.

:::photo{src="/lesson-images/rust/rs-09-notes.webp" alt="Handwritten notes about structs and methods: struct = named fields; Every field, every time; impl Type with fn inside; &self = a method; Type::new() = no self" ai="true"}
One page of notes for this chapter.
:::
:::

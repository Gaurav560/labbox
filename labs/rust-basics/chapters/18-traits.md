:::step{type=story title="An anemometer and a power meter"}
Each turbine carries several sensors: an **anemometer** on top of the nacelle measures the wind, a **power meter** at
the base measures what the turbine makes. They are different devices with different data, but Windwatch wants to ask
every one of them the same questions: who are you, what do you read, in what unit?

Rust's answer is a **trait**: a named set of methods that many types can implement. `Sensor` says "a sensor has an id,
a value and a unit"; `Anemometer` and `PowerMeter` each say how. Code that only needs "some sensor" works with both,
and with every sensor added next year. Traits are also how the standard library gives your types abilities:
printing for people is the trait `Display`.

:::mission
Teach Reading to print itself for people with `Display`, then implement the `Sensor` trait for the power meter, so
one report can describe every kind of sensor.
:::
:::

:::step{type=concept title="Display: printing for people" file="18-traits/examples/shift.rs" line="2-23"}
You have printed your own types with `{:?}`. That uses the trait `Debug`, which you get with `derive` and which is meant
for programmers. Plain `{}` uses another trait, **`Display`**, and that one you write yourself. Only you know how your type
should read for people.

This example makes a person's shift printable:

```rust
use std::fmt;

struct Shift {
    name: String,
    from: u32,
    to: u32,
}

impl fmt::Display for Shift {
    fn fmt(&self, f: &mut fmt::Formatter) -> fmt::Result {
        write!(f, "{}, {:02}:00 to {:02}:00", self.name, self.from, self.to)
    }
}
```

- `impl fmt::Display for Shift` reads "here is how a `Shift` does what `Display` asks for". This is the form for every
  trait: `impl Trait for Type`.
- `Display` asks for one method, `fmt`. Its first line is always the same, so copy it as it is.
- `f` is the place where the text goes. `write!` works like `format!`, but writes into `f`. (`{:02}` means "at least two
  digits, filled up with zeros".)
- There is no semicolon after `write!(...)`: its answer, "writing worked" or an error, is the answer of `fmt`. That is what
  `fmt::Result` says.
- `use std::fmt;` at the top brings in the module with all these names.

```rust
let early = Shift { name: "Asha".to_string(), from: 6, to: 14 };
println!("{early}");

let label = early.to_string();
println!("as a String it has {} characters", label.len());
```

```bash run
cd /workspace/18-traits && cargo run -q --example shift
```

```text
Asha, 06:00 to 14:00
as a String it has 20 characters
```

The second line shows a gift: every type with `Display` also gets the method `.to_string()`.
:::

:::step{type=example title="Without Display" file="18-traits/examples/no_display.rs" line="2-13"}
This program is broken on purpose. It has the same `Shift`, with `Debug` but without `Display`, and prints it with both:

```bash run
cd /workspace/18-traits && cargo run -q --example no_display
```

```text
error[E0277]: `Shift` doesn't implement `std::fmt::Display`
  --> 18-traits/examples/no_display.rs:12:15
   |
12 |     println!("{early}");
   |               ^^^^^^^ `Shift` cannot be formatted with the default formatter
   |
help: the trait `std::fmt::Display` is not implemented for `Shift`
  --> 18-traits/examples/no_display.rs:3:1
   |
 3 | struct Shift {
   | ^^^^^^^^^^^^
   = note: in format strings you may be able to use `{:?}` (or `{:#?}` for pretty-print) instead

For more information about this error, try `rustc --explain E0277`.
error: could not compile `ch18-traits` (example "no_display") due to 1 previous error
```

Line 11, with `{early:?}`, is fine. Line 12 is not, and the note offers the way out: use `{:?}`, or write a `Display`.
:::

:::step{type=task task=impl_display title="Your turn: Reading for people" file="18-traits/src/lib.rs" line="1-16"}
Make `Reading` printable with `{}`:

| The reading | Printed |
|---|---|
| `Reading::new("T07", 12.43, 2100.0)` | `T07: 12.4 m/s, 2100 kW` |
| `Reading::new("T31", 3.06, 2499.6)` | `T31: 3.1 m/s, 2500 kW` |

The wind has one decimal, the power has none, both rounded (chapter 3 has the signs for that). `Reading` has no such block
yet, so you write the whole of it, where the TODO stands. `std::fmt` is not brought in yet either: do that at the top of
the file, as the example does.

This chapter has no `main.rs`. Its programs are examples, and this one prints a single reading:

```bash run
cd /workspace/18-traits && cargo run -q --example reading
```

Before your change it does not compile, with the error you have just read. After it, it prints `T07: 12.4 m/s, 2100 kW`.

The usual slip, tried on this lab's machine: a semicolon at the end of the `write!` line. The compiler says that it
"expected `Result<(), Error>`, found `()`", and its help line is exact: "remove this semicolon to return this value".

Press **Check**.
:::

:::step{type=concept title="A trait of your own" file="18-traits/examples/service.rs" line="2-47"}
A trait is a list of methods. Here is one for everything on the wind farm that needs a regular check-up:

```rust
trait Service {
    fn name(&self) -> String;       // required: every type must say how
    fn days(&self) -> u32;

    fn plan(&self) -> String {      // a default: every type gets it, and may replace it
        format!("{}: every {} days", self.name(), self.days())
    }
}
```

The first two methods end with a semicolon and have no body. They are **required**: each type writes its own. `plan` has a
body. It is a **default method**, and it uses the required ones, whatever the type.

Two very different types take part, each in its own block:

```rust
struct Turbine {
    id: String,
}

struct Boat {
    seats: u32,
}

impl Service for Turbine {
    fn name(&self) -> String {
        format!("turbine {}", self.id)
    }
    fn days(&self) -> u32 {
        180
    }
}

impl Service for Boat {
    fn name(&self) -> String {
        format!("boat with {} seats", self.seats)
    }
    fn days(&self) -> u32 {
        30
    }
    fn plan(&self) -> String {
        format!("{}: every {} days, and after every storm", self.name(), self.days())
    }
}
```

`Turbine` takes the default `plan`. `Boat` replaces it with its own.

```rust
let list: Vec<Box<dyn Service>> = vec![Box::new(Turbine { id: "T07".to_string() }), Box::new(Boat { seats: 12 })];
for item in &list {
    println!("{}", item.plan());
}
```

```bash run
cd /workspace/18-traits && cargo run -q --example service
```

```text
turbine T07: every 180 days
boat with 12 seats: every 30 days, and after every storm
```

What is `Vec<Box<dyn Service>>`? A `Vec` holds values of **one** type, and here are a turbine and a boat. `dyn Service`
means "some type that has the trait `Service`, decided when the program runs". Such values can have different sizes, so each
one is put on the heap with `Box::new(...)`, and the vector holds the boxes (chapter 24 is about them).

So there are two ways to say "any type with this trait":

| Write | Means | Cost |
|---|---|---|
| `fn show<S: Service>(s: &S)` | a generic: one copy per type (chapter 17) | none at run time |
| `&dyn Service`, `Box<dyn Service>` | a **trait object**: any of the types, chosen at run time | one pointer look-up per call |

Windwatch's `report` uses the second way, because one turbine has several kinds of sensors in one list:

:::diagram{name="rs-trait-object"}
Each Box<dyn Sensor> holds the data and a pointer to its type's methods; describe() finds the right id() at run time.
:::
:::

:::step{type=history title="Interfaces and type classes"}
:::before{title="One family tree"}
In classic object-oriented languages, sharing behaviour meant inheriting from a common base class. A type could have
only one family, and everything inherited along the tree came with it.
:::

**Java** (**1995**) added **interfaces**: a list of methods any class may promise, apart from its family tree. In
**1988** Philip Wadler and Stephen Blott designed **type classes** for Haskell: abilities like "can be compared" or "can
be shown" that a type gets by an implementation, and that generic functions can require. Rust's traits come from type
classes: there is no inheritance between structs at all, and every shared ability (`Display`, `Clone`, `Iterator`,
`Sensor`) is a trait.

:::solved
**Abilities, not ancestry.** A type can have any number of traits, added where they make sense, even to types from
other crates.
:::

:::timeline
- **1988** Type classes, for Haskell.
- **1995** Java interfaces.
- **2015** Rust traits, and no inheritance.
:::

Philip Wadler, who designed type classes for Haskell with Stephen Blott. Rust's traits come from them. (The lambda on his shirt is chapter 20's.)

:::photo{src="/lesson-images/rust/wadler.webp" alt="Philip Wadler, a man with curly grey hair and a beard, in a dark jacket and bow tie, his shirt printed with a lambda, standing at a lecture desk" credit="Clq" license="CC BY 3.0" source="https://commons.wikimedia.org/wiki/File%3AWadler2.JPG"}
Philip Wadler at the University of Edinburgh.
:::
:::

:::step{type=task task=impl_sensor title="Your turn: a power meter is a sensor" file="18-traits/src/lib.rs" line="18-61"}
The trait `Sensor` and one sensor, the `Anemometer`, are written. Read both in `lib.rs`. Then make `PowerMeter` a sensor
too. For a power meter on turbine T07 at 2,100 kW:

| Method | Answer |
|---|---|
| `id()` | `T07 power meter` |
| `value()` | 2100.0 |
| `unit()` | `kW` |
| `describe()` | `T07 power meter reads 2100.0 kW` |

You do not need to write all four. Look at the trait: which methods have no body there?

```bash run
cd /workspace/18-traits && cargo run -q --example sensors
```

This is the chapter's big example. It compiles only when both tasks are done, and then prints five lines, with
`T07 power meter reads 2100.0 kW` among them.

The usual slip, tried on this lab's machine: one method forgotten. The compiler says "not all trait items implemented,
missing: `unit`", and shows the line in the trait that asks for it.

Press **Check**.
:::

:::step{type=try title="Three sensors, one report"}
```bash run
cd /workspace/18-traits && cargo run -q --example sensors
```

```text
T07: 12.4 m/s, 2100 kW
Reading { turbine: "T07", wind_ms: 12.43, power_kw: 2100.0 }
T07 anemometer reads 12.4 m/s
T07 power meter reads 2100.0 kW
T12 anemometer reads 7.5 m/s
```

The first two lines are the same reading through two traits: `Display` for people (rounded, with units) and `Debug`
for programmers (every digit, every field name).

The report held two kinds of sensor in one `Vec<Box<dyn Sensor>>`, and called the same `describe` on each. Neither
`Anemometer` nor `PowerMeter` wrote `describe`: the trait's default built the sentence from their own `id`, `value` and
`unit`. Adding a thermometer next year is one new `impl Sensor`; `report` does not change.
:::

:::step{type=predict title="Guess first"}
:::question
A new sensor type implements `id` and `value`, but nobody wrote its `unit`. What happens?
:::
- [ ] `unit` gives an empty text until somebody writes it
- [ ] It compiles, and `describe` panics when it needs the unit
- [x] It does not compile: a required method is missing
:::explain
Required methods are a promise that the compiler checks. Only a method with a default body may be left out.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
When do you need `Box<dyn Sensor>` rather than a generic `S: Sensor`?
:::
- [x] When one list holds different types of sensors
- [ ] When the sensor is too big to be copied
- [ ] When the trait has a default method such as `describe`
:::explain
A generic picks one type per use; a trait object can be a different type for each item.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
What does implementing `Display` give you besides `{}`?
:::
- [ ] `{:?}` as well, because `Debug` is built on top of it
- [x] The method `.to_string()`
- [ ] The operator `==`, to compare two values
:::explain
The standard library implements `ToString` for every type that implements `Display`.
:::
:::

:::step{type=deep-dive title="Go deeper: traits in practice"}
**Derive.** `#[derive(Debug, Clone, PartialEq)]` writes trait implementations for you; `Display` is never derived, on
purpose.

**From and into.** `impl From<A> for B` says how to make a `B` out of an `A`. `String::from("T07")` is one you know. The
same line gives you the opposite call for free, `a.into()`, and `?` uses it to turn one error type into another
(chapter 16).

**Operator traits.** `impl Add for Kw` makes `a + b` work for your own type: operators are traits too.

**The orphan rule.** You can implement your trait for any type, or any trait for your type, but not someone else's
trait for someone else's type, so two crates can never clash.
:::

:::step{type=recap}
You can now:

- implement `Display` so your types print for people;
- define a trait with required and default methods, and implement it for several types;
- choose between generics (`S: Sensor`) and trait objects (`Box<dyn Sensor>`);
- explain why Rust shares behaviour through traits instead of inheritance.

Next, chapter 19: lifetimes, for functions and structs that return or keep references.

:::photo{src="/lesson-images/rust/rs-18-notes.webp" alt="Handwritten notes about traits: trait = shared abilities; impl Trait for Type; Default methods for free; Display: braces for people; Box<dyn Trait> = mixed types" ai="true"}
One page of notes for this chapter.
:::
:::

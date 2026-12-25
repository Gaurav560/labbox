:::step{type=story title="250 faults, plus 10, makes 4"}
At the end of chapter 2 Windwatch said one turbine was 2 MW, not 2.5, because it divided whole numbers. That was a
small lie. Here is a bigger one. A counter of faults that can hold numbers up to 255 is at 250, and ten more faults
arrive. While you develop, Rust stops the program. In the version built for speed, the counter quietly becomes **4**.

Every value in Rust has a **type** that says what it is and how much space it takes: a whole number of 8 bits, a
decimal number of 64 bits, a single character, true or false. The compiler knows every type before the program runs,
which is how it can refuse `40 * 2.5`, and why choosing the type is part of writing the program.

:::mission
Turn power and minutes into energy with the right number types, and build one reading's text from a tuple, a small
group of values.
:::
:::

:::step{type=concept title="Numbers come in sizes" file="03-types/examples/online.rs" line="2-11"}
| Type | Holds | Use it for |
|---|---|---|
| `u8` | 0 to 255 | small counts, bytes |
| `u16` | 0 to 65,535 | turbine numbers, port numbers |
| `u32` | 0 to about 4.3 billion | most counts: kW, minutes |
| `u64` | 0 to about 18 quintillion | very large counts, timestamps |
| `i32`, `i64` | negative and positive | temperatures, differences |
| `usize` | as wide as a memory address: 64 bits on this machine | positions in a list |
| `f64` | decimal numbers, about 15 digits | wind speed, energy |
| `bool` | `true` or `false` | is it running? |
| `char` | one character, like `'K'` or `'₹'` | single letters |

`u` is unsigned (never negative), `i` is signed, the number is the bits. Without a type, a whole number is `i32` and a
decimal number is `f64`.

Rust never converts between number types on its own. To mix them, convert with `as`. Which share of the turbines is
online, in percent? Both counts are whole numbers, and the answer has a fraction:

```rust
fn online_percent(online: u32, all: u32) -> f64 {
    online as f64 / all as f64 * 100.0
}
```

`online as f64` makes an `f64` out of a `u32`. Three details:

- `as` works before `*` and `/`, so each number is converted first, and then Rust divides decimal numbers.
- It says `100.0`, not `100`. An `f64` can only be multiplied by or divided by another `f64`.
- **When** you convert decides the answer. The example also tries it later, and not at all:

```bash run
cd /workspace/03-types && cargo run -q --example online
```

```text
converted first: 92.5 %
converted last:  92 %
never converted: 0 %
```

"Converted last" is `(online * 100 / all) as f64`. The division already happened in whole numbers, so the half was
gone before `as f64` came. "Never converted" is `online / all * 100`: in whole numbers 37 divided by 40 is 0.
:::

:::step{type=task task=energy_kwh title="Your turn: energy from power and time" file="03-types/src/lib.rs" line="3-8"}
Finish `energy_kwh(power_kw, minutes)`. A turbine makes a steady `power_kw` kilowatts for some `minutes`. Return the
energy in kilowatt-hours (kWh), with its fraction, as an `f64`.

Energy is power times time. One kilowatt for one hour is one kilowatt-hour. The time comes in minutes here, and an
hour has 60 of them.

| Power | Time | Energy |
|---|---|---|
| 2100 kW | 10 minutes | 350.0 kWh |
| 2500 kW | 1440 minutes (a day) | 60000.0 kWh |
| 40 kW | 20 minutes | 13.3333... kWh |
| 100000 kW (the whole farm) | 43200 minutes (30 days) | 72000000.0 kWh |

Both inputs are `u32`, so convert them, as the example did: each of them, before you multiply. (Multiplied as `u32`, the two
numbers of the last row would give 4,320,000,000, and a `u32` ends at 4,294,967,295.) Do not round the answer. Then run the
program. Its first two lines are the first two rows of the table. After them it stops at the `todo!` of the next task, which
is fine for now.

```bash run
cd /workspace/03-types && cargo run -q
```

The usual slip, tried on this lab's machine: doing the whole calculation in whole numbers and converting the result. It
compiles, and most answers even look right, but 40 kW for 20 minutes gave `13.0` instead of 13.3333... Check tries that
case.

Press **Check**.
:::

:::step{type=history title="Bits, bytes and an exploding rocket"}
:::before{title="Numbers that do not fit"}
Every number type has a largest value. Put a bigger number in, and most languages either wrap around silently or keep
going with a wrong value.
:::

On **4 June 1996** the first **Ariane 5** rocket veered off course 37 seconds after launch and was destroyed. Its
guidance software converted a 64-bit decimal number (the rocket's sideways speed, far larger than on Ariane 4) into a
16-bit whole number that could not hold it, and the conversion failed. In **2014** the video of "Gangnam Style" passed
2,147,483,647 views on YouTube, the largest number a 32-bit signed counter can hold, and YouTube moved its counters to
64 bits. Rust makes a **sum** that does not fit loud: in the normal build, the one that `cargo run` makes, it **stops the
program**. And the standard library lets you say what should happen instead: `checked_add` (returns `None` if it does not
fit), `saturating_add` (stops at the top) and `wrapping_add` (wraps, on purpose).

:::solved
**Overflow you can see.** While you develop, a sum that does not fit stops the program, so you find it before your users
do. And the code can say what should happen when a number does not fit.
:::

:::timeline
- **1996** Ariane 5: a number that did not fit.
- **2014** A view counter outgrows 32 bits.
- **2015** Rust 1.0: a sum that does not fit stops the program while you develop.
:::

An Ariane 5 on its launch pad in French Guiana. The type flew more than a hundred times after its first flight ended 37 seconds after launch, because of one number that did not fit.

:::photo{src="/lesson-images/rust/ariane.webp" alt="A tall white rocket with two side boosters standing on a launch pad, seen through mist above green trees" credit="Bill Ingalls, NASA" license="Public domain" source="https://commons.wikimedia.org/wiki/File:Ariane_5_on_Launch_Pad_with_James_Webb_Space_Telescope_(December_23,_2021).jpg"}
An Ariane 5 with the James Webb Space Telescope, December 2021.
:::
:::

:::step{type=concept title="Would Rust have saved the rocket?" file="03-types/examples/casts.rs" line="2-14"}
Not on its own. What went wrong there was not a sum. It was a **conversion** into a smaller type, and the conversion you
know is `as`. `as` never complains. When the number does not fit, you get another number, without a word:

```bash run
cd /workspace/03-types && cargo run -q --example casts
```

```text
70000 as i16 is 32767
260 as u8 is 4
-1 as u32 is 4294967295
u8::try_from(250) is Ok(250)
u8::try_from(260) is Err(TryFromIntError(PosOverflow))
```

The first three lines are three numbers that did not fit:

- **A decimal number** loses its fraction, and stops at the largest or smallest value of the new type. 70,000 is too much
  for 16 bits with a sign, so you get 32,767.
- **A whole number** keeps only the bits that the new type has room for. 260 becomes 4, the same 4 as in the story. And the
  bits of -1, read as a number without a sign, are the largest `u32`.

So use `as` on the way to a type that holds every value of the old one, such as `u32` to `f64` in your first task. On the
way to a smaller type, use the conversion that can say no: **`u8::try_from(number)`**. It gives `Ok` with the number when
it fits, and `Err` when it does not. That is the same kind of answer that `parse()` gave in chapter 2, so `.unwrap()` works
here too: it takes the number out, or stops the program. Chapter 15 shows how to go on without stopping.

One gap is left. There is no `try_from` for decimal numbers. Before `sideways as i16`, compare the number with the limits
yourself. They have names: `i16::MIN` and `i16::MAX`.

And the rocket? Its computer **did** notice that the number did not fit. But nobody had planned for it. The rule was that
the computer stops at any error, and this computer told the rocket where it was going. A language can tell you that a
number does not fit. What happens next is always your decision.
:::

:::step{type=concept title="Tuples, arrays, and text with a format" file="03-types/examples/shift.rs" line="2-10"}
A **tuple** groups a few values of different types. An **array** holds a fixed number of values of one type:

```rust
let shift: (u8, f64, char) = (4, 7.5, 'B');   // crew number, hours, section
let (crew, hours, section) = shift;           // take it apart into three names
let first = shift.0;                          // or reach in by position: 4

let winds: [f64; 3] = [12.4, 13.0, 11.8];     // three f64 values
let second = winds[1];                        // 13.0: counting starts at 0
```

The second line is the useful one. The round brackets on the left have the same shape as the tuple, so each part gets
its own name.

The type `[f64; 3]` says "three values of type `f64`". Many equal values are written in the same way: `[0.0; 24]` is an
array of 24 zeros, one for every hour of a day.

And `winds[3]`? There are three values, at the positions 0, 1 and 2. The compiler sees the mistake and refuses: "this
operation will panic at runtime". When the position is only known while the program runs, the program stops at that line:
"index out of bounds: the len is 3 but the index is 3". It never goes on with whatever stands in memory behind the array.

`format!` builds a text the way `println!` prints one, and gives it to you as a **`String`**, Rust's type for text you
own (chapter 8). Inside the curly brackets, a **format** can follow a colon:

| You write | You get | Meaning |
|---|---|---|
| `{crew:03}` | `004` | at least three digits, filled up with zeros |
| `{hours:.2}` | `7.50` | exactly two digits after the point, rounded |

Here are both ideas in one function, from `examples/shift.rs`:

```rust
fn shift_text(shift: (u8, f64, char)) -> String {
    let (crew, hours, section) = shift;
    format!("crew {crew:03}, {hours:.2} hours, section {section}")
}
```

```bash run
cd /workspace/03-types && cargo run -q --example shift
```

```text
crew 004, 7.50 hours, section B
crew 012, 6.46 hours, section A
```

The second shift was 6.458 hours long. The format rounded it.
:::

:::step{type=task task=describe title="Your turn: a reading as text" file="03-types/src/lib.rs" line="10-16"}
Finish `describe(reading)`. The reading is a tuple of three values: the turbine's number, the wind speed in m/s, and the
power in kW. Return one line of text in exactly this form:

| The tuple | The text |
|---|---|
| `(7, 12.43, 2100)` | `T07: 12.4 m/s, 2100 kW` |
| `(31, 24.96, 2500)` | `T31: 25.0 m/s, 2500 kW` |

So: a `T`, the turbine number with two digits, a colon and a space, the wind with one decimal, and the power as it is.

Give the three parts names first, then build the text with `format!`. The text is what the function returns, so there
is no semicolon after it.

```bash run
cd /workspace/03-types && cargo run -q
```

Now the program runs to its end, and you see three readings as text. Press **Check**.
:::

:::step{type=try title="Three readings, and a counter that overflows"}
```bash run
cd /workspace/03-types && cargo run -q
```

```text
2100 kW for 10 minutes: 350.0 kWh
2500 kW for a day: 60000.0 kWh
T07: 12.4 m/s, 2100 kW
T12: 3.0 m/s, 40 kW
T31: 25.0 m/s, 2500 kW
u8 holds 0 to 255, so 250 + 10 does not fit: None
is 25 m/s a storm? true
the farm's code letter: K
```

The energy is a decimal number now: 350.0 kWh. Look at the second reading. In `main.rs` you can see that the turbine
sent **3.05** m/s, and `.1` rounded it to **3.0**, not 3.1. A computer stores an `f64` in binary, and 3.05 has no exact
binary form. The nearest `f64` is 3.04999..., which rounds down. Decimal numbers are approximations, so never compare
two `f64` values with `==` after arithmetic, and never use them for money.

Now the faults counter from the story. It holds 250 in a `u8`, and then adds 10:

```bash run
cd /workspace/03-types && cargo run -q --example overflow
```

```text
thread 'main' (1217) panicked at 03-types/examples/overflow.rs:5:18:
attempt to add with overflow
note: run with `RUST_BACKTRACE=1` environment variable to display a backtrace
```

The same program, built for speed:

```bash run
cd /workspace/03-types && cargo run -q --release --example overflow
```

```text
faults: 4
```

A **debug** build (the normal `cargo run`) checks every sum and stops at the overflow, with the file and line. A
**release** build (`--release`, optimised, what you give to users) skips the check for speed and wraps around:
250 + 10 = 260, minus 256, is 4. Test in debug, and use `checked_add` where a number might not fit.

:::diagram{name="rs-overflow"}
A u8 has eight bits: 250 + 10 needs a ninth, so a debug build stops and a release build keeps the low eight bits.
:::
:::

:::step{type=predict title="Guess first"}
:::question
`let total: u32 = 7 / 2;` What is `total`?
:::
- [ ] 3.5, because 7 divided by 2 is three and a half
- [x] 3, because the rest is dropped
- [ ] 4, because Rust rounds to the nearest whole number
:::explain
Two whole numbers give a whole number. `7.0 / 2.0` is 3.5, and `7 % 2` gives the rest, 1.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Which type fits a wind speed of 12.43 m/s?
:::
- [x] `f64`
- [ ] `u32`
- [ ] `char`
:::explain
Whole-number types cannot hold fractions; `f64` holds about 15 significant digits.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why did 3.05 become 3.0 with `{:.1}`?
:::
- [ ] Rust always rounds down, never up
- [ ] `.1` cuts off everything after the first digit
- [x] The number stored for it is 3.04999..., just below 3.05
:::explain
Most decimal fractions have no exact binary form. That is true in every language that uses `f64`.
:::
:::

:::step{type=deep-dive title="Go deeper: types in practice"}
**Type inference.** Rust works out most types itself (`let x = 2.5;` is `f64`); you write types where they matter,
like function signatures (the first line of a function, with its inputs and what it returns).

**Money.** Store money in the smallest unit as a whole number (paise in a `u64`), or use a decimal crate, never `f64`.

**Characters.** A `char` is four bytes and holds any Unicode character, `'₹'` included. Text (`String`) is chapter 8.
:::

:::step{type=recap}
You can now:

- choose an integer or float type, convert between them with `as`, and use `try_from` where a number might not fit;
- group values with tuples and arrays, and take a tuple apart;
- format numbers with padding and rounding;
- explain overflow in debug and release builds, and why decimal numbers are approximate.

Next, chapter 4: functions, and the semicolon that changes what a function returns.

:::photo{src="/lesson-images/rust/rs-03-notes.webp" alt="Handwritten notes about types: u8 u32 u64 / i32 / f64; Mix types? Convert with as; Tuple (a, b, c), array [x; n]; Debug: overflow stops; 3.05 is not exact in f64" ai="true"}
One page of notes for this chapter.
:::
:::

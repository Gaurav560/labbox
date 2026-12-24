:::step{type=story title="A gust is not a trend"}
At 10:30 turbine T07 jumps to 2,490 kW, and at 10:40 it drops to 1,650. Is it failing? Probably not: a gust came and
went. Engineers look at a **moving average** instead of single readings: the average of the last three readings,
then of the next three, sliding along the log. A gust becomes a small bump; a real drop stays a drop.

Windwatch also writes alerts for people: "T07, T12 and T31 need a visit". Getting the commas and the "and" right
for one, two or many turbines is a small puzzle every program that writes sentences has to solve.

Both are jobs for Rust's two workhorse types: `Vec<T>`, a list that can grow, and `String`, text that can grow. You have
used them since chapter 6; this chapter shows what they can do.

:::mission
Smooth a turbine's log with a moving average over sliding windows, then turn a list of turbine ids into a proper
sentence.
:::
:::

:::step{type=concept title="Vec: a list that grows" file="13-vec-and-string/examples/vectors.rs" line="2-22"}
A `Vec` keeps its numbers side by side on the heap, with room to spare. When it runs out of room, it moves to a block
about twice as big, which is why a `push` is fast on average. The most useful methods:

| Want | Write |
|---|---|
| a new one | `Vec::new()`, or `vec![1.0, 2.0]` |
| add at the end, take from the end | `v.push(x)`, `v.pop()` (an `Option`: the vector may be empty) |
| put in or take out at place `i` | `v.insert(i, x)`, `v.remove(i)` (the rest moves by one) |
| how many | `v.len()`, `v.is_empty()` |
| read one | `v[2]` (panics past the end), `v.get(2)` (an `Option`) |
| search | `v.contains(&x)` |
| change each one | `for x in &mut v { *x += 1.0; }` |
| sort | `v.sort()`, but not for `f64`: see the next step |
| remove repeats next to each other | `v.dedup()` (sort first) |

This program uses them on the readings of a wind sensor:

```rust
let mut winds: Vec<f64> = vec![9.5, 12.0, 8.0];
winds.push(12.0);
println!("{} readings: {winds:?}", winds.len());

for wind in &mut winds {
    *wind += 0.5; // this sensor reads half a metre per second too low
}
println!("corrected: {winds:?}");

winds.sort_by(|a, b| a.total_cmp(b));
winds.dedup();
println!("sorted, repeats removed: {winds:?}");
println!("is 10.0 in it? {}", winds.contains(&10.0));
println!("place 1: {}, place 7: {:?}", winds[1], winds.get(7));

winds.insert(0, 3.5);
let last = winds.pop();
let first = winds.remove(0);
println!("took out {first} and {last:?}, left: {winds:?}");
```

```bash run
cd /workspace/13-vec-and-string && cargo run -q --example vectors
```

```text
4 readings: [9.5, 12.0, 8.0, 12.0]
corrected: [10.0, 12.5, 8.5, 12.5]
sorted, repeats removed: [8.5, 10.0, 12.5]
is 10.0 in it? true
place 1: 10, place 7: None
took out 3.5 and Some(12.5), left: [8.5, 10.0]
```

Places count from 0, so place 1 is the second reading. There is no place 7, and `get` says so with `None` instead of a
panic.
:::

:::step{type=concept title="Why decimals do not sort" file="13-vec-and-string/examples/sort_f64.rs" line="2-6"}
For whole numbers and texts, `v.sort()` is enough. For `f64` it does not even compile. This program is broken on purpose:

```bash run
cd /workspace/13-vec-and-string && cargo run -q --example sort_f64
```

```text
error[E0277]: the trait bound `f64: Ord` is not satisfied
 --> 13-vec-and-string/examples/sort_f64.rs:4:11
  |
4 |     winds.sort();
  |           ^^^^ the trait `Ord` is not implemented for `f64`
  |
  = help: the following other types implement trait `Ord`:
            i128
            i16
            i32
            i64
            i8
            isize
            u128
            u16
          and 4 others
note: required by a bound in `slice::<impl [T]>::sort`
 --> /rustc/20ddd01716a87c0fcf06ae4752d85a4abc15bcdf/library/alloc/src/slice.rs:131:4

For more information about this error, try `rustc --explain E0277`.
error: could not compile `ch13-vec-and-string` (example "sort_f64") due to 1 previous error
```

A **trait** is something a type can do, with a name (chapter 18 is about them). `Ord` is the trait "any two values can be
put in order", and `sort` needs it. `f64` does not have it, because of one special value: **NaN**, "not a number". It is
what you get from 0.0 / 0.0. NaN is neither smaller nor larger than any number, so where should it stand?

`total_cmp` settles it: it compares two `f64` and always has an answer. You hand it to `sort_by`:

```rust
let mut winds: Vec<f64> = vec![9.5, 12.0, 8.0];
winds.sort_by(|a, b| a.total_cmp(b));
```

- `|a, b| a.total_cmp(b)` is a **closure**, a small function written in place: "for two values `a` and `b`, compare them
  like this". Chapter 20 explains closures; until then, use this line as it is.
- The type `Vec<f64>` has to be known here. Without it, the compiler does not know which kind of decimal number you mean,
  and refuses to call `total_cmp`.
- With `total_cmp`, a NaN goes to one end of the list, but you cannot rely on which one. We sorted `[2, NaN, 1]` twice: the
  NaN from 0.0 / 0.0 came first, and the constant `f64::NAN` came last. If NaN can occur in your data, remove it before
  you sort.
:::

:::step{type=concept title="windows: a list, a few at a time" file="13-vec-and-string/examples/changes.rs" line="2-14"}
Some questions need neighbours. How much did the wind change from each reading to the next? For that you look at two
readings at a time, and then move on by one. `windows(2)` does this: it gives you every run of two readings in a row,
each as a small slice.

```rust
fn changes(winds: &[f64]) -> Vec<f64> {
    let mut changes = Vec::new();
    for pair in winds.windows(2) {
        changes.push(pair[1] - pair[0]);
    }
    changes
}

fn main() {
    println!("{:?}", changes(&[8.0, 9.5, 12.0, 10.0]));
    println!("{:?}", changes(&[8.0]));
}
```

```bash run
cd /workspace/13-vec-and-string && cargo run -q --example changes
```

```text
[1.5, 2.5, -2.0]
[]
```

- The function starts with an empty vector, and pushes one result for each window.
- Four readings have three neighbours: 8.0 and 9.5, then 9.5 and 12.0, then 12.0 and 10.0. The windows overlap.
- One reading has no neighbour. `windows(2)` then gives nothing, the loop does not run, and the vector stays empty.

There is a second method, `chunks(2)`. It cuts the list into groups that do **not** overlap: 8.0 and 9.5, then 12.0 and
10.0.

A moving average slides in the same way, three readings at a time. Here is T07's log:

:::diagram{name="rs-windows"}
windows(3) slides along the log one reading at a time; each window becomes one average.
:::
:::

:::step{type=task task=moving_average title="Your turn: a moving average" file="13-vec-and-string/src/lib.rs" line="3-8"}
Finish `moving_average(log, window)`. It returns one average for every run of `window` readings, in the order of the log.

| The log | `window` | Return |
|---|---|---|
| `[10.0, 20.0, 30.0, 40.0]` | 2 | `[15.0, 25.0, 35.0]` |
| `[2100.0, 2180.0, 2490.0]` | 3 | one average, about 2256.67 |
| `[1850.0]` | 3 | an empty vector |

`window` is always 1 or more. You need two things you have already written: the sliding loop of the last step, and inside
it the adding loop of chapter 7, for the readings of one window. `window` is a whole number of type `usize`, so turn it
into an `f64` before you divide (chapter 3).

```bash run
cd /workspace/13-vec-and-string && cargo run -q
```

The second line should be `average of 3: [2256.6666666666665, 2106.6666666666665, 2116.6666666666665, 2033.3333333333333]`.
Then the program stops at the next task's `todo!`.

The usual slip, tried on this lab's machine: the sum starts at zero once, before the outer loop, and then grows from
window to window. The averages come out as 2256.7, 4363.3, 6480 and 8513.3: they climb although the power does not. Every
window needs its own sum.

Press **Check**.
:::

:::step{type=history title="Arrays that grow"}
:::before{title="Fixed sizes"}
In early languages a list's size was fixed when the program was written. Programs guessed a maximum, wasted memory, or
crashed when the guess was wrong.
:::

Growable arrays appeared in **Lisp** and **Smalltalk**, and became everyday tools with C++'s **std::vector** (part of
the Standard Template Library, accepted into C++ in **1994**) and Java's `ArrayList` (**1998**). The trick behind all
of them is the same: keep spare room, and when it runs out, move to a much bigger block (Java's is half as big again,
Rust's twice as big). Rust's `Vec` adds what the others could not: the borrow checker makes sure nobody holds a reference
into the old block when the vector moves (chapter 7).

:::solved
**Lists of any length**, fast to add to, and safe to grow while other code looks at them, because it cannot.
:::

:::timeline
- **1994** std::vector in C++.
- **1998** ArrayList in Java.
- **2015** Rust's Vec: growth checked by the borrow checker.
:::

Alexander Stepanov, who designed C++'s Standard Template Library, where std::vector comes from.

:::photo{src="/lesson-images/rust/stepanov.webp" alt="Alexander Stepanov, a man with glasses resting his chin on his hand, in front of shelves" credit="Paul R. McJones" license="CC BY-SA 3.0" source="https://commons.wikimedia.org/wiki/File%3AAlexander_Stepanov.jpg"}
Alexander Stepanov at Adobe Systems.
:::
:::

:::step{type=concept title="Building a String" file="13-vec-and-string/examples/route.rs" line="2-17"}
A `String` can grow, so you can build a text piece by piece:

| Want | Write |
|---|---|
| start empty | `String::new()` |
| add a text at the end | `text.push_str("T07");` or `text += "T07";` |
| add something with values in it | `text += &format!("{i} {id}");` |

This function writes a crew's route, the stops in order with a `>` **between** them:

```rust
fn route(stops: &[&str]) -> String {
    let mut text = String::new();
    for (i, stop) in stops.iter().enumerate() {
        if i > 0 {
            text.push_str(" > ");
        }
        text += &format!("{} {stop}", i + 1);
    }
    text
}
```

- `stops.iter()` walks through the list, and `.enumerate()` adds the position to each item. So the loop gets two values:
  `i`, which is 0, 1, 2, and `stop`.
- "Between" means: before every stop but the first. That is what `if i > 0` says.
- `+=` wants a `&str`. `format!` makes a new `String`, so it gets a `&` in front (chapter 8).

```bash run
cd /workspace/13-vec-and-string && cargo run -q --example route
```

```text
1 T07 > 2 T12 > 3 T31
1 T40
```

The next task also uses **slice patterns** (chapter 11) to tell short lists from long ones:

| Pattern | Fits |
|---|---|
| `[]` | the empty list |
| `[only]` | a list of exactly one, and names it |
| `[rest @ .., last]` | a list of one or more: the last item is `last`, and everything before it is the slice `rest` |

For the list `["T07", "T12", "T31"]`, the third pattern gives `rest` = `["T07", "T12"]` and `last` = `"T31"`.
:::

:::step{type=task task=as_sentence title="Your turn: ids as a sentence" file="13-vec-and-string/src/lib.rs" line="10-21"}
Finish `as_sentence(ids)`. It turns a list of turbine ids into words, as a person would write them:

| The list | The sentence |
|---|---|
| `[]` | `no turbines` |
| `["T07"]` | `T07` |
| `["T07", "T12"]` | `T07 and T12` |
| `["T07", "T12", "T31"]` | `T07, T12 and T31` |
| `["T07", "T12", "T31", "T40"]` | `T07, T12, T31 and T40` |

The arms for no turbine and for one are written. The third arm gets every longer list, already split into `rest` and
`last`. Build the text there and give it back.

```bash run
cd /workspace/13-vec-and-string && cargo run -q
```

Look for `underperforming: T07, T12 and T31`.

The usual slip, tried on this lab's machine: a comma before **every** id. The line then reads
`underperforming: , T07, T12 and T31`. A comma goes between two ids, so the first one gets none.

Press **Check**.
:::

:::step{type=try title="A gust, smoothed"}
```bash run
cd /workspace/13-vec-and-string && cargo run -q
```

```text
readings: [2100.0, 2180.0, 2490.0, 1650.0, 2210.0, 2240.0]
average of 3: [2256.6666666666665, 2106.6666666666665, 2116.6666666666665, 2033.3333333333333]
lowest 1650, highest 2490
underperforming: T07, T12 and T31
faulty: no turbines
Windwatch: T07 needs a visit (28 bytes, room for 44)
```

The raw readings swing by 840 kW between 10:30 and 10:40. The moving averages stay between 2,033 and 2,257: the gust
and the drop cancel out, and nobody gets called out. Six readings with a window of three give **four** averages.

The averages print with every digit: `{:.0}` would round them for people. The ids were sorted and deduplicated
(`T07` appeared twice), then joined into a sentence; an empty list said "no turbines". The last line shows a `String`
keeping spare room: 28 bytes used, room for 44, so the next few pushes need no new memory. The exact spare room is the
standard library's choice and may change between Rust versions.
:::

:::step{type=predict title="Guess first"}
:::question
How many windows does `[1.0, 2.0, 3.0, 4.0, 5.0].windows(2)` give?
:::
- [ ] 5: one window starts at each reading
- [ ] 2: two pairs, and the last reading is left over
- [x] 4: each reading together with the next one
:::explain
They are [1, 2], [2, 3], [3, 4] and [4, 5]. A list of n items has n - w + 1 windows of size w, and none if it is shorter
than w. Two pairs is what `chunks(2)` gives, plus a third group with only the 5.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why does `sort()` not compile for a vector of `f64`?
:::
- [ ] `sort` works on whole numbers only, not on texts or decimals
- [x] `f64` has no complete order, because of NaN
- [ ] The vector has to be turned into a slice first, with `&v[..]`
:::explain
Rust makes you choose where NaN goes instead of guessing: use `sort_by` with `total_cmp`. Texts have a complete order, so
`sort()` works for them. This chapter's `main.rs` sorts turbine ids with it.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
What does `v.get(10)` return on a vector of 3 items?
:::
- [x] `None`
- [ ] Nothing: it panics with "index out of bounds"
- [ ] `Some(0.0)`, the value of an empty place
:::explain
`v[10]` panics; `v.get(10)` lets you handle the missing item.
:::
:::

:::step{type=deep-dive title="Go deeper: vectors and strings in practice"}
**Capacity.** `Vec::with_capacity(4320)` (a month of ten-minute readings) allocates once instead of growing.

**Removing.** `v.retain(|kw| *kw >= 0.0)` keeps only what passes a test, so `v.retain(|kw| !kw.is_nan())` throws out every
NaN; `v.swap_remove(i)` removes fast when order does not matter.

**Joining.** `ids.join(", ")` joins with one separator; `as_sentence` needed two.
:::

:::step{type=recap}
You can now:

- create, grow, sort and search a `Vec`, and sort `f64` with `total_cmp`;
- slide over a list with `windows` and average each window;
- build a `String` with `push_str`, `+=` and `format!`;
- turn a list into a sentence with slice patterns.

Next, chapter 14: maps and sets, to group readings by turbine.

:::photo{src="/lesson-images/rust/rs-13-notes.webp" alt="Handwritten notes about vectors and strings: Vec: push, len, get, sort; f64 sort: sort_by + total_cmp; windows(3) = runs of three; String: push_str, +=, format!; get(i) gives an Option" ai="true"}
One page of notes for this chapter.
:::
:::

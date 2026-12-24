:::step{type=story title="The same function, three times"}
Windwatch needs the highest power reading of a day (an `f64`), the highest fault code of a week (a `u16`), and the latest
hour in a shift plan (a `char`: the plan names the hours of a day with letters, `a`, `b`, `c` and so on). Written plainly, that
is three functions with the same body and different types: three copies to test and three places to fix the next bug.

**Generics** write it once. `largest<T>` works for any type `T`, and the **bounds** say what `T` must be able to do:
here, compare (`PartialOrd`) and copy (`Copy`). The compiler checks the body against the bounds once, then makes a
separate, fully optimised copy for each type you actually use. You pay nothing at run time for writing it once.

:::mission
Write one `largest` function for any comparable type, then give a generic `Series<T>` a `peak` method that reuses it.
:::
:::

:::step{type=concept title="A type parameter and its bounds" file="17-generics/examples/bounds.rs" line="2-18"}
Here are two small generic functions. Each needs a different ability from its items:

```rust
/// How many items are larger than the limit.
fn count_above<T: PartialOrd>(items: &[T], limit: T) -> usize {
    let mut count = 0;
    for item in items {
        if *item > limit {
            count += 1;
        }
    }
    count
}

/// The first and the last item of a list, or None when it is empty.
fn ends<T: Copy>(items: &[T]) -> Option<(T, T)> {
    let first = *items.first()?;
    let last = *items.last()?;
    Some((first, last))
}
```

- `<T: PartialOrd>` after the name reads "for any type T that can be compared". `T` is a **type parameter**: a name that
  stands for a type, and each call fills it in. `PartialOrd` is the **bound**: the ability that `T` must have. It is what
  `<` and `>` need.
- `<T: Copy>` reads "for any type T whose values can be copied" (chapter 6: numbers, letters, `true` and `false`).
- Two bounds are joined with a plus: `T: PartialOrd + Copy`.

Now read the first line of `ends` slowly, from the inside out. `items.first()` gives an `Option<&T>`: the first item,
borrowed, or `None` for an empty list. The `?` works on an `Option` too: for `None`, it returns `None` from the whole
function. What is left is a `&T`, and the star copies the item out of the reference. That is why `ends` needs `Copy`.

```bash run
cd /workspace/17-generics && cargo run -q --example bounds
```

```text
powers above 2000: 2
fault codes above 499: 1
names after M: 2
first and last code: Some((204, 87))
first and last hour: Some(('a', 'm'))
of an empty list: None
```

`count_above` worked for decimals, for whole numbers and for texts, which compare by the alphabet. `ends` worked for whole
numbers and for letters.
:::

:::step{type=example title="Leave the bound out" file="17-generics/examples/no_bound.rs" line="2-10"}
Inside a generic function, `T` can do exactly what its bounds promise, and nothing else. This program is broken on purpose.
It is `count_above` again, but with a plain `<T>`:

```bash run
cd /workspace/17-generics && cargo run -q --example no_bound
```

```text
error[E0369]: binary operation `>` cannot be applied to type `T`
 --> 17-generics/examples/no_bound.rs:5:18
  |
5 |         if *item > limit {
  |            ----- ^ ----- T
  |            |
  |            T
  |
help: consider restricting type parameter `T` with trait `PartialOrd`
  |
2 | fn count_above<T: std::cmp::PartialOrd>(items: &[T], limit: T) -> usize {
  |                 ++++++++++++++++++++++

For more information about this error, try `rustc --explain E0369`.
error: could not compile `ch17-generics` (example "no_bound") due to 1 previous error
```

`main` calls it with decimal numbers, and those can be compared. The compiler refuses all the same: the function promises
to work for **any** `T`, and some types cannot be compared. The help line shows which bound is missing, and where it goes.
:::

:::step{type=task task=largest title="Your turn: the largest of anything" file="17-generics/src/lib.rs" line="3-7"}
Finish `largest(items)`. It returns the largest item of a list, or `None` when the list is empty, for every type that can
be compared and copied.

| The list | Return |
|---|---|
| `[2100.0, 2490.0, 1650.0]` | `Some(2490.0)` |
| `[204, 512, 87]`, fault codes | `Some(512)` |
| `['a', 'q', 'm']`, hour letters | `Some('q')` |
| an empty list | `None` |

The idea is the one from chapter 10's `peak_power`: begin with the first item, go through the list, and keep the larger
one. There is no number to begin with, since `T` may be a letter. The bounds are written already, and they are enough: you
may compare items, and you may copy them.

```bash run
cd /workspace/17-generics && cargo run -q
```

The first four lines should show the answers of the table. Then the program stops at the next task's `todo!`.

The usual slip, tried on this lab's machine: beginning with the first item, but without the star. `best` is then a
reference, and every line that uses it complains. We got three errors, and the first one said "expected type parameter `T`,
found `&T`". All three have one cause: the line that makes `best`. Look at how `ends` gets its first item, repair that one
line, and the others are gone.

Press **Check**.
:::

:::step{type=history title="Templates, erasure, and copies made for you"}
:::before{title="One copy per type, by hand"}
Without generics, code was either copied for each type, or written for "any object" and checked only when it ran.
:::

**Ada** (**1983**) and C++ **templates** (**1990**) made generic code a language feature; C++ compiled a copy for each
type, fast but with famously long error messages. **Java** (**2004**) added generics by **erasure**: one compiled copy
for all types, with the types checked and then thrown away. **Go** added generics in **2022**. Rust checks a generic
function against its bounds **once**, so errors point at the generic code, and then makes a specialised copy per type
(**monomorphisation**), as fast as code written for that type by hand.

:::solved
**Write once, run at full speed for every type**, with errors that name the missing ability.
:::

:::timeline
- **1983** Ada generics.
- **1990** C++ templates.
- **2004** Java generics.
- **2022** Go generics.
:::
:::

:::step{type=concept title="Generic structs and impl blocks" file="17-generics/examples/latest.rs" line="2-34"}
Types can be generic too. This struct remembers the newest value of something, and does not care what it is:

```rust
struct Latest<T> {
    value: Option<T>,
    count: u32,
}

impl<T: Copy> Latest<T> {
    fn new() -> Latest<T> {
        Latest { value: None, count: 0 }
    }

    fn update(&mut self, value: T) {
        self.value = Some(value);
        self.count += 1;
    }

    /// The newest value, or another one when none has come yet.
    fn or(&self, other: T) -> T {
        self.value.unwrap_or(other)
    }
}
```

- `struct Latest<T>` has one type parameter, and its field `value` uses it.
- `impl<T: Copy> Latest<T>` reads "for every type T that can be copied, a `Latest<T>` has these methods". The bound stands
  once, on the `impl`, and holds for all the methods in it.
- A method works with its own fields through `self`, as in chapter 9. `or` does not do the work itself: it hands its field
  to a function that exists already.

```rust
let mut wind: Latest<f64> = Latest::new();
wind.update(12.4);
let mut hour: Latest<char> = Latest::new();
hour.update('q');
```

```bash run
cd /workspace/17-generics && cargo run -q --example latest
```

```text
wind before the first reading: 0
wind now: 12.9, after 2 readings
shift now: q
```

`Latest<f64>` and `Latest<char>` are two different types, made from one definition. `Vec<T>`, `Option<T>` and
`HashMap<K, V>` are generic types too, written in exactly this way.
:::

:::step{type=task task=series_peak title="Your turn: the peak of a series" file="17-generics/src/lib.rs" line="9-30"}
`Series<T>` holds a name and a list of values of any one type. Finish its method `peak`. It returns the largest value of the
series, or `None` when the series is empty.

| The series | `peak()` |
|---|---|
| `Series<u16>` with 204, 512, 87 | `Some(512)` |
| `Series<f64>` with 2100, 2180, 2490 | `Some(2490.0)` |
| a series without values | `None` |

You could write the loop again. But look at the file first: this work is done already, and a method can call it for its
own field. One line is enough.

```bash run
cd /workspace/17-generics && cargo run -q
```

The last two lines should be `T07 power, kW: peak Some(2490.0)` and `T19 faults: peak Some(512)`.

Press **Check**.
:::

:::step{type=try title="One function, three types"}
```bash run
cd /workspace/17-generics && cargo run -q
```

```text
highest power: Some(2490.0)
highest fault code: Some(512)
latest hour: Some('q')
nothing: None
T07 power, kW: peak Some(2490.0)
T19 faults: peak Some(512)
```

One `largest`, called on `f64`, `u16` and `char`. The empty list needed a hint, `largest::<f64>(&[])`, because an empty
list says nothing about its type: that `::<f64>` (the "turbofish") names `T` explicitly. The two series are
`Series<f64>` and `Series<u16>`, and `peak` worked for both.

Behind the scenes the compiler made three versions of `largest`, one per type, each as fast as a hand-written
function.

:::diagram{name="rs-monomorph"}
One generic function in the source; the compiler checks it once and makes one specialised copy per type used.
:::
:::

:::step{type=predict title="Guess first"}
:::question
Could you call `largest` on a `&[String]`?
:::
- [ ] Yes: texts can be compared, and that is all it needs
- [x] No: `String` can be compared, but it is not `Copy`
- [ ] No: two `String` values cannot be compared with `>`
:::explain
We tried it: `error[E0277]: the trait bound String: Copy is not satisfied`, with a note pointing at the bound in
`largest`. The bounds are a contract. A version returning `Option<&T>` would need only `PartialOrd`, and work for
`String` too.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
What does `T: PartialOrd + Copy` mean?
:::
- [ ] `T` is a number, because only numbers can be compared
- [ ] `T` is one type for comparing and another one for copying
- [x] `T` is any type that can be compared and copied
:::explain
Bounds list the abilities that the function's body needs. A `char` has both, and it is not a number.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Is a generic Rust function slower than one written for `f64`?
:::
- [x] No: each type gets its own copy, made at compile time
- [ ] Yes: it looks up the type of its items each time it is called
- [ ] Only in release builds, where all the copies are merged into one
:::explain
Each copy is optimised like code written by hand. The price is compile time and a slightly bigger program, not speed.
:::
:::

:::step{type=deep-dive title="Go deeper: generics in practice"}
**where clauses.** Long bounds read better after the signature: `fn f<T>(x: T) where T: PartialOrd + Copy`.

**Const generics.** `[f64; N]` with `const N: usize` lets a function work on arrays of any fixed length.

**When not to.** A generic used with one type is just harder to read; make code generic when the second type arrives.
:::

:::step{type=recap}
You can now:

- write a generic function with a type parameter and bounds;
- read E0369 and add the bound it asks for;
- define a generic struct and an `impl` block for it;
- explain monomorphisation: one source, a fast copy per type.

Next, chapter 18: traits, the abilities that bounds name.

:::photo{src="/lesson-images/rust/rs-17-notes.webp" alt="Handwritten notes about generics: fn f<T: Bound>(x: T); Bounds = what T can do; Checked once, copied per type; Series<T> is generic too; No run-time cost" ai="true"}
One page of notes for this chapter.
:::
:::

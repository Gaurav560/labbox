:::step{type=story title="Who to call, and who shares the crew"}
When T12's blade sensor trips at night, Windwatch calls the **shift engineer**. If nobody answers, the **site manager**.
If nobody answers there, the **turbine maker's hotline**. An escalation chain: each step is a person, plus the rest
of the chain. That is a value that contains a smaller copy of its own kind, and Rust's first answer is "that type has
infinite size".

Then the repair crews. The North crew looks after T12 and T19. Both turbines report faults to **the same** crew, so
both need to hold it, and both need to add jobs to its list. One owner per value (chapter 6) and "shared or mutable,
not both" (chapter 7) seem to forbid exactly that.

Both problems have the same kind of answer: **smart pointers**, small types from the standard library that own
data in a particular way. This chapter uses three: `Box`, `Rc` and `RefCell`.

A real repair crew at work: two technicians on ropes at a turbine's blade.

:::photo{src="/lesson-images/rust/turbine-crew.webp" alt="Two technicians hanging on ropes beside the blade of a large white wind turbine, seen from below against a pale sky" credit="U.S. Department of Energy" license="Public domain" source="https://commons.wikimedia.org/wiki/File%3AWind_turbine_maintenance_%2851689968067%29.jpg"}
Rope-access technicians checking a turbine blade.
:::

:::mission
Build an escalation chain with `Box`, then let two turbines share one crew with `Rc<RefCell<Crew>>` and add jobs
to it.
:::
:::

:::step{type=concept title="Box: a value on the heap" file="24-smart-pointers/examples/route.rs" line="2-29"}
Take a smaller problem first. A technician drives from turbine to turbine, and then back to the office. A route is a stop,
followed by the rest of the route, and the rest is a route again. Written down directly, it looks like this:

```rust
enum Route {
    End,
    Stop(u32, Route),
}
```

The file `examples/no_box.rs` holds exactly this. The compiler refuses it:

```bash run
cd /workspace/24-smart-pointers && cargo run -q --example no_box
```

```text
error[E0072]: recursive type `Route` has infinite size
 --> 24-smart-pointers/examples/no_box.rs:2:1
  |
2 | enum Route {
  | ^^^^^^^^^^
3 |     End,
4 |     Stop(u32, Route),
  |               ----- recursive without indirection
  |
help: insert some indirection (e.g., a `Box`, `Rc`, or `&`) to break the cycle
  |
4 |     Stop(u32, Box<Route>),
  |               ++++     +

For more information about this error, try `rustc --explain E0072`.
error: could not compile `ch24-smart-pointers` (example "no_box") due to 1 previous error
```

Rust must know the size of every type when it compiles. A `Route` with a `Route` inside, which has a `Route` inside, has no
end, so it has no size. ("Recursive" means: it contains itself.)

The help line names the way out. The **heap** (chapter 6) is the memory that a program asks for while it runs. `Box<T>` puts
a `T` there and keeps only its address, a **pointer**. A pointer always has the same size, whatever it points to. Now the
type has an end:

```rust
#[derive(Debug)]
enum Route {
    End,
    Stop(u32, Box<Route>),
}

/// The route that visits these turbines, in this order.
fn route(turbines: &[u32]) -> Route {
    match turbines {
        [] => Route::End,
        [first, rest @ ..] => Route::Stop(*first, Box::new(route(rest))),
    }
}
```

The function builds a route from a list of turbine numbers:

- A `match` can look into a slice. `[]` fits an empty list.
- `[first, rest @ ..]` fits a list with one item or more. `first` is the first item, and `rest` is a slice of everything
  after it. With one item, `rest` is empty.
- For the rest, `route` calls **itself**. Each call gets a list that is one shorter, so in the end the list is empty, and
  the first arm stops it.
- `Box::new(...)` puts the finished rest on the heap and gives back the box.

A second function in the file turns a route into words. It also calls itself for the rest: `in_words(next)`. The `next` it
gets is a box, and Rust lets you use it like the value inside.

```bash run
cd /workspace/24-smart-pointers && cargo run -q --example route
```

```text
Stop(7, Stop(12, Stop(31, End)))
T07, then T12, then T31, then back to the office
a Route takes 16 bytes, a Box 8
```

Look at the last line. However long the route is, one `Route` takes 16 bytes and the box in it 8, an address on a 64-bit
machine like this one. (`size_of::<Route>()` asks for the size of a type.)

A `Box` is the simplest smart pointer. It has one owner, like any value. When the box is dropped, the value on the heap is
dropped with it, and so is the rest of the route.
:::

:::step{type=task task=build_chain title="Your turn: build the chain" file="24-smart-pointers/src/lib.rs" line="6-32"}
Finish `chain(contacts)`. It turns a list of contacts into an `Escalation`, the enum at the top of the file. Its two
variants are `Call`, with one person, and `CallThen`, with a person and a box with the rest of the chain.

| `contacts` | Return |
|---|---|
| `["duty phone"]` | `Some` with `Call("duty phone")` |
| `["shift engineer", "site manager"]` | `Some` with `CallThen("shift engineer", ...)`, and in the box `Call("site manager")` |
| three contacts | the first two are each followed by the rest, the last one is a `Call` |
| `[]` | `None`: there is nobody to call |

It is the route again, with two differences. A route ended with `End`, but a chain ends with a **person**, so think about
which lists need an arm of their own. And `chain` gives an `Option`, while the box needs an `Escalation`. The `?` of
chapter 17 takes the value out of a `Some`.

```bash run
cd /workspace/24-smart-pointers && cargo run -q
```

The first two lines should be the chain of three people as nested values, and then `call in order: ["shift engineer", "site
manager", "turbine maker's hotline"]`. After a line about the owners of the crew, the program stops at the next task's
`todo!`.

The usual slips, tried on this lab's machine:

- **The arms in the wrong order.** A pattern for "the first and the rest" also fits a list with one contact, with an empty
  `rest`. When it stands first, your arm for one contact is never reached. The compiler warns "unreachable pattern", and
  every chain comes out as `None`.
- **The `Option` put into the box.** The compiler says "mismatched types", expected `Escalation`, found
  `Option<Escalation>`, and its help line shows the one character that is missing.
- **The same list again.** When `chain` calls itself with all of `contacts` and not with the rest, the list never gets
  shorter, and the calls never end. Each waiting call takes a piece of the stack (chapter 6), until the program stops: "thread
  'main' has overflowed its stack". The compiler had given a clue: "unused variable: `rest`".

Press **Check**.
:::

:::step{type=concept title="Rc and RefCell: shared, and changeable" file="24-smart-pointers/examples/store.rs" line="2-18"}
Now the crew that two turbines share. The small version: two vans take spare parts from **one** store. Here is all of
`examples/store.rs`:

```rust
use std::cell::RefCell;
use std::rc::Rc;

fn main() {
    let store = Rc::new(RefCell::new(vec!["fuse", "blade bolt"]));
    let van_a = Rc::clone(&store);
    let van_b = Rc::clone(&store);
    println!("owners: {}", Rc::strong_count(&store));

    van_a.borrow_mut().push("bearing"); // van A brings a part
    let taken = van_b.borrow_mut().remove(0); // van B takes the first one
    println!("van B took the {taken}");
    println!("in the store: {:?}", store.borrow());

    drop(van_b); // van B is sold
    println!("owners: {}, parts: {}", Rc::strong_count(&store), van_a.borrow().len());
}
```

```bash run
cd /workspace/24-smart-pointers && cargo run -q --example store
```

```text
owners: 3
van B took the fuse
in the store: ["blade bolt", "bearing"]
owners: 2, parts: 2
```

**`Rc<T>`** (reference counted) lets several owners hold one value. `Rc::clone(&store)` does not copy the store. It adds one
to a counter and gives back another pointer to the same store. Every owner that is dropped takes one off, and at zero the
store itself is dropped. `Rc::strong_count` reads the counter: `store`, `van_a` and `van_b` are three owners.

An `Rc` alone gives only shared access, like `&T`: everyone may look and nobody may change. **`RefCell<T>`** adds the
changing. It keeps chapter 7's rule, "many readers or one writer", but it checks the rule while the program runs:

- `.borrow()` lends the value for reading;
- `.borrow_mut()` lends it for changing;
- the loan ends when it is no longer used, here at the end of each line, and the `RefCell` keeps count.

Van A pushes a part and van B sees it, because there is only one store.

| Type | Owners | Change it? | Rules checked |
|---|---|---|---|
| `T` | one | if `mut` | when compiling |
| `Box<T>` | one, data on the heap | if `mut` | when compiling |
| `Rc<T>` | many | no | when compiling |
| `Rc<RefCell<T>>` | many | yes, with `.borrow_mut()` | **while running** |

:::diagram{name="rs-rc-refcell"}
Two turbines hold Rc pointers to one RefCell; each borrow_mut is counted, and the count drops when a turbine goes.
:::
:::

:::step{type=example title="The rule, broken while running" file="24-smart-pointers/examples/double_borrow.rs" line="2-9"}
What happens when somebody breaks the rule of the `RefCell`? This small program keeps a list borrowed for reading and asks
for a change at the same time:

```rust
use std::cell::RefCell;

fn main() {
    let parts = RefCell::new(vec!["fuse", "blade bolt"]);
    let list = parts.borrow(); // a shared borrow, still in use two lines further down
    parts.borrow_mut().push("bearing");
    println!("{list:?}");
}
```

It compiles without a word. Then it stops:

```bash run
cd /workspace/24-smart-pointers && cargo run -q --example double_borrow
```

```text
thread 'main' (12361) panicked at 24-smart-pointers/examples/double_borrow.rs:7:11:
RefCell already borrowed
note: run with `RUST_BACKTRACE=1` environment variable to display a backtrace
```

It is the mistake of chapter 7, found a moment later: not by the compiler, but by a panic with the exact line. That is the
price of `RefCell`. So keep each borrow short. In `store.rs` every one of them was over at the end of its line.
:::

:::step{type=history title="Who frees shared memory?"}
:::before{title="Count by hand, or collect garbage"}
In C, memory shared by several parts of a program is freed by whoever is "last", and working out who is last is the
programmer's job. Get it wrong and the memory is freed twice, or never.
:::

**Reference counting** goes back to George Collins (**1960**): keep a count of the pointers to each object, and free
it when the count reaches zero. CPython (the usual Python) counts the references to every object, with an extra
collector for the cycles counting cannot free; Swift and Objective-C count too, with the compiler adding the counting
code for you. C++ put it in a library type,
`shared_ptr` (Boost around **2000**, the C++ standard in **2011**), next to `unique_ptr`, the equivalent of `Box`.
Early Rust had a garbage-collected pointer built into the language, written `@T`; it was removed in **2014**, a year before Rust 1.0, and `Rc` and `RefCell` in the standard library took its place. You pay for counting only where you choose
`Rc`; everything else has one owner and no counter at all.

:::solved
**Sharing when you ask for it.** One owner by default, many owners with `Rc`, changes to shared data with `RefCell`,
each visible in the type.
:::

:::timeline
- **1960** Reference counting (Collins).
- **2011** shared_ptr and unique_ptr in C++.
- **2014** Rust removes @T; Rc and RefCell instead.
:::
:::

:::step{type=task task=shared_crew title="Your turn: report a fault to the shared crew" file="24-smart-pointers/src/lib.rs" line="34-53"}
Two turbines share the North crew. Read the two structs first: a `Crew` has a name and a list of `jobs`, and every `Turbine`
has an id and holds the crew as an `Rc<RefCell<Crew>>`, like a van and the store.

Finish `report_fault(&self, fault)`. It puts one line at the end of the crew's jobs: the turbine's id, a colon, a space, and
the fault.

| The call | The jobs of the crew afterwards |
|---|---|
| `t12.report_fault("blade inspection")` | `["T12: blade inspection"]` |
| then `t19.report_fault("yaw motor noise")` | `["T12: blade inspection", "T19: yaw motor noise"]` |

Notice `&self` in the first line: the turbine itself is only lent for reading. The change happens inside the `RefCell`, and
that is allowed.

```bash run
cd /workspace/24-smart-pointers && cargo run -q
```

Look for the line `North crew: ["T12: blade inspection", "T19: yaw motor noise"]`.

The usual slip, tried on this lab's machine: going straight from the turbine to the jobs. The compiler says
"no field `jobs` on type `Rc<RefCell<Crew>>`". The crew is inside two wrappers, and you have to ask the `RefCell` for it
first.

Press **Check**.
:::

:::step{type=try title="One chain, one crew, three owners" file="24-smart-pointers/src/main.rs" line="7-23"}
Run the whole program once more and read `main.rs` next to it:

```bash run
cd /workspace/24-smart-pointers && cargo run -q
```

```text
CallThen("shift engineer", CallThen("site manager", Call("turbine maker's hotline")))
call in order: ["shift engineer", "site manager", "turbine maker's hotline"]
owners of the North crew: 3
North crew: ["T12: blade inspection", "T19: yaw motor noise"]
owners after T19 is removed: 2
```

- The chain prints as nested values, three people deep. `people()` walked through it by calling itself, as `in_words` did.
- The North crew has **3** owners: the variable `north` in `main`, T12 and T19.
- Each turbine added a job through its own `Rc`, and both jobs are in the one list.
- `drop(t19)` takes T19 out of service. The count falls to 2, and the crew lives on while anyone still holds it.
:::

:::step{type=predict title="Guess first"}
:::question
`let t20 = Turbine { id: "T20".to_string(), crew: Rc::clone(&north) };` How many North crews exist now?
:::
- [x] One, and its counter went up by one
- [ ] Two: T20 has a crew of its own, with the same jobs
- [ ] None, until T20 reports its first fault
:::explain
`Rc::clone` copies only the pointer. That is why it is cheap, however long the list of jobs is.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why does `CallThen` hold a `Box<Escalation>` and not an `Escalation`?
:::
- [ ] With a box, the next person is found faster
- [ ] An enum may not hold a value of an enum
- [x] Without the box, the type would have no fixed size
:::explain
E0072 says exactly this: "recursive type has infinite size". A box is only an address, 8 bytes, whatever it points to.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
What does a `RefCell` do with the rule "many readers or one writer"?
:::
- [ ] It switches the rule off for the value inside
- [x] It checks the rule while the program runs, and stops the program when it is broken
- [ ] It lets several threads write at the same time
:::explain
The rule stays the same, only the moment of the check moves. `RefCell` works in one thread; for several threads, chapter 25
shows `Mutex`.
:::
:::

:::step{type=deep-dive title="Go deeper: smart pointers in practice"}
**Cycles.** Two `Rc`s pointing at each other never reach zero, so they are never freed. `Weak<T>` (from
`Rc::downgrade`) points without owning; a crew can hold `Weak` pointers back to its turbines.

**Reach for them last.** Most Rust code needs none of these: one owner and borrows cover it. `Rc<RefCell<T>>`
everywhere is usually a sign that the data wants a different shape, such as a `HashMap` of crews looked up by name.

**Two traits make a pointer smart.** `Deref` lets you use the pointer like the value behind it, which is why `rest.people()`
works on a `Box` directly. `Drop` holds the code that runs when an owner goes away: a `Box` gives its memory back, an `Rc`
takes one off its counter.
:::

:::step{type=recap}
You can now:

- put a value on the heap with `Box`, and build a type that contains itself;
- share one value between several owners with `Rc`, and read `Rc::strong_count`;
- change shared data with `RefCell` and `borrow_mut`, and read the panic when the rule is broken;
- choose the simplest owner that works.

Next, chapter 25: threads, and many turbines at once.

:::photo{src="/lesson-images/rust/rs-24-notes.webp" alt="Handwritten notes about smart pointers: Box = one owner, on the heap; Box makes recursive types work; Rc = many owners, counted; RefCell = borrow rules at run time; Rc of RefCell: shared and changeable" ai="true"}
One page of notes for this chapter.
:::
:::

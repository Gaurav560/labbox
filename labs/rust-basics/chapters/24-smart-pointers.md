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
Build an escalation chain with `Box`, let two turbines share one crew with `Rc<RefCell<Crew>>`, and then write two types of
your own: a board, and safety tags that nobody can forget to take off it.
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

- `.borrow()` lends the value for reading, and `.borrow_mut()` lends it for changing.
- Both give you a small value that stands for the loan, a **guard**. You use it like the store itself, and the `RefCell`
  counts its guards. That is how it knows who has the store just now.
- The loan ends when its guard is dropped. On the lines above, nobody gave the guard a name, so it is gone at the end of its
  line.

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
What happens when somebody breaks the rule of the `RefCell`? In this small program the guard gets a name, `list`. It is
printed, and after that line nobody uses it any more. Then a new part arrives:

```rust
use std::cell::RefCell;

fn main() {
    let parts = RefCell::new(vec!["fuse", "blade bolt"]);
    let list = parts.borrow(); // a loan for reading, with a name
    println!("{list:?}"); // after this line nobody uses `list` any more
    parts.borrow_mut().push("bearing");
}
```

It compiles without a word. Then it prints the list, and stops:

```bash run
cd /workspace/24-smart-pointers && cargo run -q --example double_borrow
```

```text
["fuse", "blade bolt"]

thread 'main' (21) panicked at 24-smart-pointers/examples/double_borrow.rs:8:11:
RefCell already borrowed
note: run with `RUST_BACKTRACE=1` environment variable to display a backtrace
```

Does that surprise you? With a plain reference, `let list = &parts;`, the same lines are fine. We tried it. The compiler sees
where a reference is used for the last time, and its loan ends there (chapter 7). A `RefCell` cannot see that. It only knows
whether the guard still exists, and **a guard with a name lives until the end of its block**, used or not.

So end each loan in time. There are three ways, and `examples/short_borrow.rs` uses all of them:

```rust
println!("{:?}", parts.borrow()); // 1. without a name, the loan is over at the end of the line
parts.borrow_mut().push("bearing");

{
    let list = parts.borrow();
    println!("{list:?}");
} // 2. in a block of its own, the loan is over here
parts.borrow_mut().push("fan belt");

let list = parts.borrow();
println!("{list:?}");
drop(list); // 3. or you give it back yourself
parts.borrow_mut().push("oil filter");

println!("{} parts", parts.borrow().len());
```

```bash run
cd /workspace/24-smart-pointers && cargo run -q --example short_borrow
```

```text
["fuse", "blade bolt"]
["fuse", "blade bolt", "bearing"]
["fuse", "blade bolt", "bearing", "fan belt"]
5 parts
```

The first way is the usual one. In `store.rs` no guard had a name, and every loan was over at the end of its line.

The panic is the mistake of chapter 7, found a moment later: not by the compiler, but by the running program, with the exact
line. That is the price of `RefCell`.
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

:::step{type=concept title="The last owner goes: Drop and Deref" file="24-smart-pointers/examples/last_owner.rs" line="2-38"}
"When the last owner goes, the value is dropped." You have read that several times now, and never seen it, because a crew goes
without a sound. So let us build a small smart pointer that speaks. It needs two traits:

```rust
/// Holds a value, lets you use it like the value itself, and says when it goes.
struct Tracked<T> {
    value: T,
}

impl<T> Deref for Tracked<T> {
    type Target = T;
    fn deref(&self) -> &T {
        &self.value
    }
}

impl<T> Drop for Tracked<T> {
    fn drop(&mut self) {
        println!("    (dropped)");
    }
}
```

- **`Deref`** says which value is behind the pointer. That is what you get with `*`, and Rust also goes there by itself when you
  write a dot. So a `Tracked` with a vector in it has a `.len()`, the vector's. (`type Target = T;` names the type behind the
  pointer. It is an associated type, like `Item` in chapter 21.)
- **`Drop`** has one method, for the last thing to do when a value goes. You never call it yourself. Rust does, at the end of the
  value's life.

`main` uses it twice, first without a name, and then in an `Rc` with two owners. (`new_store()` makes a `Tracked` with a vector
of two parts.)

```rust
println!("{} parts, without a name", new_store().len());
println!("the next line");

let store = Rc::new(new_store());
let van = Rc::clone(&store);
println!("{} parts, {} owners", store.len(), Rc::strong_count(&store));
drop(store);
println!("one owner is gone, one is left");
drop(van);
println!("the end of main");
```

```bash run
cd /workspace/24-smart-pointers && cargo run -q --example last_owner
```

```text
2 parts, without a name
    (dropped)
the next line
2 parts, 2 owners
one owner is gone, one is left
    (dropped)
the end of main
```

- The first store has no name, so it lives for one line. The guard of a `RefCell` goes in the same way.
- `drop(store)` takes one owner away, and nothing is printed: the van still has the store. When the van goes too, the store is
  dropped.
- `store.len()` went through two pointers, from the `Rc` to the `Tracked`, and from there to the vector.

All smart pointers are made like this: a small struct with these two traits. In its `drop`, a `Box` gives its memory back, an `Rc`
takes one off its counter, and the guard of a `RefCell` ends the loan. Even `String` has a `Deref`, to `str`. That is why you can
pass `&line` where a `&str` is wanted, when `line` is a `String` (chapter 8).
:::

:::step{type=task task=safety_tags title="Your turn: a tag that nobody can forget" file="24-smart-pointers/src/tags.rs" line="1-4"}
When somebody climbs a turbine, nobody may start it. For that a board hangs in the control room. Before Asha goes out to T12, she
hangs up a tag with her name, and T12 may start again only when no tag hangs there for it. Last week Ravi went home and forgot his
tag. T12 stood still for a whole night of good wind.

In Windwatch, a tag goes off the board by itself, whichever way the work ends. This time you choose the way, and you write
everything: the two types, their fields, and the first lines of their methods.

| The line | What it does |
|---|---|
| `let board = Board::new();` | makes an empty board |
| `let tag = board.hang("T12", "Asha");` | hangs up a tag and hands it to you, as a `Tag` |
| `board.people("T12")` | gives a `Vec<String>` with one name for each tag that hangs there for T12, first the one that was hung up first |
| `board.may_start("T12")` | gives `true` when no tag hangs there for T12, and `false` otherwise |
| `tag` goes: by `drop(tag)`, or at the end of its block, or because the function returns early | this tag is off the board, and no other one |

All these lines have to compile exactly as they stand here. So `board` is not `mut`, and it can be used while many tags hang on it.
Your types belong into `src/tags.rs`, and other programs bring them in with `use ch24_smart_pointers::tags::Board;`.

Check hangs up tags, lets them go, and looks at the board after every step:

- Asha and Ravi are both on T12. It waits for both, whoever leaves first.
- Asha has a tag on T12 and one on T19. When the one goes, the other stays.
- Asha has two tags on T12. When the one goes, T12 still waits for the other.
- Five people are on T12, and two of them leave. The other three stay on the board, in their order.
- With two boards, each one knows only its own tags.

The program `examples/repair_day.rs` uses your types as the control room will. It does not compile yet:

```bash run
cd /workspace/24-smart-pointers && cargo run -q --example repair_day
```

When your board works, it prints:

```text
may T12 start? true
  on T12 now: ["Ravi", "Asha"]
Err("2 cracks, the rope crew has to come")
on T12 now: ["Ravi"], may it start? false
on T12 now: [], may it start? true
```

Press **Check**.
:::

:::step{type=try title="Whichever way the work ends" file="24-smart-pointers/examples/repair_day.rs" line="5-13"}
Read `inspect` in `examples/repair_day.rs`. Asha looks at a blade of T12, and when it has a crack, she stops early:

```rust
fn inspect(board: &Board, cracks: u32) -> Result<String, String> {
    let _tag = board.hang("T12", "Asha");
    println!("  on T12 now: {:?}", board.people("T12"));
    if cracks > 0 {
        return Err(format!("{cracks} cracks, the rope crew has to come"));
    }
    Ok("the blade is fine".to_string())
}
```

The function has two ways out, and at neither of them does it say that the tag comes off. It comes off at both. The same is true
for a `?` in the middle, and even for a panic. Ravi's paper tag needed somebody who thinks of it. Yours does not.

The name `_tag` begins with an underscore because nothing uses it again, and without the underscore the compiler would warn. But a
name it needs. This command makes a copy of the program in which only `_` stands there, and runs it:

```bash run
cd /workspace/24-smart-pointers && sed 's/let _tag/let _/' examples/repair_day.rs > examples/no_name.rs && cargo run -q --example no_name
```

```text
may T12 start? true
  on T12 now: ["Ravi"]
Err("2 cracks, the rope crew has to come")
on T12 now: ["Ravi"], may it start? false
on T12 now: [], may it start? true
```

Look at the second line. Asha is up on T12, and her tag is not on the board. An underscore alone keeps nothing, so the tag was gone
at the end of its own line.

A value that does something when it comes, and undoes it when it goes, is called a **guard**. The guards of a `RefCell` are made in
this way, and in the next chapter you meet one that opens a lock again.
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
**Owners in a circle.** Counting has one weak spot. In `examples/cycle.rs`, every crew has a stand-in for the days when it is ill,
and holds it with an `Rc`. North's stand-in is South, and South's is North. A `Drop` prints a line for each crew that goes:

```rust
struct Crew {
    name: String,
    stand_in: RefCell<Option<Rc<Crew>>>,
}
```

```bash run
cd /workspace/24-smart-pointers && cargo run -q --example cycle
```

```text
owners: 2 and 2
the end of main
the East crew is dropped
```

At the end of `main` its three variables go. The East crew, which is nobody's stand-in, is dropped. But North and South still have
one owner each: the other one. They keep each other alive, although nobody can reach them any more. That is a **memory leak**. It
does no harm to other data, and the memory comes back only when the program ends.

The cure is a pointer that does not count as an owner, **`Weak<T>`**. `Rc::downgrade(&south)` makes one. Before you use it, you ask
whether the value is still there: `upgrade()` gives `Some` with an `Rc`, or `None`. In `examples/weak.rs` the field is a
`RefCell<Weak<Crew>>`, and South leaves before North:

```bash run
cd /workspace/24-smart-pointers && cargo run -q --example weak
```

```text
owners: 1 and 1
South stands in for North
the South crew is dropped
is anybody there for North now? false
the end of main
the North crew is dropped
```

So when two values point at each other, decide which one owns the other, and make the way back `Weak`. A turbine owns its crew,
together with the other turbines; a list of turbines inside the crew would be a list of `Weak`s.

**Reach for them last.** Most Rust code needs none of these: one owner and borrows cover it. `Rc<RefCell<T>>`
everywhere is usually a sign that the data wants a different shape, such as a `HashMap` of crews looked up by name.
:::

:::step{type=recap}
You can now:

- put a value on the heap with `Box`, and build a type that contains itself;
- share one value between several owners with `Rc`, and read `Rc::strong_count`;
- change shared data with `RefCell` and `borrow_mut`, and end each loan in time: a guard with a name lives until the end of
  its block;
- write a `Drop` and a `Deref` of your own, and say what happens when the last owner goes;
- build a guard, a value that cleans up after itself whichever way a function ends;
- choose the simplest owner that works.

Next, chapter 25: threads, and many turbines at once.

:::photo{src="/lesson-images/rust/rs-24-notes.webp" alt="Handwritten notes about smart pointers: Box = one owner, on the heap; Box makes recursive types work; Rc = many owners, counted; RefCell = borrow rules at run time; Rc of RefCell: shared and changeable" ai="true"}
One page of notes for this chapter.
:::
:::

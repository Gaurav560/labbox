:::step{type=story title="Forty radios, mostly waiting"}
Every ten minutes Windwatch asks each turbine for its power over the farm's radio link. Each answer takes about 130 to
140 ms to arrive (in this lab the radio is pretend: `delay_ms` in `src/lib.rs` makes up each turbine's wait), and T31, at the
far end of the farm with a weak signal, takes three seconds or never answers at all.

Asking one turbine after another, 40 answers take 8.3 seconds (all 40 waits together are 8,310 ms), three of them
spent waiting for T31. Almost all of that time the program is doing **nothing**: it is waiting. Chapter 25's threads would
help, but a thread is a lot of machinery to spend on waiting. Each one needs its own **stack**, the memory for its function
calls, and Rust sets two megabytes aside for it.

**async** Rust is built for exactly this: thousands of things in progress at once, on a handful of threads, each one
put aside while it waits and picked up when its answer arrives. The library that runs it is **Tokio**.

:::mission
Ask every turbine at once and gather the answers, then give up on a turbine that takes longer than a time limit.
:::
:::

:::step{type=concept title="async, await, and a runtime" file="26-async/examples/prices.rs" line="7-32"}
The farm needs new blade bolts, and three suppliers are asked for a price. An answer takes a while. Here is the function that
asks one of them (the waits and the prices are made up):

```rust
use std::time::Duration;

use tokio::time::sleep;

#[derive(Debug)]
struct Offer {
    supplier: String,
    price: u32,
}

async fn ask(supplier: String) -> Offer {
    let (wait_ms, price) = match supplier.as_str() {
        "Bolt House" => (300, 45),
        "Steel Yard" => (200, 52),
        _ => (100, 48),
    };
    sleep(Duration::from_millis(wait_ms)).await;
    Offer { supplier, price }
}
```

| Piece | Means |
|---|---|
| `async fn` | calling it does not run it. It gives back a **future**: work that can be run later |
| `.await` | run this future until it is done. While it waits, the thread is free for other work |
| `tokio::time::sleep` | a wait that gives the thread back. (`std::thread::sleep` from chapter 25 would keep it) |
| `#[tokio::main]` above `async fn main` | starts the Tokio **runtime**, which runs the futures and wakes them when their wait is over |

`main` first asks one supplier after another:

```rust
for supplier in suppliers {
    ask(supplier.to_string()).await;
}
```

Every `.await` waits until that answer is there, and only then does the loop go on. So the waits add up: 300, 200 and 100
milliseconds. You will see the measured time in the next step.

Futures are lazy, like iterators (chapter 21). What happens when somebody forgets the `.await`? The program
`examples/forgotten.rs` asks two suppliers, the second one without it:

```bash run
cd /workspace/26-async && cargo run -q --example forgotten
```

```text
warning: unused implementer of `Future` that must be used
 --> 26-async/examples/forgotten.rs:9:5
  |
9 |     ask("Steel Yard");
  |     ^^^^^^^^^^^^^^^^^
  |
  = note: futures do nothing unless you `.await` or poll them
  = note: `#[warn(unused_must_use)]` (part of `#[warn(unused)]`) on by default

asking Bolt House
done
```

The second supplier was never asked. The program does not stop, but the compiler warns, and the first `note` line says it
exactly. (**Poll** is the runtime's word for asking a future "are you done?".)
:::

:::step{type=concept title="Many at once: JoinSet" file="26-async/examples/prices.rs" line="34-48"}
To let all three wait at the same time, hand each future to the runtime as its own **task**. A `JoinSet` keeps the tasks
together:

```rust
let mut set = JoinSet::new();
for supplier in suppliers {
    set.spawn(ask(supplier.to_string()));
}
let mut offers = Vec::new();
while let Some(answer) = set.join_next().await {
    let offer = answer.unwrap();
    println!("{} answers after {} ms", offer.supplier, start.elapsed().as_millis());
    offers.push(offer);
}

offers.sort_by(|a, b| a.price.cmp(&b.price));
println!("cheapest: {:?}", offers[0]);
```

```bash run
cd /workspace/26-async && cargo run -q --example prices
```

```text
one after another: 603 ms
Fast Parts answers after 101 ms
Steel Yard answers after 201 ms
Bolt House answers after 301 ms
cheapest: Offer { supplier: "Bolt House", price: 45 }
```

One after another it took 603 ms. All at once it took 301 ms, as long as the slowest supplier. (Your times may differ by a
few milliseconds.) Piece by piece:

- `set.spawn(...)` starts the task and does not wait for it. After the loop, all three are on their way.
- `set.join_next().await` waits for the next task that is **done**, whichever that is. It gives `Some`, and `None` when no
  task is left, which ends the `while let` loop (chapter 11's `if let`, repeated).
- `answer` is a `Result`. It is an `Err` only if the task panicked.
- The answers arrive in the order in which they finish, and not in the order in which you asked. If the order matters, sort at the
  end. `sort_by` asks a closure about two items at a time. `a.price.cmp(&b.price)` compares two values and says which one comes
  first. `cmp` works for whole numbers and for texts. (Decimal numbers need `total_cmp`, chapter 13.)

Why does `ask` take a `String` and not a `&str`? A task may live longer than the function that started it, like a thread from
`thread::spawn`. So it has to own everything it uses, and `to_string()` makes it a text of its own.

:::diagram{name="rs-async"}
Every poll is started and put aside while it waits. A timer wakes each one when its answer arrives.
:::
:::

:::step{type=example title="Windwatch, one after another" file="26-async/src/lib.rs" line="6-34"}
Windwatch can already ask its turbines, only slowly. In `src/lib.rs`, `poll` asks one turbine: it waits as long as `delay_ms`
says, makes up a power from the same number, and gives back the id and the power. `poll_all` calls it for one turbine after the
other. Run the program as it is:

```bash run
cd /workspace/26-async && cargo run -q
```

```text
10 turbines one after another: 1.36 s
39 turbines at once: 5.36 s, first ("T01", 2300.0)
T07: Ok(("T07", 2200.0)) after 0.14 s
T31: Ok(("T31", 2200.0)) after 3.00 s
```

The second line promises "at once", and it is not true yet: 39 turbines take 5.36 s. (`main` leaves T31 out of this round.) The
last line shows the other problem. One weak radio keeps everybody waiting for three seconds. You repair the first now, and the
second in the next task.
:::

:::step{type=task task=concurrent_poll title="Your turn: ask them all at once" file="26-async/src/lib.rs" line="18-27"}
Rewrite `poll_all(ids)` so that all turbines are asked at the same time. It returns one `(id, power)` pair for each turbine,
**sorted by id**.

| `ids` | Return | Time |
|---|---|---|
| `["T12", "T07"]` | T07's pair, then T12's | about 0.14 s |
| 39 turbines | 39 pairs, from T01 to T40 | about 0.14 s, not 5.36 s |

`poll` stays as it is. It takes a `String`, for the reason you have just read. The answers are pairs here, not structs, so the
id is the field `.0` (chapter 3). At the top of the file you need `tokio::task::JoinSet`, as in the example.

```bash run
cd /workspace/26-async && cargo run -q
```

The second line should now say `39 turbines at once: 0.14 s, first ("T01", 2300.0)`.

The usual slip, tried on this lab's machine: forgetting the sort. The answers then come in the order in which they finished, and
Check says so.

Press **Check**. It asks 20 turbines, with T20 first in the list.
:::

:::step{type=history title="The C10K problem"}
:::before{title="A thread per connection"}
Servers in the 1990s gave every connection its own thread or process. Ten thousand slow clients meant ten thousand
threads, each with its own memory, mostly asleep, and the machine ran out long before the network did.
:::

In **1999** Dan Kegel named it **the C10K problem**: serving ten thousand connections at once. The answer was the
**event loop**: one thread, told by the operating system which connections are ready, doing a little work for each.
nginx (**2004**) served the web that way, and Node.js (**2009**) made it the way JavaScript works. Writing event-loop
code by hand meant callbacks inside callbacks, so C# added **async and await** (**2012**) to write it like ordinary
code, and JavaScript and Python followed. Rust's version arrived in Rust 1.39 (**November 2019**), with one difference:
a Rust future is a plain value that does nothing until it is run, so it needs no garbage collector and no hidden
threads. Carl Lerche's **Tokio** (**2016**) is the runtime most Rust services use.

:::solved
**Waiting is nearly free.** A Tokio task is a small value on the heap, not a thread with a stack, so a server can keep a
hundred thousand of them in progress at once.
:::

:::timeline
- **1999** The C10K problem.
- **2009** Node.js: an event loop for everyone.
- **2012** async and await in C#.
- **2016** Tokio.
- **2019** async and await in Rust 1.39.
:::

Ryan Dahl, who built Node.js in 2009 to show that one thread with an event loop could serve thousands of connections at once.

:::photo{src="/lesson-images/rust/ryan-dahl.webp" alt="Ryan Dahl, a young man with glasses and a beard in a dark T-shirt, speaking at a lectern" credit="David Calhoun (cropped)" license="CC BY 2.0" source="https://commons.wikimedia.org/wiki/File%3ARyan_Dahl.jpg"}
Ryan Dahl at YUIConf, 2010.
:::
:::

:::step{type=concept title="Giving up in time" file="26-async/examples/patience.rs" line="2-22"}
How long do you wait for a supplier who does not answer? `tokio::time::timeout(limit, future)` runs a future, but not longer
than `limit`:

```rust
use std::time::{Duration, Instant};

use tokio::time::{sleep, timeout};

async fn price(wait_ms: u64) -> u32 {
    sleep(Duration::from_millis(wait_ms)).await;
    45
}

#[tokio::main]
async fn main() {
    let limit = Duration::from_millis(250);
    for wait_ms in [100, 5_000] {
        let start = Instant::now();
        match timeout(limit, price(wait_ms)).await {
            Ok(rupees) => println!("{rupees} rupees, after {} ms", start.elapsed().as_millis()),
            Err(_) => println!("no price within {} ms, so we move on after {} ms", limit.as_millis(), start.elapsed().as_millis()),
        }
    }
}
```

```bash run
cd /workspace/26-async && cargo run -q --example patience
```

```text
45 rupees, after 101 ms
no price within 250 ms, so we move on after 251 ms
```

- `timeout(...)` gives a new future, so it needs `.await`, too.
- Its answer is a `Result`. `Ok` holds what your future gave, and `Err` means that the time was up. The error itself says
  nothing more, so `_` is enough for it.
- `as_millis()` turns a `Duration` into a whole number of milliseconds.

The second price would have taken five seconds. After 250 milliseconds its future was **dropped**: it stops where it was
waiting, and nothing of it keeps running. That is an advantage of futures. A thread cannot be stopped from outside like that.
:::

:::step{type=task task=with_timeout title="Your turn: a time limit for T31" file="26-async/src/lib.rs" line="29-34"}
Rewrite `poll_with_timeout(id, limit)`. It asks one turbine, but waits no longer than `limit`.

| The call | Return |
|---|---|
| T07 with a limit of 500 ms | `Ok` with T07's pair, as soon as it answers |
| T31 with a limit of 500 ms | `Err` with the text `T31 did not answer in 500 ms`, after 500 ms |
| any turbine, any limit | the message names that turbine and that limit, in milliseconds |

The error is a `String` that a person will read, so the message has to be exactly as in the table. The line `let _ = limit;` only
tells the compiler that the limit is not used yet. Remove it. You also need `timeout` at the top of the file.

```bash run
cd /workspace/26-async && cargo run -q
```

The last line should be `T31: Err("T31 did not answer in 500 ms") after 0.50 s`.

Press **Check**. It tries two turbines and three limits.
:::

:::step{type=concept title="select!: whichever comes first" file="26-async/examples/watch.rs" line="7-33"}
`timeout` waits for two things at once, your future and a clock, and goes on with the first of them. Sometimes the two things
are of another kind. At night, reports come in over the radio, nobody knows when, and the watch goes home when the shift is
over.

The radio is a task of its own. It sends its reports through a channel, like the threads of chapter 25. Tokio brings its own
channel, `tokio::sync::mpsc`, because waiting for a message must not keep the thread here:

```rust
async fn radio(tx: mpsc::Sender<String>) {
    for n in 1.. {
        sleep(Duration::from_millis(200)).await;
        if tx.send(format!("report {n}")).await.is_err() {
            return;
        }
    }
}
```

The range `1..` has no end, so the radio goes on for as long as somebody listens. When nobody does any more, `send` gives an
`Err`, and the task is over.

`main` starts it with `tokio::spawn`, which makes a single task (a `JoinSet` is for many). Then it listens:

```rust
let (tx, mut rx) = mpsc::channel(10);
tokio::spawn(radio(tx));

let shift = sleep(Duration::from_millis(700));
tokio::pin!(shift);
loop {
    tokio::select! {
        Some(report) = rx.recv() => println!("{report}"),
        _ = &mut shift => {
            println!("the shift is over");
            break;
        }
    }
}
```

```bash run
cd /workspace/26-async && cargo run -q --example watch
```

```text
report 1
report 2
report 3
the shift is over
```

- **`select!`** waits for all its futures at the same time. Each arm has a pattern, the future after the `=`, and what to do
  after the arrow. The arm that is ready first runs, and the others are dropped for this round. For `recv` that does no harm:
  a report that nobody has taken yet stays in the channel.
- **`channel(10)`** has room for ten messages. When it is full, `send(...).await` waits until there is room again. So a fast
  sender cannot fill the memory.
- **A stream** is what the reports are: values that come one after another, with waiting in between. Think of an iterator
  whose next item you have to await. When there is nothing else to wait for, a loop is enough, and you know its form from
  `join_next`: `while let Some(report) = rx.recv().await`. (There is also a trait `Stream`, which has `map`, `filter` and
  `take` for such values. It is not in the standard library yet. It comes from crates such as `tokio-stream`, which this lab
  does not have.)
- **`tokio::pin!(shift)`** belongs to the clock. `select!` comes back to the same clock in every round, so you only lend it,
  with `&mut shift`. But a future that has begun must not be moved to another place in memory, because it may hold references
  to parts of itself. `pin!` keeps it where it is. Without this line the compiler says "`PhantomPinned` cannot be unpinned",
  and its note names the cure: "consider using the `pin!` macro". The type behind this promise is **`Pin`**. You will see it
  in signatures, and you will seldom write it.
:::

:::step{type=try title="Five seconds become a seventh of one" file="26-async/src/main.rs" line="6-26"}
Read `main.rs` and run the finished program once more:

```bash run
cd /workspace/26-async && cargo run -q
```

```text
10 turbines one after another: 1.36 s
39 turbines at once: 0.14 s, first ("T01", 2300.0)
T07: Ok(("T07", 2200.0)) after 0.14 s
T31: Err("T31 did not answer in 500 ms") after 0.50 s
```

Ten turbines one after another took 1.36 s, a little more than the sum of their waits (1,346 ms). **Thirty-nine** at once took
0.14 s. That is the longest single wait, 142 ms, and no more. There was no thread for each turbine: Tokio starts as many
threads as it sees CPUs, two in this lab, and all the tasks share them.

T07 answered in 0.14 s, well inside its 500 ms. T31 would have taken 3 s. After 0.50 s the timeout dropped the request and gave
back the error, so one weak radio can no longer hold up the round.

**Something else still can.** The tasks can share two threads because each of them gives its thread back at every `.await`. A
long calculation has no `.await`. `examples/busy.rs` asks a radio that answers after 100 ms, and calculates for 600 ms in the
meantime. The first time it does so in the middle of the async code, the second time with `spawn_blocking`:

```rust
let answer = tokio::spawn(radio());
sleep(Duration::from_millis(10)).await; // the question is on its way
yearly_report();
println!("in the async code: {} ms for an answer", answer.await.unwrap());

let answer = tokio::spawn(radio());
let report = spawn_blocking(yearly_report);
println!("spawn_blocking:    {} ms for an answer", answer.await.unwrap());
report.await.unwrap();
```

```bash run
cd /workspace/26-async && cargo run -q --example busy
```

```text
in the async code: 611 ms for an answer
spawn_blocking:    101 ms for an answer
```

The answer was there after 100 ms both times. In the first round nobody could take it, because the only thread was
calculating. (This program runs all its tasks on one thread, `#[tokio::main(flavor = "current_thread")]`, so that you see the
trouble at once. With two threads it takes two such calculations.) `tokio::task::spawn_blocking` hands the function to
another thread, one that Tokio keeps for this kind of work, and gives you a handle that you can await. So whatever takes long
**without an `.await`** goes there: calculations, and also ordinary file or database calls, which wait in the old way.
:::

:::step{type=predict title="Guess first"}
:::question
Inside `poll`, somebody writes `std::thread::sleep(...)` instead of Tokio's `sleep(...).await`. What happens to the other
turbines' tasks?
:::
- [ ] Nothing changes for them, because each task has a thread of its own
- [ ] The program does not compile, so there are no tasks
- [x] They have to wait, because the thread itself sleeps
:::explain
We tried it on this lab's machine. With only that line changed, 39 turbines took 2.72 s instead of 0.14 s. A thread that sleeps
can do nothing else. Tokio has two threads here, so two turbines wait at a time, and the other tasks stand in line behind them.

The time limit stopped working, too: T31 answered `Ok` after 3.00 s. `timeout` can only drop a future while it waits at an
`.await`, and this `poll` has none any more. The compiler does not complain about any of this, so remember it: inside async code,
use Tokio's `sleep`.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
`let f = poll("T07".to_string());` and nothing else. Has T07 been asked?
:::
- [x] No: a future does nothing until it is awaited or spawned
- [ ] Yes, but nobody waits for the answer
- [ ] Yes, and `f` holds the answer when it arrives
:::explain
Calling an `async fn` only makes the future. The first line of `poll` runs when somebody awaits it, or when a task runs it.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
When should you pick async, and not threads?
:::
- [ ] For a long calculation that should use every CPU of the machine
- [x] For many things that mostly wait: network, disks, timers
- [ ] For every new program, because async code runs faster
:::explain
A calculation needs CPUs, and threads give it several (chapter 25). Waiting needs no CPU, only somebody who wakes the task at the
right moment.
:::
:::

:::step{type=deep-dive title="Go deeper: async in practice"}
**Both together.** Tokio runs its tasks on a few threads, one per CPU, so async code uses every CPU too. (`busy.rs` switched
that off.)

**What a future is.** `Future` is a trait with one method, `poll`. The runtime calls it, and the answer is either
`Poll::Ready(value)` or `Poll::Pending`, which means "not yet". Its first parameter is a `Pin<&mut Self>`: here the promise
from `pin!` is asked for. For an `async fn`, the compiler writes this method for you.

**Real networks.** The same code shape works with `reqwest` for HTTP clients and `tokio::net` for sockets; chapter 28's
web server is built on it.
:::

:::step{type=recap}
You can now:

- write `async fn`s and `.await` them inside a Tokio runtime;
- start many tasks at once with a `JoinSet` and gather their answers;
- put a time limit on any future with `timeout`, and know that it is dropped;
- wait for whichever comes first with `select!`, and take values from a channel as they arrive;
- keep a long calculation off the async threads with `spawn_blocking`;
- choose async for waiting and threads for computing.

Next, chapter 27: how fast Rust really is, against Python.

:::photo{src="/lesson-images/rust/rs-26-notes.webp" alt="Handwritten notes about async: async fn gives a future; Nothing runs until .await; JoinSet: many at once; timeout drops the slow one; Async for waiting, threads for work" ai="true"}
One page of notes for this chapter.
:::
:::

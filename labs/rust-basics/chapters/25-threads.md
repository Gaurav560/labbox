:::step{type=story title="Forty turbines, one CPU busy"}
Every night Windwatch checks a year of wind for each of the 40 turbines: what power the curve expected, reading by
reading. It does them one after another, on one CPU, while the other CPUs of the server sit idle.

The work for T07 has nothing to do with the work for T12. They could run at the same time, on separate **threads**: lines of
work inside one program that the operating system can run side by side. In most languages that is where the trouble starts:
two threads touch the same data, and once in a few thousand runs the answer is wrong. These **data races** are among the
hardest bugs to find, because they rarely happen twice the same way.

Rust makes a strong promise here: a program with a data race **does not compile**. (The promise holds for all code without
the word `unsafe`, and this course never needs it.) This chapter shows the promise at work.

:::mission
Total each turbine's log on its own thread and join the results in order, then have each thread send its alerts back
over a channel.
:::
:::

:::step{type=concept title="Scoped threads" file="25-threads/examples/inspect.rs" line="5-36"}
Three pictures of turbine blades wait for an inspection, and each one takes a while. This function plays the inspector. It
waits 300 milliseconds and then counts the cracks, which are marked `x`:

```rust
use std::thread;
use std::time::Duration;

fn inspect(blade: &str) -> usize {
    thread::sleep(Duration::from_millis(300));
    blade.matches('x').count()
}
```

One after the other, three pictures take 900 ms. With one thread for each picture, they take only as long as the slowest:

```rust
fn together(blades: &[&str]) -> Vec<usize> {
    thread::scope(|s| {
        let mut handles = Vec::new();
        for blade in blades {
            handles.push(s.spawn(move || inspect(blade)));
        }
        let mut cracks = Vec::new();
        for handle in handles {
            cracks.push(handle.join().unwrap());
        }
        cracks
    })
}
```

| Piece | Does |
|---|---|
| `thread::scope(\|s\| ...)` | opens a scope, a space for threads. It ends only when every thread started in it has finished |
| `s.spawn(move \|\| ...)` | starts a thread that runs the closure, and gives back a **handle** at once, without waiting |
| `handle.join()` | waits for that thread and gives its answer. It is a `Result`: an `Err` means that the thread panicked |

Read the function in two halves:

- The first loop starts all the threads and keeps their handles. After it, all inspections are running.
- The second loop waits for them, in the order in which they were started. So the answers stand in the order of the pictures,
  whichever thread was ready first.
- `cracks`, the last expression of the closure, is what the scope gives back, and so it is the answer of the function.

`blades` is only borrowed. That is safe because the scope waits: the compiler knows that `blades` lives longer than every
thread in it. `move` gives the closure its own copy of `blade`, and `blade` is only a reference.

The file has a second version, `one_by_one`, with one small difference: it joins each thread inside the first loop, right
after starting it. Run both:

```bash run
cd /workspace/25-threads && cargo run -q --example inspect
```

```text
together:   [1, 0, 3] after 300 ms
one by one: [1, 0, 3] after 904 ms
```

The answers are the same. But the second version waits for each thread before it starts the next one, so three threads are
as slow as none.

:::diagram{name="rs-threads"}
Forty threads start at once on the logs they borrow, run on every CPU, and are joined in order before the scope ends.
:::
:::

:::step{type=task task=scoped_threads title="Your turn: a thread per log" file="25-threads/src/lib.rs" line="3-8"}
Finish `parallel_totals(logs)`. It adds up each log and returns the sums in the order of the logs.

| `logs` | Return |
|---|---|
| `[2100.0, 2180.0]`, `[140.0, 165.0]` and `[305.0]` | `[4280.0, 305.0, 305.0]` |
| no logs at all | an empty list |

Every log is added up on a thread of its own, and all threads run at the same time. Nothing is copied: the threads borrow
the logs. For the sum itself you can write a loop, or `log.iter().sum::<f64>()` (chapter 21). The file does not know
`thread` yet: it needs the same `use` line at its top as `examples/inspect.rs`.

```bash run
cd /workspace/25-threads && cargo run -q
```

The first line should be `totals: [4280.0, 305.0, 305.0]`. Then the program stops at the next task's `todo!`.

The usual slip, tried on this lab's machine: start and join in the same step, in a loop or in one chain. The sums are right,
so nothing looks wrong. But only one thread works at a time.

Press **Check**. It counts the threads that your code starts, and looks whether they work together and whether the logs were
copied.
:::

:::step{type=history title="From semaphores to fearless concurrency"}
:::before{title="Locks, and hoping"}
Threads that share memory need rules about who may touch it when. For decades the rules lived in comments and in
programmers' heads; the compiler could not check them, so one missed lock meant a rare, random wrong answer.
:::

Edsger Dijkstra described **semaphores** in **1965**, the first standard tool for taking turns. Tony Hoare's
**monitors** (**1974**) bundled data with its lock, and his **Communicating Sequential Processes** (**1978**)
proposed something different: processes that share nothing and **send messages** to each other. In that paper a process
names its partner directly. Later versions of the idea put **channels** between them, and Go built its concurrency on
those (**2009**). Rust's contribution (**2015**) is to check the rules when compiling,
with two marker traits: `Send` (this value may move to another thread) and `Sync` (it may be shared between threads).
The Rust team called it **fearless concurrency**. Scoped threads were in Rust before 1.0. In **2015** somebody found a way to
use memory through them that was already freed, without the word `unsafe`, so they were taken out. They came back, done safely,
in Rust 1.63 (**2022**).

:::solved
**Data races caught when compiling.** Sharing something that is not safe to share is a type error, not a bug report.
:::

:::timeline
- **1965** Semaphores (Dijkstra).
- **1978** CSP: processes that send messages (Hoare).
- **2015** Rust: Send, Sync, fearless concurrency.
- **2022** Scoped threads in the standard library.
:::

Rob Pike, one of Go's designers, whose goroutines and channels brought Hoare's message-passing idea to everyday programming.

:::photo{src="/lesson-images/rust/rob-pike.webp" alt="Rob Pike, a man with glasses in a black T-shirt with a cartoon bear, speaking at a lectern" credit="Kevin Shockey" license="CC BY 2.0" source="https://commons.wikimedia.org/wiki/File%3ARob-pike-oscon.jpg"}
Rob Pike at OSCON, 2010.
:::
:::

:::step{type=concept title="Channels: threads send, one place receives" file="25-threads/examples/reports.rs" line="2-28"}
A thread can give back one answer through `join`. Often you want something else: many threads that report whenever they have
something to say, and one place that listens. That is a **channel**. It has two ends, a sender and a receiver.

Asha and Ravi each walk along a blade. A meter takes 100 ms, and when one of them finds a crack (`x`), the office wants to hear it in
that moment, and not at the end of the walk:

```rust
fn walk(name: &str, blade: &str, tx: Sender<String>) {
    for (meter, sign) in blade.chars().enumerate() {
        thread::sleep(Duration::from_millis(100));
        if sign == 'x' {
            tx.send(format!("{name} found a crack at meter {meter}")).unwrap();
        }
    }
}
```

`main` makes the channel, sends the two on their way, and listens:

```rust
let (tx, rx) = mpsc::channel();
let ravis_tx = tx.clone();
thread::scope(|s| {
    s.spawn(move || walk("Asha", "-x---x-", tx));
    s.spawn(move || walk("Ravi", "---x---", ravis_tx));
    for report in rx {
        println!("after {} ms: {report}", start.elapsed().as_millis());
    }
    println!("after {} ms: nobody can send any more", start.elapsed().as_millis());
});
```

```bash run
cd /workspace/25-threads && cargo run -q --example reports
```

```text
after 200 ms: Asha found a crack at meter 1
after 400 ms: Ravi found a crack at meter 3
after 600 ms: Asha found a crack at meter 5
after 700 ms: nobody can send any more
```

- `mpsc::channel()` gives a tuple: `tx`, the sender, and `rx`, the receiver. The name means **m**ulti-**p**roducer,
  **s**ingle-**c**onsumer: many may send, one receives.
- `tx.clone()` makes another sender for the same channel, because everybody who sends needs one. `move` hands it to the thread for
  good, and it goes when the thread ends.
- `tx.send(...)` hands a text over. The text moves into the channel, so afterwards no two threads share it. `send` gives an `Err` only
  when the receiver is gone.
- `for report in rx` takes the messages out, one after the other, and waits when there is none. The loop ends when **every** sender is
  gone. Here that is after 700 ms, when both have reached the end of their blades.

That last rule is worth a second look. We made one more clone, gave it to nobody, and kept it in `main`. The three reports came, and then
the program stood still for ever: somebody could still have sent something.

Threads that only send messages share nothing, so there is nothing to protect.
:::

:::step{type=task task=channel_alerts title="Your turn: alerts over a channel" file="25-threads/src/lib.rs" line="10-15"}
`collect_alerts(logs, low_kw)` looks through the night of every turbine and gives back one line for each one that had readings **below**
`low_kw`: the turbine, and how many there were. With a limit of 200 kW:

| Turbine | Its readings | Its line |
|---|---|---|
| T07 | 2100, 2180 | none |
| T12 | 140, 165, 90 | `T12: 3 low readings` |
| T19 | 305, 150 | `T19: 1 low readings` |
| any turbine | exactly 200 | none: 200 is not below 200 |

- Every turbine is counted on a thread of its own, and the threads report over a channel.
- The lines come back **sorted**, whichever thread was ready first, and however the turbines stand in `logs`.
- When there is nothing to report, or no turbine at all, the list is empty. The function comes back then, too.

This time you write all of it.

```bash run
cd /workspace/25-threads && cargo run -q
```

The second line should be `alerts: ["T12: 3 low readings", "T19: 1 low readings"]`. Does the program stand still after its first line
instead? Then it waits for a message, and somebody could still send one. (**Ctrl + C** ends it.)

Press **Check**. It uses more turbines, in another order.
:::

:::step{type=example title="Only what is safe may cross" file="25-threads/examples/rc_thread.rs" line="2-9"}
Now the promise from the beginning. Chapter 24's `Rc` counts its owners with a plain number. If two threads changed that
number at the same moment, the count could go wrong, and the value could be freed too early. This program tries to move an
`Rc` into a thread:

```rust
use std::rc::Rc;
use std::thread;

fn main() {
    let parts = Rc::new(vec!["fuse", "blade bolt"]);
    let handle = thread::spawn(move || parts.len());
    println!("{} parts", handle.join().unwrap());
}
```

(`thread::spawn` starts a thread without a scope. Such a thread may live longer than the function that started it, so it can
only take values it owns.)

```bash run
cd /workspace/25-threads && cargo run -q --example rc_thread
```

```text
error[E0277]: `Rc<Vec<&str>>` cannot be sent between threads safely
 --> 25-threads/examples/rc_thread.rs:7:32
  |
7 |     let handle = thread::spawn(move || parts.len());
  |                  ------------- -------^^^^^^^^^^^^
  |                  |             |
  |                  |             `Rc<Vec<&str>>` cannot be sent between threads safely
  |                  |             within this `{closure@25-threads/examples/rc_thread.rs:7:32: 7:39}`
  |                  required by a bound introduced by this call
  |
  = help: within `{closure@25-threads/examples/rc_thread.rs:7:32: 7:39}`, the trait `Send` is not implemented for `Rc<Vec<&str>>`
...
error: could not compile `ch25-threads` (example "rc_thread") due to 1 previous error
```

(Shortened with "...".) Read the last `help` line: the trait `Send` is missing. **`Send`** means "this value may move to another
thread", and the compiler knows for every type whether it holds. `Vec` and `String` are `Send`, `Rc` is not. So the program
with the race never runs.

Its sister is **`Sync`**: "several threads may use this value at the same time, through references". Your scoped threads could
borrow the logs because a `Vec` is `Sync`. A `RefCell` is not, because it counts its loans with a plain number, too. We tried
to borrow one in a scoped thread, and the compiler said "`RefCell<i32>` cannot be shared between threads safely".
:::

:::step{type=example title="One value for all threads: Arc, Mutex and RwLock" file="25-threads/examples/tally.rs" line="2-20"}
Channels are the calm way. But sometimes several threads have to change **one** value. For that there are two types, and
together they look much like chapter 24's `Rc<RefCell<T>>`:

| In one thread | Between threads | Does |
|---|---|---|
| `Rc` | `Arc` (**a**tomically **r**eference **c**ounted) | many owners; the counter of an `Arc` is safe to change from several threads |
| `RefCell` | `Mutex` (from "mutual exclusion") | lets one at a time change the value |

Three inspectors add the cracks they find to one tally:

```rust
use std::sync::{Arc, Mutex};
use std::thread;

fn main() {
    let tally = Arc::new(Mutex::new(0));
    let mut handles = Vec::new();
    for found in [3, 0, 5] {
        let tally = Arc::clone(&tally); // this thread's own pointer to the one tally
        handles.push(thread::spawn(move || {
            for _ in 0..found {
                *tally.lock().unwrap() += 1;
            }
        }));
    }
    for handle in handles {
        handle.join().unwrap();
    }
    println!("cracks found: {}", *tally.lock().unwrap());
}
```

```bash run
cd /workspace/25-threads && cargo run -q --example tally
```

```text
cracks found: 8
```

- `tally.lock()` asks for the value. If another thread has it just now, `lock` **waits** until it is free. A `RefCell` would
  panic there.
- What you get back is a **guard**, as with the `RefCell` in chapter 24. It works like a mutable reference, so `*` reaches the
  number. When the guard is dropped, here at the end of the line, the value is free for the next thread.
- `unwrap()` is there because `lock` gives a `Result`. It is an `Err` only when another thread panicked while it held the
  value, so that the value may be half changed.

Without `lock`, Rust gives you no way to the number, so nobody can forget it. The web service in chapter 28 keeps all its
readings behind such a `Mutex`.

**When nearly everybody only reads.** A `Mutex` lets one thread in at a time, even when nobody wants to change anything. An
**`RwLock`** has two doors: `read()` lets in any number of readers together, and `write()` waits until it is alone. Here eight
threads look at the storm limit, and each of them holds it for 50 ms:

```rust
let limit = RwLock::new(25.0);
let start = Instant::now();
thread::scope(|s| {
    for _ in 0..8 {
        s.spawn(|| {
            let seen = limit.read().unwrap();
            thread::sleep(Duration::from_millis(50));
            assert_eq!(*seen, 25.0);
        });
    }
});
println!("RwLock: {} ms", start.elapsed().as_millis());

*limit.write().unwrap() = 24.0;
println!("the new limit is {} m/s", limit.read().unwrap());
```

(There is no `Arc` here. The threads run in a scope, so they may borrow the lock.) The program `examples/readers.rs` does the
same with a `Mutex` first:

```bash run
cd /workspace/25-threads && cargo run -q --example readers
```

```text
Mutex:  400 ms
RwLock: 50 ms
the new limit is 24 m/s
```

Behind the `Mutex` the eight had to queue: 8 times 50 ms. Behind the `RwLock` they read together. For work this slow the
choice matters. When a thread only needs the value for a moment, a `Mutex` is simpler and just as good, so begin with that one.
:::

:::step{type=try title="One thread against forty" file="25-threads/examples/speedup.rs" line="5-30"}
How much time do threads save? The program `examples/speedup.rs` takes 40 turbines with a year of wind each, and works out
the expected power of every reading. It does all of it on one thread, and then again with a thread for each turbine.
`--release` builds the fast, optimised program (chapter 27):

```bash run
cd /workspace/25-threads && cargo run -q --release --example speedup
```

```text
this machine has 2 CPU threads
one thread: 2852760917 kW expected in total, 17.1 ms
40 threads: 2852760917 kW expected in total, 9.3 ms
```

And with 30 times the work:

```bash run
cd /workspace/25-threads && cargo run -q --release --example speedup -- 30
```

```text
this machine has 2 CPU threads
one thread: 2852760917 kW expected in total, 594.2 ms
40 threads: 2852760917 kW expected in total, 371.9 ms
```

The totals agree, and your times will differ. We ran the short one 13 times and the long one 9 times, on a server that had
other work to do as well:

| Work | One thread | 40 threads | The 40 threads were |
|---|---|---|---|
| once | 16 to 25 ms | 3 to 18 ms | sometimes no faster at all, sometimes 7 times as fast |
| 30 times | 491 to 1,022 ms | 324 to 405 ms | 1.5 to 2.5 times as fast |

Look at the long run first. The threads are nearly twice as fast, and not 40 times. The first line says why: this machine has
**2** CPU threads. In your lab that number is a **quota**: in every tenth of a second, your programs may use as much CPU time
as two CPUs have to give. 40 threads share it and take turns. More threads than CPUs do not make a calculation faster, and
starting a thread costs a little time, too.

The short run is over before its quota is used up. For that moment it may use every CPU that the server has free. So it can be
faster than two CPUs allow, and it comes out differently each time. To see what threads bring, give them enough work.

It was different with the blades at the beginning. Those threads only **waited**, and waiting needs no CPU. That is the
subject of the next chapter.
:::

:::step{type=predict title="Guess first"}
:::question
`logs.iter().map(|log| s.spawn(...).join().unwrap()).collect()`: spawn and join stand in one `map`. How do the threads run?
:::
- [ ] All at the same time, because every one of them is a thread
- [ ] It does not compile, because the handles are not kept
- [x] One after the other, because each is joined before the next one starts
:::explain
An iterator works on one item from start to end before it takes the next (chapter 21). So the first log goes through `spawn`
and `join` before the second one starts. Collect the handles first, then join.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why may a scoped thread borrow `logs`, when a thread from `thread::spawn` may not?
:::
- [x] The scope waits for its threads, so `logs` lives longer than they do
- [ ] A scoped thread gets its own copy of everything that it uses
- [ ] A scoped thread only reads, and reading is allowed everywhere
:::explain
A thread from `thread::spawn` may still run when the function has ended and its values are gone. So it may only use what it
owns.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
A loop `for report in rx` prints every message and then never ends. What was forgotten?
:::
- [ ] A `join` for every thread that sends
- [x] `drop(tx)`: a sender is still there
- [ ] An empty message, as the sign for the end
:::explain
The receiver waits as long as anyone could still send. Only when the last sender is gone does the loop end.
:::
:::

:::step{type=deep-dive title="Go deeper: threads in practice"}
**Two signs in a closure.** Counting in a list of plain numbers looks odd with `filter` (chapter 21):

```rust
let hours = [7, 10, 8, 12];
let long = hours.iter().filter(|&&h| h > 8).count();
println!("{long} shifts of more than 8 hours");
```

`iter()` hands out references to the numbers, `&i32`. `filter` only lends each item to the closure, so the closure gets a
reference to a reference, `&&i32`. The pattern `|&&h|` takes both signs off, and `h` is a plain number. (`|h| **h > 8` does
the same with stars.) The answer here is 2.

**Two locks, one trap.** If one thread holds lock A and waits for B, while another holds B and waits for A, both wait for
ever. That is a **deadlock**, and Rust does not prevent it. The usual cure: hold one lock at a time, and only for a moment.

**A number without a lock.** For a single counter there is a smaller tool: `AtomicU32` and its relatives. Its
`fetch_add(1, Ordering::Relaxed)` adds in one step that no other thread can interrupt. An `Arc` counts its owners in this way.

**rayon.** For "do this to every item, on every CPU", the `rayon` crate's `.par_iter()` replaces `.iter()`, splits
the work and joins it for you.

**How many.** A thread per CPU is usually right for computing. Waiting is different: a thread per turbine just to
wait on a slow radio link wastes memory. That is chapter 26.
:::

:::step{type=recap}
You can now:

- start threads in a scope, let them borrow, and join them in order;
- send results from many threads to one receiver over a channel, and end it by dropping senders;
- share one value between threads with `Arc` and `Mutex`, and let many read it together with `RwLock`;
- measure the speed-up, and know that threads cannot give you more CPUs than you have;
- read E0277 for `Rc`, and know that data races do not compile.

Next, chapter 26: waiting for 40 radios at once, with async.

:::photo{src="/lesson-images/rust/rs-25-notes.webp" alt="Handwritten notes about threads: thread::scope + spawn; Collect handles, then join; Channel: tx sends, rx receives; Rc is not Send: use Arc; Data races do not compile" ai="true"}
One page of notes for this chapter.
:::
:::

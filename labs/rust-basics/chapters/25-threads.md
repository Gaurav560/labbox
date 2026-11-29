:::step{type=story title="Forty turbines, one CPU busy"}
Every night Windwatch checks a year of wind for each of the 40 turbines: what power the curve expected, reading by
reading. It does them one after another, on one CPU, while the other CPUs of the server sit idle.

The work for T07 has nothing to do with the work for T12. They could run at the same time, on separate **threads**.
In most languages that is where the trouble starts: two threads touch the same data, and once in a few thousand runs
the answer is wrong. These **data races** are among the hardest bugs to find, because they rarely happen twice the
same way.

Rust makes a strong promise here: if a program has a data race, it **does not compile**. This chapter shows the
promise at work.

:::mission
Total each turbine's log on its own thread and join the results in order, then have each thread send its alerts back
over a channel.
:::
:::

:::step{type=concept title="Scoped threads" file="25-threads/src/lib.rs" line="5-14"}
```rust
thread::scope(|s| {
    let handles: Vec<_> = logs.iter()
        .map(|log| s.spawn(move || log.iter().sum::<f64>()))   // one thread per log, started now
        .collect();                                            // collect first: every thread is running
    handles.into_iter().map(|h| h.join().unwrap()).collect()   // then wait for each, in order
})
```

| Piece | Does |
|---|---|
| `thread::scope(\|s\| ...)` | opens a scope; every thread started in it has finished when the scope ends |
| `s.spawn(move \|\| ...)` | starts a thread running the closure, and returns a handle |
| `h.join()` | waits for that thread and gives its result (an `Err` if it panicked) |

Because the scope waits for its threads, they may **borrow** `logs`: the compiler knows `logs` outlives every
thread. The `collect()` in the middle matters. Without it, the iterator would start one thread and join it before
starting the next, one at a time again.

:::diagram{name="rs-threads"}
Forty threads start at once on the logs they borrow, run on every CPU, and are joined in order before the scope ends.
:::
:::

:::step{type=task task=scoped_threads title="Your turn: a thread per log" file="25-threads/src/lib.rs" line="5-14"}
Finish `parallel_totals(logs)`: inside `thread::scope(|s| { ... })`, start one thread per log with
`s.spawn(move || log.iter().sum::<f64>())`, keep the handles in a `Vec`, then join each one in order and collect the
sums.

Step by step:

1. In `25-threads/src/lib.rs`, delete the TODO and the placeholder lines in `parallel_totals`.
2. Write `thread::scope(|s| { ... })` as the function's last expression, so its result is what the function returns.
3. Inside: `let handles: Vec<_> = logs.iter().map(|log| s.spawn(move || log.iter().sum::<f64>())).collect();`.
   `Vec<_>` means "a Vec, you work out of what": here, of thread handles. `sum::<f64>()` says the sum is an `f64`.
4. Then, as the scope's last line: `handles.into_iter().map(|h| h.join().unwrap()).collect()`.

`move` is optional in this task: each `log` is already a reference, and Rust copies the reference into the thread
either way. In the next task it is not optional.

Press **Check**.
:::

:::step{type=history title="From semaphores to fearless concurrency"}
:::before{title="Locks, and hoping"}
Threads that share memory need rules about who may touch it when. For decades the rules lived in comments and in
programmers' heads; the compiler could not check them, so one missed lock meant a rare, random wrong answer.
:::

Edsger Dijkstra described **semaphores** in **1965**, the first standard tool for taking turns. Tony Hoare's
**monitors** (**1974**) bundled data with its lock, and his **Communicating Sequential Processes** (**1978**)
proposed something different: threads that share nothing and **send messages** to each other over channels. Go
built its concurrency on that idea (**2009**). Rust's contribution (**2015**) is to check the rules when compiling,
with two marker traits: `Send` (this value may move to another thread) and `Sync` (it may be shared between threads).
The Rust team called it **fearless concurrency**. Scoped threads were in Rust before 1.0, were taken out in **2015**
when a soundness hole was found in their design, and came back, done safely, in Rust 1.63 (**2022**).

:::solved
**Data races caught when compiling.** Sharing something that is not safe to share is a type error, not a bug report.
:::

:::timeline
- **1965** Semaphores (Dijkstra).
- **1978** CSP: processes and channels (Hoare).
- **2015** Rust: Send, Sync, fearless concurrency.
- **2022** Scoped threads in the standard library.
:::

Rob Pike, one of Go's designers, whose goroutines and channels brought Hoare's message-passing idea to everyday programming.

:::photo{src="/lesson-images/rust/rob-pike.webp" alt="Rob Pike, a man with glasses in a black T-shirt with a cartoon bear, speaking at a lectern" credit="Kevin Shockey" license="CC BY 2.0" source="https://commons.wikimedia.org/wiki/File%3ARob-pike-oscon.jpg"}
Rob Pike at OSCON, 2010.
:::
:::

:::step{type=concept title="Channels: threads send, one place receives" file="25-threads/src/lib.rs" line="16-33"}
A **channel** has two ends. `mpsc::channel()` gives `(tx, rx)`: many senders, one receiver (**m**ulti-**p**roducer,
**s**ingle-**c**onsumer). Each thread gets its own clone of `tx` and sends what it found; `rx` receives everything,
in whatever order it arrives.

```rust
let tx = tx.clone();                                      // this thread's own sender
s.spawn(move || {                                         // move: the thread owns tx, id and log references
    let low = log.iter().filter(|&&kw| kw < low_kw).count();
    if low > 0 {
        tx.send(format!("{id}: {low} low readings")).unwrap();
    }
});
```

`rx.iter()` gives messages until every sender has been dropped. That is why the function drops the original `tx`
after the scope: if one sender stayed alive, `rx.iter()` would wait for it forever. Threads that only send messages
share nothing, so there is nothing to lock.
:::

:::step{type=task task=channel_alerts title="Your turn: alerts over a channel" file="25-threads/src/lib.rs" line="18-28"}
In `collect_alerts`, replace the `let _ = ...` line with a thread: `s.spawn(move || { ... })` that counts the log's
readings below `low_kw` and, when there are any, sends `format!("{id}: {low} low readings")` with
`tx.send(...).unwrap()`.

Step by step:

1. Delete the TODO and the line `let _ = (tx, id, log, s);`.
2. `s.spawn(move || {`, then inside it `let low = log.iter().filter(|&&kw| kw < low_kw).count();`. `log.iter()` gives
   `&f64` items and `filter` passes each one as a reference again (`&&f64`), so the pattern `|&&kw|` takes off both
   `&` and `kw` is a plain `f64`.
3. `if low > 0 { tx.send(format!("{id}: {low} low readings")).unwrap(); }`, then close the closure with `});`.

The usual slip: **`s.spawn(|| {` without `move`.** The `tx` clone belongs to one turn of the `for` loop and is gone
at the end of it, but the thread may still be running, so it must own `tx` instead of borrowing it:

```text
error[E0373]: closure may outlive the current function, but it borrows `tx`, which is owned by the current function
  --> 25-threads/src/lib.rs:20:21
   |
20 |             s.spawn(|| {
   |                     ^^ may outlive borrowed value `tx`
...
23 |                     tx.send(format!("{id}: {low} low readings")).unwrap();
   |                     -- `tx` is borrowed here
```

(Shortened with "...".) The same error follows for `id`. `move` fixes both.

```bash run
cd /workspace/25-threads && cargo run -q --release
```

Press **Check**.
:::

:::step{type=try title="One thread against forty"}
On a laptop with 16 CPU threads (`--release` builds the fast, optimised program, chapter 27):

```text
$ cargo run -q --release
this machine has 16 CPU threads
one thread:  2852760917 kW expected in total, 16.0 ms
40 threads:  2852760917 kW expected in total, 3.5 ms
totals: [4280.0, 305.0, 305.0]
alerts: ["T12: 3 low readings", "T19: 1 low readings"]
```

The same total both ways, about 4.6 times faster with threads (we ran it three times: 3.4 to 3.7 ms). Not 16 times:
starting 40 threads costs time, and 16 ms of work is very little.

On your lab machine the first line says **2**. That number is a **quota**, not two fixed CPUs: the lab may use two CPUs'
worth of time in every tenth of a second, spread over any of the server's CPUs. A job as short as this one fits
inside the quota, so it still ran on many CPUs at once: we measured 16.0 ms against 3.0 to 5.4 ms in a lab machine on
this laptop. A job 30 times longer (half a second) used up the quota and was slowed down to fit it: 474 ms on one
thread against 326 to 405 ms on 40. On the same laptop without a quota, that long job took 63 ms on 40 threads. More
threads than CPUs never makes work faster; they only take turns.

The channel's alerts came back from three threads in an unknown order and were sorted at the end; T07 sent nothing.

Now the promise. A thread given an `Rc` (chapter 24, whose counter is not safe to change from two threads at once):

```text
error[E0277]: `Rc<Vec<f64>>` cannot be sent between threads safely
 --> 25-threads/src/bin/rc_thread.rs:6:32
  |
6 |     let handle = thread::spawn(move || log.iter().sum::<f64>());
  |                  ------------- -------^^^^^^^^^^^^^^^^^^^^^^^^
  |                  |             |
  |                  |             `Rc<Vec<f64>>` cannot be sent between threads safely
...
  = help: within `{closure@25-threads/src/bin/rc_thread.rs:6:32: 6:39}`, the trait `Send` is not implemented for `Rc<Vec<f64>>`
```

(Shortened with "...". The program is short: an `Rc::new(vec![2100.0, 2180.0])` moved into `thread::spawn`.)
`Rc` is not `Send`, so this program never runs. The thread-safe version is `Arc` (**a**tomic
reference count), used in chapter 28.
:::

:::step{type=predict title="Guess first"}
:::question
`logs.iter().map(|log| s.spawn(...).join().unwrap()).collect()`: spawn and join in one `map`. How fast is it?
:::
- [ ] As fast as the version with two steps
- [x] No faster than one thread: each thread is joined before the next one starts
- [ ] It does not compile
:::explain
Iterators are lazy (chapter 21): each item goes through spawn and join before the next. We measured it: 34 to 37 ms,
slower than one thread's 16 ms, because it pays for starting 40 threads and still does one log at a time. Collect the
handles first.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why may a scoped thread borrow `logs`, when `thread::spawn` would need it moved or copied?
:::
- [x] The scope waits for all its threads, so `logs` is guaranteed to outlive them
- [ ] Scoped threads copy their data
- [ ] Borrowing is always allowed in threads
:::explain
A plain `thread::spawn` thread may outlive the function, so it may only hold data it owns.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
`rx.iter()` never ends. What was forgotten?
:::
- [ ] A `join`
- [x] A sender is still alive (the original `tx` was not dropped), so the receiver keeps waiting for it
- [ ] The channel is full
:::explain
The receiver ends when every sender is gone. `drop(tx)` after the scope is what lets it finish.
:::
:::

:::step{type=deep-dive title="Go deeper: threads in practice"}
**Shared state.** When threads must change one value, `Arc<Mutex<T>>`: `Arc` for shared ownership across threads,
`Mutex` so one thread at a time can `.lock()` it. Chapter 28's web service keeps its readings that way.

**rayon.** For "do this to every item, on every CPU", the `rayon` crate's `.par_iter()` replaces `.iter()`, splits
the work and joins it for you.

**How many.** A thread per CPU is usually right for computing. Waiting is different: a thread per turbine just to
wait on a slow radio link wastes memory. That is chapter 26.
:::

:::step{type=recap}
You can now:

- start threads in a scope, let them borrow, and join them in order;
- send results from many threads to one receiver over a channel, and end it by dropping senders;
- measure the speed-up, and know why it is less than the number of CPUs;
- read E0277 for `Rc`, and know that data races do not compile.

Next, chapter 26: waiting for 40 radios at once, with async.

:::photo{src="/lesson-images/rust/rs-25-notes.webp" alt="Handwritten notes about threads: thread::scope + spawn; Collect handles, then join; Channel: tx sends, rx receives; Rc is not Send: use Arc; Data races do not compile" ai="true"}
One page of notes for this chapter.
:::
:::

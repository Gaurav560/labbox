:::step{type=story title="Can one program do three things at once?"}
Parcel has three vans out, each taking 300 milliseconds to deliver (a **millisecond**, ms, is a thousandth of a
second). Do them one after another, and it takes 900. Do them at the same time, and it takes 300.

Doing many things at once, called **concurrency**, was one of the three reasons Go was made (chapter 1: fast builds,
clear code, and this). Its designers worked on Google's servers, where every program handles thousands of requests
at the same moment, and the languages they had made that painful. So they built it into
Go itself, with one tiny keyword: `go`. Put it in front of a function call, and the call runs **alongside** everything
else, in a **goroutine**.

:::photo{src="/lesson-images/go/rob-pike.webp" alt="Rob Pike, one of the designers of Go: a man with short dark hair and rimless glasses, in a dark shirt" credit="Chlor at English Wikipedia" license="CC BY-SA 3.0" source="https://commons.wikimedia.org/wiki/File:Rob-pike_(cropped).jpg"}
Rob Pike, one of Go's three designers, who has spent decades on languages for doing many things at once.
:::

It sounds too easy, and it is: your first goroutines will vanish without a trace. Today you find out why, and learn
the two tools that make them reliable: **WaitGroups** and **channels**.

:::mission
Make `FetchAll` call every fetch at the same time while keeping the results in order, and make `CountWords` count
words with one goroutine per text, without crashing.
:::
:::

:::step{type=try title="Three deliveries that vanish" file="16-goroutines/forgot.go" line="16-21"}
Open `forgot.go`:

```go
for _, stop := range []string{"MG Road", "FC Road", "JM Road"} {
	go deliver(stop)
}
fmt.Println("all sent!")
```

```bash run
cd /workspace/16-goroutines && go run forgot.go
```

```text
all sent!
```

Not a single delivery printed. Line 12, `time.Sleep(100 * time.Millisecond)`, makes each delivery pause for 100
milliseconds (the package `time` handles durations and clocks), standing in for the time a real delivery takes.

Line 18, `go deliver(stop)`, started three goroutines and **did not wait** for them. `main` went straight on, printed
`all sent!` and returned, and when `main` returns, the whole program ends, goroutines and all. They were still
sleeping on their way to MG Road. (Chapter 1's panic said `goroutine 1 [running]`: `main` itself runs in goroutine
1.)
:::

:::step{type=try title="Wait for them, and time it" file="16-goroutines/waitgroup.go" line="16-36"}
Open `waitgroup.go`:

```go
var wg sync.WaitGroup
for _, stop := range stops {
	wg.Add(1)
	go func() {
		defer wg.Done()
		deliver(stop)
	}()
}
wg.Wait()
```

```bash run
cd /workspace/16-goroutines && go run waitgroup.go
```

```text
one by one: 900ms
all at once: 300ms
```

The file times the same three deliveries twice. Lines 19 to 23: `time.Now()` notes the time, the plain loop calls
`deliver` three times, and `time.Since(start)` says how long that took (`Round` tidies it to the nearest 100 ms).
Then lines 25 to 35 do it with goroutines.

A `sync.WaitGroup` (from the package `sync`, "synchronisation") is a counter: `Add(1)` before starting each
goroutine, `Done()` (deferred, chapter 13) when it finishes, and `Wait()` **blocks** (stops and waits right there)
until the counter is back to zero. Three deliveries in the time of one. We ran it with this lab's own limit of half a
processor, and still got `900ms` and `300ms`: the goroutines spend their time waiting, not computing, and waiting
needs no processor.

`go func() { ... }()` starts an unnamed function as a goroutine, right there: chapter 2's function values, called at
once by the `()` at the end. Since Go 1.22, each lap of the loop gets its own `stop`, so every goroutine delivers to
the right address.
:::

:::step{type=concept title="Channels: goroutines talk"}
A **channel** is a pipe between goroutines. One sends, another receives:

```go
results := make(chan string)
go func() { results <- "P-1 weighs 4 kg" }()   // send
msg := <-results                                // receive: waits until something arrives
```

- `make(chan string)` makes a channel that carries strings.
- `results <- "..."` sends a value into it (the arrow points into the channel).
- `<-results` receives the next value (the arrow points out of it).

Receiving **waits**, which is how goroutines hand work back without any shared variables. A sentence from Go's
documentation, often quoted by Rob Pike: "Do not communicate by sharing memory; instead, share memory by
communicating."

:::diagram{name="go-channels"}
Three goroutines send into one channel, and main receives the results in the order they finish.
:::
:::

:::step{type=try title="Results come back in any order" file="16-goroutines/channel.go" line="12-20"}
Open `channel.go`: three goroutines each send one result.

```bash run
cd /workspace/16-goroutines && go run channel.go
```

```text
P-3 weighs 7 kg
P-1 weighs 4 kg
P-2 weighs 12 kg
```

Line 8's parameter type `chan<- string` means "a channel this function may only send into". Lines 17 to 19 receive
exactly three times, once for each goroutine, so `main` waits until all three have reported.

Your order may differ: results arrive in the order the goroutines **finish**, not the order they started. We ran it
twice and got P-3, P-1, P-2, then P-3, P-2, P-1. When the order matters, as in your next task, each goroutine must
write to its **own** place: for example, `results[i]` of a slice, where `i` is its position.
:::

:::step{type=example title="Worked example: weigh every parcel at once"}
```go
func WeighAll(parcels []string, weigh func(string) int) []int {
	weights := make([]int, len(parcels))
	var wg sync.WaitGroup
	for i, p := range parcels {
		wg.Add(1)
		go func() {
			defer wg.Done()
			weights[i] = weigh(p)
		}()
	}
	wg.Wait()
	return weights
}
```

1. Make the result slice first, the right length.
2. Each goroutine writes only to **its own slot**, `weights[i]`, so the order is kept and no two goroutines touch the
   same place.
3. `wg.Wait()` before returning, or you would return half-empty results.
:::

:::step{type=task task=fetch_all title="Your turn: fetch everything at once" file="16-goroutines/concurrent.go" line="4-11"}
Open `concurrent.go`. `FetchAll(items, fetch)` works, but calls `fetch` for one item after another. Make it call every
fetch **at the same time**, and still return the results in the items' order. (`fetch func(string) string` is a
function passed in as a value: give it a string, get a string back.)

Your steps, in words: keep the results slice, add a WaitGroup and import `sync`, and turn the body of the loop into a
goroutine that writes its own slot, exactly like the worked example. `Wait` before returning.

```bash run
cd /workspace/16-goroutines && go run run.go
```

The first line should still read `[MG Road! FC Road!]`. Then press **Check**: it gives five fetches that each take
200 ms, and wants them all back in well under 600 ms, in order.

The usual slips, each one tried on this lab's machine:

- Forgetting `wg.Wait()`: the function returns before any goroutine has written, so five fetches came back as five
  empty strings, `["" "" "" "" ""]`.
- Appending to one shared slice from the goroutines (with a mutex): every result is there, but in the order they
  finished: `[A E D C B]`, then `[D B A C E]` on the next run.
:::

:::step{type=try title="Many goroutines, one map" file="16-goroutines/race.go" line="11-25"}
Now the danger. Open `race.go`: 50 goroutines each add 1000 to the same map entry.

```bash run
cd /workspace/16-goroutines && go run race.go
```

```text
fatal error: concurrent map writes

goroutine 28 [running]:
internal/runtime/maps.fatal({0x49dfd4?, 0x553238?})
	/opt/go/src/runtime/panic.go:1197 +0x18
main.main.func1()
	/workspace/16-goroutines/race.go:19 +0x6c
created by main.main in goroutine 1
```

A **fatal error** is stronger than a panic: it cannot be caught, and the program ends. Go caught two goroutines
writing the map at the same instant and stopped the program, on purpose, rather than let it quietly corrupt your
data. The trace says which goroutine was writing (`main.main.func1`, the unnamed function inside `main`, at
`race.go:19`) and that `main` created it. We ran it three times with this lab's limits, and all three stopped this way.
(A lucky run may survive and print a wrong total; that is worse, because nothing tells you.)

Two goroutines touching the same data at the same time, with at least one of them writing, is called a **data
race**. Shared data needs a guard: a `sync.Mutex` ("mutual exclusion"), which only one goroutine can hold at a time.

```go
var mu sync.Mutex
mu.Lock()
counts["parcels"]++
mu.Unlock()
```

`Lock` waits until no other goroutine holds the mutex, then takes it; `Unlock` gives it back. Every write to the map
goes between the two, so writes happen one at a time.
:::

:::step{type=predict title="Guess first"}
:::question
`main` starts five goroutines with `go work()` and returns at once. How many finish their work?
:::
- [ ] All five
- [x] Probably none: the program ends when `main` returns
:::explain
Nothing waits for them. Use a `sync.WaitGroup` and call `Wait()` before `main` ends.
:::
:::

:::step{type=task task=word_counts title="Your turn: count words in parallel" file="16-goroutines/concurrent.go" line="13-16"}
In `concurrent.go`, make `CountWords(texts)` count every word, in lower case, across all the texts, with **one
goroutine per text**. All of them add to one shared map, so protect it with a `sync.Mutex`.

Your steps, in words:

1. Make an empty map (not `nil`, as in chapter 10), a `sync.Mutex` and a `sync.WaitGroup`. Import `strings`.
2. For each text, start a goroutine that splits the lower-cased text into words with `strings.Fields` (chapter 8)
   and, for each word, locks, adds one, and unlocks.
3. `Wait`, then return the map.

```bash run
cd /workspace/16-goroutines && go run run.go
```

The second line should read `map[fast:1 go:3]`. Then press **Check**: it counts 200 texts, five times over.

The usual slips, each one tried on this lab's machine:

- No mutex: with 200 goroutines the program stops with `fatal error: concurrent map writes`, and Check reports the
  crash.
- `Lock` without `Unlock`: the next goroutine waits for ever, and so does `Wait`. Go notices that nothing can move
  and stops with `fatal error: all goroutines are asleep - deadlock!`. A **deadlock** is exactly that: everyone
  waiting for someone who will never come.
:::

:::step{type=predict title="Quick check (1 of 3)"}
:::question
What does `wg.Wait()` do?
:::
- [x] Blocks until every `Done` has balanced every `Add`
- [ ] Waits one second
- [ ] Starts the goroutines
:::explain
A WaitGroup is a counter; `Wait` blocks until it is back to zero.
:::
:::

:::step{type=predict title="Quick check (2 of 3)"}
:::question
What does `msg := <-results` do when nothing has been sent yet?
:::
- [ ] Gives an empty string
- [x] Waits until a value arrives
:::explain
Receiving from a channel blocks until another goroutine sends.
:::
:::

:::step{type=predict title="Quick check (3 of 3)"}
:::question
How do you keep results in order when many goroutines finish in any order?
:::
- [x] Each goroutine writes to its own slot, like `results[i]`
- [ ] Sort them afterwards
- [ ] Goroutines always finish in order
:::explain
Writing to its own index keeps the order and means no two goroutines share a slot.
:::
:::

:::step{type=deep-dive title="Go deeper: buffered channels, select and the race detector"}
**Buffered channels.** `make(chan string, 10)` can hold 10 values before a sender has to wait. The channels in this
chapter have no buffer, so every send waits for a receiver.

**select.** `select { case r := <-results: ...; case <-time.After(time.Second): ... }` waits for whichever comes
first: the classic way to give up after a **timeout** (a time limit).

**The race detector.** `go run -race` watches every memory access and reports a data race, even when the program
happens to survive. It needs a C compiler on the machine; this lab's machine has none, so here it answers
`-race requires cgo`. On your own computer with Go and a C compiler installed, it is worth running on any program
with goroutines.

**Why so cheap.** A goroutine starts with a small stack of a few kilobytes and grows only if it needs to, and Go's own
**scheduler** (the part of the runtime that decides which goroutine runs next) spreads them across the computer's
processor cores. An operating-system thread, by comparison, usually reserves a megabyte or more. We started 100,000
goroutines that each slept 10 ms, on this lab's half a processor: all of them finished in about 0.3 seconds. That is
why a Go server can give every incoming request its own goroutine, and why one machine can serve many thousands of
users at once: fewer machines for the same traffic, which is real money.
:::

:::step{type=recap title="What you can do now"}
You can now:

- Start goroutines with `go`, and explain why they vanish when `main` returns.
- Wait for them with a `sync.WaitGroup`: `Add`, `defer Done`, `Wait`.
- Send and receive through channels, knowing results arrive in the order goroutines finish.
- Keep results in order with one slot per goroutine, and guard shared maps with a `sync.Mutex`.

:::photo{src="/lesson-images/go/go-16-notes.webp" alt="Handwritten notes about goroutines: go starts a goroutine, main returning ends everything, WaitGroup Add Done Wait, channels send and receive, results arrive in finish order, one slot each keeps order, Mutex guards a shared map" ai="true"}
One page of notes for this chapter.
:::

Next, chapter 17: tests with `go test`, the testing tool built into Go itself.
:::

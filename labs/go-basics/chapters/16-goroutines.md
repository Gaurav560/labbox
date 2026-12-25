:::step{type=story title="Can one program do three things at once?"}
Parcel has three vans out, each taking 300 milliseconds to deliver (a **millisecond**, ms, is a thousandth of a
second). Do them one after another, and it takes 900. Do them at the same time, and it takes 300.

Doing many things at once, called **concurrency**, was one of the three reasons Go was made (chapter 1: fast builds,
clear code, and this). Its designers worked on Google's servers, where every program handles thousands of requests
at the same moment, and the languages they had made that painful. So they built it into Go itself, with one tiny keyword:
`go`. Put it in front of a function call, and the call runs **alongside** everything else, in a **goroutine**.

:::photo{src="/lesson-images/go/rob-pike.webp" alt="Rob Pike, one of the designers of Go: a man with short dark hair and rimless glasses, in a dark shirt" credit="Chlor at English Wikipedia" license="CC BY-SA 3.0" source="https://commons.wikimedia.org/wiki/File:Rob-pike_(cropped).jpg"}
Rob Pike, one of Go's three designers, who has spent decades on languages for doing many things at once.
:::

It sounds too easy, and it is: your first goroutines will vanish without a trace. Today you find out why, and learn
the two tools that make them reliable: **WaitGroups** and **channels**.

:::mission
Make `FetchAll` call every fetch at the same time while keeping the results in order, and make `CountWords` count
words with one goroutine per text, without crashing. At the end you run Parcel's office: many vans, a few phones, and a time
when the office closes.
:::
:::

:::step{type=try title="Three deliveries that vanish" file="16-goroutines/forgot.go" line="11-21"}
Open `forgot.go`:

```go
func deliver(stop string) {
	time.Sleep(100 * time.Millisecond)
	fmt.Println("delivered to", stop)
}

func main() {
	for _, stop := range []string{"MG Road", "FC Road", "JM Road"} {
		go deliver(stop)
	}
	fmt.Println("all sent!")
}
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

`go func() { ... }()` starts a function without a name as a goroutine, right there. The `()` at the end calls it at once.
It is a closure (chapter 10), so it can use `stop` and `wg`. Since Go 1.22, each lap of the loop gets its own `stop`, so
every goroutine delivers to the right address.

Since Go 1.25 (2025) there is a shorter way to write the same thing. `wg.Go(func() { deliver(stop) })` does the `Add(1)`,
the `go` and the `Done()` in one call. You will meet both. This chapter shows the long form, because there you can see what
happens. In the tasks, use the one you like.
:::

:::step{type=try title="Channels: goroutines talk" file="16-goroutines/channel.go" line="8-20"}
A WaitGroup only tells you **when** goroutines are done. A **channel** lets them hand something over. It is a pipe: one
goroutine sends a value into it, another one receives it. Open `channel.go`, where three goroutines weigh one parcel each
and report to `main`:

```go
func weigh(parcel string, kg int, results chan<- string) {
	results <- fmt.Sprintf("%s weighs %d kg", parcel, kg)
}

func main() {
	results := make(chan string)
	go weigh("P-1", 4, results)
	go weigh("P-2", 12, results)
	go weigh("P-3", 7, results)
	for i := 0; i < 3; i++ {
		fmt.Println(<-results)
	}
}
```

```bash run
cd /workspace/16-goroutines && go run channel.go
```

```text
P-3 weighs 7 kg
P-1 weighs 4 kg
P-2 weighs 12 kg
```

- Line 13, `make(chan string)`, makes a channel that carries strings.
- Line 9 **sends**. In `results <- ...` the arrow points into the channel. (The parameter type `chan<- string` in line 8 says
  "a channel this function may only send into".)
- Line 18 **receives**. In `<-results` the arrow points out of the channel. Receiving **waits** until something arrives.
  Lines 17 to 19 receive exactly three times, once for each goroutine, so `main` waits until all three have reported.

The goroutines share no variable at all. A sentence from Go's documentation, often quoted by Rob Pike, says it like this:
"Do not communicate by sharing memory; instead, share memory by communicating."

:::diagram{name="go-channels"}
Three goroutines send into one channel, and main receives the results in the order they finish.
:::

Your order may differ: results arrive in the order in which the goroutines **finish**, not in the order in which they
started. We ran it 60 times on this lab's machine: 54 times the order was P-3, P-1, P-2, four times P-3, P-2, P-1, and
twice P-1, P-2, P-3. So you cannot build on any of them. When the order matters, as in your next task, every goroutine
needs a place of its **own** for its result.
:::

:::step{type=example title="Worked example: two vans, added up at the same time"}
How heavy is the load of each of two vans? Two goroutines work it out at the same time, with chapter 6's `TotalWeight`
(only to read, it is not in your folder):

```go
func BothWeights(first, second []int) (int, int) {
	var a, b int
	var wg sync.WaitGroup
	wg.Add(2)
	go func() {
		defer wg.Done()
		a = TotalWeight(first)
	}()
	go func() {
		defer wg.Done()
		b = TotalWeight(second)
	}()
	wg.Wait()
	return a, b
}
```

`BothWeights([]int{4, 12, 7}, []int{9, 2})` gave `23 11`.

1. `wg.Add(2)`: two goroutines are about to start, so the counter begins at 2.
2. The goroutine for the first van writes to `a`, the one for the second van to `b`. Each has a variable of its **own**.
   So it does not matter which of them is ready first, and the two never touch the same thing.
3. `wg.Wait()` stands before `return`. We left it out, together with the counting, and got `0 0`: the function had
   returned before the goroutines had written anything.
:::

:::step{type=task task=fetch_all title="Your turn: fetch everything at once" file="16-goroutines/concurrent.go" line="4-11"}
`FetchAll(items, fetch)` in `concurrent.go` calls the function `fetch` once for every item and gives back all the results.
(`fetch func(string) string` is a function that is passed in as a value: give it a string, get a string back.) The results
are right, but it calls `fetch` for one item after another. With five slow fetches of 200 ms, that is a whole second.

Change it so that all the fetches run **at the same time**. The results must still be in the order of the items: the
result of item 0 first.

How many goroutines do you need, and where do you start them? In the worked example, every goroutine wrote to a variable
of its own. What is the own place of item number `i`? And what must have happened before you may return?

```bash run
cd /workspace/16-goroutines && go run run.go
```

The first line should still read `[MG Road! FC Road!]`. But it did so before you changed anything, so it says nothing about
the time. Make `shout` slow, and stop the clock, as `waitgroup.go` does. In `run.go`, add `"time"` to the imports, and write
these four lines in place of the first two of `main`:

```go
shout := func(s string) string { time.Sleep(time.Second); return s + "!" }
start := time.Now()
fmt.Println(concurrent.FetchAll([]string{"MG Road", "FC Road"}, shout))
fmt.Println("took", time.Since(start).Round(100*time.Millisecond))
```

With the old `FetchAll` it says `took 2s`. When both fetches run at the same time, it says `took 1s`.

Then press **Check**. It passes in five items and a `fetch` that waits until all five fetches have begun, so they can only
finish when they really run at the same time. After 3 seconds, Check gives up.

The usual slips, each one tried on this lab's machine with five fetches of 200 ms:

- No `wg.Wait()`: the function returns before any goroutine has written, and you get five empty strings,
  `["" "" "" "" ""]`.
- `time.Sleep(300 * time.Millisecond)` in place of `wg.Wait()`. All five results were there. Then we let one fetch take
  400 ms, and got `["a!" "b!" "" "d!" "e!"]`. A pause only guesses how long the others need. `Wait` knows it.
- `wg.Wait()` inside the loop: the results are right, but it took `1s` again. Each lap waits for its own goroutine before
  the next one starts.
- All goroutines append to one slice, with a lock around it (the next step shows what a lock is): every result is there, but
  in the order of finishing. We got `[d! e! a! b! c!]`, and `[a! e! b! c! d!]` a moment later.
:::

:::step{type=try title="Many goroutines, one map" file="16-goroutines/race.go" line="11-25"}
Now the danger. Open `race.go`: 50 goroutines each add 1 to the same map entry, 1,000 times.

```go
for i := 0; i < 50; i++ {
	wg.Add(1)
	go func() {
		defer wg.Done()
		for j := 0; j < 1000; j++ {
			counts["parcels"]++
		}
	}()
}
wg.Wait()
fmt.Println(counts["parcels"])
```

```bash run
cd /workspace/16-goroutines && go run race.go
```

```text
fatal error: concurrent map writes

goroutine 53 [running]:
internal/runtime/maps.fatal({0x49dfd4?, 0x553238?})
	/opt/go/src/runtime/panic.go:1197 +0x18
main.main.func1()
	/workspace/16-goroutines/race.go:19 +0x6c
created by main.main in goroutine 1
	/workspace/16-goroutines/race.go:16 +0x48
exit status 2
```

A **fatal error** is stronger than a panic: it cannot be caught, and the program ends. Go caught two goroutines
writing the map at the same instant and stopped the program, on purpose, rather than let it quietly corrupt your
data. The trace says which goroutine was writing (`main.main.func1`, the unnamed function inside `main`, at
`race.go:19`) and that `main` created it.

Run it a few times. We did it 30 times on this lab's machine: 20 times it stopped like this, and 10 times it printed
`50000`, the right total, as if nothing were wrong. That is what makes such a mistake so hard to find: it only shows
sometimes.

Two goroutines touching the same data at the same time, with at least one of them writing, is called a **data
race**. Shared data needs a guard: a `sync.Mutex` ("mutual exclusion"), which only one goroutine can hold at a time.

```go
var mu sync.Mutex
mu.Lock()
counts["parcels"]++
mu.Unlock()
```

`Lock` waits until no other goroutine holds the mutex, then takes it; `Unlock` gives it back. Every use of the map
goes between the two, so only one goroutine at a time touches it. There is one mutex for all of them, made next to the map,
before the loop. A mutex that each goroutine makes for itself guards nothing.
:::

:::step{type=predict title="Guess first"}
:::question
Now without a map: 50 goroutines each do `n++` 1,000 times, on one `int` that they share, and nobody locks anything. What
does the program print?
:::
- [ ] Always `50000`, because `n++` is only one small step
- [x] Often `50000`, but sometimes a smaller number
- [ ] Nothing: Go stops it with a fatal error, as for the map
:::explain
We ran it 30 times: 24 times it was `50000`, and six times it was less, once only `33406`, without any error. `n++` reads
the number, adds 1 and writes it back. When two goroutines read the same number, one of the two additions is lost. Go
watches only its maps for this.
:::
:::

:::step{type=task task=word_counts title="Your turn: count words in parallel" file="16-goroutines/concurrent.go" line="13-16"}
`CountWords(texts)`, in the same file, counts how often each word occurs in all the texts together, in lower case:

- `CountWords([]string{"go go", "Go fast"})` gives `map[fast:1 go:3]`.
- No texts at all give an empty map, not `nil`.
- Every text gets **one goroutine of its own**, and all of them add to one shared map.

For a single text you can do this without any goroutine: `strings.Fields` and `strings.ToLower` (chapter 8), and a map that
counts (chapter 10). Now many goroutines do it side by side. Which line must never run in two of them at the same moment?
And how does the function know that the last one is done?

```bash run
cd /workspace/16-goroutines && go run run.go
```

The second line should read `map[fast:1 go:3]`. Then press **Check**. It counts the words of 200 texts, five times over. It
also counts your goroutines, and looks whether they are there at the same time.

The usual slips, each one tried on this lab's machine:

- No mutex: with its two small texts, `run.go` looked fine, 40 times out of 40. Check, with its 200 texts, stops with
  `concurrent map writes`.
- `Lock` without `Unlock`: the next goroutine waits for ever, and so does `Wait`. Go notices that nothing can move any
  more, and `go run run.go` ends with `fatal error: all goroutines are asleep - deadlock!`. A **deadlock** is exactly
  that: everyone waits for someone who will never come.
- No `Wait`: the map comes back empty, because nobody has counted yet.
- `wg.Wait()` inside the loop: the counts are right, but each goroutine is done before the next one starts, as with the
  fetches. Nothing is counted side by side, and Check says so.
:::

:::step{type=try title="Three workers, and a channel that ends" file="16-goroutines/workers.go" line="12-33"}
One goroutine for every text, or for every fetch: that is easy to write. But 10,000 fetches at the same moment, all from one
small server? It would not thank you. So real programs often start only a **few** goroutines, and these share the work. That
is called a **worker pool**. Open `workers.go`. There are six parcels to pack, three workers, and 100 milliseconds of work
on every parcel:

```go
func worker(id int, parcels <-chan string) {
	for p := range parcels {
		time.Sleep(100 * time.Millisecond)
		fmt.Printf("worker %d packed %s\n", id, p)
	}
}

func main() {
	start := time.Now()
	parcels := make(chan string, 6)
	for i := 1; i <= 6; i++ {
		parcels <- fmt.Sprintf("P-%d", i)
	}
	close(parcels)

	var wg sync.WaitGroup
	for id := 1; id <= 3; id++ {
		wg.Go(func() { worker(id, parcels) })
	}
	wg.Wait()
	fmt.Println("took", time.Since(start).Round(100*time.Millisecond))
}
```

```bash run
cd /workspace/16-goroutines && go run workers.go
```

```text
worker 3 packed P-1
worker 1 packed P-2
worker 2 packed P-3
worker 2 packed P-6
worker 1 packed P-5
worker 3 packed P-4
took 200ms
```

Nobody has planned who packs what. Whoever is free takes the next parcel out of the channel, so your lines may come in
another order. Three things are new here:

- **A buffer.** `make(chan string, 6)` in line 21 makes a channel with six places. As long as a place is free, a sender puts
  its value down and goes on. Without the number there is no place at all, and every send waits for somebody who receives.
  We took the `, 6` out: `main` waited at its first parcel, the workers had not even started, and Go stopped the program
  with `fatal error: all goroutines are asleep - deadlock!`.
- **`close(parcels)`** in line 25 says that nothing more will come. What is in the channel can still be taken out. The one
  who **sends** closes it, never the one who receives, because a send after that panics: `panic: send on closed channel`.
- **`range` over a channel**, in line 13, takes out one value after the other. It ends when the channel is closed **and**
  empty. That is how a worker learns that the day is over. We left `close` out. All six parcels were packed, and then
  three workers waited for a seventh one, and `wg.Wait()` waited for the workers. It ended with the same deadlock.

Line 29 uses `wg.Go`, the short form from the beginning of this chapter.

Now you: what will the clock say with two workers, and what with twelve? Say it first, then change the `3` in line 28. We
got `300ms` and `100ms`. Twelve workers were not faster than six would be: there are only six parcels.
:::

:::step{type=try title="Do not wait for ever" file="16-goroutines/timeout.go" line="12-44"}
`<-results` waits until something arrives. And if nothing ever does? A driver sits in a tunnel, a server hangs, and your
program stands still with them. A program that asks somebody else needs a limit for its waiting, a **timeout**. Open
`timeout.go`. `askDriver(pause)` gives you a channel, and after the pause the driver's answer comes out of it. `main` asks
two drivers. The first one needs 100 milliseconds, the second one 2 seconds:

```go
select {
case place := <-askDriver(pause):
	fmt.Println("the van is", place)
case <-time.After(500 * time.Millisecond):
	fmt.Println("no answer, we try again later")
}
```

```bash run
cd /workspace/16-goroutines && go run timeout.go
```

```text
the van is at MG Road
no answer, we try again later
"" context deadline exceeded
```

**`select`** looks like a `switch`, but its cases are channels. It waits for all of them at once, and the first one that has
something wins. (And when several have something at the same moment, Go picks one of them **by chance**. We asked 1,000 times
with two cases that were both ready: the first one won 513 times, the second one 487 times.) `time.After` is an alarm clock: it
gives you a channel, and when the time is over, a value comes out. So each question ends after half a second at the latest, with
an answer or without one.

Now the last line of the output. One question seldom comes alone. For one page, a server may ask a driver, a map and a
database, and the customer wants to wait for half a second in all, not half a second for each. So the limit has to travel
along, from function to function. Go has a value for that, the **context**:

```go
func whereIs(ctx context.Context, pause time.Duration) (string, error) {
	select {
	case place := <-askDriver(pause):
		return place, nil
	case <-ctx.Done():
		return "", ctx.Err()
	}
}
```

And this is how `main` calls it:

```go
ctx, cancel := context.WithTimeout(context.Background(), 500*time.Millisecond)
defer cancel()
place, err := whereIs(ctx, 2*time.Second)
```

- `context.WithTimeout` makes a context that is over after 500 milliseconds. (`context.Background()` is the empty one that
  you begin with.) `cancel` ends it before that, and `defer cancel()` cleans up in any case. Throw `cancel` away with `_`,
  and `go vet` warns you: `should be called, not discarded, to avoid a context leak`.
- `ctx.Done()` is a channel that gets closed when the time is over, and `ctx.Err()` is the reason:
  `context deadline exceeded`.
- By habit, `ctx` is the first parameter. You will meet it in the standard library wherever something can take long: at web
  requests, at databases, at other programs.

One detail is easy to miss: the `1` in line 13, `make(chan string, 1)`. The slow driver still answers after 2 seconds, when
nobody listens any more. With one place in the channel he puts his answer down, and his goroutine ends. Without it, the
goroutine waits for ever. We counted 3 seconds later: with the place there was 1 goroutine left, `main` itself. Without it
there were 3. This is called a **goroutine leak**, and a server that loses one with every slow answer is full one day.

Now you: let the second driver answer after 400 milliseconds, in line 31 and in line 42. What do the three lines say now?
Say it before you run it. We got the place three times, the last time as `"at MG Road" <nil>`.
:::

:::step{type=task task=ask_all title="Your turn: many vans, few phones" file="16-goroutines/phones.go" line="6-9"}
Every evening, Parcel's office calls the vans that are still out: is everything fine? There are many vans and only a few phones, every
call takes a while, and at some moment the office closes, whether everybody was called or not. Write `AskAll` in `phones.go`:

```go
func AskAll(ctx context.Context, vans []string, phones int,
	ask func(van string) string) []string
```

`ask(van)` is one call. It comes back with the van's answer when the call is over. And this has to be true, whatever happens:

| Rule | What it means |
|---|---|
| **The phones** | There are never more than `phones` calls at the same moment. |
| **No idle phone** | As long as a van is waiting, a phone that has become free makes the next call. It waits for no other phone. |
| **The answers** | One for every van, in the order of `vans`. The answer of a van that nobody called is `""`. No van is called twice. |
| **Closing time** | As soon as `ctx` is over, no new call begins, not even the first one. But a call that is going on is finished, and its answer counts. |
| **The end** | `AskAll` comes back when no call is going on any more, and it leaves no goroutine behind. |

This time you choose the way. The chapter has shown you every part of it, but never together.

`office.go` tries your function: eight vans, two phones, 200 milliseconds for a call, and an office that closes after half a second.

```bash run
cd /workspace/16-goroutines && go run office.go
```

When all five lines of the table are true, it prints something like this:

```text
0s calling V1
0s calling V2
200ms calling V3
200ms calling V4
400ms calling V5
400ms calling V6
["V1 is fine" "V2 is fine" "V3 is fine" "V4 is fine" "V5 is fine" "V6 is fine" "" ""]
took 600ms
```

At 500 milliseconds the office closes. V5 and V6 are on the phone then, so their calls go on until 600. Nobody calls V7 and V8 any
more. (Two calls that begin at the same moment may print their lines in the other order.)

Then press **Check**. It holds the other end of the phones itself, and decides which call is over and when the office closes. So a
function that is only lucky does not pass.
:::

:::step{type=predict title="Quick check (1 of 3)"}
:::question
What does `wg.Wait()` do?
:::
- [x] It waits until the counter is back at zero
- [ ] It waits until the first goroutine is done
- [ ] It starts all the goroutines and then waits for them
:::explain
A WaitGroup is a counter: `Add` counts up, `Done` counts down, and `Wait` blocks until every `Add` has had its `Done`.
:::
:::

:::step{type=predict title="Quick check (2 of 3)"}
:::question
What does `msg := <-results` do when nothing has been sent yet?
:::
- [ ] It gives an empty string at once
- [ ] It panics, because the channel is empty
- [x] It waits until a value arrives
:::explain
Receiving from a channel blocks until another goroutine sends. That is why `main` in `channel.go` needs no WaitGroup.
:::
:::

:::step{type=predict title="Quick check (3 of 3)"}
:::question
How do you keep results in order when many goroutines finish in any order?
:::
- [ ] Append to one slice, with a mutex around the append
- [x] Give every goroutine a place of its own, like `results[i]`
- [ ] Start them in the right order: they also finish in that order
:::explain
A mutex makes the append safe, but the order is still the order of finishing. In a place of its own, every result lands
where it belongs, and no two goroutines share anything.
:::
:::

:::step{type=deep-dive title="Go deeper: closed or empty, the race detector, and why goroutines are cheap"}
**Closed or empty?** A receive has a comma ok form as well: `p, ok := <-parcels`. As long as a real value came out, `ok` was
`true`. From a channel that was closed and empty we got `""` and `false`, at once.

**The race detector.** `go run -race` watches every memory access and reports a data race, even when the program
happens to survive. On Linux it needs a C compiler; this lab's machine has none, so here it answers
`go: -race requires cgo; enable cgo by setting CGO_ENABLED=1`. On your own computer with Go and a C compiler installed, it
is worth running on any program with goroutines.

**Why so cheap.** A goroutine starts with a small stack of a few kilobytes and grows only if it needs to, and Go's own
**scheduler** (the part of the runtime that decides which goroutine runs next) spreads them across the computer's
processor cores. An operating-system thread, by comparison, usually reserves a megabyte or more. We started 100,000
goroutines that each slept 10 ms, on this lab's half a processor: all of them were done after about 0.4 seconds. That is
why a Go server can give every incoming request its own goroutine, and why one machine can serve many thousands of
users at once: fewer machines for the same traffic, which is real money.
:::

:::step{type=recap title="What you can do now"}
You can now:

- Start goroutines with `go`, and explain why they vanish when `main` returns.
- Wait for them with a `sync.WaitGroup`: `Add`, `defer Done`, `Wait`.
- Send and receive through channels, knowing results arrive in the order goroutines finish.
- Share work between a few workers: a channel with a buffer, `close` at the end, and `range` to take the work out.
- Put a limit on waiting with `select` and `time.After`, or with a `context` that travels from function to function.
- Put all of it together: many jobs, a few workers, and an end that leaves nobody behind.
- Keep results in order with one slot per goroutine, and guard shared maps with a `sync.Mutex`.

:::photo{src="/lesson-images/go/go-16-notes.webp" alt="Handwritten notes about goroutines: go starts a goroutine, main returning ends everything, WaitGroup Add Done Wait, channels send and receive, results arrive in finish order, one slot each keeps order, Mutex guards a shared map" ai="true"}
One page of notes for this chapter.
:::

Next, chapter 17: tests with `go test`, the testing tool built into Go itself.
:::

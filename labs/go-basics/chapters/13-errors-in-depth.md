:::step{type=story title="How can an error remember where it came from?"}
A van cannot be dispatched. The error message says so. But **why**? Because loading failed. And why did loading fail?
Because the van was full.

In chapter 7 an error was one plain sentence. Real programs go deeper: one function calls another, which calls
another, and an error from the bottom has to travel up to the top without losing its story, and while staying
recognisable, so the code at the top can still ask "was this the van-is-full problem?". Go solves it with one small
verb, `%w`, and one function, `errors.Is`, both added in Go 1.13 (2019) after years of programmers building their own
versions in separate libraries. You will also meet `defer`, Go's way to clean up on the way out.

:::mission
Write `Withdraw`, which refuses bad amounts and wraps a known error, and `ParseAge`, which wraps the error it got from
`strconv`.
:::
:::

:::step{type=try title="An error wrapped twice" file="13-errors-in-depth/wrap.go" line="11-32"}
Open `wrap.go`:

```go
var ErrNoRoom = errors.New("van is full")

func load(van string, count int) error {
	if count >= 10 {
		return fmt.Errorf("load parcel onto %s: %w", van, ErrNoRoom)
	}
	return nil
}

func dispatch(van string, count int) error {
	if err := load(van, count); err != nil {
		return fmt.Errorf("dispatch failed: %w", err)
	}
	return nil
}

func main() {
	err := dispatch("Van 7", 10)
	fmt.Println(err)
	fmt.Println(errors.Is(err, ErrNoRoom), err == ErrNoRoom)
	fmt.Println(errors.Unwrap(errors.Unwrap(err)) == ErrNoRoom)
}
```

```bash run
cd /workspace/13-errors-in-depth && go run wrap.go
```

```text
dispatch failed: load parcel onto Van 7: van is full
true false
true
```

Read the functions from the top down. That is the way the error travels, from the deepest one to `main`:

- Line 11 makes one error value, `ErrNoRoom`, once, with a capital `E` so other packages could use it too.
- Lines 13 to 18: `load` returns an `error` only (no other result). With 10 or more parcels it returns a new error
  built by `fmt.Errorf`, whose text is `load parcel onto Van 7: van is full`. Otherwise it returns `nil`, no error.
- Lines 20 to 25: `dispatch` calls `load` inside the short `if` from chapter 4's deep dive. If `load` failed, it
  returns another new error, `dispatch failed: ...`, around the first one.
- Line 28 asks to dispatch Van 7 with 10 parcels, so both functions fail.

The first output line tells the whole story, outside in: each layer added the words it knows. And look at the
second line: `errors.Is(err, ErrNoRoom)` is `true`, even though `err == ErrNoRoom` is `false`. The error at the top is
not `ErrNoRoom` itself; it **wraps** it, two layers deep.
:::

:::step{type=concept title="%w wraps, errors.Is looks inside"}
`fmt.Errorf` builds an error from a format, like `Sprintf`. With the special verb `%w` (for "wrap"), the new error
also **keeps** the old one inside it.

Think of Russian **matryoshka** dolls: each one opens to reveal a smaller one inside, all the way down to the
smallest. `%w` puts an error inside a new one; `errors.Is` opens every doll until it finds the one it is looking for.

:::photo{src="/lesson-images/go/matryoshka.webp" alt="Shelves in a glass cabinet filled with many brightly painted matryoshka nesting dolls of different sizes" credit="LR0725" license="CC BY-SA 4.0" source="https://commons.wikimedia.org/wiki/File:Many_matryoshka_dolls.jpg"}
Matryoshka dolls: each one holds a smaller one inside.
:::

- `errors.Is(err, ErrNoRoom)` opens every doll, looking for `ErrNoRoom`. That is how the top of a program asks
  "is this the van-is-full problem?" without caring how many layers there are.
- `errors.Unwrap(err)` opens one doll, which is why the third line, unwrapping twice, found `ErrNoRoom`.
- `%v` instead of `%w` would copy the **text** only: the message would look the same, but `errors.Is` would say
  `false`. We tried `fmt.Errorf("oops: %v", ErrNoRoom)`: it printed `oops: van is full`, and `errors.Is` said `false`.

The layers of the error from `wrap.go`:

| Layer | Made by | Its own words | Wraps |
|---|---|---|---|
| outside | `dispatch`, line 22 | `dispatch failed: ` | the error from `load` |
| middle | `load`, line 15 | `load parcel onto Van 7: ` | `ErrNoRoom` |
| inside | line 11 | `van is full` | nothing |

A known error stored in a variable, like `ErrNoRoom`, is called a **sentinel error**. By convention its name starts with
`Err`. The `os` package has `os.ErrNotExist`, which chapter 15 uses.

:::

:::step{type=example title="Worked example: a depot nobody knows"}
A function that looks up how far away a depot is, and one way to use it (only to read, it is not in your folder):

```go
var ErrUnknownDepot = errors.New("unknown depot")

func Kilometres(distances map[string]int, depot string) (int, error) {
	km, ok := distances[depot]
	if !ok {
		return 0, fmt.Errorf("distance to %q: %w", depot, ErrUnknownDepot)
	}
	return km, nil
}

func main() {
	distances := map[string]int{"Pune": 150, "Nashik": 170}
	km, err := Kilometres(distances, "Goa")
	fmt.Println(km, err)
	if errors.Is(err, ErrUnknownDepot) {
		fmt.Println("Ask the office for the route.")
	}
}
```

```text
0 distance to "Goa": unknown depot
Ask the office for the route.
```

1. `km, ok := distances[depot]` is chapter 10's comma ok form. Without it, an unknown depot would be 0 kilometres away.
2. The new error says which depot was asked for, and `%w` puts `ErrUnknownDepot` inside. People read the words. The
   code of the caller asks `errors.Is`.
3. Why a sentinel here? Because the caller wants to **do** something about this one problem. An error that nobody needs to
   tell apart is fine without one: `fmt.Errorf` with plain words, or `errors.New` (chapter 7).
:::

:::step{type=task task=withdraw title="Your turn: a withdrawal that refuses" file="13-errors-in-depth/bank.go" line="9-13"}
`bank.go` looks after the depot's **petty cash**, the small box of money for small expenses. `Withdraw(balance, amount)`
takes an amount out of it and gives back the new balance and an error:

- `Withdraw(500, 200)` gives `300` and `nil`. Taking everything is allowed: `Withdraw(500, 500)` gives `0` and `nil`.
- `Withdraw(100, 250)` gives `100`, because nothing was taken out, and an error with `ErrInsufficientFunds` inside.
- `Withdraw(100, 0)` and `Withdraw(100, -50)` give `100` and an error too. But the box has enough money for them, so this
  error has words of its own, and `ErrInsufficientFunds` must not be inside.

So there are two ways to refuse. Which one does the code of the caller want to recognise? And what would happen to the
balance if you forgot the other one? Work out `100 - (-50)`.

```bash run
cd /workspace/13-errors-in-depth && go run run.go
```

The first two lines should be `300 <nil>`, and your message about too little money with `true` behind it. Then press
**Check**.

The usual slips:

- `%v` instead of `%w`: the message looks right, but `errors.Is` gives `false`, and Check says so.
- No test for "0 or less": -50 is not bigger than the balance, so it passes the other test, and the new balance is `150`.
  Taking out a negative amount puts money in.
- Giving back `0` with the error. A program that goes on with this number has just lost its 100 rupees. A withdrawal that
  is refused changes nothing.
:::

:::step{type=predict title="Guess first"}
:::question
`99999999999999999999` is a whole number, but it is bigger than any `int`. What does
`strconv.Atoi("99999999999999999999")` give you?
:::
- [ ] The biggest number that fits into an `int`, and no error
- [ ] The number 0 and the error `invalid syntax`
- [x] An error that says `value out of range`
:::explain
It is written like a number, so nothing is wrong with the syntax. It only does not fit. `strconv` has a sentinel error for
each of the two problems, and in the next task you keep them for the caller. (Together with this error, `Atoi` hands you
the biggest `int`, `9223372036854775807`. Never use the number before you have looked at the error.)
:::
:::

:::step{type=task task=parse_age title="Your turn: wrap what strconv tells you" file="13-errors-in-depth/bank.go" line="15-19"}
`ParseAge(text)`, in the same file, reads an age that somebody typed: a whole number from 0 to 150.

- `ParseAge("42")` gives `42` and `nil`. `0` and `150` are good ages too.
- `ParseAge("abc")`, `ParseAge("")`, `ParseAge("12.5")` and `ParseAge("99999999999999999999")` give `0` and an error with
  `strconv`'s own error inside.
- `ParseAge("-1")` and `ParseAge("151")` give `0` and an error of your own.

`strconv` has two sentinel errors: `strconv.ErrSyntax` (not a whole number at all) and `strconv.ErrRange` (too big for an
`int`). The error that `strconv.Atoi` gives you already wraps one of them, and it knows which text was wrong. So what do
you put inside your own error, so that the caller can still find all of that? And why is there nothing to wrap for
`"151"`?

```bash run
cd /workspace/13-errors-in-depth && go run run.go
```

The last two lines should be `42 <nil>`, then `0` and your error for `"forty"`. Ours read
`0 age "forty": strconv.Atoi: parsing "forty": invalid syntax`: first our words, then those of `strconv`. Then press
**Check**.

The usual slips, each one tried on this lab's machine:

- Making a fresh error, `errors.New("not a number")`. The message is fine, but the error of `strconv` is lost, so
  `errors.Is(err, strconv.ErrSyntax)` is `false`.
- Wrapping only the sentinel, `strconv.ErrSyntax`. That loses the wrong text. Check looks for the whole error, with
  `errors.As` (see Go deeper).
- `%w` for `"151"` too. `Atoi` had no complaint about it, so `err` is `nil` there. Our message then read
  `age 151: %!w(<nil>)`.
- Giving back the `151` together with the error. It is the same trap as in `Withdraw`: a program that does not look at the
  error goes on with a wrong age.
:::

:::step{type=try title="defer: clean up on the way out" file="13-errors-in-depth/defer.go" line="8-17"}
Open `defer.go`:

```go
func deliver(stop string) {
	fmt.Println("open the van doors")
	defer fmt.Println("close the van doors")
	defer fmt.Println("lock the van")
	fmt.Println("hand over the parcel at", stop)
}
```

```bash run
cd /workspace/13-errors-in-depth && go run defer.go
```

```text
open the van doors
hand over the parcel at MG Road
lock the van
close the van doors
```

`defer` postpones a call until the function **returns**, however it returns: normally, through an early `return`, or
in a panic. And several defers run **last in, first out**, like a stack of plates: line 11's "lock the van" was
deferred last, so it ran first. Go programs write `defer f.Close()` right after opening a file, so it can never be
forgotten (chapter 15).

One detail catches people out: the **values** given to a deferred call are worked out at once, when the `defer` line
runs, not later. We tried these four lines in a function:

```go
x := 1
defer fmt.Println("deferred sees", x)
x = 2
fmt.Println("x is now", x)
```

It printed `x is now 2` first, and then `deferred sees 1`.
:::

:::step{type=predict title="Quick check (1 of 3)"}
:::question
Which verb in `fmt.Errorf` keeps the original error inside the new one?
:::
- [ ] `%v`
- [x] `%w`
- [ ] `%s`
:::explain
`%w` wraps. `%v` and `%s` copy the text only.
:::
:::

:::step{type=predict title="Quick check (2 of 3)"}
:::question
A function has `defer fmt.Println("A")` then `defer fmt.Println("B")`. What prints when it returns?
:::
- [x] First B, then A
- [ ] First A, then B
- [ ] Only B, because the second `defer` replaces the first
:::explain
Every deferred call runs, last in, first out: B was deferred last, so it comes first.
:::
:::

:::step{type=predict title="Quick check (3 of 3)"}
:::question
Why compare with `errors.Is(err, ErrNoRoom)` instead of `err == ErrNoRoom`?
:::
- [ ] Because Go cannot compare two errors with `==` at all
- [ ] Because `errors.Is` compares the texts of the two errors
- [x] Because the error may be wrapped in other errors
:::explain
`==` works, but it is only true for the very same error. `errors.Is` looks through every layer of wrapping, and it never
looks at the text.
:::
:::

:::step{type=deep-dive title="Go deeper: errors.As, custom error types, errors.Join and recover"}
**Custom error types.** `error` is an interface with one method, `Error() string` (chapter 12's interfaces again),
so any type with that method is an error. `type LoadError struct { Van string; Kg int }` can carry details, not just a
sentence. A function that uses such a type ends with a plain `return nil` when all went well. It must not give back a nil
pointer of the type. We tried that: nothing was wrong, and `err != nil` still said `true` (the trap at the end of chapter
12).

**errors.As.** `var le *LoadError; if errors.As(err, &le) { fmt.Println(le.Van) }` finds an error of a **type** inside
the wrapping, and hands it to you. We wrapped a `&LoadError{"Van 7", 40}` and `errors.As` gave back `Van 7 40`.
`strconv`'s errors are of the type `*strconv.NumError`, which is what this chapter's check looks for. Since Go 1.26 (2026)
there is a shorter way that needs no variable first: `if le, ok := errors.AsType[*LoadError](err); ok { ... }`. The type
stands in square brackets, because `AsType` is a generic function (chapter 9).

**errors.Join.** `errors.Join(err1, err2)` (Go 1.20) combines several errors into one, for "three of the ten parcels
failed". Printed, each error is on its own line, and `errors.Is` looks inside every one of them.

**recover.** A deferred function runs in a panic too, and there it can catch the panic. We tried this:

```go
func deliver(stops []string) {
	defer func() {
		if r := recover(); r != nil {
			fmt.Println("this van had a problem:", r)
		}
	}()
	fmt.Println("first stop:", stops[0])
}
```

For a van without stops, `stops[0]` panics. `recover()` gives back what the panic has to say, and `deliver` returns as if
nothing had happened. We got `this van had a problem: runtime error: index out of range [0] with length 0`, and the program
went on with the next van. It only works in a deferred function: without the word `defer`, the panic ended everything, as
usual. Web servers do this around every request, so one bad request cannot stop them. It is a net for mistakes in your
code. For everything that you can expect, a wrong amount or a missing file, give back an error.

**Why it matters in production.** When a server fails at 3 in the morning, the person on call reads one log line. A
wrapped error like `dispatch failed: load parcel onto Van 7: van is full` names the path of the failure; a bare
`van is full` from somewhere deep does not. Good wrapping is cheap to write and saves real time later.
:::

:::step{type=recap title="What you can do now"}
You can now:

- Wrap an error with `fmt.Errorf("...: %w", err)`, keeping its story and its identity.
- Check for a known error anywhere inside with `errors.Is`, and define sentinel errors named `Err...`.
- Return the value unchanged on every error, so a refused operation never half-happens.
- Use `defer` for clean-up that always runs, last in, first out.

:::photo{src="/lesson-images/go/go-13-notes.webp" alt="Handwritten notes about Go errors in depth: wrap with percent w, errors.Is looks inside every layer, percent v only copies text, sentinel errors start with Err, defer runs on the way out, last in first out" ai="true"}
One page of notes for this chapter.
:::

Next, chapter 14: packages, modules and JSON, so Parcel can save a van's manifest and send it anywhere.
:::

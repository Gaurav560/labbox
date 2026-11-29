:::step{type=story title="What if the language came with its own tester?"}
Every chapter so far, you pressed **Check** and LabBox told you whether your code worked. Someone wrote those checks,
in Go, with a tool every Go programmer has: `go test`. It is not a library you download. It ships with Go itself, and
every Go project in the world, including Go's own compiler, is tested with it.

In 1940 the **Tacoma Narrows Bridge** in Washington State, in the United States, opened on 1 July and fell into the
water on 7 November, twisted apart by a wind of about 65 kilometres an hour: strong, but nothing like a storm. Its
slim deck had never been tested against the way such a wind could make it twist. After it fell, engineers began
testing models of long bridges in wind tunnels before building them, and they still do: engineering learned the value
of tests the hard way.

:::photo{src="/lesson-images/go/tacoma-narrows.webp" alt="A black and white photo of the Tacoma Narrows suspension bridge breaking apart, its deck collapsing into the water" credit="Unknown photographer" license="Public domain" source="https://commons.wikimedia.org/wiki/File:Tacoma-narrows-bridge-collapse.jpg"}
The Tacoma Narrows Bridge collapsing, 7 November 1940.
:::

Tests matter more than you might think. Change one line of Parcel next month, and a delivery time could quietly show
`1 h 5 min` instead of `1 h 05 min`. Nobody notices, until a test notices for you, the moment you run it. Today you
write the tests yourself.

:::mission
Make a failing test pass by fixing `NextStop`, then write a table of tests for `FormatETA` that is good enough to catch
three bugs you cannot see.
:::
:::

:::step{type=try title="Red: a test that fails" file="17-testing/stops_test.go" line="6-16"}
Open `stops_test.go`. A test is a function whose name starts with `Test`, in a file ending in `_test.go`:

```go
func TestNextStopWrapsToTheDepot(t *testing.T) {
	if got := NextStop(2, 3); got != 0 {
		t.Errorf("NextStop(2, 3) = %d, want 0: after the last stop, back to the depot", got)
	}
}
```

Run every test in the folder:

```bash run
cd /workspace/17-testing && go test
```

```text
--- FAIL: TestNextStopWrapsToTheDepot (0.00s)
    stops_test.go:14: NextStop(2, 3) = 3, want 0: after the last stop, back to the depot
FAIL
exit status 1
FAIL	labbox/lab/17-testing	0.001s
```

First the test file itself, line by line:

- A test file sits next to the code and is part of the same package (`package eta`, line 2), so it can call
  `NextStop` directly.
- Line 4, `import "testing"`: Go's standard package for tests.
- Lines 12 to 16: a test function's name starts with `Test`, and it takes one parameter, `t *testing.T`, a pointer
  (chapter 11) to the object that records how the test went.
- Line 13 calls the code with a known input and compares the result with the answer worked out by hand.
- Line 14, `t.Errorf(...)`, reports a failure with a message (formatted like `Sprintf`) and lets the test carry on.

A failing test is called **red** (test tools often print it in red). Read the output like a sentence: the test
`TestNextStopWrapsToTheDepot` failed at `stops_test.go` line 14, and its message says what it got (3) and what it
wanted (0). `(0.00s)` is how long it took. The other test, `TestNextStopMovesOn`, passed, so it is not mentioned:
`go test` runs every test, stays quiet about the ones that pass, and only says `ok` when all of them pass. The last
line names the package and how long the whole run took.
:::

:::step{type=task task=fix_next_stop title="Your turn: make it green" file="17-testing/stops.go" line="4-8"}
Open `stops.go`. With 3 stops, the positions are 0, 1 and 2; after the last one, the van returns to the depot, 0.
Find the mistake the test points at, fix it, and run the tests again.

Your steps, in words: `index + 1` is right for every stop except the last, where it gives `count`. Make the answer
go back to 0 there. Either an `if` does it, or chapter 2's remainder `%`: `3 % 3` is 0, while `1 % 3` is 1 and
`2 % 3` is 2, so "plus one, then the remainder after dividing by `count`" goes 1, 2, 0.

```bash run
cd /workspace/17-testing && go test
```

```text
PASS
ok  	labbox/lab/17-testing	0.001s
```

That is a **green** run: every test passed. Then press **Check**. It runs your `stops.go` with tests of its own as
well, so a fix that only makes `NextStop(2, 3)` return 0 and nothing else will not pass.
:::

:::step{type=concept title="Table-driven tests"}
Go programmers rarely write one test per input. They write a **table**: a slice of cases, and one loop. Open
`eta_test.go`:

```go
func TestFormatETA(t *testing.T) {
	cases := []struct {
		minutes int
		want    string
	}{
		{45, "45 min"},
	}
	for _, c := range cases {
		got, err := FormatETA(c.minutes)
		if err != nil || got != c.want {
			t.Errorf("FormatETA(%d) = %q, %v; want %q", c.minutes, got, err, c.want)
		}
	}
}
```

- `[]struct{ minutes int; want string }{ ... }` is a slice of **anonymous structs** (struct types with no name,
  written right there, chapter 10): each row is one case, an input and the answer wanted.
- The loop runs every row through `FormatETA` and compares. `got, err :=` catches both results (chapter 7).
- Adding a case is one line. Ten edge cases cost ten lines, not ten functions.
- The message names the input, what came back, and what was wanted, so a red test explains itself.

Get the expected answer wrong, and the test tells you just as clearly. We put the case `{65, "1 h 5 min"}` into a
table and ran it:

```text
--- FAIL: TestFormatETA (0.00s)
    eta_test.go:21: FormatETA(65) = "1 h 05 min", <nil>; want "1 h 5 min"
```

(The line number is the `t.Errorf` line, so it depends on how many rows are above it.) Before blaming the code, check
the rule: minutes always have two digits. Here the **test** was wrong.
:::

:::step{type=example title="Worked example: tests for CanLoad"}
Chapter 6's `CanLoad(count, limit)` says a van may take another parcel while it holds fewer than its limit. A good
table for it:

```go
func TestCanLoad(t *testing.T) {
	cases := []struct {
		count, limit int
		want         bool
	}{
		{9, 10, true},
		{10, 10, false},
		{0, 0, false},
	}
	for _, c := range cases {
		if got := CanLoad(c.count, c.limit); got != c.want {
			t.Errorf("CanLoad(%d, %d) = %v, want %v", c.count, c.limit, got, c.want)
		}
	}
}
```

1. **Test the edges.** `9, 10` and `10, 10` sit on either side of the boundary, exactly where chapter 6's `>=` bug
   lived. `1, 10` would never have caught it.
2. **Name what each row proves**, in your head or in a comment: "one short of full", "exactly full", "no room at all".
3. Errors are tested too: `if _, err := F(-1); err == nil { t.Error("want an error") }`.
:::

:::step{type=concept title="Who tests the tests?"}
Here is a curious question. Your tests pass. Does that prove anything?

Not by itself. A table with only `{45, "45 min"}` passes on the correct code, and **also** on many broken versions
of it. We tried exactly that: we changed one character of `FormatETA`, so hours start at 120 minutes instead of 60,
and ran the starter's one-row table against it. `PASS`. The test was green on broken code.

`go test -cover` (see Go deeper) said that one-row table ran only 60% of `FormatETA`'s statements: the negative check
and the hours line never ran at all. But even 100% is not proof: a line can run in a test whose answer nobody checks.

So professionals test their tests: they break the code on purpose, one small change at a time (each broken copy is
called a **mutant**), and check that some test goes red. That is called **mutation testing**.

When you press **Check** for your next task, LabBox does exactly that. It runs your `eta_test.go` against the real
`FormatETA` (every case must pass), and then against three copies of it, each with one small bug planted inside. Each
broken copy must make your test fail.
:::

:::step{type=predict title="Guess first"}
:::question
`FormatETA` shows hours from 60 minutes up. Which **one** case best catches a bug in where hours start?
:::
- [ ] `{45, "45 min"}`
- [x] `{60, "1 h 00 min"}`
- [ ] `{200, "3 h 20 min"}`
:::explain
60 is exactly the first value that must show hours. A bug that starts hours at 120 would still pass the other two.
:::
:::

:::step{type=task task=test_eta title="Your turn: a table that catches a broken ETA"}
Read `eta.go`. Its `FormatETA(minutes)` is correct:

- under an hour: `45` gives `"45 min"`, `0` gives `"0 min"`, `59` gives `"59 min"`;
- an hour or more shows hours, with **two-digit** minutes: `60` gives `"1 h 00 min"`, `65` gives `"1 h 05 min"`, `125`
  gives `"2 h 05 min"`;
- negative minutes return an **error**.

Add cases to the table in `eta_test.go` (and a small test for the error), so that **any** of three small wrong changes
to `FormatETA` would make your tests fail. Work out each expected answer from the rules, not by running the code: if
you copy the code's answer into the test, the test can only ever agree with the code.

Your steps, in words:

1. For each rule above, add at least one row to the table: the edges especially (59 and 60, one minute either side
   of the hour), and a time a few minutes past an hour, where the two-digit rule shows.
2. Below the table's test, write a second function, `func TestFormatETARefusesNegative(t *testing.T)`, that calls
   `FormatETA(-1)` and reports with `t.Error` if the error is `nil`, like point 3 of the worked example.
3. Run `go test -v`: `-v` ("verbose") lists every test with `=== RUN` and `--- PASS`, instead of just `ok`.

```bash run
cd /workspace/17-testing && go test -v
```

All green on the real code? Then press **Check**, and LabBox will try your tests against the broken copies. If one
broken copy survives, Check tells you which kind of mistake your table missed.
:::

:::step{type=predict title="Quick check (1 of 3)"}
:::question
Which files does `go test` run tests from?
:::
- [ ] Every `.go` file
- [x] Files ending in `_test.go`, functions starting with `Test`
:::explain
Test files are compiled only by `go test`, never into your program.
:::
:::

:::step{type=predict title="Quick check (2 of 3)"}
:::question
What is the difference between `t.Errorf` and `t.Fatalf`?
:::
- [x] `Errorf` reports and carries on; `Fatalf` reports and stops this test
- [ ] There is none
:::explain
Use `Fatalf` when the rest of the test cannot make sense, like after a failed setup.
:::
:::

:::step{type=predict title="Quick check (3 of 3)"}
:::question
Every test passes. What does that prove?
:::
- [ ] The code has no bugs
- [x] The code does what these tests check, and nothing more
:::explain
Tests only prove what they check: that is why good tables cover the edges, and why mutation testing tests the tests.
:::
:::

:::step{type=deep-dive title="Go deeper: subtests, coverage, benchmarks and fuzzing"}
**Subtests.** `t.Run(name, func(t *testing.T) { ... })` inside the loop gives every row its own name in the report,
and `go test -run TestFormatETA/one_hour` runs just that one.

**Coverage.** `go test -cover` prints the share of statements your tests ran: 60% for the one-row table, 100% for
this lab's solution table. `go test -coverprofile=c.out` saves which lines ran, for a report.

**Benchmarks.** `func BenchmarkFormatETA(b *testing.B)` and `go test -bench .` measure speed.

**Fuzzing.** `func FuzzFormatETA(f *testing.F)` lets Go invent thousands of inputs looking for a crash (added in Go
1.18). All built in, no downloads.

**What tests are worth.** A bug found by a test on your own machine costs minutes. The same bug found by a customer
costs a support call, a fix in a hurry, a new release, and some trust. That difference is why teams run every test
automatically on every change, and why LabBox's Check exists.
:::

:::step{type=recap title="What you can do now"}
You can now:

- Run tests with `go test`, and read a red report: test name, file and line, got and want.
- Write tests: `func TestX(t *testing.T)` in a `_test.go` file, reporting with `t.Errorf`.
- Write table-driven tests: a slice of cases and one loop, with the edges in the table.
- Explain why passing tests are not enough, and how mutation testing checks the tests themselves.

:::photo{src="/lesson-images/go/go-17-notes.webp" alt="Handwritten notes about go test: files end in _test.go, func TestX with t testing.T, t.Errorf reports and carries on, a table of cases and one loop, test the edges, red then green, break the code to test the tests" ai="true"}
One page of notes for this chapter.
:::

That is the end of Part 3. Parcel handles errors, speaks JSON, reads files, runs from the terminal, does many things at
once and proves itself with tests. One chapter left: the capstone.
:::

:::step{type=story title="What if the language came with its own tester?"}
Every chapter so far, you pressed **Check** and LabBox told you whether your code worked. Somebody had to write those
checks. Go programmers write checks for their own code too, with a tool that every one of them has: `go test`. It is not a
library that you download. It comes with Go itself, and Go's own compiler and library are tested with it.

In 1940 the **Tacoma Narrows Bridge** in Washington State, in the United States, opened on 1 July and fell into the
water on 7 November, twisted apart by a wind of about 65 kilometres an hour: strong, but nothing like a storm. Before it
was built, nobody had tested what such a wind could do to its slim deck. The test came that autumn, with a model in a wind
tunnel. The model began to twist, and the professor who watched it said that on the real bridge this would be the end. He
finished his tests on 2 November. Five days were not enough to change anything. Today models of long bridges stand in a
wind tunnel **before** anybody builds them: engineering learned the value of early tests the hard way.

:::photo{src="/lesson-images/go/tacoma-narrows.webp" alt="A black and white photo of the Tacoma Narrows suspension bridge breaking apart, its deck collapsing into the water" credit="Unknown photographer" license="Public domain" source="https://commons.wikimedia.org/wiki/File:Tacoma-narrows-bridge-collapse.jpg"}
The Tacoma Narrows Bridge collapsing, 7 November 1940.
:::

Tests matter more than you might think. Change one line of Parcel next month, and a customer may read a wrong delivery
time without anybody noticing. A test notices for you, the moment you run it. Today you write the tests yourself.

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
FAIL	labbox/lab/17-testing	0.011s
```

First the test file itself, line by line:

- A test file sits next to the code and is part of the same package (`package eta`, line 2), so it can call
  `NextStop` directly.
- Line 4, `import "testing"`: Go's standard package for tests.
- Lines 12 to 16: a test function's name starts with `Test`, and it takes one parameter, `t *testing.T`, a pointer
  (chapter 11) to the object that records how the test went.
- Line 13 calls the code with a known input and compares the result with the answer worked out by hand.
- Line 14, `t.Errorf(...)`, reports a failure with a message (formatted like `Sprintf`) and lets the test carry on. Its
  sister `t.Fatalf` reports in the same way and then ends this test at once, for a failure after which the rest makes no
  sense.

A failing test is called **red** (test tools often print it in red). Read the output like a sentence: the test
`TestNextStopWrapsToTheDepot` failed at `stops_test.go` line 14, and its message says what it got (3) and what it
wanted (0). `(0.00s)` is how long it took. The folder has two more tests, `TestNextStopMovesOn` in this file and one in
`eta_test.go`. They passed, so they are not mentioned: `go test` runs every test, stays quiet about the ones that pass, and
only says `ok` when all of them pass. The last line names the package and how long the whole run took.
:::

:::step{type=task task=fix_next_stop title="Your turn: make it green" file="17-testing/stops.go" line="4-8"}
The red test told you what it called (`NextStop(2, 3)`), what it got (3) and what it wanted (0). A route with 3 stops has
the positions 0, 1 and 2, and after the last stop the van goes back to the depot, which is position 0:

| The van is at | The next stop, on a route with 3 stops |
|---|---|
| 0 | 1 |
| 1 | 2 |
| 2 | 0 |

Open `stops.go`, find the line that goes wrong, and repair it, for a route with any number of stops. For which rows of the
table is the old line right already? What is special about the last one? (There is a good way with chapter 4, and a short
one with a sign from chapter 2.) Then run the tests again:

```bash run
cd /workspace/17-testing && go test
```

```text
PASS
ok  	labbox/lab/17-testing	0.002s
```

That is a **green** run: every test passed. Then press **Check**.

The usual slips, each one tried on this lab's machine:

- `if index == 2` turns both tests green, but it is only right for a route with 3 stops. Check also tries routes with 5
  stops and with 1.
- A print that is left over from the hunt, like `fmt.Println("index = %d", index)`. `go test` first asks a part of
  `go vet`, and then it said `fmt.Println call has possible Printf formatting directive %d` and `[build failed]`, and ran
  no test at all. Repair such a line, or delete it.
:::

:::step{type=concept title="Table-driven tests" file="17-testing/eta_test.go" line="6-20"}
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

- `[]struct { ... }{ ... }` looks hard, so take it in two halves. The **first** braces describe a row, as the braces of a
  `type` do: a field `minutes` and a field `want`. This struct type has no name, because only this table needs it; that is
  called an **anonymous struct**. The **second** braces hold the rows. `{45, "45 min"}` is one of them: an input, and the
  answer that you want, in the order of the fields.
- The loop runs every row through `FormatETA` and compares. `got, err :=` catches both results (chapter 7).
- In the message, `%v` shows any value the way `Println` does, here the error.
- Adding a case is one line. Ten edge cases cost ten lines, not ten functions.
- The message names the input, what came back, and what was wanted, so a red test explains itself.

Get the expected answer wrong, and the test tells you just as clearly. We changed the row to `{45, "45 minutes"}` and ran
it:

```text
--- FAIL: TestFormatETA (0.00s)
    eta_test.go:17: FormatETA(45) = "45 min", <nil>; want "45 minutes"
```

Line 17 is the line with `t.Errorf`; the row itself is found by its input, 45. Before you blame the code, look at the rule
at the top of `FormatETA`: it says `45 min`. Here the **test** was wrong.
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

1. **Test the edges.** `9, 10` and `10, 10` sit on either side of the boundary, exactly where chapter 6's bug lived.
   `1, 10` would never have caught it.
2. **Name what each row proves**, in your head or in a comment: "one short of full", "exactly full", "no room at all".

Errors are tested too, and usually in a test of their own. This one is for chapter 13's `Withdraw`, which must refuse a
negative amount:

```go
func TestWithdrawRefusesNegative(t *testing.T) {
	if _, err := Withdraw(100, -50); err == nil {
		t.Error("Withdraw(100, -50) gave no error")
	}
}
```

Read the `if` slowly: the test fails when the error **is** `nil`. `t.Error` reports like `t.Errorf`, but it takes plain
values, as `Println` does.

And what if a function gives back a slice, as `TopN` in chapter 9 does? There `got != c.want` does not even compile. Go said
`invalid operation: got != c.want (slice can only be compared to nil)`. The standard library has the comparison for you:

| What comes back | The test fails when |
|---|---|
| a number, a text, a `bool`, or a struct of these | `got != c.want` |
| a slice | `!slices.Equal(got, c.want)` |
| a map | `!maps.Equal(got, c.want)` |
| a struct with a slice or a map in it | `!reflect.DeepEqual(got, c.want)` |

`slices`, `maps` and `reflect` are packages, so a test that uses them imports them. `reflect.DeepEqual` compares two values
of any type, down to the last field. It is strict: for a nil slice and an empty one, `slices.Equal` said `true` and
`reflect.DeepEqual` said `false`.
:::

:::step{type=concept title="Who tests the tests?"}
Here is a curious question. Your tests pass. Does that prove anything?

Not by itself. We wrote a weak table for `CanLoad`, with only two rows, `{3, 10, true}` and `{12, 10, false}`. On the right
code it passed. Then we broke the code on purpose and changed `count < limit` to `count <= limit`. That is chapter 6's bug
written the other way round: there `room >= 0` let one parcel too many into a full van. The table passed again: green on
broken code. With the good table from the last step, the same bug gave this:

```text
--- FAIL: TestCanLoad (0.00s)
    load_test.go:16: CanLoad(10, 10) = true, want false
    load_test.go:16: CanLoad(0, 0) = true, want false
```

Is there a number that shows how good your tests are? `go test -cover` prints the **coverage**: how many of your
statements ran during the tests. For the weak table it said `coverage: 100.0% of statements`, with the bug and without. A
line can run in a test and still be wrong, when nobody asks at the right place.

So professionals test their tests: they break the code on purpose, one small change at a time (each broken copy is
called a **mutant**), and check that some test goes red. That is called **mutation testing**.

When you press **Check** for your next task, LabBox does exactly that. It runs your tests against the real `FormatETA`
(all must pass), and then against three copies of it, each with one small mistake planted inside. Each broken copy must
turn your tests red.
:::

:::step{type=predict title="Guess first"}
:::question
`FormatETA` shows hours from 60 minutes on. Which **one** case is the best to catch a mistake in where the hours start?
:::
- [ ] `{45, "45 min"}`
- [ ] `{200, "3 h 20 min"}`
- [x] `{60, "1 h 00 min"}`
:::explain
60 is the first value that must show hours, so a mistake about the border shows there. 45 and 200 are far away from it:
they stay right, even when the border has moved.
:::
:::

:::step{type=task task=test_eta title="Your turn: a table that catches a broken ETA" file="17-testing/eta_test.go" line="6-20"}
`FormatETA(minutes)` in `eta.go` turns minutes into the text that a customer reads. This time the code is right. It has
three rules:

1. Under an hour it shows only minutes, like `45 min`.
2. From one hour on it shows hours and minutes, and the minutes always have two digits, like `2 h 05 min`.
3. Negative minutes are an error.

But `eta_test.go` has only one row, for the first rule. Write tests that notice when somebody breaks any of the three.

Which inputs do you choose? Each rule begins somewhere and ends somewhere: ask there, as the table for `CanLoad` does. Not
everything fits into the table. For the third rule you want an error, and the loop of the table takes every error for a
failure, so that rule needs a test function of its own.

Work out each expected text from the rules, not by running the code. If you copy the code's answer into the test, the test
can only ever agree with the code.

```bash run
cd /workspace/17-testing && go test -v
```

`-v` ("verbose") lists every test with `=== RUN` and `--- PASS`, instead of only `ok`. Is everything green, and is your new
test in the list?

Then play the mutant yourself. In `eta.go`, make `minutes < 60` into `minutes <= 60`, save, and run the tests again. One of
them must go red now. If all stay green, nobody asks at the border between the first two rules. Which number of minutes is
the first one that must show an hour? Give it a row. Change the line back, and break the other two rules in the same way.

Then press **Check**. When a broken copy survives, it tells you which kind of mistake your tests have missed.

The usual slips, each one tried on this lab's machine:

- Rows with 45, 90 and 125 look like a good spread, but none of them stands at the border. With `minutes <= 60` in the
  code, all three stayed green.
- The name `testNegative`, with a small t. Go does not run such a function, and it does not say a word about it. A test's
  name begins with `Test`.
- `{60, "60 min"}`: red, although the code is right. Read the rules again before you touch `eta.go`: from one hour on, it
  shows hours.
:::

:::step{type=predict title="Quick check (1 of 3)"}
:::question
Which files does `go test` run tests from?
:::
- [ ] Every `.go` file in the folder
- [x] Files whose names end in `_test.go`
- [ ] Files whose names begin with `Test`
:::explain
In these files it runs the functions whose names begin with `Test`. Test files are only for `go test`: they never become a
part of your program.
:::
:::

:::step{type=predict title="Quick check (2 of 3)"}
:::question
What is the difference between `t.Errorf` and `t.Fatalf`?
:::
- [ ] `Errorf` is only for functions that return an error, `Fatalf` for all others
- [ ] `Errorf` ends the test, `Fatalf` ends the whole run with all the other tests
- [x] `Errorf` reports and carries on, `Fatalf` reports and ends this test
:::explain
Use `Fatalf` when the rest of the test makes no sense any more, for example when a file it needs could not be opened. The
other tests still run.
:::
:::

:::step{type=predict title="Quick check (3 of 3)"}
:::question
Every test passes. What does that prove?
:::
- [x] The code does what these tests ask for
- [ ] The code has no mistakes any more
- [ ] Every line of the code has run at least once
:::explain
Tests only prove what they ask. That is why good tables ask at the edges, and why mutation testing tests the tests. How
many lines have run is what the coverage says, and that is less than it sounds.
:::
:::

:::step{type=deep-dive title="Go deeper: fakes, subtests, coverage, benchmarks and fuzzing"}
**Fakes.** Some code is hard to test, because it asks something that you cannot control: a clock, a server, a van in the
traffic. If it asks through an interface (chapter 12), a test can hand it a stand-in. Suppose Parcel has this function:

```go
func Promise(d Deliverer, km int) (string, error) {
	return FormatETA(d.MinutesFor(km))
}
```

Its test needs no bike and no van. It brings a vehicle that always needs as many minutes as the test wants:

```go
type always int

func (a always) MinutesFor(km int) int { return int(a) }

func TestPromise(t *testing.T) {
	if got, err := Promise(always(60), 10); err != nil || got != "1 h 00 min" {
		t.Errorf("Promise for 60 minutes = %q, %v", got, err)
	}
}
```

`always` is called a **fake**. It has the one method that `Deliverer` asks for, and `Promise` cannot tell the difference. We
ran it, and it was green. With `always(-1)`, a second test asked what happens when a vehicle talks nonsense. No real van
would have done us that favour.

**Subtests.** `t.Run(c.want, func(t *testing.T) { ... })` inside the loop gives every row its own name in the report, such as
`TestFormatETA/1_h_00_min`. Then `go test -v -run TestFormatETA/1_h` runs just that row.

**Coverage.** With the starter's single row, `go test -cover` says `coverage: 66.7% of statements` for this folder: the line
for negative minutes and the line for hours never ran. A low number is a useful warning. A high one is no proof, as you
saw. `go test -coverprofile=c.out` saves which lines ran, for a report.

**Benchmarks** measure speed. They stand in a `_test.go` file too, and `go test -bench .` runs them:

```go
func BenchmarkFormatETA(b *testing.B) {
	for b.Loop() {
		FormatETA(125)
	}
}
```

Go repeats the loop for about a second. We got `5803393` laps and `210.2 ns/op`: 210 nanoseconds, billionths of a second, for
one call.

**Fuzzing.** You choose the rows of a table. In a fuzz test, Go invents the inputs, thousands of them, and you say what must
be true for every one:

```go
func FuzzFormatETA(f *testing.F) {
	f.Add(45)
	f.Fuzz(func(t *testing.T, minutes int) {
		got, err := FormatETA(minutes)
		if err == nil && !strings.HasSuffix(got, " min") {
			t.Errorf("FormatETA(%d) = %q", minutes, got)
		}
	})
}
```

`f.Add` gives it a first example. We planted a silly bug, a wrong text for exactly 37 minutes, and ran
`go test -fuzz FuzzFormatETA -fuzztime 10s`. It needed a fraction of a second: `FormatETA(37) = "soon"`. Go also saved the 37
in a file, and from then on a plain `go test` tried it every time. All of this is built in, with no downloads.

**What tests are worth.** A bug found by a test on your own machine costs minutes. The same bug found by a customer
costs a support call, a fix in a hurry, a new release, and some trust. That difference is why teams run every test
automatically on every change, and why LabBox's Check exists.
:::

:::step{type=recap title="What you can do now"}
You can now:

- Run tests with `go test`, and read a red report: test name, file and line, got and want.
- Write tests: `func TestX(t *testing.T)` in a `_test.go` file, reporting with `t.Errorf`.
- Write table-driven tests: a slice of cases and one loop, with the edges in the table.
- Compare whatever comes back: `!=`, `slices.Equal`, `maps.Equal` or `reflect.DeepEqual`.
- Explain why passing tests are not enough, and how mutation testing checks the tests themselves.

:::photo{src="/lesson-images/go/go-17-notes.webp" alt="Handwritten notes about go test: files end in _test.go, func TestX with t testing.T, t.Errorf reports and carries on, a table of cases and one loop, test the edges, red then green, break the code to test the tests" ai="true"}
One page of notes for this chapter.
:::

That is the end of Part 3. Parcel handles errors, speaks JSON, reads files, runs from the terminal, does many things at
once and proves itself with tests. One chapter left: the capstone.
:::

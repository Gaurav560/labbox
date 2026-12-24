:::step{type=story title="How many kinds of loop does a language need?"}
A **loop** repeats some lines of code: once for each parcel in a van, or until the fuel runs out. Most languages have
several kinds of loop, each with a name of its own (Python has two, C has three, Java has four), and you have to pick the
right one.

Go has **one**. It is called `for`, and it does every job the others do. That is Go all over: fewer features, each one
doing more, so every Go program reads the same way. Today Parcel goes through its whole van, parcel by parcel, with
that single loop in three different shapes.

:::mission
Write `SumTo`, which adds up 1 to n, and `CountVowels`, which counts the vowels in a street name.
:::
:::

:::step{type=try title="A van, stop by stop" file="05-loops/route.go" line="9-24"}
Open `route.go`. The same `for`, three ways:

```go
weights := []int{4, 12, 7}
total := 0
for i := 0; i < len(weights); i++ {
	total += weights[i]
	fmt.Printf("stop %d: %d kg so far\n", i+1, total)
}

for i, w := range weights {
	fmt.Println(i, w)
}

fuel := 10
for fuel > 0 {
	fuel -= 4
}
fmt.Println("fuel left:", fuel)
```

```bash run
cd /workspace/05-loops && go run route.go
```

```text
stop 1: 4 kg so far
stop 2: 16 kg so far
stop 3: 23 kg so far
0 4
1 12
2 7
fuel left: -2
```

Three loops, three blocks of output. Before reading them, two small pieces of code:

- `[]int{4, 12, 7}` is a **slice**, a list, like chapter 1's `[]string`, but of whole numbers (chapter 7 is all about
  slices). `weights[0]` is 4, `weights[1]` is 12 and `weights[2]` is 7.
- `total += weights[i]` is short for `total = total + weights[i]`: add to what is already there. In the same way,
  `fuel -= 4` means `fuel = fuel - 4`.

The next two steps take each loop apart.
:::

:::step{type=concept title="Repeating with a counter" file="05-loops/route.go" line="11-14"}
The first shape is the classic counting loop, with three parts separated by `;`:

```go
for i := 0; i < len(weights); i++ {
	// runs once for each i
}
```

1. `i := 0` runs once, at the start: positions begin at 0.
2. `i < len(weights)` is checked **before every lap**; when it is false, the loop ends.
3. `i++` (add 1 to `i`) runs **after every lap**.

Each time the body runs is called one **lap** (programmers also say one **iteration**). Here is every lap of the
first loop in `route.go`, lines 11 to 14:

:::trace{title="the counting loop over 4, 12, 7"}
| Lap | `i` | `i < 3`? | `weights[i]` | `total` after | Printed |
|---|---|---|---|---|---|
| 1 | 0 | yes | 4 | 4 | `stop 1: 4 kg so far` |
| 2 | 1 | yes | 12 | 16 | `stop 2: 16 kg so far` |
| 3 | 2 | yes | 7 | 23 | `stop 3: 23 kg so far` |
| end | 3 | no | | 23 | the loop ends |
:::

So `i` is 0, 1, 2, and then 3 fails the check. Three laps for three parcels. The print says `i+1` because people
count stops from 1 while positions count from 0.

:::picture{name="running-track"}
The counter marks each lap until the runner reaches the finish line.
:::
:::

:::step{type=concept title="range, and the loop with only a condition" file="05-loops/route.go" line="16-24"}
**range** hands you each item with its position:

```go
for i, w := range weights { ... }   // i is the position, w the weight
for _, w := range weights { ... }   // only the weight: _ throws the position away
for i := range weights { ... }      // only the position
```

`range` does the counting for you: no start, no check, no `i++`, and no way to step past the end. The second loop
in `route.go` (lines 16 to 18) printed each position and weight: `0 4`, `1 12`, `2 7`.

Look twice at the third form. With **one** name you get the position, whatever you call it. We wanted the total weight and
wrote `for w := range weights { total += w }`. Go did not complain, because a position is a whole number too, and the
total was `3`: that is 0 + 1 + 2, and not 4 + 12 + 7. When you want the items, write two names.

Go's rule about unused variables applies here too. We wrote `for i, w := range weights` and printed only `w`, and
Go refused: `declared and not used: i`. The blank `_` from chapter 2 says "I do not need it".

**A condition alone** is Go's `while`: `for fuel > 0 { ... }` repeats while it is true. (Go has no `while` keyword: we
tried `while len(weights) > 0 { }` and Go answered `syntax error: unexpected name len at end of statement`, because
it read `while` as an ordinary name.) Notice the last line of the output: fuel went 10, 6, 2, then -2. The check
happens **before** each lap: with 2 litres left, `2 > 0` is true, so one more lap ran and took 4. Loops end at the
check, not in the middle.

And `for { ... }` with nothing at all loops forever, until a `break` (which leaves the loop) or a `return` gets out.

Sooner or later you will write a loop that never ends without wanting it: everybody does. The terminal then seems to
hang, or the same line runs past again and again. Click into the terminal and press **Ctrl + C**. That stops the
program, and you can look for the reason in peace: which value should have changed inside the loop, so that the check
becomes false?

The one `for`, in all its shapes:

| Shape | Looks like | Other languages call it |
|---|---|---|
| three parts | `for i := 0; i < n; i++ { }` | `for` |
| range | `for _, w := range weights { }` | for each |
| a condition | `for fuel > 0 { }` | `while` |
| nothing | `for { }` | an endless loop, left with `break` |
:::

:::step{type=example title="Worked example: count the heavy parcels"}
How many parcels weigh 10 kg or more? (Only to read, it is not in your folder.)

```go
func CountHeavy(weights []int) int {
	count := 0
	for _, w := range weights {
		if w >= 10 {
			count++
		}
	}
	return count
}

CountHeavy([]int{4, 12, 7, 15})   // 2
```

:::trace{title="CountHeavy with 4, 12, 7, 15"}
| w | w >= 10? | count |
|---|---|---|
| 4 | no | 0 |
| 12 | yes | 1 |
| 7 | no | 1 |
| 15 | yes | 2 |
:::

1. Start the counter at 0, before the loop.
2. Inside the loop, decide (chapter 4) and add one when it fits.
3. Return the counter **after** the loop, once every item has been looked at.

**Why must the counter be made before the loop?** A variable lives only inside the curly brackets in which it was made.
At the closing `}` it is gone. (`w` lives like that too: the loop makes it, and below the loop it does not exist.) We
moved `count := 0` into the loop, and Go refused to compile the last line, `return count`: `undefined: count`. Down
there, outside the loop, nothing has that name any more.

There is a trap right beside this rule. We kept `count := 0` before the loop, and wrote it once more inside. That
compiles, and the answer is 0. Inside new curly brackets `:=` makes a **new** variable, even when the name exists
outside, so now there were two with the same name. The inner one did the counting, and it was gone after every lap. The
outer one, which `return` gives back, never changed. So remember: `:=` makes a variable, and `=`, `+=` or `++` change
one that is there already.
:::

:::step{type=predict title="Guess first"}
:::question
`total := 0; for i := 1; i <= 3; i++ { total += i }`. What is `total` after the loop?
:::
- [x] `6`
- [ ] `3`
- [ ] `10`
:::explain
`i` is 1, 2 and 3 (`<=` includes 3), so the total is 1 + 2 + 3 = 6.
:::
:::

:::step{type=task task=sum_to title="Your turn: add up 1 to n" file="05-loops/loops.go" line="4-7"}
Open `loops.go`. `SumTo(n)` should add up all whole numbers from 1 to `n`:

- `SumTo(5)` is 1 + 2 + 3 + 4 + 5, so it gives `15`.
- `SumTo(100)` gives `5050`.
- `SumTo(0)` gives `0`, and so does every number below 0.

The worked example counted; now you add up. Three things to decide before you write: where the total is made, at which
number the loop starts, and which number must be the last one it takes. Then give the total back, once the loop is done.

Do you need an `if` for 0 and for the negative numbers? Look at the check of your loop. Go asks it before the first
lap too. When it is false right away, the loop never runs, and the total is still what it was at the start.

```bash run
cd /workspace/05-loops && go run run.go
```

The first line should read `15 5050 0`. Then press **Check**.

The usual slips, each one tried on this lab's machine:

- Stopping one lap too early, with `<` where `<=` is needed: the last number is left out, and `SumTo(5)` gives `10`.
- Making the total inside the loop, with `total := 0` there: Go answers `undefined: total` at the `return`, because
  the variable ended with the loop, as in the worked example. With one `total := 0` before the loop and a second one
  inside, the program runs and prints `0 0 0`.
- Setting the total back to 0 on every lap, with `total = 0` inside the loop: only the last number is left, and
  `SumTo(5)` gives `5`.

(A story told about the mathematician Carl Friedrich Gauss says he added 1 to 100 as a schoolboy in seconds: 50 pairs
that each make 101, so 5050. We checked: `100*101/2` and the loop both give 5050.)
:::

:::step{type=concept title="Looking at text one character at a time"}
`range` over a string gives each character, as a **rune** (chapter 3's deep dive):

```go
for _, r := range "Pune" {
	fmt.Println(string(r))   // P, then u, then n, then e
}
```

`r` is a rune, which is a number: printed as it is, the four runes of `"Pune"` came out as `80 117 110 101` (we
tried it). `string(r)` turns the number back into its character. The numbers come from **Unicode**, the world's list
of characters, where `P` is 80 and a small `u` is 117. Capital and small letters have different numbers, so `'A'` and
`'a'` are not equal.

Two questions come up again and again when you walk through a text.

**Is this character one of these?** `strings.ContainsRune(".,!?", r)` is `true` when the rune `r` is one of the four
characters in the string (it needs `import "strings"`). A `switch` can ask the same question. In single quotes, each of
these is a rune:

```go
switch r {
case '.', ',', '!', '?':
	marks++
}
```

In a loop over the text `"Stop! Really? Yes."` this counted 3 punctuation marks.

**Capital or small?** `'A'` and `'a'` are two different runes, so a question about `'a'` says no to an `'A'`.
`unicode.ToLower(r)` gives you the small version of one rune (it needs `import "unicode"`), and
`strings.ToLower("PUNE")` makes a whole string small: `pune`. A character that has no small version, like `!`, stays
as it is.
:::

:::step{type=task task=count_vowels title="Your turn: count the vowels" file="05-loops/loops.go" line="9-12"}
`CountVowels(text)`, in the same file, says how many letters of a text are vowels: a, e, i, o or u, small or capital.

- `CountVowels("Hello World")` gives `3`.
- `CountVowels("AEIOU")` gives `5`.
- `CountVowels("rhythm")` gives `0`.

You have seen all the parts: a counter that grows inside a loop (the worked example), a loop over the characters of a
text, and two ways to ask whether a character is one of several (the last step). Pick the way you like better. What is
left for you to decide: where do you make the letters small, so that an `A` counts like an `a`? The package you use
needs its import at the top of the file.

```bash run
cd /workspace/05-loops && go run run.go
```

The second line should read `3 0`. Then press **Check**.

The usual slip, tried on this lab's machine: forgetting to make the letters small. `"Hello World"` still gives `3`
(its vowels are already small), so `run.go` looks right, but `"AEIOU"` gives `0`. That is why Check tries capitals
too.
:::

:::step{type=example title="Worked example: a loop inside a loop"}
One more shape, because you will meet it soon: the body of a loop can hold another loop. Two vans, three stops each
(only to read, it is not in your folder):

```go
for van := 1; van <= 2; van++ {
	for stop := 1; stop <= 3; stop++ {
		fmt.Println("van", van, "stop", stop)
	}
	fmt.Println("van", van, "is back")
}
```

The inner loop is an instruction like any other, so Go runs it **from start to end in every lap of the outer loop**.
Press Play and watch `stop`:

:::trace{title="two vans, three stops each"}
| `van` | `stop` | Printed | What happens |
|---|---|---|---|
| 1 | 1 | `van 1 stop 1` | the outer loop starts; the inner loop starts |
| 1 | 2 | `van 1 stop 2` | only the inner loop goes on |
| 1 | 3 | `van 1 stop 3` | the last lap of the inner loop |
| 1 | | `van 1 is back` | the inner loop is over; `stop` is gone |
| 2 | 1 | `van 2 stop 1` | next lap outside; the inner loop starts again at 1 |
| 2 | 2 | `van 2 stop 2` | the inner loop goes on |
| 2 | 3 | `van 2 stop 3` | its last lap again |
| 2 | | `van 2 is back` | both loops are over |
:::

- `stop := 1` runs again in every lap of the outer loop. That is why each van starts at its stop 1.
- The laps multiply: 2 vans times 3 stops are 6 laps of the inner loop. With 100 vans and 100 stops it would be 10,000.
- The inner body can use both variables. The line "is back" stands outside the inner loop, so it can use only `van`.
:::

:::step{type=predict title="Quick check (1 of 3)"}
:::question
How do you write a `while` loop in Go?
:::
- [ ] `while fuel > 0 { }`
- [ ] `for while fuel > 0 { }`
- [x] `for fuel > 0 { }`
:::explain
`for` with only a condition is Go's `while`. The word `while` does not exist in Go.
:::
:::

:::step{type=predict title="Quick check (2 of 3)"}
:::question
`for i, w := range weights { fmt.Println(w) }`. What happens?
:::
- [ ] It prints every weight
- [x] It does not compile
- [ ] It prints every position with its weight
:::explain
`i` gets a value and nobody uses it: `declared and not used: i`. Write `for _, w := range weights` when you do not need
the position.
:::
:::

:::step{type=predict title="Quick check (3 of 3)"}
:::question
Where should `total := 0` go, to add up a list?
:::
- [x] Before the loop
- [ ] Inside the loop, as its first line
- [ ] After the loop, just before the `return`
:::explain
A variable that is made inside the loop's curly brackets is gone after them, so `return total` below the loop would not
even compile: `undefined: total`. Made before the loop, it lives through every lap, and the `return` can still use it.
:::
:::

:::step{type=deep-dive title="Go deeper: break, continue, labels and range over a number"}
**break and continue.** `break` leaves the loop at once; `continue` skips the rest of this lap and goes to the
next one. A loop over 0 to 9 that says `continue` when `i == 2` and `break` when `i == 5` printed `0 1 3 4`: 2 was
skipped, and the loop stopped at 5.

**Labels.** In a loop inside a loop, a plain `break` leaves only the inner one. A **label**, a name followed by a colon
and written before a loop, can be the target of a `break`: `outer: for ... { for ... { break outer } }` leaves both
loops at once.

**range over a number.** Since Go 1.22 (2024), `for i := range 3` counts 0, 1, 2. We ran it: `0 1 2`.

**What loops cost.** A loop's time grows with the number of laps. Adding 1 to n with a loop does n additions;
the formula `n*(n+1)/2` does one multiplication and one division, whatever n is. For 100 numbers the difference is
too small to notice, but the habit of asking "how many laps?" is the start of making programs fast. Chapter 9 meets a
case where it matters.
:::

:::step{type=recap title="What you can do now"}
You can now:

- Count with `for i := 0; i < n; i++`, and know the check runs before every lap.
- Walk through every item with `for _, w := range items`, and know that a single name gets the positions.
- Repeat while a condition holds with `for condition { }`.
- Keep a running total or a count: start before the loop, add inside, return after.
- Explain why a variable made inside `{ }` cannot be used after the `}`.
- Read a loop inside a loop: the inner one runs from start to end in every lap of the outer one.
- Stop a program that never ends, with Ctrl + C.

:::photo{src="/lesson-images/go/go-05-notes.webp" alt="Handwritten notes about Go loops: one loop called for, for i colon equals 0, for range gives position and item, underscore when you do not need one, for with a condition is while, total before the loop" ai="true"}
One page of notes for this chapter.
:::

Next, chapter 6: finding bugs, and how to read a Go panic.
:::

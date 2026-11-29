:::step{type=story title="How many kinds of loop does a language need?"}
A **loop** repeats some lines of code: once for each parcel in a van, or until the fuel runs out. Most languages
give you a collection of loops. Java has four kinds (`for`, the "for each" `for`, `while` and `do`...`while`).
JavaScript has five (`for`, `for`...`in`, `for`...`of`, `while` and `do`...`while`).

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

:::step{type=concept title="Repeating with a counter"}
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

:::step{type=concept title="range, and the loop with only a condition"}
**range** hands you each item with its position:

```go
for i, w := range weights { ... }   // i is the position, w the weight
for _, w := range weights { ... }   // only the weight: _ throws the position away
```

`range` does the counting for you: no start, no check, no `i++`, and no way to step past the end. The second loop
in `route.go` (lines 16 to 18) printed each position and weight: `0 4`, `1 12`, `2 7`.

Go's rule about unused variables applies here too. We wrote `for i, w := range weights` and printed only `w`, and
Go refused: `declared and not used: i`. The blank `_` from chapter 2 says "I do not need it".

**A condition alone** is Go's `while`: `for fuel > 0 { ... }` repeats while it is true. (Go has no `while` keyword: we
tried `while len(weights) > 0 { }` and Go answered `syntax error: unexpected name len at end of statement`, because
it read `while` as an ordinary name.) Notice the last line of the output: fuel went 10, 6, 2, then -2. The check
happens **before** each lap: with 2 litres left, `2 > 0` is true, so one more lap ran and took 4. Loops end at the
check, not in the middle.

And `for { ... }` with nothing at all loops forever, until a `break` or a `return` gets out.

The one `for`, in all its shapes:

| Shape | Looks like | Other languages call it |
|---|---|---|
| three parts | `for i := 0; i < n; i++ { }` | `for` |
| range | `for i, w := range weights { }` | for each |
| a condition | `for fuel > 0 { }` | `while` |
| nothing | `for { }` | an endless loop, left with `break` |
:::

:::step{type=example title="Worked example: count the heavy parcels"}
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
:::

:::step{type=predict title="Guess first"}
:::question
`total := 0; for i := 1; i <= 3; i++ { total += i }`. What is `total` after the loop?
:::
- [ ] `3`
- [x] `6`
- [ ] `10`
:::explain
`i` is 1, 2 and 3 (`<=` includes 3), so the total is 1 + 2 + 3 = 6.
:::
:::

:::step{type=task task=sum_to title="Your turn: add up 1 to n" file="05-loops/loops.go" line="4-7"}
Open `loops.go` and make `SumTo(n)` give back 1 + 2 + ... + n. When `n` is 0 or less, give back `0`.

`SumTo(5)` gives `15`, `SumTo(100)` gives `5050`, and `SumTo(0)` gives `0`.

Your steps, in words:

1. Before the loop, make a running total that starts at 0.
2. A counting loop where `i` starts at 1 and goes up to **and including** `n`, adding `i` to the total each lap.
3. After the loop, return the total.

You do not need an `if` for 0 or negative numbers: when `n` is 0, the check `1 <= 0` is false before the first lap,
so the loop never runs and the total stays 0.

```bash run
cd /workspace/05-loops && go run run.go
```

The first line should read `15 5050 0`. Then press **Check**.

The usual slips, each one tried on this lab's machine:

- `i < n` instead of `i <= n`: the last number is left out, and `SumTo(5)` gives `10`.
- Making the total inside the loop: it starts again at 0 on every lap, so only the last number is left, and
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

Two ways to ignore capitals, from two standard packages:

- `strings.ToLower("PUNE")` makes a whole string small first (`import "strings"`); `unicode.ToLower(r)` does the
  same for one rune (`import "unicode"`).
- `strings.ContainsRune("aeiou", r)` asks whether one character appears in a string, so it answers "is this a
  vowel?". A `switch` with `case 'a', 'e', 'i', 'o', 'u':` works too: in single quotes, each one is a rune.
:::

:::step{type=task task=count_vowels title="Your turn: count the vowels" file="05-loops/loops.go" line="9-12"}
In `loops.go`, make `CountVowels(text)` count the vowels (a, e, i, o, u) in either case.

`CountVowels("Hello World")` gives `3`, `CountVowels("AEIOU")` gives `5`, and `CountVowels("rhythm")` gives `0`.

Your steps, in words:

1. Import `unicode` (or `strings`) at the top of the file.
2. Start a count at 0, then `range` over `text`, one rune at a time.
3. Make each rune small, ask whether it is one of the five vowels, and add one when it is.
4. Return the count after the loop.

```bash run
cd /workspace/05-loops && go run run.go
```

The second line should read `3 0`. Then press **Check**.

The usual slip, tried on this lab's machine: forgetting to make the letters small. `"Hello World"` still gives `3`
(its vowels are already small), so `run.go` looks right, but `"AEIOU"` gives `0`. That is why Check tries capitals
too.
:::

:::step{type=predict title="Quick check (1 of 3)"}
:::question
How do you write a `while` loop in Go?
:::
- [ ] `while fuel > 0 { }`
- [x] `for fuel > 0 { }`
- [ ] Go cannot do it
:::explain
`for` with only a condition is Go's `while`.
:::
:::

:::step{type=predict title="Quick check (2 of 3)"}
:::question
`for i, w := range weights { fmt.Println(w) }`. What does Go say?
:::
- [ ] It prints every weight
- [x] A compile error: `i` is declared and not used
:::explain
Write `for _, w := range weights` when you do not need the position.
:::
:::

:::step{type=predict title="Quick check (3 of 3)"}
:::question
Where should `total := 0` go, to add up a list?
:::
- [x] Before the loop
- [ ] Inside the loop
:::explain
Inside the loop it would be reset on every lap, and only the last item would count.
:::
:::

:::step{type=deep-dive title="Go deeper: break, continue, labels and range over a number"}
**break and continue.** `break` leaves the loop at once; `continue` skips the rest of this lap and goes to the
next one. A loop over 0 to 9 that says `continue` when `i == 2` and `break` when `i == 5` printed `0 1 3 4`: 2 was
skipped, and the loop stopped at 5.

**Labels.** A **label** is a name followed by a colon, written before a loop: `outer: for ... { for ... { break outer } }`
breaks out of both loops at once, where a plain `break` would leave only the inner one.

**range over a number.** Since Go 1.22 (2024), `for i := range 3` counts 0, 1, 2. We ran it: `0 1 2`.

**Stuck?** A loop whose condition never becomes false runs forever. Press **Ctrl + C** in the terminal to stop it.

**What loops cost.** A loop's time grows with the number of laps. Adding 1 to n with a loop does n additions;
the formula `n*(n+1)/2` does one multiplication and one division, whatever n is. For 100 numbers the difference is
too small to notice, but the habit of asking "how many laps?" is the start of making programs fast. Chapter 9 meets a
case where it matters.
:::

:::step{type=recap title="What you can do now"}
You can now:

- Count with `for i := 0; i < n; i++`, and know the check runs before every lap.
- Walk through every item with `for _, w := range items`, using `_` for what you do not need.
- Repeat while a condition holds with `for condition { }`.
- Keep a running total or a count: start before the loop, add inside, return after.

:::photo{src="/lesson-images/go/go-05-notes.webp" alt="Handwritten notes about Go loops: one loop called for, for i colon equals 0, for range gives position and item, underscore when you do not need one, for with a condition is while, total before the loop" ai="true"}
One page of notes for this chapter.
:::

Next, chapter 6: finding bugs, and how to read a Go panic.
:::

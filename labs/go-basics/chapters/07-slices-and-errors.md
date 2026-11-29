:::step{type=story title="Where are Go's exceptions?"}
Python has `try` and `except`. Java and JavaScript have `try` and `catch`. When something goes wrong in those
languages, the code **throws** an **exception**: a special object that describes the problem. It flies up out of
the function, and out of the function that called it, and so on, until some code that wrote `catch` (or `except`)
catches it. If nobody does, the program stops.

Go has none of that. No `try`, no `catch`, no throwing. So what happens when Parcel reads a weight typed as `twelve`?
The answer is so simple it surprises people: the function **hands the error back to you**, as its second result
(chapter 2's two answers), like any other value, and you decide what to do with it, right there, on the next line. Go
programmers love it and joke about it in equal measure, and by the end of this chapter you will see why.

Errors come with their best friend: the **slice**, Go's list that grows.

:::mission
Write `Total`, which adds up a slice of prices, and `ParseAmount`, which reads an amount like "12.50" or hands back an
error.
:::
:::

:::step{type=try title="A slice that grows" file="07-slices-and-errors/slices.go" line="9-14"}
Open `slices.go`:

```go
var weights []int
fmt.Println(weights, len(weights), weights == nil)
weights = append(weights, 4)
weights = append(weights, 12, 7)
fmt.Println(weights, len(weights), weights[0], weights[len(weights)-1])
fmt.Println(weights[1:3])
```

```bash run
cd /workspace/07-slices-and-errors && go run slices.go
```

```text
[] 0 true
[4 12 7] 3 4 7
[12 7]
```

Read it line by line:

- Line 9, `var weights []int`, makes a slice variable without giving it a value. In Go, every variable that is not
  given a value starts at its type's **zero value**: `0` for an `int`, `""` for a string, `false` for a `bool`, and
  `nil` for a slice. **`nil`** is Go's word for "nothing here yet". A nil slice works fine: line 10 printed `[]`, its
  length `0`, and `true` for `weights == nil`.
- Line 11, `append(weights, 4)`, gives back a slice with 4 added at the end. It does not change `weights` by itself,
  so you store the result: `weights = append(weights, 4)`. (We tried `append(weights, 4)` alone, and Go refused:
  `append(weights, 4) (value of type []int) is not used`.)
- Line 12 shows `append` takes several values at once: 12 and 7.
- Line 13 prints the slice, its length `3`, the first item `weights[0]` (`4`) and the last one,
  `weights[len(weights)-1]` (`7`). The last position is always the length minus one, because positions start at 0.
- Line 14, `weights[1:3]`, is a **slice of the slice**: from position 1 up to, **not including**, position 3, so
  positions 1 and 2: `[12 7]`. Asking past the end panics: `w[1:5]` on these three items gave
  `slice bounds out of range [:5] with capacity 3` (chapter 9 explains capacity).
:::

:::step{type=example title="Worked example: the heaviest parcel"}
```go
func Heaviest(weights []int) int {
	best := 0
	for _, w := range weights {
		if w > best {
			best = w
		}
	}
	return best
}
```

1. `range` over the slice gives each weight (chapter 5).
2. Keep the best so far, starting at 0, which is also the answer for an empty slice: with no items, the loop never
   runs. (Chapter 6's `heaviest` started from `weights[0]` instead, and panicked on an empty van.)
3. `Total` is the same shape, with `+=` instead of a comparison.
:::

:::step{type=task task=total title="Your turn: add up prices" file="07-slices-and-errors/till.go" line="4-7"}
Open `till.go` (the depot's little counter, which sells boxes and tape, and snacks for the drivers) and make `Total(prices)` return the sum of a
slice of prices in paise (chapter 3: whole paise keep money exact). An empty slice gives `0`.

`Total([]int{1500, 2000})` gives `3500`.

Your steps, in words: a total that starts at 0, a `range` loop over `prices` that adds each price, and the total
returned after the loop.

```bash run
cd /workspace/07-slices-and-errors && go run run.go
```

The first line should read `3500`. Then press **Check**.
:::

:::step{type=concept title="An error is just a value" file="07-slices-and-errors/errors.go" line="12-19"}
Open `errors.go`. `strconv.Atoi` turns text into an int, and gives back **two** things:

```go
for _, text := range []string{"42", "twelve", "7"} {
	n, err := strconv.Atoi(text)
	if err != nil {
		fmt.Println("problem:", err)
		continue
	}
	fmt.Println("parcel weighs", n, "kg")
}
```

```bash run
cd /workspace/07-slices-and-errors && go run errors.go
```

```text
parcel weighs 42 kg
problem: strconv.Atoi: parsing "twelve": invalid syntax
parcel weighs 7 kg
```

`strconv` is the standard package for converting text to numbers and back ("string conversion"), and `Atoi` means
"ASCII to integer", a name borrowed from the C language. Line by line:

- Line 13, `n, err := strconv.Atoi(text)`, catches two results: the number, and a value of type **`error`**. When the
  text is a proper whole number, `err` is `nil`, meaning "no error".
- Line 14, `if err != nil`, asks "did something go wrong?". For `"twelve"` it did: `err` holds a description, and
  line 15 prints it. The message names the function, the text it was given in quotes, and the reason.
- Line 16, `continue` (chapter 5's deep dive), skips the rest of this lap, so the bad weight is never printed as a
  weight, and the loop carries on with `"7"`.

No crash, no exception. `if err != nil` is one of the most common lines in Go code: you check it, deal with it, and
carry on.

:::picture{name="result-and-note"}
Every call hands back two things: the result, and a note saying whether anything went wrong.
:::
:::

:::step{type=example title="Worked example: your own error"}
```go
var errWeight = errors.New("weight must be 1 to 50 kg")

func ParseWeight(text string) (int, error) {
	kg, err := strconv.Atoi(strings.TrimSpace(text))
	if err != nil || kg < 1 || kg > 50 {
		return 0, errWeight
	}
	return kg, nil
}
```

1. `errors.New` makes an error value with your own message (`import "errors"`). Making it once, outside the function,
   in a package-level `var`, means every failure hands back the same error value.
2. The result types `(int, error)` promise two results. On failure, return the **zero value** (`0`) together with
   the error. On success, the value with `nil`.
3. `strings.TrimSpace` removes spaces (and tabs and new lines) at both ends first, because `Atoi` itself refuses
   them: we tried `strconv.Atoi(" 7")` and it gave `parsing " 7": invalid syntax`.
4. `||` joins the three ways to fail: not a number, too small, too big.
5. The caller checks `err` first, every time. Bad input never panics; it comes back as an error.

For the next task you also need **`strings.Cut(text, ".")`**: it splits text at the first dot and gives back
**three** results, the part before, the part after, and a `bool` that says whether there was a dot at all. We ran it:

| Call | Before | After | Found a dot? |
|---|---|---|---|
| `strings.Cut("12.50", ".")` | `"12"` | `"50"` | `true` |
| `strings.Cut("7", ".")` | `"7"` | `""` | `false` |
| `strings.Cut("1.2.3", ".")` | `"1"` | `"2.3"` | `true` |
:::

:::step{type=predict title="Guess first"}
:::question
`n, err := strconv.Atoi("12a")`. What are `n` and `err`?
:::
- [ ] `12` and `nil`
- [x] `0` and an error
- [ ] The program panics
:::explain
Bad input comes back as an error, with the zero value for the number. Go functions panic only for real bugs.
:::
:::

:::step{type=task task=parse_amount title="Your turn: read an amount" file="07-slices-and-errors/till.go" line="9-13"}
In `till.go`, make `ParseAmount(text)` turn `"12.50"` into `1250` and `"7"` into `700` (paise). Anything else, like `""`,
`"abc"`, `"1.5"`, `"-3"` or `"12.505"`, returns `0` and a non-nil error.

Your steps, in words:

1. Import `errors`, `strconv` and `strings`, and make one error value with `errors.New` and a helpful message.
2. Cut the text at the dot with `strings.Cut`: rupees before, paise after, and whether there was a dot.
3. If there was a dot, the paise part must be exactly two characters (`len(paiseText) != 2` means fail).
4. Turn the rupees into an int with `strconv.Atoi`. Fail on an error, and on a negative number.
5. If there was a dot, turn the paise into an int the same way, and fail on an error.
6. Return `rupees*100 + paise` and `nil`. Every failure returns `0` and your error.

```bash run
cd /workspace/07-slices-and-errors && go run run.go
```

The last two lines should read `1250 <nil>` and then `0` followed by your error's message. Before you start, both
show `0 <nil>`. Then press **Check**; it also tries `"0.05"`, `"120.00"` and `"1.ab"`.

We wrote a first try that only did steps 2, 4 and 5 (no length check, no negative check) and fed it the task's bad
inputs. It caught `""`, `"abc"` and `"1.ab"`, and quietly got three wrong, with no error at all:

| Input | First try gave | Why it is wrong |
|---|---|---|
| `"1.5"` | `105` | `"5"` was read as 5 paise; it means 50. That is why the paise need two digits. |
| `"-3"` | `-300` | `Atoi` accepts a minus sign; an amount cannot be negative. |
| `"12.505"` | `1705` | `"505"` paise was added as 5 rupees and 5 paise. |

These are logic bugs (chapter 6): no panic, just wrong money. Steps 3 and 4 exist to stop them.
:::

:::step{type=predict title="Quick check (1 of 3)"}
:::question
Why write `weights = append(weights, 4)` and not just `append(weights, 4)`?
:::
- [ ] It is only a style rule
- [x] `append` gives back the new slice; without storing it, the 4 is lost
:::explain
`append` may need a bigger block of memory, so it returns the slice to use from now on. Go refuses `append(...)` on
its own line: `value of type []int is not used`.
:::
:::

:::step{type=predict title="Quick check (2 of 3)"}
:::question
What does a Go function usually do with bad input?
:::
- [ ] Throws an exception
- [x] Returns an error value alongside its result
- [ ] Prints a message and stops
:::explain
Errors are ordinary values in Go. The caller checks `err != nil`.
:::
:::

:::step{type=predict title="Quick check (3 of 3)"}
:::question
What is `[]int{4, 12, 7}[1:3]`?
:::
- [ ] `[4 12]`
- [x] `[12 7]`
- [ ] `[12 7 0]`
:::explain
From position 1 up to, but not including, position 3.
:::
:::

:::step{type=deep-dive title="Go deeper: arrays, panics and the great error debate"}
**Arrays.** `[3]int{4, 12, 7}` is an **array**: a fixed number of items, and the size is part of its type. We printed
the types: the array is `[3]int`, and a slice of it, `a[1:3]`, is `[]int`. A slice is a view onto an array, and you
will use slices almost all the time. Chapter 9 shows what that "view" means.

**panic.** `panic("...")` exists, for impossible situations (bugs), not for bad input. A panic you do not recover
from stops the program, as you saw in chapter 6. So Go does have a way to "throw", but it is kept for bugs; ordinary
problems, like a typo in a price, are errors.

**The debate.** Some people find `if err != nil` repetitive, and Go's team has discussed shorter forms for years
without adopting one. Go's designers chose it because every error is visible in the code, right where it happens.
Nothing flies past three functions without anyone noticing, and a reader can see every place a function might fail.
:::

:::step{type=recap title="What you can do now"}
You can now:

- Make slices, grow them with `x = append(x, ...)`, and take slices of slices.
- Read Go's error style: two results, the value and an `error`, checked with `if err != nil`.
- Return your own errors with `errors.New`, and the zero value on failure.
- Turn text into numbers with `strconv.Atoi` and split text with `strings.Cut`.
- Test a parser with bad inputs, because a parser that accepts too much fails quietly.

:::photo{src="/lesson-images/go/go-07-notes.webp" alt="Handwritten notes about Go slices and errors: append gives back the slice, a nil slice has length 0, no exceptions in Go, value and err, if err not equal nil, errors.New, return 0 and the error" ai="true"}
One page of notes for this chapter.
:::

Next, chapter 8: strings, and why the name José has 5 bytes but 4 letters.
:::

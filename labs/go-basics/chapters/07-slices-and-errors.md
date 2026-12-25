:::step{type=story title="Where are Go's exceptions?"}
Python has `try` and `except`. Java and JavaScript have `try` and `catch`. When something goes wrong in those
languages, the code **throws** an **exception**: a special object that describes the problem. It flies up out of
the function, and out of the function that called it, and so on, until some code that wrote `catch` (or `except`)
catches it. If nobody does, the program stops.

Go has none of that. No `try`, no `catch`, no throwing. So what happens when Parcel reads a weight typed as `twelve`?
The answer is so simple it surprises people: the function **hands the error back to you**, as its second result
(chapter 2's two answers), like any other value, and you decide what to do with it, right there, on the next line. Go
programmers love it and joke about it in equal measure, and by the end of this chapter you will see why.

The chapter has two tools that you will use every day from now on. First comes the **slice**, Go's list that grows. Then
come errors.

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
  positions 1 and 2: `[12 7]`. Asking past the end panics: with `weights[1:5]` in this line we got
  `slice bounds out of range [:5] with capacity 3` (chapter 9 explains capacity).
:::

:::step{type=example title="Worked example: the heaviest parcel" file="07-slices-and-errors/heaviest.go" line="8-27"}
A loop that walks through a slice and keeps something in mind. Open `heaviest.go`; this is its first function:

```go
func heaviest(weights []int) int {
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
2. Keep the best so far. It can start at 0 here, because every parcel weighs more than 0 kg. That 0 is also the answer
   for an empty slice: with no items, the loop never runs. (Chapter 6's `heaviest` started from `weights[0]` instead,
   and panicked on an empty van.)
3. After the loop every weight has been seen, so `best` is the answer, and the function gives it back.

The rest of the file answers a question that you may have had about `append`. It took one value in line 11 of `slices.go`
and two in line 12. `fmt.Println` takes as many as you like. How do you write such a function?

```go
func heaviestOf(weights ...int) int {
	return heaviest(weights)
}

func main() {
	van := []int{4, 12, 7}
	fmt.Println(heaviest(van))
	fmt.Println(heaviestOf(4, 12, 7), heaviestOf(9), heaviestOf())
	fmt.Println(heaviestOf(van...))
}
```

```bash run
cd /workspace/07-slices-and-errors && go run heaviest.go
```

```text
12
12 9 0
12
```

- Line 18: three dots before the type of the **last** parameter say "any number of ints, also none". Such a function is
  called **variadic**. The caller writes the numbers one after the other. Inside the function they are an ordinary slice,
  so `heaviestOf` can hand them to `heaviest`. With no number at all that slice is empty, and the answer is 0.
- Line 26 goes the other way. `van` is a slice already, and the three dots **behind** it say "take the items out, one by
  one". Without the dots Go refused: `cannot use van (variable of type []int) as int value in argument to heaviestOf`.

You will write these dots most often with `append`. `append(van, more...)` puts all items of a second slice behind those of
the first: `[4 12]` and `[7 9]` became `[4 12 7 9]`.
:::

:::step{type=task task=total title="Your turn: add up prices" file="07-slices-and-errors/till.go" line="4-7"}
The depot has a little counter that sells boxes and tape, and snacks for the drivers. Its code is `till.go`. Open it.

`Total(prices)` adds up a slice of prices in paise (chapter 3: whole paise keep money exact):

- `Total([]int{1500, 2000})` gives `3500`.
- An empty slice gives `0`. You need no `if` for that, when your total starts at the right number.

You wrote such a loop in chapter 5, over the numbers from 1 to n. This time the numbers come out of a slice, so let
`range` hand them to you, one price in each lap.

```bash run
cd /workspace/07-slices-and-errors && go run run.go
```

The first line should read `3500`. Then press **Check**.

The usual slips, each one tried on this lab's machine:

- `1` instead of `3500`: the loop has only one name, `for price := range prices`. That name gets the positions, 0 and 1
  here, and their sum is 1. Go says nothing, because prices and positions are both whole numbers. You need two names, as
  in the worked example.
- `2000`, the last price alone: `=` puts the new price in place of the old total. `+=` adds it.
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

Could you leave the check out? Chapter 2 had the blank `_` for a result that you do not need. We tried it on the error:

```go
n, _ := strconv.Atoi("twelve")
fmt.Println("parcel weighs", n, "kg")
```

```text
parcel weighs 0 kg
```

Go compiles this without a word, and `go vet` has nothing to say either. But now Parcel has a parcel of 0 kg on its list,
and nobody will ever know that somebody typed `twelve`. The error was the only sign, and the `_` threw it away. So here is
a rule that careful Go programmers keep: **never drop an error with `_`**. The same goes for a call on a line of its own,
like `strconv.Atoi("twelve")`: nobody listens, and it compiles just as quietly. (There is one exception that you use all the
time. `fmt.Println` gives back an error too, in case it cannot write, and by custom nobody looks at it.)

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

For the next task you need three more tools. The first is **`strings.Cut(text, sep)`**. It cuts a text in two at the first
place where `sep` stands, and gives back **three** results: the part before it, the part after it, and a `bool` that says
whether `sep` was there at all. We ran it with a dot:

| Call | Before | After | Found? |
|---|---|---|---|
| `strings.Cut("12.50", ".")` | `"12"` | `"50"` | `true` |
| `strings.Cut("7", ".")` | `"7"` | `""` | `false` |
| `strings.Cut("1.2.3", ".")` | `"1"` | `"2.3"` | `true` |

The second is **`strings.Contains(text, part)`**. It says `true` or `false`: does `part` stand somewhere in `text`?
`strings.Contains("12-50", "-")` is `true`, `strings.Contains("1250", "-")` is `false`.

The third you know already from slices: **`len`**. It takes a text too, and says how long it is: `len("50")` is `2`,
`len("5")` is `1`, and `len("")` is `0`. (To be exact, it counts bytes, and a digit is one byte. Chapter 8 shows where that
makes a difference.)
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
`ParseAmount(text)`, in the same file, reads an amount that somebody typed, and gives it back in paise. Two forms are
right, and only these two:

- whole rupees: `"7"` gives `700`,
- rupees, a dot, and exactly two digits for the paise: `"12.50"` gives `1250`, and `"0.05"` gives `5`.

Everything else gives back `0` and an error with a helpful message. That is the harder half of the work. We wrote a quick
first try, which gave an error only when `strconv.Atoi` gave one. It refused `""`, `"abc"` and `"1.ab"`, as it should.
And it got these five wrong, without a word:

| Input | The first try gave | What is wrong with that |
|---|---|---|
| `"1.5"` | `105` | is `.5` five paise or fifty? Two digits leave no doubt |
| `"12.505"` | `1705` | `505` paise were added as 5 rupees and 5 paise |
| `"-3"` | `-300` | `Atoi` reads a minus sign happily, but no price is negative |
| `"1.-5"` | `95` | the same for the paise: five were taken away |
| `"-0.50"` | `50` | `Atoi` reads `-0` as 0, so the minus sign was lost on the way |

These are logic bugs (chapter 6): no panic, just wrong money. So plan before you write:

1. Take `"12.50"` apart on paper. Which part becomes which number, and what is each of them worth in paise?
2. What is different when there is no dot?
3. At which moments must the function stop and give back the error? One rule about the minus sign covers all three
   cases in the table. The worked example shows how several reasons fit into one `if`.

You need the packages `errors`, `strconv` and `strings`.

```bash run
cd /workspace/07-slices-and-errors && go run run.go
```

The last two lines should read `1250 <nil>`, and then `0` followed by your own message. (Before you start, both show
`0 <nil>`.) Now give the five amounts of the table to `run.go` as well, one line for each, such as
`fmt.Println(till.ParseAmount("1.5"))`. All five should come back as `0` with your message. Then press **Check**. It tries
every amount named here, and a few more, such as `"120.00"`, `"0.29"`, `"12."` and `"1.20.30"`.

(`Atoi` reads a plus sign too, as in `"+3"`. Refuse that as well if you like; Check does not ask for it.)
:::

:::step{type=predict title="Quick check (1 of 3)"}
:::question
Why write `weights = append(weights, 4)` and not just `append(weights, 4)`?
:::
- [x] Because `append` gives back the new slice
- [ ] It is only a style rule: both lines do the same
- [ ] Because `append` alone would empty the slice
:::explain
`append` may need a bigger block of memory, so it returns the slice to use from now on. Without storing it, the 4 would be
lost. Go even refuses such a line: `append(weights, 4) (value of type []int) is not used`.
:::
:::

:::step{type=predict title="Quick check (2 of 3)"}
:::question
What does a Go function usually do with bad input?
:::
- [ ] It throws an exception, and the caller catches it
- [x] It gives back an error as a second value
- [ ] It prints a message and ends the program
:::explain
Errors are ordinary values in Go. The caller checks `err != nil` and decides what to do.
:::
:::

:::step{type=predict title="Quick check (3 of 3)"}
:::question
What is `[]int{4, 12, 7}[1:3]`?
:::
- [ ] `[4 12]`
- [ ] `[4 12 7]`
- [x] `[12 7]`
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

**The debate.** Some people find `if err != nil` repetitive. For years the Go team looked at shorter forms, three of
them its own proposals. In June 2025 it wrote that it will stop looking for a new syntax for errors, "for the foreseeable
future": no proposal had found enough agreement. So the form you have just learned is here to stay. Its strength: an error
is an ordinary value, on the line where it happens. It does not fly past three functions on its own, and a reader can see
every place where something might fail. Its weakness you have seen too. Go does not force you to look: whoever writes
`_` in place of `err`, or calls a function and ignores what it gives back, loses the error without a sound.
:::

:::step{type=recap title="What you can do now"}
You can now:

- Make slices, grow them with `x = append(x, ...)`, and take slices of slices.
- Write a function that takes any number of values (`weights ...int`), and hand it a slice with `van...`.
- Read Go's error style: two results, the value and an `error`, checked with `if err != nil`, and never dropped with `_`.
- Return your own errors with `errors.New`, and the zero value on failure.
- Turn text into numbers with `strconv.Atoi` and split text with `strings.Cut`.
- Test a parser with bad inputs, because a parser that accepts too much fails quietly.

:::photo{src="/lesson-images/go/go-07-notes.webp" alt="Handwritten notes about Go slices and errors: append gives back the slice, a nil slice has length 0, no exceptions in Go, value and err, if err not equal nil, errors.New, return 0 and the error" ai="true"}
One page of notes for this chapter.
:::

Next, chapter 8: strings, and why the name José has 5 bytes but 4 letters.
:::

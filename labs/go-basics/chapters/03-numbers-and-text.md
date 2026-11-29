:::step{type=story title="Does Go get 0.1 + 0.2 right?"}
In JavaScript, Python and Java, `0.1 + 0.2` prints `0.30000000000000004`. Computers store decimal numbers in
**binary** (only the digits 0 and 1), and in binary 0.1 has no exact form, just as 1/3 has no exact form in our
decimal digits (0.3333... never ends). So the computer stores the closest value it can, and a tiny leftover shows up.
Ask Go to print `0.1 + 0.2`:

```text
0.3
```

Perfect. Has Go fixed computer maths? Now store the same numbers in two variables first, and add those. You will see
the answer in a minute, and the reason is one of Go's cleverest and least known ideas. Along the way you will meet
Go's strictness about **types**: whole numbers, decimals and text are never quietly mixed.

:::mission
Write `Percent`, a safe percentage that never divides by zero, and `FormatRupees`, which shows an amount of money
exactly right.
:::
:::

:::step{type=concept title="Variables and types"}
A **variable** is a name for a value. Go has two ways to make one:

```go
var weight int = 12     // the long way: name, type, value
parcels := 3            // the short way: Go works out the type (int)
price := 249.50         // a float64: a number with a decimal point
label := "fragile"      // a string
```

- `var weight int = 12` says everything: the word `var`, the name, the type, then `=` and the value.
- `:=` is the short way, and the one you will see most. Go looks at the value and picks the type for you: `3` gives
  an `int`, `249.50` gives a `float64`, `"fragile"` gives a `string`. We printed each one's type with `%T` (below)
  to be sure: `int`, `float64`, `string`.
- `float64` is Go's usual type for numbers with a decimal point. The name says how it is stored: a **floating-point**
  number in 64 **bits** (a bit is one binary digit, a 0 or a 1).

`:=` makes a **new** variable. To change one that exists, use a plain `=`: `parcels = 4`.

Every variable has a **type**, decided once and forever. We tried `parcels = "three"` and Go refused:
`cannot use "three" (untyped string constant) as int value in assignment`. `parcels` is an `int` and will always be
one. ("Untyped constant" is explained in a moment.)

:::picture{name="labelled-jars"}
The labels name the values, and each jar holds only one kind of thing.
:::
:::

:::step{type=try title="Five lines, five surprises" file="03-numbers-and-text/surprises.go" line="9-16"}
Open `surprises.go` and run it:

```go
fmt.Println(0.1 + 0.2)
a, b := 0.1, 0.2
fmt.Println(a + b)
fmt.Println(7/2, 7.0/2, float64(7)/2)
var small int8 = 127
small++
fmt.Println(small)
fmt.Printf("%.2f %5d| %q %T\n", 3.14159, 42, "box", 42)
```

```bash run
cd /workspace/03-numbers-and-text && go run surprises.go
```

```text
0.3
0.30000000000000004
3 3.5 3.5
-128
3.14    42| "box" int
```

The same sum, two answers. Here is why, one output line at a time. Line 16 of the file uses `fmt.Printf`, which
prints with a format like `Sprintf` does (chapter 2), but does not add a new line by itself: the `\n` at the end of
the format is how you write "new line" inside a string.
:::

:::step{type=concept title="Exact constants, and ordinary variables"}
**Output line 1 is a constant.** A number written straight into the code, like `0.1`, is a **constant**: a value
fixed when the program is compiled. `0.1 + 0.2`, with only constants in it, is a **constant expression**, and Go
works it out at compile time **exactly**, with as many digits as it needs, not in binary. The exact answer, 0.3, is
then turned into a `float64` once: the closest `float64` to 0.3, which prints as `0.3`. Go even says
`0.1+0.2 == 0.3` is `true` (we tried it).

**Output line 2 uses variables.** `a` and `b` are `float64` variables: each already holds the closest binary value
to 0.1 and 0.2, with its tiny error, and adding them while the program runs adds the errors too. That gives the same
`0.30000000000000004` as other languages, and `a+b == 0.3` is `false`. The surprise is not that Go gets variables
wrong; it is that constants get it **right**. (Constants that have no type yet, like the `"three"` above, are called
**untyped constants**: Go gives them a type only when they are used.)

**Output line 3:** `7/2` is two whole numbers, so the answer is whole: `3`. Make one side a decimal (`7.0`) or
**convert** it with `float64(7)` (writing a type's name like a function turns a value into that type), and you get
`3.5`. Go never converts for you.

**Output line 4:** an `int8` is a whole number stored in 8 bits, which has room for only 256 values: -128 to 127.
`small++` adds 1 (`++` means "add one"). Add 1 to 127 and it **wraps around** to -128, silently, with no error. Go's
normal `int` uses 64 bits on this machine, so it goes up to 9,223,372,036,854,775,807 (about 9.2 quintillion; we
printed `math.MaxInt`), and this rarely bites, but now you know.

Wrapping around is not only a computer thing. A car's odometer has six digits, so after 99,999.9 miles it rolls
back to all zeros, exactly like an `int8` going from 127 to -128: the counter simply has no room for more.

:::photo{src="/lesson-images/go/odometer.webp" alt="Three close-ups of a car odometer: reading 99999.9, rolling over, then showing all zeros" credit="Hellbus" license="Public domain" source="https://commons.wikimedia.org/wiki/File:Odometer_rollover.jpg"}
An odometer rolling over from 99999.9 to zero.
:::

**Output line 5:** each **verb** (the `%` codes) takes the next value in turn:

| Verb | Meaning | Value | Printed |
|---|---|---|---|
| `%.2f` | a decimal number with 2 digits after the point (rounded) | `3.14159` | `3.14` |
| `%5d` | a whole number, at least 5 characters wide, spaces on the left | `42` | three spaces, then `42` |
| `%q` | a string with its double quotes shown | `"box"` | `"box"` |
| `%T` | the **type** of the value, not the value | `42` | `int` |

The `|` in the format is just a character, there so you can see where the padded `42` ends.

:::

:::step{type=try title="A number and some text" file="03-numbers-and-text/mismatch.go" line="8-12"}
JavaScript happily computes `5 + "kg"` and gives `"5kg"`. Open `mismatch.go`, which tries the same in Go:

```bash run
cd /workspace/03-numbers-and-text && go run mismatch.go
```

```text
# command-line-arguments
./mismatch.go:11:14: invalid operation: weight + label (mismatched types int and string)
```

Refused: line 11, column 14 is the `+`, and the message says the two sides have **mismatched types**, an `int` and a
`string`. `+` adds two numbers or joins two strings, never one of each. To join them, convert on purpose:
`fmt.Sprint(weight) + label` (`fmt.Sprint` turns any value into its text), or `fmt.Sprintf("%d%s", weight, label)`.
Both give `"5kg"`. Go makes you say exactly what you mean, every time.

Why so strict? When a language converts quietly, a mistake like adding a weight to a label still runs and gives a
strange answer later, somewhere far from the cause. Go stops it on the exact line, before anything runs.
:::

:::step{type=example title="Worked example: an average, rounded"}
```go
func Average(a, b, c int) float64 {
	exact := float64(a+b+c) / 3
	return math.Round(exact*10) / 10
}

Average(7, 8, 8)   // 7.7
```

1. Add the whole numbers, then convert to `float64` **before** dividing, or `23 / 3` would be `7`.
2. `float64(23) / 3` is `7.666666666666667`. `math.Round` rounds to the nearest **whole** number, so to keep one
   decimal, multiply by 10 first: `math.Round(76.666...)` is `77`, and divided by 10 that is `7.7`. (`math` is
   another standard package: write `import "math"` at the top.)
3. And a guard: what if you divide by zero? We tried both kinds. A `float64` divided by a zero `float64` gives
   `+Inf` (infinity), a strange value that spreads through every sum. An `int` divided by a zero `int` **panics**:
   `panic: runtime error: integer divide by zero`. (Writing `7/0` with constants does not even compile: Go answers
   `invalid operation: division by zero`.) So check for zero first. Your first task needs exactly that check.

To check something first, Go uses `if`. Chapter 4 covers it fully; for now, this is all you need:

```go
if total == 0 {
	return 0
}
```

`==` asks "is it equal?" (one `=` would mean "store"). When `total` is 0, the lines inside the curly brackets run and
`return 0` ends the function there. Otherwise Go skips them and carries on below.
:::

:::step{type=predict title="Guess first"}
:::question
What is `9 / 4` in Go?
:::
- [ ] `2.25`
- [x] `2`
- [ ] `3`
:::explain
Two whole numbers give a whole number: the decimal part is cut off, not rounded. `9.0 / 4` gives 2.25.
:::
:::

:::step{type=task task=percent title="Your turn: a safe percentage" file="03-numbers-and-text/numbers.go" line="4-7"}
Open `numbers.go` and make `Percent(scored, total)` give back `scored` as a percentage of `total`, rounded to one
decimal. When `total` is `0`, give back `0`.

`Percent(45, 50)` gives `90`, `Percent(1, 3)` gives `33.3`, and `Percent(7, 0)` gives `0`.

Your steps, in words:

1. Add `import "math"` under `package numbers` (line 2).
2. First, the guard: if `total` is 0, return 0.
3. Convert both numbers to `float64`, divide, and multiply by 100 to get the percentage.
4. Round to one decimal the way the worked example does: times 10, `math.Round`, divided by 10.

```bash run
cd /workspace/03-numbers-and-text && go run run.go
```

The first line shows the three percentages. Then press **Check**.

The usual slips, each one tried on this lab's machine:

- Dividing before converting, `float64(scored/total) * 100`: `scored/total` is whole-number division, so `1/3` is
  already `0`, and you get `0` instead of `33.3`.
- Rounding to a whole number, `math.Round(percent)`: `Percent(1, 3)` gives `33`, not `33.3`.
- No zero guard: `Percent(7, 0)` gives `+Inf` (the float division by zero above), and Check names that call.
:::

:::step{type=concept title="Money: whole paise, shown as rupees"}
Because a `float64` cannot hold most decimals exactly, payment systems usually keep money as a whole number of the
smallest unit: **paise** in India (100 paise make one rupee), cents in the US. That is an `int`, so adding a million
prices never drifts by a paisa. The number is turned into rupees only for display. Whole-number division and the
remainder do the work:

```go
paise := 1999
paise / 100   // 19: the rupees
paise % 100   // 99: the paise left over
fmt.Sprintf("%02d", 5)   // "05": at least 2 digits, padded with 0
```

We ran these: `19`, `99` and `05`. In `%02d`, the `2` is the smallest width and the `0` says "pad with zeros, not
spaces". A number already longer stays as it is: `fmt.Sprintf("%02d", 123)` is `123`.
:::

:::step{type=task task=format_rupees title="Your turn: show an amount in rupees" file="03-numbers-and-text/numbers.go" line="9-12"}
In `numbers.go`, make `FormatRupees(paise)` return the amount as text with the ₹ sign and two decimals:
`FormatRupees(1250)` gives `"₹12.50"`, and `FormatRupees(5)` gives `"₹0.05"`.

Your steps, in words:

1. Add `"fmt"` to the imports (with two packages, use the `import ( ... )` form from chapter 1).
2. The rupees are `paise / 100`, and the paise left over are `paise % 100`.
3. Return one `fmt.Sprintf` whose format is the ₹ sign, a `%d` for the rupees, a dot, and a `%02d` for the paise.
   The ₹ sign can be typed straight into the string.

```bash run
cd /workspace/03-numbers-and-text && go run run.go
```

Then press **Check**. The check also tries 0, 99, 100 and 120000 paise.

The usual slips, each one tried on this lab's machine:

- `%d` instead of `%02d` for the paise: `FormatRupees(5)` gives `"₹0.5"`, which reads as fifty paise.
- `%2d` without the zero: it pads with a space, `"₹0. 5"`.
- Converting to a decimal, `fmt.Sprintf("₹%.2f", float64(paise)/100)`: this one happens to print `"₹12.50"`
  correctly for these amounts, but it brings floats back into money. The task wants the whole-number way.
:::

:::step{type=predict title="Quick check (1 of 3)"}
:::question
`a, b := 0.1, 0.2` then `a + b`. What prints?
:::
- [ ] `0.3`
- [x] `0.30000000000000004`
:::explain
Variables are ordinary binary floats. Only constant expressions written straight in the code are exact.
:::
:::

:::step{type=predict title="Quick check (2 of 3)"}
:::question
How do you get 3.5 from the ints 7 and 2?
:::
- [ ] `7 / 2`
- [x] `float64(7) / 2`
- [ ] `int(7 / 2)`
:::explain
Convert to `float64` before dividing; Go never converts types for you.
:::
:::

:::step{type=predict title="Quick check (3 of 3)"}
:::question
What does `%02d` do to the number 5?
:::
- [x] Shows it as `05`
- [ ] Shows it as `5.00`
- [ ] Shows it as `52`
:::explain
At least 2 digits wide, padded with zeros: exactly what the paise part of a price needs.
:::
:::

:::step{type=deep-dive title="Go deeper: sizes of int, runes and math/big"}
**Sizes.** Go has `int8`, `int16`, `int32`, `int64` and plain `int` (64 bits on 64-bit machines like this one, 32
bits on older 32-bit ones), plus **unsigned** `uint` versions that hold no negative numbers and so reach twice as
high. Use plain `int` unless you have a reason, such as a file format that fixes the size.

**What a float can hold.** A `float64` keeps about 15 to 17 significant digits. That is plenty for a parcel's weight
in kilograms, and wrong for money, where every paisa counts: that is why the task keeps paise as an `int`.

**Runes.** A single character in single quotes, `'A'`, is a **rune**: a number (65) that stands for a character.
Chapter 8 shows why that matters for text like "José".

**math/big.** For numbers too large for 64 bits, or fractions that must stay exact, the `math/big` package gives
whole numbers of any size (`big.Int`) and exact fractions (`big.Rat`). It is slower than `int`, so use it only when
you need it.
:::

:::step{type=recap title="What you can do now"}
You can now:

- Make variables with `var` and `:=`, and know that a variable's type never changes.
- Explain why `0.1 + 0.2` is exact as a constant and not as variables.
- Guard a division with `if total == 0`, knowing an `int` divided by zero panics.
- Convert between types on purpose (`float64(n)`), knowing `7 / 2` is 3.
- Format numbers with `fmt.Sprintf` and `%d`, `%02d`, `%.2f`, and keep money in whole paise.

:::photo{src="/lesson-images/go/go-03-notes.webp" alt="Handwritten notes about numbers in Go: colon equals makes a variable, a type never changes, constants are exact so 0.1 plus 0.2 is 0.3, variables are not, 7 divided by 2 is 3, float64 to convert, money in whole paise" ai="true"}
One page of notes for this chapter.
:::

Next, chapter 4: decisions, and why Go will not let you write `if 0`.
:::

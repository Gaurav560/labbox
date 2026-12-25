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

:::step{type=concept title="Exact constants, and ordinary variables" file="03-numbers-and-text/surprises.go" line="9-16"}
**Output line 1 is a constant.** A number written straight into the code, like `0.1`, is a **constant**: a value
fixed when the program is compiled. `0.1 + 0.2`, with only constants in it, is a **constant expression**, and Go
works it out at compile time **exactly**, with as many digits as it needs, not in binary. The exact answer, 0.3, is
then turned into a `float64` once: the closest `float64` to 0.3, which prints as `0.3`. Go even says
`0.1+0.2 == 0.3` is `true` (we tried it; `==` asks whether two values are equal). A constant can have a name as well: the
step about money below shows how.

**Output line 2 uses variables.** `a` and `b` are `float64` variables: each already holds the closest binary value
to 0.1 and 0.2, with its tiny error, and adding them while the program runs adds the errors too. That gives the same
`0.30000000000000004` as other languages, and `a+b == 0.3` is `false`. The surprise is not that Go gets variables
wrong; it is that constants get it **right**. (Constants that have no type yet, like the `"three"` above, are called
**untyped constants**: Go gives them a type only when they are used.)

**Output line 3:** `7/2` is two whole numbers, so the answer is whole: `3`. Make one side a decimal (`7.0`) or
**convert** it with `float64(7)` (writing a type's name like a function turns a value into that type), and you get
`3.5`. One side is enough here because the `2` is a constant: it has no type yet, so it takes the type of its neighbour.
A variable has its type and keeps it. We made two `int` variables, `km` and `hours`, and tried `float64(km) / hours`. Go
refused: `invalid operation: float64(km) / hours (mismatched types float64 and int)`. With two variables you convert
**both**: `float64(km) / float64(hours)`. Go never converts for you.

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

The `|` in the format is just a character, there so you can see where the padded `42` ends. One more verb for later: `%v`
shows any value the way `Println` does.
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

Refused: line 11, column 14 is where `weight + label` begins, and the message says that its two sides have **mismatched
types**, an `int` and a `string`. `+` adds two numbers or joins two strings, never one of each. To join them, convert on
purpose: `fmt.Sprint(weight) + label` (`fmt.Sprint` turns any value into its text), or
`fmt.Sprintf("%d%s", weight, label)`. Both give `"5kg"`. Go makes you say exactly what you mean, every time.

Why so strict? When a language converts quietly, a mistake like adding a weight to a label still runs and gives a
strange answer later, somewhere far from the cause. Go stops it on the exact line, before anything runs.
:::

:::step{type=example title="Worked example: an average, rounded"}
This function works out the average of three whole numbers (only to read, it is not in your folder):

```go
func Average(a, b, c int) float64 {
	exact := float64(a+b+c) / 3
	return math.Round(exact*10) / 10
}

Average(7, 8, 8)   // 7.7
```

1. Add the whole numbers, then convert to `float64` **before** dividing, or `23 / 3` would be `7`. (The `3` is a
   constant, so it may stay as it is.)
2. `float64(23) / 3` is `7.666666666666667`. `math.Round` rounds to the nearest **whole** number, so to keep one
   decimal, multiply by 10 first: `math.Round(76.666...)` is `77`, and divided by 10 that is `7.7`. (`math` is
   another standard package: write `import "math"` at the top.)
3. And a guard: what if you divide by zero? We tried both kinds. With `float64` values Go does not stop, but the answers
   are strange: 5 divided by zero gives `+Inf` (infinity), -5 divided by zero gives `-Inf`, and zero divided by zero
   gives `NaN` ("not a number"). Such a value then spreads through every sum it touches. An `int` divided by a zero
   `int` **panics**: `panic: runtime error: integer divide by zero`. (Writing `7/0` with constants does not even
   compile: Go answers `invalid operation: division by zero`.) So check for zero first, before you divide.

To check something first, Go uses `if`. Chapter 4 covers it fully; for now, this is all you need:

```go
if count == 0 {
	return 0
}
```

`==` asks "is it equal?" (one `=` would mean "store"). When `count` is 0, the lines inside the curly brackets run and
`return 0` ends the function there. Otherwise Go skips them and carries on below.
:::

:::step{type=predict title="Guess first"}
:::question
What is `9 / 4` in Go?
:::
- [x] `2`
- [ ] `2.25`
- [ ] `3`
:::explain
Two whole numbers give a whole number: the decimal part is cut off, not rounded. `9.0 / 4` gives 2.25.
:::
:::

:::step{type=task task=percent title="Your turn: a safe percentage" file="03-numbers-and-text/numbers.go" line="4-7"}
Open `numbers.go`. `Percent(scored, total)` should say how many percent of `total` were scored, rounded to one decimal:

- `Percent(45, 50)` gives `90`, because 45 is 90 percent of 50.
- `Percent(1, 3)` gives `33.3`.
- `Percent(7, 0)` gives `0`. When `total` is `0` there is nothing to take a percentage of, so your function answers 0
  and never divides.

The worked example has the techniques for this: a guard, a conversion, and rounding to one decimal. Before you write,
answer three questions for yourself. Where must the guard stand, so that no division happens before it? What does Go do
with the fraction when it divides two ints, and how do you avoid that when both of them are variables? And where does the
100 of "percent" come in?

`math.Round` lives in the package `math`, so the file needs an import. It goes under `package numbers`, in line 3.

```bash run
cd /workspace/03-numbers-and-text && go run run.go
```

The first line shows the three percentages, `90 33.3 0`. Then press **Check**.

The usual slips, each one tried on this lab's machine:

- Dividing before converting, `float64(scored/total) * 100`: `scored/total` is whole-number division, so `1/3` is
  already `0`, and you get `0` instead of `33.3`.
- Converting only one of the two numbers: the file does not compile, and Go speaks of `mismatched types float64 and int`,
  as it did for `km` and `hours`.
- Rounding to a whole number, `math.Round(percent)`: `Percent(1, 3)` gives `33`, not `33.3`.
- No guard for zero: `Percent(7, 0)` gives `+Inf`, as in the worked example, and Check names that call.
:::

:::step{type=try title="Money: whole paise, shown as rupees" file="03-numbers-and-text/clock.go" line="8-15"}
Because a `float64` cannot hold most decimals exactly, payment systems usually keep money as a whole number of the
smallest unit: **paise** in India (100 paise make one rupee), cents in the US. That is an `int`, so adding a million
prices never drifts by a paisa. The number is turned into rupees only for display.

How do you show one whole number as two parts? Half of the answer you know from chapter 2: `/` and `%` turned 245
seconds into 4 minutes and 5 seconds. The other half is how it must look. A clock shows 12 minutes and 5 seconds as
`12:05`, with a zero in front of the 5. Open `clock.go`, which tries it:

```go
const secondsPerMinute = 60

func main() {
	seconds := 725
	fmt.Println(seconds/secondsPerMinute, seconds%secondsPerMinute)
	fmt.Printf("%d:%d\n", seconds/secondsPerMinute, seconds%secondsPerMinute)
	fmt.Printf("%d:%02d\n", seconds/secondsPerMinute, seconds%secondsPerMinute)
}
```

```bash run
cd /workspace/03-numbers-and-text && go run clock.go
```

```text
12 5
12:5
12:05
```

The first line has the right numbers: 725 seconds are 12 minutes, and 5 seconds are left over. The second line puts a
colon between them, but `12:5` looks wrong on a clock. The third line is right, thanks to `%02d`: the `2` is the
smallest width, and the `0` says "fill the empty places with zeros, not with spaces". A number that is already longer
stays as it is: `fmt.Sprintf("%02d", 123)` is `123`. Everything else in the format, here the colon, is printed as it
stands.

Now look at line 8. **`const`** gives a constant a name. We could have written `60` six times, but a bare 60 says nothing.
Is it the seconds of a minute, the minutes of an hour, or the heaviest parcel that Parcel takes? The name says it. And if
such a number ever changes, you change it in one place.

A constant is not a variable: it keeps its value for as long as the program runs. We put `secondsPerMinute = 100` into
`main`, and Go refused: `cannot assign to secondsPerMinute (neither addressable nor a map index expression)`. In plain
words: this is nothing that you can store into. Two more things to know:

- Its value must be known when the program is compiled: a number, a text, or a sum of other constants. What a function
  gives back only while the program runs is refused. For `const start = time.Now()`, the time of day, Go said
  `time.Now() (value of struct type time.Time) is not constant`.
- Several constants can share one pair of round brackets, as imports do:

```go
const (
	depotCity = "Pune"
	maxKg     = 50
)
```
:::

:::step{type=task task=format_rupees title="Your turn: show an amount in rupees" file="03-numbers-and-text/numbers.go" line="9-12"}
The second function in `numbers.go`, `FormatRupees(paise)`, turns an amount in paise into the text a customer sees: the
₹ sign, the rupees, a dot, and the paise, always with two digits.

- `FormatRupees(1250)` gives `"₹12.50"`.
- `FormatRupees(5)` gives `"₹0.05"`: no rupees, and five paise.

It is the clock's problem with other numbers. A minute has 60 seconds; how many paise make a rupee? Give that number a name
with `const` if you like, as the clock does. Give the text back with `return`; `fmt.Sprintf` builds it for you. The ₹ sign
is a character like any other: copy it from here straight into your string. The file now needs two packages, so write the
import with round brackets, as `fixme.go` in chapter 1 did.

```bash run
cd /workspace/03-numbers-and-text && go run run.go
```

The second line should be `₹12.50 ₹0.05`. Then press **Check**. It also tries 0, 99, 100, 120000 and 123456789 paise.

The usual slips, each one tried on this lab's machine:

- The paise printed without a fixed width: `FormatRupees(5)` gives `"₹0.5"`, which reads as fifty paise.
- A width without the zero, `%2d`: Go fills up with a space, and the text is `"₹0. 5"`.
- Converting to a decimal first, `float64(paise)/100` with `%.2f`: the text comes out right, and Check accepts it. But
  it brings floats back into money, and the next person may start to add them. Practise the whole-number way here.
:::

:::step{type=predict title="Quick check (1 of 3)"}
:::question
Which of these prints exactly `0.3`?
:::
- [ ] `a, b := 0.1, 0.2` and then `fmt.Println(a + b)`
- [ ] `a := 0.1` and then `fmt.Println(a + 0.2)`
- [x] `fmt.Println(0.1 + 0.2)`
:::explain
Only an expression made of constants alone is worked out exactly. As soon as one variable takes part, the sum is done
with ordinary binary floats while the program runs, and it prints `0.30000000000000004`.
:::
:::

:::step{type=predict title="Quick check (2 of 3)"}
:::question
How do you get 3.5 from the ints 7 and 2?
:::
- [x] `float64(7) / 2`
- [ ] `float64(7 / 2)`
- [ ] `7 / 2 * 1.0`
:::explain
Convert before you divide. In the other two lines `7 / 2` is worked out first, as a whole number, and it is 3 already.
Nothing that comes after can bring the lost half back: both give 3.
:::
:::

:::step{type=predict title="Quick check (3 of 3)"}
:::question
What does `%02d` do to the number 5?
:::
- [ ] Shows it as `5.00`
- [x] Shows it as `05`
- [ ] Shows it as `52`
:::explain
At least 2 places wide, and the empty ones are filled with zeros: exactly what a clock and a price need.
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
- Explain why `0.1 + 0.2` is exact as a constant and not as variables, and give a fixed number a name with `const`.
- Guard a division with `if total == 0`, knowing an `int` divided by zero panics.
- Convert between types on purpose (`float64(n)`), knowing `7 / 2` is 3.
- Format numbers with `fmt.Sprintf` and `%d`, `%02d`, `%.2f`, and keep money in whole paise.

:::photo{src="/lesson-images/go/go-03-notes.webp" alt="Handwritten notes about numbers in Go: colon equals makes a variable, a type never changes, constants are exact so 0.1 plus 0.2 is 0.3, variables are not, 7 divided by 2 is 3, float64 to convert, money in whole paise" ai="true"}
One page of notes for this chapter.
:::

Next, chapter 4: decisions, and why Go will not let you write `if 0`.
:::

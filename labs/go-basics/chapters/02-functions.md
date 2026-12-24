:::step{type=story title="Can one function give back two answers?"}
How long is a 245-second journey? You could say 245 seconds, or 4.08 minutes. But on a delivery sheet you want
**4 minutes and 5 seconds**: two numbers. In many languages a function hands back one value, and to give back two you
first pack them into one bundle (a list, a tuple or an object). In Go, giving back several values is built into the
language: a function simply returns 4 **and** 5.

That is one of Go's small, practical ideas, and the next chapters lean on it constantly. Today you write your first
Go functions, see the two-answer trick, and find out what Go does when you forget an argument. (Spoiler: it refuses,
politely, before the program ever runs.)

:::mission
Write `Greeting`, which builds a welcome message, then two functions that undo each other: `TotalMinutes` turns hours
and minutes into minutes, and `HoursAndMinutes` turns them back, with two answers at once.
:::
:::

:::step{type=concept title="Why functions exist"}
Imagine Parcel greeting every customer with the same three steps, copied into twenty places. Then the greeting
changes. You would hunt down twenty copies, and miss one.

A **function** fixes that. Write the steps **once**, give them a name, and **call** the name wherever you need them
(calling a function means asking it to run). Change the function, and every place that uses it changes too.

You have used one already: `fmt.Println` is a function that somebody else wrote. You never saw the steps inside it, and
you did not have to. You gave it a text, and it did its job.

:::picture{name="recipe-card"}
A function is a recipe card: name, inputs, steps, result.
:::
:::

:::step{type=concept title="A function, part by part" file="02-functions/split.go" line="8-10"}
Open `split.go`. Its first function:

```go
func minutesAndSeconds(total int) (int, int) {
	return total / 60, total % 60
}
```

Read it piece by piece:

- `func` says "here comes a function", and `minutesAndSeconds` is its name.
- `(total int)` is its parameter: a value called `total`, of **type** `int`. A type says what kind of value
  something is; `int` (short for integer) means a whole number, like 245 or -3, never 4.08. In Go, every parameter
  has a type, written **after** its name.
- `(int, int)` after the parameters says what it gives back: **two** whole numbers. A function with one result writes
  just the type, without brackets: `func twice(n int) int`.
- `{ ... }` holds the body, the instructions that run on each call.
- `return total / 60, total % 60` gives back both values, separated by a comma. `/` divides; with two whole numbers it
  gives a whole number and drops the rest, so `245 / 60` is `4`. `%` (say "mod" or "remainder") gives what is left
  over: `245 % 60` is `5`, because 4 times 60 is 240 and 245 minus 240 is 5.

Four words come up again and again with functions. Here they are once, plainly, for the call `minutesAndSeconds(245)`:

| Word | What it means | Here |
|---|---|---|
| parameter | a named input in the function's definition | `total` |
| argument | the actual value you pass when you call it | `245` |
| return | hand a result back to the code that called it | `return total / 60, total % 60` |
| result | the value (or values) the call is worth | `4` and `5` |
:::

:::step{type=try title="Two answers, and a blank" file="02-functions/split.go" line="12-22"}
The rest of the file uses it:

```go
func describe(name string, seconds int) string {
	m, s := minutesAndSeconds(seconds)
	return fmt.Sprintf("%s: %d min %d s", name, m, s)
}

func main() {
	fmt.Println(minutesAndSeconds(245))
	fmt.Println(describe("Pune to Mumbai", 9015))
	m, _ := minutesAndSeconds(130)
	fmt.Println(m)
}
```

```bash run
cd /workspace/02-functions && go run split.go
```

```text
4 5
Pune to Mumbai: 150 min 15 s
2
```

Each output line comes from one line of `main`:

1. Line 18 prints `4 5`. `Println` was handed both results of `minutesAndSeconds(245)` and printed them with a space
   between, just as if you had written `fmt.Println(4, 5)`.
2. Line 19 calls `describe` with a string and a number. Inside it, line 13, `m, s := minutesAndSeconds(seconds)`,
   catches both answers in two new variables at once: `m` is 150 and `s` is 15 (9015 seconds is 150 minutes and 15
   seconds). Line 14 builds the text with `fmt.Sprintf`. It prints nothing: it gives the finished text back, and here
   `return` hands it on. Its first argument is the **format**, a text with gaps. Each `%s` in it is replaced by the next
   string and each `%d` by the next whole number, in order: `name`, then `m`, then `s`.
3. Line 20, `m, _ := minutesAndSeconds(130)`, keeps only the minutes. The underscore `_` is called the **blank
   identifier**: it means "I do not need this one". It is how you tell Go you are throwing a value away **on purpose**
   (remember from chapter 1: Go refuses unused variables). Line 21 prints `2`, because 130 seconds is 2 minutes and 10
   seconds.

There is an `m` in `describe` and an `m` in `main`, both made with `:=`. They are two different variables. They share a
name, and nothing else: what is made inside a function is known only inside it. We added `fmt.Println(s)` at the end of
`main`, and Go refused: `undefined: s`. The `s` of `describe` means nothing in `main`. What one function has to tell
another goes in as an argument and comes out as a result.

And what if you catch only one of the two results? We tried `x := minutesAndSeconds(245)` in `main`. Go refused again:
`assignment mismatch: 1 variable but minutesAndSeconds returns 2 values`. You take all the results, or skip the ones you
do not need with `_`.
:::

:::step{type=try title="Forgetting an argument" file="02-functions/missing.go" line="8-14"}
Open `missing.go`. It calls `describe` with only the name:

```bash run
cd /workspace/02-functions && go run missing.go
```

```text
# command-line-arguments
./missing.go:13:23: not enough arguments in call to describe
	have (string)
	want (string, int)
```

Go refused to build it. Line 13, column 23 is right after `describe(`, where the arguments start. And the message is
exact: you **have** one string, it **wants** a string and an int. In some languages, JavaScript for example, a missing
argument quietly becomes "nothing", and the program carries on and may print a wrong answer. Go catches it before
anything runs. (To make it run, pass a number as well, for example `describe("Pune to Mumbai", 9015)`.)
:::

:::step{type=example title="Worked example: a function that builds text"}
```go
func Welcome(city string) string {
	return "Welcome to " + city + "!"
}

Welcome("Pune")   // "Welcome to Pune!"
```

1. One parameter, `city`, of type `string`; one result, also a `string`.
2. `+` joins strings in Go: `"Welcome to " + "Pune" + "!"` is `"Welcome to Pune!"`. Spaces inside the quotes are
   kept exactly, so the space after `to` matters. (`fmt.Sprintf("Welcome to %s!", city)` gives the same text.)
3. A capital first letter, `Welcome`, means code in **other packages** may use this function; Go calls such a name
   **exported**. A small letter, like `minutesAndSeconds`, keeps it private to its own package. That is Go's whole
   rule for public and private: no extra keywords, just the first letter.

Your first task is a function of this kind, with other words.
:::

:::step{type=concept title="Where your functions live" file="02-functions/run.go" line="4-15"}
Your two task functions are in `hello.go`, which starts with `package hello`, not `package main`. It is a small
**library package**: code for other programs to use, with no `main` of its own, so you cannot `go run` it directly.

`run.go` is the little program that uses it:

```go
package main

import (
	"fmt"

	hello "labbox/lab/02-functions"
)

func main() {
	fmt.Println(hello.Greeting("Asha"))
	fmt.Println(hello.TotalMinutes(2, 15))
}
```

- Line 9 imports your package by its path: `labbox/lab` is this lab's **module** name (it is written in the file
  `go.mod` at the top of your workspace; a module is a set of packages that are built together), and `02-functions`
  is the folder. The word `hello` in front gives it a short name to use in this file.
- Lines 13 and 14 call your functions as `hello.Greeting` and `hello.TotalMinutes`. This only works because both
  names start with a capital letter.

Run it now, before you change anything:

```bash run
cd /workspace/02-functions && go run run.go
```

```text

0
```

The first line is empty, because `Greeting` still returns `""` (an empty string), and the second is `0`. Both only
hold the place, so that the file compiles from the start. The two tasks replace them.

`run.go` is yours as well, here and in almost every later chapter. Change the values in it, or add a line to its `main`
with a case of your own, and run it as often as you like: Check never looks at this file. It is also the right place for
such a line. At the bottom of `hello.go`, `fmt.Println(Greeting("Asha"))` would stand outside of every function, and Go
refuses that: `syntax error: non-declaration statement outside function body`.
:::

:::step{type=task task=greeting title="Your turn: a greeting" file="02-functions/hello.go" line="4-7"}
Open `hello.go`. `Greeting(name)` should build the welcome text for one customer: the word `Hello`, a comma and a space,
the name, and an exclamation mark. So `Greeting("Asha")` gives `"Hello, Asha!"`. Check compares the text exactly, letter
by letter.

At the moment the function gives back `""`. What you change is the part after the word `return`. The worked example
shows the technique: pieces of text, and `+` between them. Before you write, decide which parts of the text are always
the same, and which part comes from `name`.

With `+` the file needs no import, and it has none yet. If you prefer `fmt.Sprintf`, write `import "fmt"` under
`package hello` first. Without that line Go answers `undefined: fmt`.

Then run it. The first line should be `Hello, Asha!`:

```bash run
cd /workspace/02-functions && go run run.go
```

Then press **Check**. It tries other names too, and an empty name. With an empty name only the name is missing:
`"Hello, !"`.

The usual slips, each one tried on this lab's machine:

- A missing comma or space: the program runs and prints `Hello Asha!`; Check shows what it wanted next to what you
  returned.
- Forgetting the word `return`, so that the line holds only the joined text. We did this to `Welcome` from the worked
  example, and Go answered `"Welcome to " + city + "!" (value of type string) is not used`, and then `missing return`.
  A function with a result type must say `return`.
- Printing instead of returning: `fmt.Println(...)` in the body (and `fmt` in the imports), with the `return ""` still
  under it. The greeting appears on the screen, but it is printed by the function, not given back: whoever called
  `Greeting` still gets an empty text. A function that others use gives its result back with `return`, and the caller
  decides what to do with it.
:::

:::step{type=concept title="Numbers and arithmetic"}
Go does arithmetic like school maths, with one twist you will meet in the next chapter:

```go
2 + 3*4     // 14: * before +
(2 + 3) * 4 // 20: brackets first
7 % 3       // 1: the remainder
7 / 2       // 3, not 3.5: whole numbers stay whole
-7 / 2      // -3: the fraction is cut off, towards zero
```

We ran each line on the lab machine; the comments show what Go printed. The `//` comments here are only notes. The
last line surprises people who expect `-4` (rounding down): Go cuts the fraction off towards zero, so `-3.5` becomes
`-3`. Chapter 3 shows how to get `3.5` when you want it.

A function can take two parameters of the same type written together: `func add(a, b int) int` means `a` and `b` are
both `int`. Your next task uses exactly that.
:::

:::step{type=predict title="Guess first"}
:::question
`func twice(n int) int { return n * 2 }`. What happens with `twice("7")`?
:::
- [x] It does not compile
- [ ] It gives `14`, because Go turns the text into a number
- [ ] It gives `"77"`, the text two times
:::explain
`"7"` is a string and `n` is an int. Go checks the type of every argument before anything runs, and refuses:
`cannot use "7" (untyped string constant) as int value in argument to twice`. JavaScript would quietly turn `"7"` into
7. Go never does that for you; chapter 7 shows how to turn text into a number yourself.
:::
:::

:::step{type=task task=total_minutes title="Your turn: hours and minutes, there and back" file="02-functions/hello.go" line="9-14"}
Parcel adds up a day of driving in minutes, because that is one number. People read hours and minutes. So the tracker
needs both directions.

**There.** The second function in `hello.go` turns a time into minutes only. Two hours and fifteen minutes are 135 minutes,
so `TotalMinutes(2, 15)` gives `135`, and `TotalMinutes(0, 45)` gives `45`.

Work it out on paper first: what do you do with the 2, and what with the 15? Then write the same sum with the names
`hours` and `minutes`, and give it back where the function now gives back `0`.

Run it. The second line should be `135`:

```bash run
cd /workspace/02-functions && go run run.go
```

**And back.** `HoursAndMinutes(total)` takes the 135 and gives back two answers, `2` and `15`. This time the first line is
yours too: write the whole function, under `TotalMinutes`. The question of this chapter was whether one function can give
two answers, and now you build one that does.

Keep `split.go` in view; it has a function of the same kind. Answer three questions before you write the first line. What
is the name, and why does it need a capital letter here? What goes in? How many values come out, and of which types?

To see it work, add these two lines at the end of `main` in `run.go`, and run it again with the same command:

```go
fmt.Println(hello.HoursAndMinutes(135))
fmt.Println(hello.TotalMinutes(hello.HoursAndMinutes(135)))
```

The first prints `2 15`. The second goes there and back, and prints `135` again: Go hands the two results of the inner
call on as the two arguments of the outer one. Then press **Check**.

The usual slips, each one tried on this lab's machine:

- Adding first and multiplying after, `(hours + minutes) * 60`. For 2 hours 15 minutes that prints `1020` instead of
  `135`, because it counts the 15 minutes as 15 hours. Only the hours need the 60. (Go multiplies before it adds, so you
  may not need brackets at all.)
- `undefined: hello.HoursAndMinutes`, from `run.go`: the function is not in `hello.go` yet, or its name begins with a
  small letter, and then `run.go`, which is another package, cannot see it.
- `syntax error: unexpected comma after top level declaration`: the two result types stand there without their brackets.
  It is `(int, int)`.
- `not enough return values`, and under it `have (int)` and `want (int, int)`: a function ends at its first `return`, so
  one `return` has to give back both values, with a comma between them.
:::

:::step{type=predict title="Quick check (1 of 3)"}
:::question
What does `m, _ := minutesAndSeconds(130)` do with the seconds?
:::
- [ ] It keeps them in a variable with the name `_`
- [x] It throws them away
- [ ] It does not compile, because one result has no name
:::explain
The blank identifier `_` takes a value and drops it at once. That is on purpose, so Go does not complain about an
unused variable. You cannot read `_` later.
:::
:::

:::step{type=predict title="Quick check (2 of 3)"}
:::question
A package has these three functions. Which one can another package call?
:::
- [x] `Greeting`
- [ ] `greeting`
- [ ] `greetingText`
:::explain
In Go, a name that starts with a capital letter is exported (public). A small first letter keeps the name private to its
own package, whatever comes after it.
:::
:::

:::step{type=predict title="Quick check (3 of 3)"}
:::question
In `func describe(name string, seconds int) string`, what is the last `string`?
:::
- [ ] A third parameter that has no name
- [ ] The type of the parameter `seconds`
- [x] The type of the result
:::explain
After the round brackets with the parameters comes the type of the result: `describe` gives back a string.
:::
:::

:::step{type=deep-dive title="Go deeper: named results, and why two results matter"}
**Named results.** `func split(total int) (minutes, seconds int)` names the results. They start at 0, you set them
like variables (`minutes = total / 60`), and a bare `return` with nothing after it gives them back. We ran
`split(245)` written this way, and it printed `4 5`, the same as before. Named results document what each answer
means; most Go code keeps them for short functions only, because a bare `return` far from the top is hard to read.

**What else a function can do in Go.** `fmt.Println` takes one thing to print, or five. Chapter 7 shows how a function
takes any number of values. And a function is itself a value: you can store it in a variable and hand it to another
function. Chapter 10 sorts parcels that way.

**Why two results matter in Go.** The next chapters use the second result for one job above all: saying whether
something went wrong. `strconv.Atoi("12")` (chapter 7) returns the number **and** an error value. That pattern,
`value, err := ...`, is in almost every Go program.
:::

:::step{type=recap title="What you can do now"}
You can now:

- Write Go functions with typed parameters and a result type, and call them from another package.
- Write a function that gives back two results at once, catch them with `a, b :=`, and skip one with `_`.
- Say where a name is known: what is made inside a function stays inside it.
- Build text with `+` and `fmt.Sprintf`, and explain capital (public) versus small (private) names.
- Trust Go to catch a missing or wrong argument before anything runs.

:::photo{src="/lesson-images/go/go-02-notes.webp" alt="Handwritten notes about Go functions: func name, parameter then its type, the result type after the brackets, two results at once, the blank underscore throws one away, capital letter means public" ai="true"}
One page of notes for this chapter.
:::

Next, chapter 3: numbers and text, and whether Go gets 0.1 + 0.2 right.
:::

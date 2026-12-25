:::step{type=story title="Is 0 true or false?"}
Every program decides things. Is this parcel too heavy for the bike? Does it go west or north? Go decides with `if`
and `switch`, and `if` needs a yes or a no.

In JavaScript, you can give `if` almost anything: `0` counts as false, `"hello"` as true. Python is the same. Try that
in Go, and something different happens. By the end of this chapter you will know what, and why Go's designers chose
it.

:::mission
Write `Grade`, which turns marks into a grade (and refuses impossible marks), and `IsLeapYear`, which follows the real
calendar rule.
:::
:::

:::step{type=concept title="if and else"}
`if` asks a yes-or-no question. When the answer is `true`, its block runs; otherwise the `else` block runs:

```go
if kg > 10 {
	fmt.Println("send it by van")
} else {
	fmt.Println("a bike will do")
}
```

Read it piece by piece:

- `kg > 10` is the **condition**, the question. It needs no round brackets around it (C and Java require them; Go
  does not).
- The block in curly brackets `{ }` after it runs only when the answer is `true`.
- `else` means "otherwise", and its block runs when the answer is `false`. It must sit on the same line as the `}`
  before it: we put `else` on a new line and Go answered `syntax error: unexpected keyword else, expected }`. (The
  reason is chapter 1's hidden semicolons: Go ends a line after a `}`, and an `else` cannot start a new statement.)
- The curly brackets are always required, even for one line: `if kg > 1 fmt.Println("x")` gave
  `syntax error: unexpected name fmt, expected {`.

A comparison gives a value of type **`bool`** (short for Boolean, after the mathematician George Boole), which is
either `true` or `false`. The six comparisons:

| Write | Means | `kg` is 3: the answer |
|---|---|---|
| `kg > 10` | greater than | `false` |
| `kg >= 3` | greater than or equal to | `true` |
| `kg < 10` | less than | `true` |
| `kg <= 2` | less than or equal to | `false` |
| `kg == 3` | equal to (two `=` signs) | `true` |
| `kg != 3` | not equal to | `false` |

One `=` stores a value; two ask a question. Writing `if kg = 3` by mistake does not compile: Go answers
`cannot use assignment kg = 3 as value`.

:::picture{name="fork-in-road"}
One question, and the answer picks the road.
:::
:::

:::step{type=try title="A shipping price, one question at a time" file="04-decisions/shipping.go" line="8-17"}
Open `shipping.go`. Shipping costs ₹60 up to 2 kg, ₹120 up to 10 kg, and ₹250 above that:

```go
func shipping(kg int) int {
	if kg <= 0 {
		return -1
	} else if kg <= 2 {
		return 60
	} else if kg <= 10 {
		return 120
	}
	return 250
}
```

```bash run
cd /workspace/04-decisions && go run shipping.go
```

```text
60 60 120 250 -1
west north elsewhere
```

The first output line comes from line 31: `shipping(1)`, `shipping(2)`, `shipping(3)`, `shipping(30)` and
`shipping(0)`. `else if` means "otherwise, ask this next question". Go asks the questions **from the top**, and the
first `true` wins; the rest are not even asked:

:::trace{title="shipping(3), one question at a time"}
| Line | Question | Answer | What happens |
|---|---|---|---|
| 9 | `kg <= 0`, is 3 at most 0? | `false` | go on |
| 11 | `kg <= 2`, is 3 at most 2? | `false` | go on |
| 13 | `kg <= 10`, is 3 at most 10? | `true` | `return 120`: the function ends |
:::

For 30 kg all three questions are false, so Go reaches line 16, `return 250`. For 0 kg the very first question is
true, so it returns `-1`, the program's way of saying "not a real weight". Notice the edges: 2 kg is still ₹60,
because `<=` includes 2. Edges, the exact values where the answer changes, are where bugs live; a good test always
tries them.

The second line comes from line 32, a `switch`, coming up next.
:::

:::step{type=concept title="switch: many answers, one value" file="04-decisions/shipping.go" line="19-28"}
When one value is compared against many fixed answers, `switch` reads better than a ladder of `if`s:

```go
switch city {
case "Pune", "Mumbai":
	return "west"
case "Delhi":
	return "north"
default:
	return "elsewhere"
}
```

This is the function `zone` in `shipping.go`, lines 19 to 28. Read it like this:

- `switch city` names the value to compare. Each `case` is one possible answer, followed by a colon and the lines
  to run.
- A `case` can list several values: `case "Pune", "Mumbai":` matches either.
- Go stops after the matching case. There is no `break` to forget, unlike C, Java and JavaScript, where a missing
  `break` quietly runs the next case too.
- `default` runs when nothing else matches: `zone("Goa")` gave `elsewhere`.

So line 32 printed `west north elsewhere`.
:::

:::step{type=try title="Can 0 be false?" file="04-decisions/truthy.go" line="8-13"}
Now the question from the start. Open `truthy.go`:

```go
parcels := 0
if parcels {
	fmt.Println("the van has parcels")
}
```

```bash run
cd /workspace/04-decisions && go run truthy.go
```

```text
# command-line-arguments
./truthy.go:10:5: non-boolean condition in if statement
```

Go refuses: line 10, column 5 is `parcels`, and the message says the condition is **non-boolean**, not a `bool`.
An `if` must be given a real `bool`, nothing else. In JavaScript and Python, some values count as false inside an `if`
(`0` and an empty string in both, an empty list only in Python) and everything else counts as true; programmers call them
"falsy" and "truthy". Go has no such values, so a whole family of bugs cannot happen, like a count of 0 being treated the
same as "no count at all". Say what you mean: `if parcels > 0`.
:::

:::step{type=example title="Worked example: impossible values first"}
A star rating from 1 to 5, as words (only to read, it is not in your folder):

```go
func Stars(n int) string {
	if n < 1 || n > 5 {
		return "Invalid"
	} else if n >= 4 {
		return "Loved it"
	} else if n >= 2 {
		return "It was fine"
	}
	return "Not for me"
}
```

1. Impossible values first, so they can never sneak into a real answer. `n < 1 || n > 5` is true for 0, for -3
   and for 9.
2. `||` means "or": true when at least one side is true. Each side is a whole question, with the `n` in it. We tried
   `n < 1 || > 5`, and Go answered `syntax error: unexpected >, expected expression`. (The next steps cover `||` together
   with `&&` and `!`.)
3. Then the ranges **from the top down**: once `n >= 4` has been ruled out, `n >= 2` only catches 2 and 3.
4. The last `return` is outside every `if`, for whatever is left: only 1 gets there. Go insists on an answer for every
   way through the function. (A last `else { return "Not for me" }` would do as well.) We wrote a function whose only
   `return` was inside an `if`, and Go answered `missing return`: it cannot be sure the `if` is ever true.

Your first task can be solved in the same way.
:::

:::step{type=task task=grade title="Your turn: a grade from marks" file="04-decisions/decisions.go" line="4-7"}
Open `decisions.go`. `Grade(marks)` turns marks out of 100 into a grade:

| Marks | Grade |
|---|---|
| 80 to 100 | `"A"` |
| 60 to 79 | `"B"` |
| 40 to 59 | `"C"` |
| 0 to 39 | `"F"` |
| below 0, or above 100 | `"Invalid"` |

Before you write, decide the order of your questions, because the first one that is true wins. Which question has to come
before all the others? And in which order do you ask about the grades, so that 95 becomes an `"A"` and nothing else?
Look at the edges too: 80 itself is an `"A"`, 79 is not.

```bash run
cd /workspace/04-decisions && go run run.go
```

The first line shows the grades for 80, 79, 39 and 101. It should read `A B F Invalid`. (Before you start, it prints
four empty strings, so the line looks blank.) Then press **Check**. It also tries the other edges: 100, 60, 59, 40, 0
and -1.

The usual slip, tried on this lab's machine: asking from the bottom up, `if marks >= 40` first. Then 80 is caught by
the first question and gets `"C"`. The order is the logic: the first `true` wins.
:::

:::step{type=concept title="Combining conditions: && and ||"}
Some decisions need more than one test:

- `a && b` ("and") is true only when **both** are true.
- `a || b` ("or") is true when **at least one** is true.
- `!a` ("not") flips true and false: `!true` is `false`.

All four combinations, for "and" and "or":

| `a` | `b` | `a && b` | `a \|\| b` |
|---|---|---|---|
| `true` | `true` | `true` | `true` |
| `true` | `false` | `false` | `true` |
| `false` | `true` | `false` | `true` |
| `false` | `false` | `false` | `false` |

When both appear in one condition, `&&` is worked out before `||`, just as `*` comes before `+`. Brackets make your
meaning clear to the reader, so use them when you mix the two.

Go also stops early. In `a && b`, if `a` is already `false`, the answer must be `false`, so Go never looks at `b`.
In `a || b`, if `a` is `true`, Go skips `b`. That is handy: `count > 0 && total/count > 10` never divides by zero.

The remainder operator `%` tests "divisible by": `2024%4 == 0` is `true`, because 2024 divides by 4 with nothing left
over.
:::

:::step{type=concept title="Two conditions that look right, and do not compile"}
Two slips happen to nearly everybody at the start. We tried both on a whole number `n`:

- `1 <= n <= 5`, as in maths, gave `invalid operation: 1 <= n <= 5 (mismatched types untyped bool and untyped int)`. Go
  compares two values at a time. `1 <= n` comes out as a `bool`, and a `bool` cannot be compared with 5. So a range is two
  questions, joined with "and": `n >= 1 && n <= 5`.
- `!n%3 == 0` gave `invalid operation: operator ! not defined on n (variable of type int)`. The `!` belongs to the `n`
  right behind it, and a number is neither true nor false. Put the whole comparison in brackets, `!(n%3 == 0)`, or ask the
  opposite question, `n%3 != 0`.
:::

:::step{type=concept title="An exception, and an exception to the exception"}
Many rules in real life are built like this one: *the post office opens on weekdays, but not on holidays, except the main
office, which opens on holidays too.* It looks like a knot. Take it one part at a time. Here `weekday`, `holiday` and
`mainOffice` are three `bool` variables:

```go
weekday                               // the rule
weekday && !holiday                   // the exception takes some days away
weekday && (!holiday || mainOffice)   // its own exception gives some of them back
```

Read the last line aloud: it must be a weekday, and it must be either no holiday or the main office. An exception that
takes something away is an "and not". An exception that gives something back is an "or", and it stands next to the
part it belongs to, inside the brackets. Without the brackets `&&` would go first, and the main office would be open on
Sundays too.
:::

:::step{type=concept title="A rule from 1582"}
The Earth takes about 365.2422 days to go round the Sun once (from one spring to the next), not 365. The old
Julian calendar, from Roman times, added a leap day every 4 years, which makes its average year 365.25 days: about
11 minutes too long. Those minutes add up to a whole day every 128 years or so, and by 1582 the calendar had drifted
ten days away from the seasons. Pope Gregory XIII fixed it with the rule we still use: skip the leap day in years
divisible by 100, but keep it in years divisible by 400. That makes the average year 365.2425 days, very close to the
real one. To catch up, ten days were simply dropped: in Rome, Thursday 4 October 1582 was followed by Friday 15
October.

:::photo{src="/lesson-images/python/pope-gregory-xiii.webp" alt="A portrait of Pope Gregory XIII in red robes" credit="Unknown artist" license="Public domain" source="https://commons.wikimedia.org/wiki/File:Pope_Gregory_XIII_portrait.jpg"}
Pope Gregory XIII, whose calendar we still use.
:::
:::

:::step{type=task task=leap_year title="Your turn: is it a leap year?" file="04-decisions/decisions.go" line="9-12"}
The calendar's rule has an exception with an exception of its own, like the post office. Write it as `IsLeapYear(year)`
in `decisions.go`:

1. a year divisible by 4 is a leap year,
2. **except** years divisible by 100,
3. **except** years divisible by 400, which are leap years again.

Let the condition grow one sentence at a time, and run the program after each. "Divisible by" is a question for `%`. The
finished condition is a `bool` already, so you can give it back with `return` as it is.

```bash run
cd /workspace/04-decisions && go run run.go
```

The second line is about the years 2024, 1900 and 2000. With the first sentence alone it reads `true true true`. With the
second it becomes `true false false`. When all three are in, it reads `true false true`, and that is right.

Then press **Check**. It also tries 2023, 2100, 1600, 2019 and a few more.

The usual slip, tried on this lab's machine: stopping after the first exception. 1900 is right then (`false`), but 2000
comes out `false` too, and it was a leap year. Always test the 400 rule.
:::

:::step{type=predict title="Quick check (1 of 3)"}
:::question
What does Go say to `if count { ... }` when `count` is an `int`?
:::
- [ ] It runs the block when `count` is not 0
- [ ] It panics when `count` is 0
- [x] It does not compile
:::explain
The message is `non-boolean condition in if statement`. Go has no truthy values: a condition must be a real `bool`,
like `count > 0`.
:::
:::

:::step{type=predict title="Quick check (2 of 3)"}
:::question
In a Go `switch`, does the next case run after a matching one?
:::
- [x] No, never by itself
- [ ] Yes, unless the case ends with `break`
- [ ] Only when the next case matches too
:::explain
Go runs the first case that matches and then leaves the `switch`, even when a later case would match as well. (The rare
opposite wish has its own keyword, `fallthrough`.)
:::
:::

:::step{type=predict title="Quick check (3 of 3)"}
:::question
What is `true && false || true`?
:::
- [ ] `false`
- [x] `true`
- [ ] It does not compile without brackets
:::explain
`&&` goes first: `true && false` is `false`, then `false || true` is `true`.
:::
:::

:::step{type=deep-dive title="Go deeper: if with a short statement, and switch with no value"}
**if with a short statement.** `if err := save(); err != nil { ... }` runs `save()` and tests its result in one line,
and `err` exists only inside the `if`. (`nil` means "nothing"; chapter 7 explains it.) You will write this many times
from chapter 7 on.

**switch with no value.** `switch { case kg <= 2: ...; case kg <= 10: ... }` has no value after `switch`: each `case`
is a full condition, and the first true one wins. It is a tidy ladder of conditions, often cleaner than `else if`.
This lab's solution to `Grade` is written this way.

**fallthrough.** If you really want the next case to run too, write `fallthrough` at the end of a case. We tried it:
with it, the next case ran even though its condition was false. It is rare in real Go code, and that is the point:
the safe behaviour is the default.
:::

:::step{type=recap title="What you can do now"}
You can now:

- Decide with `if`, `else if` and `else`, from the top down, impossible values first.
- Use `switch` with several values per case, knowing Go never falls into the next case.
- Combine conditions with `&&`, `||` and `!`, and test "divisible by" with `%`.
- Explain why Go refuses `if 0`: conditions must be real booleans.

:::photo{src="/lesson-images/go/go-04-notes.webp" alt="Handwritten notes about decisions in Go: if needs a real bool, no brackets but braces always, the first true wins, switch stops after the matching case, and or not, impossible values first" ai="true"}
One page of notes for this chapter.
:::

Next, chapter 5: loops, and the language that needs only one kind of loop.
:::

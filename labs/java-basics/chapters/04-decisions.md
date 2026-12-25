:::step{type=story title="Is 2100 a leap year?"}
Quick, without looking it up: is 2100 a leap year? It is divisible by 4, so... yes?

Most people say yes. The answer is **no**. And 2000, which was also divisible by 100, *was* a leap year. The
calendar has rules inside rules, and a program gets them right every time, but only if someone writes the rules
down exactly.

:::photo{src="/lesson-images/python/pope-gregory-xiii.webp" alt="A portrait of Pope Gregory XIII in red robes" credit="Unknown artist" license="Public domain" source="https://commons.wikimedia.org/wiki/File:Pope_Gregory_XIII_portrait.jpg"}
Pope Gregory XIII. His calendar reform of 1582 added the rule about years divisible by 100 and 400, the exact rule you will write in Java today, and most of the world still uses his calendar for everyday dates.
:::

Programs are full of rules like this: *if* a book is late, charge a fine; *if* the member has too many books, say
no; *otherwise*, carry on. Today Shelf learns to decide.

:::mission
Write `grade`, which turns marks into a grade, and `isLeapYear`, which gets the calendar's tricky rule exactly
right.
:::
:::

:::step{type=concept title="Questions with true or false answers"}
Every decision starts with a question whose answer is a `boolean`: `true` or `false`. **Comparisons** ask those
questions:

| Operator | Asks | Example | Answer |
|---|---|---|---|
| `==` | equal? | `5 == 5` | `true` |
| `!=` | not equal? | `5 != 5` | `false` |
| `<` `>` | less, greater? | `3 < 7` | `true` |
| `<=` `>=` | less or equal, greater or equal? | `7 >= 7` | `true` |

Three words combine them, written as symbols in Java:

- `a && b` ("and"): `true` only when both are.
- `a || b` ("or"): `true` when at least one is.
- `!a` ("not"): flips it.

```java
5 > 3 && 2 > 1        // true
!(5 > 3) || 2 > 1     // true: the left part is false, the right part is true
```

One habit from maths does not work here: `0 <= marks <= 100`. Java compares **two** values at a time. It works out
`0 <= marks` first, gets `true` or `false`, and cannot compare that with 100. It says
`error: bad operand types for binary operator '<='`. Ask two questions and join them: `marks >= 0 && marks <= 100`.

One warning for later: never compare **strings** with `==`. It compiles, but it asks a different question.
Chapter 7 shows why, and the right way.
:::

:::step{type=concept title="if and else: two paths" file="04-decisions/Loan.java" line="4-12"}
Open `Loan.java`:

```java
int daysLate = 3;

if (daysLate > 0) {
    System.out.println("Late by " + daysLate + " days: fine of " + daysLate * 2 + " rupees.");
} else {
    System.out.println("Returned on time. Thank you!");
}

System.out.println("Shelf checked the loan.");
```

1. Java works out the **condition** in the round brackets, `daysLate > 0`: `true`.
2. When it is `true`, the block in `{ }` after `if` runs, and the `else` block is skipped.
3. When it is `false`, the `if` block is skipped and the `else` block runs.
4. Either way, the program carries on after the closing brace.

The condition **must** be a `boolean`. That catches a famous slip: one `=` (store) where you meant `==` (compare).
`daysLate` is an `int`. If line 6 of `Loan.java` said `if (daysLate = 3) {`, Java would stop you before anything runs:

```text
Loan.java:6: error: incompatible types: int cannot be converted to boolean
        if (daysLate = 3) {
                     ^
```

There is one gap in that fence. When the variable is a `boolean` itself, the same slip compiles:

```java
boolean late = false;
if (late = true) {
    System.out.println("There is a fine to pay.");
}
```

It prints `There is a fine to pay.` for a book that is not late at all. `late = true` stores `true` in `late`, and then
the `if` finds a `true`. The cure is simple: a `boolean` is already an answer, so do not compare it with anything. Write
`if (late)`, and for the opposite `if (!late)`.

:::picture{name="fork-in-road"}
An if is a fork in the road: the condition decides the path, then both paths meet again.
:::
:::

:::step{type=try title="Change the facts, change the path" file="04-decisions/Loan.java" line="4"}
Run it:

```bash run
cd /workspace/04-decisions && java Loan.java
```

```text
Late by 3 days: fine of 6 rupees.
Shelf checked the loan.
```

Now change `daysLate` to 0 in the editor and run it again:

```text
Returned on time. Thank you!
Shelf checked the loan.
```

Same program, different path. What would a negative `daysLate` print? Predict, then try it. (With -2 it prints
`Returned on time. Thank you!`, because -2 > 0 is false. A program only knows the rules you write; whether a negative
number of days should even be possible is a question for the person writing it.)
:::

:::step{type=example title="Worked example: more than two paths"}
`else if` adds more conditions, checked from the top:

```java
static String fineLevel(int rupees) {
    if (rupees >= 100) {
        return "high";
    } else if (rupees >= 20) {
        return "medium";
    } else {
        return "low";
    }
}
```

Follow `fineLevel(50)`: is 50 >= 100? No. Is 50 >= 20? Yes: return `"medium"`, and the method ends right there.

**Java stops at the first condition that is `true`**, so test the biggest threshold first, and let `else` catch
everything else.
:::

:::step{type=predict title="Guess first"}
:::question
Someone swapped the first two conditions: `if (rupees >= 20) return "medium"; else if (rupees >= 100) return "high";`.
What does `fineLevel(150)` give back?
:::
- [ ] `"high"`
- [x] `"medium"`
- [ ] `"low"`
:::explain
150 is >= 20, so the first condition is already `true`: `"medium"`. The `"high"` branch can never be reached.
:::
:::

:::step{type=task task=grade title="Your turn: a grade from marks"}
Open `Decisions.java` and make `grade(marks)` give back:

- `"A"` for 80 and above, `"B"` for 60 and above, `"C"` for 40 and above, `"F"` below 40;
- `"Invalid"` for marks below 0 or above 100.

Deal with the invalid marks first, then test from the highest grade down. Watch the edges: 80 is an A, 79 a B.

```bash run
cd /workspace/04-decisions && java Decisions.java
```

The first line it prints is `grade(80)`. Look at the edges too: change the 80 in `main` to 79, which must give `B`, and
then to 101, which must give `Invalid`. Then press **Check**.

The usual slips: `>` instead of `>=` (80 becomes a B); testing for invalid marks last (101 becomes an A); a semicolon
right behind the brackets, `if (marks > 100);`, which ends the `if` there, so the block below it runs for every mark; or
`return 'A';` with single quotes, which `javac` refuses: `incompatible types: char cannot be converted to String`.
`'A'` is one `char`; `"A"` is a `String`.
:::

:::step{type=example title="Worked example: a whole rule in one line"}
A rule with an exception: free delivery for orders of ₹500 or more, except heavy items, unless the customer is a
member.

```java
static boolean freeDelivery(int total, boolean heavy, boolean member) {
    return total >= 500 && (!heavy || member);
}
```

Read it as a sentence: "at least 500, **and** either not heavy **or** a member". The brackets keep the exception
together. Without them Java does `&&` before `||`, as it does `*` before `+`, and a member would get free delivery for any
order, even one of ₹100. The whole rule is one `boolean` value, returned directly. No `if` needed.

`freeDelivery(600, false, false)` is `true`, `freeDelivery(600, true, false)` is `false`, and
`freeDelivery(600, true, true)` is `true`.
:::

:::step{type=task task=leap_year title="Your turn: the calendar's tricky rule"}
In `Decisions.java`, make `isLeapYear(year)` give back `true` for leap years:

- divisible by 4 is a leap year,
- **except** divisible by 100, which is not,
- **unless** also divisible by 400, which is.

2024 is `true`, 2023 `false`, 1900 `false`, 2000 `true`, 2100 `false`. "Divisible by 4" is `year % 4 == 0`.

```bash run
cd /workspace/04-decisions && java Decisions.java
```

The second line is `isLeapYear(2100)`. Careful: the starter already prints `false` there, because it returns
`false` for every year, which happens to be right for 2100. Change the year in `main` to 2024 while you work, to
see your rule really answer `true`. Then press **Check**; it tries all the years above, and others such as 1600
and 2019.

The usual slips: only `year % 4 == 0` (1900 and 2100 come out as leap years); the 100 and 400 parts without the
4 (2023 comes out as a leap year); or a single `=`. With `year % 4 = 0` Java says `error: unexpected type`: `=` stores a
value, and `year % 4` is no place to store one. To ask, write `==`.
:::

:::step{type=concept title="switch: choosing by value"}
When you compare one value against several fixed options, Java has a neat tool, the **switch expression**:

```java
static String shelfFor(String genre) {
    return switch (genre) {
        case "fantasy", "science fiction" -> "Shelf A";
        case "history" -> "Shelf B";
        default -> "Shelf C";
    };
}
```

`shelfFor("fantasy")` is `"Shelf A"`, `shelfFor("history")` is `"Shelf B"`, and anything else lands on
`default`: `"Shelf C"`. Each `case` can list several values, and the whole `switch` is one value you can return. (Want to
see it run? Copy the method into `Loan.java`, right below `public class Loan {`, and print `shelfFor("history")` in
`main`.)

For a tiny either-or there is also the **ternary** operator: `books == 1 ? "book" : "books"` reads "if books is 1,
then "book", else "books"". With 4 books it gives `"books"`.
:::

:::step{type=predict title="Quick check (1 of 3)"}
:::question
What does `if (count = 1)` do in Java, where `count` is an `int`?
:::
- [ ] It stores 1 in `count`, then runs the block
- [ ] It compares `count` with 1
- [x] It does not compile
:::explain
An `if` needs a `boolean`. `count = 1` stores a value, and that value is an `int`, so `javac` refuses it. (With a
`boolean` variable it would compile, and always run the block.)
:::
:::

:::step{type=predict title="Quick check (2 of 3)"}
:::question
In an `if` / `else if` chain, two conditions are both `true`. Which block runs?
:::
- [x] Only the first one
- [ ] Both, from top to bottom
- [ ] Only the last one
:::explain
Java stops at the first `true` condition and skips the rest.
:::
:::

:::step{type=predict title="Quick check (3 of 3)"}
:::question
What is `true && !false`?
:::
- [ ] `false`
- [x] `true`
:::explain
`!false` is `true`, and `true && true` is `true`.
:::
:::

:::step{type=deep-dive title="Go deeper: short-circuits and why 2100 is not a leap year"}
**Short-circuit.** `&&` and `||` stop as soon as they know the answer. In `member != null && member.isActive()`,
if `member` is `null`, the right side never runs, which avoids a crash. Professional Java code relies on this all
the time.

**Braces.** Java lets you leave out `{ }` when an `if` has a single line, but then adding a second line later
silently puts it outside the `if`. Most teams always write the braces.

**The calendar.** A year is about 365.2422 days. A leap day every 4 years gives 365.25, slightly too much. Skipping
3 leap days every 400 years (1700, 1800, 1900, but not 2000) brings the average to 365.2425 days (400 years hold
146,097 days). That is still a tiny bit long, so the calendar drifts by about one day in roughly 3,000 years.
:::

:::step{type=recap title="What you can do now"}
You can now:

- Ask true-or-false questions with `== != < > <= >=`, and combine them with `&&`, `||` and `!`.
- Choose a path with `if`, `else if` and `else`, testing the biggest threshold first.
- Return a whole rule as one `boolean`, and pick by value with a `switch` expression.
- Compare with `==`, and write a plain `if (late)` for a `boolean`, because `if (late = true)` compiles and always runs.

:::photo{src="/lesson-images/java/java-04-sketch.webp" alt="Sketchnote: Making decisions. A condition is a question whose answer is true or false; if runs its block only when the answer is true. Flow: if marks > 100, true gives Invalid, else if marks >= 80, true gives A, else the next rule. Remember: Java stops at the first condition that is true; if (x = 3) does not compile, = stores and == compares; A in double quotes is a String, in single quotes a char; 2100 is not a leap year, 2000 was." ai="true"}
One page of notes for this chapter.
:::

Next, chapter 5: loops, so Shelf can go through every book without a line of code for each.
:::

:::step{type=story title="A program that runs is not a program that is right"}
In 1947, the team running the Harvard Mark II computer found it giving wrong answers. The Mark II did its sums
with thousands of **relays**, small electrical switches that click open and shut, and inside one of them they
found the cause: a real moth, stuck between the contacts. They taped it into the logbook with the note "First actual case of bug being
found." That page is now in the Smithsonian museum.

:::photo{src="/lesson-images/python/first-computer-bug-1947.webp" alt="A page of the Harvard Mark II logbook from 9 September 1947, with a moth taped to it and the note First actual case of bug being found" credit="U.S. Naval History and Heritage Command" license="Public domain" source="https://commons.wikimedia.org/wiki/File:First_Computer_Bug,_1947.jpg"}
The real logbook page, 9 September 1947: the moth is still taped to it. It was found the way you will find your bugs today: by looking closely at where the wrong answer came from.
:::

Java catches many mistakes before your program even starts (chapter 2 showed how). But no compiler can catch
this kind: Shelf's `totalFines` compiles perfectly, runs without a crash, and says ₹50 when the fines add up to
₹60. Today you learn to hunt both kinds: the loud ones that crash, and the quiet ones that just lie.

:::mission
Read a real stack trace, then use println and jshell to find and fix two bugs that never crash.
:::
:::

:::step{type=try title="Make a program crash" file="06-finding-bugs/Report.java" line="3-18"}
Open `Report.java`. It prints the average fine for each day:

```java
static int average(int[] fines) {
    int total = 0;
    for (int fine : fines) {
        total += fine;
    }
    return total / fines.length;
}

static String summary(String day, int[] fines) {
    return day + ": average fine " + average(fines) + " rupees";
}
```

`total += fine` is short for `total = total + fine`. Run it:

```bash run
cd /workspace/06-finding-bugs && java Report.java
```

```text
Monday: average fine 20 rupees
Exception in thread "main" java.lang.ArithmeticException: / by zero
	at Report.average(Report.java:8)
	at Report.summary(Report.java:12)
	at Report.main(Report.java:17)
```

Monday worked; Tuesday, with no fines at all, crashed. This is a **stack trace**: the list of method calls that
were waiting for an answer when the exception happened. Java puts the newest call at the **top**.
:::

:::step{type=concept title="Read a stack trace from the top"}
Press Play and read this one the way Java developers do:

:::diagram{name="java-stack-trace"}
The first line says what went wrong; the first at line says where; the lines below say how the program got there.
:::

So the story, told in the order things happened, is: `main` (line 17) called `summary("Tuesday", ...)`, which
(line 12) called `average` with an empty array, which (line 8) divided `0 / 0`. Integer division by zero has no
answer, so Java threw an `ArithmeticException`.

The fix is a **decision**: what should the average of no fines be? For Shelf, 0 makes sense. With chapter 4's
tools, that is one `if` at the top of `average`:

```java
if (fines.length == 0) {
    return 0;
}
```

Add it, and run the same command again: Tuesday now says `average fine 0 rupees`.

In big programs, a stack trace can be 50 lines long, most of them inside Java's own libraries (`java.base/...`).
Look for the **first line that names your own class**: that is where to start.
:::

:::step{type=try title="Now the quiet kind" file="06-finding-bugs/Fines.java" line="4-21"}
Open `Fines.java` and run it:

```bash run
cd /workspace/06-finding-bugs && java Fines.java
```

```text
50
true
```

No exception, no error. But the fines 10 + 20 + 30 are **60**, not 50. And `canBorrow(5, 5)` says `true`: a
member who already has 5 books, with a limit of 5, is allowed one more? That breaks the library's rule.

The compiler checked every type and found nothing wrong, because nothing *is* wrong with the types. The logic is
wrong. Time for detective work.
:::

:::step{type=example title="Worked example: make the invisible visible"}
A bug lives in values you cannot see: the variables inside a method while it runs. The simplest debugging tool
in the world is still `println`: print what you want to see, run, compare with what you expected, then remove it.

Suppose you doubt a loop that doubles every price. Add one line inside it:

```java
static int doubledTotal(int[] prices) {
    int total = 0;
    for (int i = 0; i < prices.length; i++) {
        System.out.println("i=" + i + " price=" + prices[i] + " total so far=" + total);
        total = total + prices[i] * 2;
    }
    return total;
}
```

With `{10, 20}`, it prints `i=0 price=10 total so far=0`, then `i=1 price=20 total so far=20`. Each line shows
one lap. Compare them with what you expected, lap by lap; the first lap that differs points at the bug. Label your
values (`"i=" + i`), or a screen full of bare numbers becomes a puzzle of its own.

The same trick finds a bug that hides in another method. Print what each method gives back, in the order they work, and
look for the **first** wrong number. The method that shows you a wrong answer is often not the one that made it.
:::

:::step{type=predict title="Guess first"}
:::question
A method adds up the pages you read this week. Its loop is `for (int i = 0; i < pages.length - 1; i++)`. For
`{30, 12, 25}`, which numbers does it add?
:::
- [x] 30 and 12
- [ ] 12 and 25
- [ ] 30, 12 and 25
:::explain
The array has 3 numbers, so the loop runs while `i < 2`: positions 0 and 1. The 25 at position 2 is never added, and
the answer is 42 instead of 67. Nothing crashes. But print one line on every lap, and you see it at once: two lines,
`i=0 pages=30` and `i=1 pages=12`, where you expected three.
:::
:::

:::step{type=task task=fix_total_fines title="Your turn: the total that forgets"}
Fix `totalFines` in `Fines.java`, so `totalFines(new int[] {10, 20, 30})` gives `60`.

1. Do not guess. Print `i` and the fine on every lap, as in the worked example, and run the file. How many lines do you
   see for three fines? Which fine never shows up?
2. A counting loop has three parts: where it starts, how long it goes on, and its step. Find the part that leaves
   that fine out, and repair it.
3. Take your `println` out again, and run the file once more.

```bash run
cd /workspace/06-finding-bugs && java Fines.java
```

The first line is `60` when you are done. An empty array must still give `0`. Then press **Check**. The usual slip:
also changing `<` to `<=` "to be safe", which reaches position 3 and crashes with chapter 5's
`ArrayIndexOutOfBoundsException`.
:::

:::step{type=concept title="jshell: call one method by hand"}
`println` means editing the file and running the whole program. Sometimes you just want to **ask a method a
question**. Java's interactive shell, **jshell**, lets you do exactly that. Start it:

```bash run
cd /workspace/06-finding-bugs && jshell
```

```text
|  Welcome to JShell -- Version 25.0.5.1
|  For an introduction type: /help intro

jshell>
```

(The very first time, a line like `INFO: Created user preferences directory.` comes before it: Java makes a folder for
its settings. It is harmless.) jshell now waits for you. Type the lines after `jshell>` one by one, and press Enter
after each:

```text
jshell> /open Fines.java

jshell> Fines.totalFines(new int[] {10, 20, 30})
$2 ==> 60

jshell> Fines.canBorrow(4, 5)
$3 ==> true

jshell> Fines.canBorrow(5, 5)
$4 ==> true

jshell> Fines.canBorrow(6, 5)
$5 ==> false

jshell> /exit
|  Goodbye
```

Your total is right now. Look at the three questions about borrowing. With 4 books of 5, `true` is right. With 6 of
5, `false` is right. Only the one in the middle, **exactly at the limit**, is wrong. That is what small, sharp questions
do for you: they show where the bug sits, and in jshell each one takes two seconds.

Why `Fines.` in front? Inside `Fines.java` the call is just `totalFines(...)`. jshell stands outside the class, so you
say whose method you mean. Without `Fines.`, it answers `cannot find symbol`.

`$4 ==> true` means "the answer is `true`, and jshell keeps it under the name `$4`". (Why does the first answer get
`$2`, and not `$1`? jshell counts everything you give it, and the class you loaded with `/open` was number 1.)

If you change the file, type `/open Fines.java` again: jshell knows only what it has loaded.
:::

:::step{type=task task=fix_can_borrow title="Your turn: at the limit means no more"}
Fix `canBorrow` in `Fines.java`. A member may borrow while they have **fewer** books than the limit; at the limit,
no more:

- `canBorrow(4, 5)` gives `true` (one slot of room left),
- `canBorrow(5, 5)` gives `false` (no room left),
- `canBorrow(0, 0)` gives `false`.

1. Look inside: print `room` before the `return`, or try the values in jshell.
2. What is `room` exactly at the limit? Is that enough room to borrow?
3. Fix the comparison, take your debugging line out, and run the file: `60`, then `false`.

```bash run
cd /workspace/06-finding-bugs && java Fines.java
```

Then press **Check**. The usual slip: `borrowed <= limit`, which is the same bug written another way: 5 <= 5 is
true.
:::

:::step{type=predict title="Quick check (1 of 3)"}
:::question
In a Java stack trace, which line usually tells you where the problem happened in **your** code?
:::
- [ ] The last `at` line, at the bottom
- [x] The first `at` line that names your own class
- [ ] The line that starts with `Exception in thread "main"`
:::explain
The line with `Exception in thread` says **what** went wrong. The `at` lines say where, newest first, so the first one
in your own class is where to look. The bottom one is only where the program began.
:::
:::

:::step{type=predict title="Quick check (2 of 3)"}
:::question
A method compiles, runs, and returns a wrong number. What helps most?
:::
- [ ] Compile it again with `javac`, for a better message
- [ ] Read its stack trace from the top
- [x] Call it with a tiny input whose answer you know
:::explain
It compiles and it does not crash, so there is no message and no stack trace to read. Give it a tiny input, in jshell
for example, and print the values inside it until you see the first one that is wrong.
:::
:::

:::step{type=predict title="Quick check (3 of 3)"}
:::question
The library buys shelves for 100 new books. One shelf holds 40 books and costs ₹900, and the carpenter takes ₹500. That
makes 3 shelves and ₹3200, but Shelf says 2300:

```java
static int shelves(int books) {
    return books / 40;
}

static int price(int books) {
    return shelves(books) * 900;
}

static int total(int books) {
    return price(books) + 500;
}
```

You print all three for 100 books: `shelves=2 price=1800 total=2300`. In which method is the bug?
:::
- [ ] `total`: its answer is wrong
- [ ] `price`: 1800 is wrong
- [x] `shelves`: the first wrong number is its 2
:::explain
`price` and `total` do their sums right, with a wrong number that they were given. It began with the 2: `100 / 40` drops
everything after the point (chapter 3), and the last 20 books get no shelf. So you repair `shelves`, and the other two are
right by themselves.
:::
:::

:::step{type=deep-dive title="Go deeper: debuggers, assertions and logs"}
**A real debugger.** Big Java editors (IntelliJ IDEA, Eclipse, VS Code with Java support) let you click next to a
line to set a **breakpoint**, run the program, and pause there to look at every variable. It is `println` without
editing the file. Java's own command-line debugger is called `jdb`.

**Assertions.** `assert total >= 0 : "total can never be negative";` stops the program when something impossible
happens. Java ignores assertions unless you run with `java -ea`. Without `-ea` the program just runs on. With it, it
stops with `java.lang.AssertionError: total can never be negative`. So do not rely on them in a finished program. Tests
have their own checks, which are always on (chapter 18).

**Reproduce it small.** The jshell session above is the professional habit: find the smallest input that shows
the bug (5 books of 5, instead of a whole month of loans), and the cause is usually obvious.

**Off-by-one.** Starting at 1 instead of 0, or `>=` where `>` was meant: one too few or one too many, in every
language, every day. You have now fixed one of each.
:::

:::step{type=recap title="What you can do now"}
You can now:

- Tell a compile error, an exception (a loud crash) and a logic bug (a quiet wrong answer) apart.
- Read a Java stack trace: what went wrong first, then the `at` lines, newest first.
- Make hidden values visible with labelled `println`s.
- Ask a method questions directly in jshell with `/open` and a call.

:::photo{src="/lesson-images/java/java-06-sketch.webp" alt="Sketchnote: Finding bugs. An exception stops the program with a stack trace; a logic bug runs to the end and gives a wrong answer. Flow: know the right answer, run it and get 50 not 60, println with the label i=, find the first wrong lap, fix that line. Remember: a Java stack trace lists the newest call at the top; look for the first line that names your own class; in jshell, /open the file, then call one method; test with tiny inputs whose answer you know." ai="true"}
One page of notes for this chapter.
:::

That is the end of Part 1. Shelf can talk, count, decide and loop, and you can fix it when it misbehaves. Next,
Part 2: working with data, starting with strings.
:::

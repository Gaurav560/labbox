:::step{type=story title="How would you count ten thousand books?"}
Shelf's library has 10,000 books. To total up today's returns, would you write one line per book? Ten thousand
lines? Nobody does. You write the instruction **once** and tell Java: "do this for every item". That is a
**loop**, and it is why computers are so good at boring, repetitive work: they never get tired and never skip one.

Java has four kinds of loops, and today you meet all of them. You also meet one famous crash that every Java developer
has seen at least once.

:::mission
Write `sumTo`, which adds up 1 + 2 + ... + n, and `countVowels`, which counts the vowels in any text.
:::
:::

:::step{type=concept title="for-each: once for every item" file="05-loops/Week.java" line="4-10"}
Open `Week.java`, and run it:

```java
int[] returned = {12, 9, 15, 4, 20};

for (int count : returned) {
    System.out.println("Returned: " + count);
}

System.out.println("Done: that was the whole week.");
```

```bash run
cd /workspace/05-loops && java Week.java
```

```text
Returned: 12
Returned: 9
Returned: 15
Returned: 4
Returned: 20
Done: that was the whole week.
```

`int[] returned = {12, 9, 15, 4, 20};` is an **array**: several `int` values in one variable (chapter 8 is all
about arrays). The loop reads: "for each `int count` in `returned`, run the body".

1. Java takes the first value, `12`, puts it in `count`, and runs the body.
2. It takes the next one, `9`, and runs the body again.
3. It repeats until there are no values left, then carries on after the loop.

Each pass is a **lap**, or in the language of the books an **iteration** (from the Latin word for "again"). The loop
variable needs a type too, `int count`, because every value in the array is an `int`.

One `println` in the loop, five lines of output. Add a sixth number to the array and run it again: the loop does one
more lap without you touching it.

:::picture{name="running-track"}
A loop is a lap around a track: the same route each time, with a new item on every lap.
:::
:::

:::step{type=try title="A variable lives inside its braces" file="05-loops/Scope.java" line="6-11"}
Next you want the **sum** of the week. Here is a first attempt, in `Scope.java`. It looks reasonable, and it does not
even compile:

```java
int[] returned = {12, 9, 15};

for (int count : returned) {
    int total = 0;
    total = total + count;
}

System.out.println(total);
```

```bash run
cd /workspace/05-loops && java Scope.java
```

```text
Scope.java:11: error: cannot find symbol
        System.out.println(total);
                           ^
  symbol:   variable total
  location: class Scope
1 error
error: compilation failed
```

"Cannot find `total`", although it stands right there, four lines higher? Yes, because of one simple rule: **a variable
lives from the line that makes it to the closing `}` of the braces it was made in**. `total` was made inside the
loop's braces. At the closing `}` it is gone, and line 11 stands outside. The part of the code where a variable exists
is called its **scope**.

The braces do one more thing here: every lap makes a brand-new `total`, starting at 0 again. So even inside the loop
it would never grow.

Repair it: move the line `int total = 0;` **above** the loop, and run the file again. Now `total` is made once, before
the first lap, and it is still alive after the last one:

```text
36
```
:::

:::step{type=example title="Worked example: a running total"}
The most useful loop in the world keeps a **running total**:

```java
static int weekTotal(int[] counts) {
    int total = 0;
    for (int count : counts) {
        total = total + count;
    }
    return total;
}

weekTotal(new int[] {12, 9, 15})    // 36
```

(`new int[] {12, 9, 15}` makes an array on the spot, without giving it a name first.) Step through it and watch
`total` grow:

:::trace{title="weekTotal(new int[] {12, 9, 15})"}
| count | total | note |
|---|---|---|
|  | 0 | Before the loop: total starts at zero. |
| 12 | 12 | First lap: 0 + 12. |
| 9 | 21 | 12 + 9. |
| 15 | 36 | 21 + 15. |
|  | 36 | No values left: return 36. |
:::

Three parts, always in this order: **before** the loop, set up the answer; **inside**, update it with one item;
**after**, return it. The rule about braces is the reason: only a variable made before the loop is still there after
it. Counting works the same way: add 1 instead of the item, and only when a condition is true.
:::

:::step{type=concept title="The counting for loop"}
Sometimes you do not have a list: you want to count. Java's classic `for` loop has three parts in its brackets:

```java
for (int i = 0; i < 3; i++) {
    System.out.println("Lap " + i);
}
```

```text
Lap 0
Lap 1
Lap 2
```

- `int i = 0` runs once, before the loop: start the counter at 0.
- `i < 3` is checked **before** every lap: keep going while it is `true`.
- `i++` runs **after** every lap: add 1 to `i` (`i++` is short for `i = i + 1`).

The counter is often used as a **position**. Positions in Java arrays start at **0**, so a counter that visits a whole
array starts at 0 and stops **before** the length. `returned[i]` is the item at position `i`:

```java
int[] returned = {12, 9, 15};
for (int i = 0; i < returned.length; i++) {
    System.out.println(returned[i]);
}
```

This array has 3 items, at the positions 0, 1 and 2, and the loop prints all three. Get it wrong by one, with `<=`
instead of `<`, and Java crashes on the last lap (this comes from a small file called `Oops.java`):

```text
12
9
15
Exception in thread "main" java.lang.ArrayIndexOutOfBoundsException: Index 3 out of bounds for length 3
	at Oops.main(Oops.java:5)
```

Position 3 does not exist in an array of length 3. That message, `Index ... out of bounds`, is one of the most
common in Java. Now you know what it means. (`returned.length` is the number of items in the array; for arrays
it is written **without** brackets, unlike a string's `length()`.)
:::

:::step{type=predict title="Guess first"}
:::question
Which numbers does this loop print?

```java
for (int i = 1; i < 4; i++) {
    System.out.println(i);
}
```
:::
- [x] 1, 2 and 3
- [ ] 1, 2, 3 and 4
- [ ] 0, 1, 2 and 3
:::explain
The counter starts at 1. `i < 4` is checked before every lap, and when `i` is 4 it is false, so 4 is never printed. To
include the last number, write `<=`. Keep that in mind for your next task.
:::
:::

:::step{type=task task=sum_to title="Your turn: 1 + 2 + ... + n"}
Open `Loops.java` and make `sumTo(n)` give back 1 + 2 + ... + n. For 0 or a negative `n`, give back 0.

`sumTo(5)` gives `15`, `sumTo(1)` gives `1`, and `sumTo(0)` gives `0`. A counting `for` loop and a running total
do it; a loop whose condition is false from the start simply never runs, which handles 0 and negatives for free.

```bash run
cd /workspace/05-loops && java Loops.java
```

The first line it prints is `sumTo(5)`. Then press **Check**.

The usual slip: `i < n` instead of `i <= n`. It leaves `n` itself out, and `sumTo(5)` gives `10`, not 15. "Up to and
including n" is `<=`.
:::

:::step{type=try title="while: when nobody knows the number of laps" file="05-loops/Savings.java" line="7-10"}
A `for` loop is right when you can count the laps. Sometimes you cannot. The library saves ₹300 a month for a new
bookshelf that costs ₹1,000. After how many months is there enough? A **`while`** loop repeats as long as its
condition is `true`. Open `Savings.java`:

```java
int saved = 0;
int months = 0;

while (saved < 1000) {
    saved = saved + 300;
    months++;
}

System.out.println("After " + months + " months: " + saved + " rupees.");
```

```bash run
cd /workspace/05-loops && java Savings.java
```

```text
After 4 months: 1200 rupees.
```

1. Java looks at the condition **before** every lap: is `saved` still below 1000?
2. While it is `true`, the body runs: 300, 600, 900, 1200.
3. At 1200 the condition is `false`, and the program carries on below the loop.

Change `300` to `50` and run it again: 20 months. You did not have to know that number, the loop found it.

**The loop that never ends.** Something in the body must change the condition. Leave out the line
`saved = saved + 300;`, and `saved` stays 0 for ever: the program prints nothing and never comes back. That happens to
everyone, and it breaks nothing. Press **Ctrl+C** in the terminal to stop it. (**Check** stops such a loop by itself
after a few seconds and tells you the line.)
:::

:::step{type=try title="do...while: at least one lap" file="05-loops/Digits.java" line="7-10"}
The fourth loop turns the order round. **`do...while`** runs the body first and looks at the condition **after** the
lap, so the body always runs at least once. `Digits.java` counts the digits of a number:

```java
int number = 2026;
int digits = 0;

do {
    number = number / 10;
    digits++;
} while (number > 0);
```

```bash run
cd /workspace/05-loops && java Digits.java
```

```text
Digits: 4
```

`number / 10` cuts off the last digit (integer division, from chapter 3): 2026, 202, 20, 2, 0. Four laps, four digits.
Note the semicolon after the last bracket: only this loop needs one.

Why not a plain `while`? Change `number` to `0` and run it again. It says `Digits: 1`, and that is right, because 0 is
written with one digit. A `while (number > 0)` would find its condition false from the start, never run, and say 0. You
will need this loop far less often than the other three, but now you know it when you see it.
:::

:::step{type=try title="continue and break: skip one, or stop early" file="05-loops/Returns.java" line="4-17"}
A loop does not have to treat every item the same way, and it does not have to go on to the end. Six books came back
today, and `Returns.java` knows how many days late each one is:

```java
int[] daysLate = {3, 0, 12, 40, 5, 7};

for (int days : daysLate) {
    if (days == 0) {
        continue;
    }
    if (days > 30) {
        System.out.println(days + " days late: call the librarian.");
        break;
    }
    System.out.println(days + " days late: " + days * 2 + " rupees.");
}
System.out.println("The desk is free again.");
```

```bash run
cd /workspace/05-loops && java Returns.java
```

```text
3 days late: 6 rupees.
12 days late: 24 rupees.
40 days late: call the librarian.
The desk is free again.
```

- **`continue`** ends **this lap** and goes on with the next one. The second book is on time, so there is nothing to pay
  and nothing to print.
- **`break`** ends **the whole loop** at once, and the program carries on below it. After the book that is 40 days late,
  the 5 and the 7 never get their turn.

Change `40` to `4` and run it again. Now nothing stops the loop, and all five late books are printed.

`continue` is handy when there are several reasons to skip an item: in chapter 16 you skip the broken lines of a file this
way. `break` saves work: when the book you are looking for is the third of 10,000, there is no reason to look at the
others. In a loop inside a loop, which you meet in a moment, both work on the inner loop only.
:::

:::step{type=concept title="Looping over the characters of a string"}
A `String` is a sequence of characters, type `char`. You can look at one with `charAt(i)`, or loop over all of
them with `toCharArray()`:

```java
"Hobbit".charAt(0)     // 'H'
"Hobbit".length()      // 6

for (char c : "pen".toCharArray()) {
    System.out.println(c);
}
```

```text
p
e
n
```

Two helpers for characters: `Character.toLowerCase(c)` gives the small letter, and `"aeiou".indexOf(c)` gives
the position of `c` in `"aeiou"`, or `-1` when it is not there. So `"aeiou".indexOf(c) >= 0` asks "is `c` a
vowel?".
:::

:::step{type=task task=count_vowels title="Your turn: count the vowels"}
In `Loops.java`, make `countVowels(text)` give back how many vowels (a, e, i, o, u) the text has, in either case.

`countVowels("Hello World")` gives `3`, and `countVowels("The Hobbit")` gives `3`. Uppercase vowels count too:
`countVowels("AEIOU")` gives `5`.

Loop over the characters, lower each one, and count the vowels: a counter, a loop and an `if`.

```bash run
cd /workspace/05-loops && java Loops.java
```

The second line it prints is `countVowels("The Hobbit")`, so it must say `3`. Then press **Check**.

The usual slips: comparing a `char` with a string in double quotes, `c == "a"`, which `javac` refuses with
`error: bad operand types for binary operator '=='` (a `char` is written `'a'`); or forgetting
`Character.toLowerCase`, so `AEIOU` counts as 0.
:::

:::step{type=try title="A loop inside a loop" file="05-loops/Labels.java" line="4-10"}
The library has 3 shelves with 4 places each, and every place needs a label. For each shelf you go through all its
places: a loop inside a loop. Open `Labels.java`:

```java
for (int shelf = 1; shelf <= 3; shelf++) {
    String row = "Shelf " + shelf + ":";
    for (int place = 1; place <= 4; place++) {
        row = row + " " + shelf + "-" + place;
    }
    System.out.println(row);
}
```

```bash run
cd /workspace/05-loops && java Labels.java
```

```text
Shelf 1: 1-1 1-2 1-3 1-4
Shelf 2: 2-1 2-2 2-3 2-4
Shelf 3: 3-1 3-2 3-3 3-4
```

The inner loop does **all** its laps for **every single lap** of the outer loop. Step through the beginning:

:::trace{title="The first laps of Labels.java"}
| shelf | place | row | note |
|---|---|---|---|
| 1 |  | Shelf 1: | The outer loop starts its first lap and makes a new row. |
| 1 | 1 | Shelf 1: 1-1 | The inner loop starts at 1. |
| 1 | 2 | Shelf 1: 1-1 1-2 | Its second lap. shelf is still 1. |
| 1 | 3 | Shelf 1: 1-1 1-2 1-3 | Its third lap. |
| 1 | 4 | Shelf 1: 1-1 1-2 1-3 1-4 | Its last lap. Then the row is printed. |
| 2 |  | Shelf 2: | The outer loop goes on to 2, and makes a new row. |
| 2 | 1 | Shelf 2: 2-1 | The inner loop starts at 1 again. |
:::

Look where `row` is made: inside the outer loop, so every shelf gets a fresh one, and before the inner loop, so it
survives all four places. The rule about braces again.

The laps **multiply**: 3 shelves times 4 places is 12 labels. Make it 5 shelves and you get 20. Keep that in mind for
big numbers. Comparing each of the library's 10,000 books with each of the others takes about 100 million laps.
:::

:::step{type=predict title="Quick check (1 of 3)"}
:::question
An outer loop does 3 laps. The loop inside it does 5 laps each time. How often does the inner body run?
:::
- [ ] 8
- [x] 15
- [ ] 5
:::explain
The inner loop does all its 5 laps for every single lap of the outer loop: 3 times 5 is 15.
:::
:::

:::step{type=predict title="Quick check (2 of 3)"}
:::question
What does `ArrayIndexOutOfBoundsException: Index 3 out of bounds for length 3` mean?
:::
- [x] The code asked for position 3, one too far
- [ ] The item at position 3 has no value yet
- [ ] The array has no items at all
:::explain
An array of length 3 has positions 0, 1 and 2. Asking for 3 is one too far: usually a `<=` that should be `<`.
:::
:::

:::step{type=predict title="Quick check (3 of 3)"}
:::question
In a running total, `int total = 0;` stands inside the loop's braces, and `return total;` below the loop. What
happens?
:::
- [ ] It gives back only the last item
- [ ] It gives back 0
- [x] It does not compile
:::explain
A variable lives only inside the braces it was made in. Below the loop there is no `total`, so Java says
`cannot find symbol`. Even inside, it would start again at 0 on every lap. Make it once, before the loop.
:::
:::

:::step{type=deep-dive title="Go deeper: a loop that knows the answer, and streams"}
**Is there a shorter way than a loop?** For 1 + 2 + ... + n there is: `n * (n + 1) / 2`. For 5 that is 5 * 6 / 2 = 15, and
for 10,000 it is one small sum instead of 10,000 laps. The loop is still worth knowing, because most sums in a real
program (all the fines of a week, all the pages of a shelf) have no such shortcut.

**Streams.** In chapter 14 you will write many loops in a shorter style: `IntStream.rangeClosed(1, n).sum()` adds 1 to n
in one line. (`rangeClosed` includes n, so for 5 it gives 15.) Knowing the loop first means you will understand what that
line does.
:::

:::step{type=recap title="What you can do now"}
You can now:

- Loop over every item with `for (int x : array)`, and count with `for (int i = 0; i < n; i++)`.
- Repeat with `while` as long as a condition is true, and with `do...while` at least once.
- Skip an item with `continue`, and leave a loop early with `break`.
- Say where a variable lives: from its line to the closing brace of its block.
- Build an answer with the before / inside / after pattern: running totals and counters.
- Put a loop inside a loop, and work out how many laps that makes.
- Explain `ArrayIndexOutOfBoundsException` and the off-by-one mistake that causes it.
- Loop over a string's characters with `toCharArray()`.

:::photo{src="/lesson-images/java/java-05-sketch.webp" alt="Sketchnote: Loops. A loop runs its body again and again, once for each item, or while a condition stays true. Flow: int total = 0, for i from 1 while i <= n, total = total + i, i++ and check again, return total. Remember: array positions start at 0; i < length stops in time, i <= length crashes; set up the answer before the loop; a char is written with single quotes, a String with double quotes." ai="true"}
One page of notes for this chapter.
:::

Next, chapter 6: finding bugs. Two of Shelf's methods compile and run, and give wrong answers anyway.
:::

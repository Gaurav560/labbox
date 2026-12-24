:::step{type=story title="Can adding 1 make a number negative?"}
Take the biggest whole number Java's `int` can hold, 2147483647, and add 1. What do you get? 2147483648, surely.
Java says:

```text
-2147483648
```

A huge **negative** number. Is Java broken? No: every `int` lives in a fixed-size box of 32 **bits** (a bit is a
single 0 or 1). When the box is full, the next number is the smallest one that fits, the way the distance counter of
an old car goes from 99999 back to 00000. But the car goes back to 0, and Java went to minus two billion. By the end of
this chapter you will know exactly why, and why programs that handle money care so much about types.

Shelf counts books and adds up late fees, so today you learn how Java stores numbers and text.

:::mission
Write `percent`, which tells Shelf what share of books came back on time, and `formatRupees`, which shows a late
fee stored in paise as rupees.
:::
:::

:::step{type=concept title="Variables: a name, a type and a value" file="03-variables-and-types/Today.java" line="4-10"}
Open `Today.java`:

```java
int borrowed = 7;
int returned = 4;
double fineRupees = 12.5;

int stillOut = borrowed - returned;
System.out.println("Books still out: " + stillOut);
```

`int borrowed = 7;` creates a **variable**: a name (`borrowed`) for a value (`7`), with a **type** (`int`). In Java
the type comes first, and it never changes: `borrowed` will always hold a whole number. Give it text, with
`int borrowed = "seven";` in line 4, and Java refuses before anything runs:

```text
Today.java:4: error: incompatible types: String cannot be converted to int
        int borrowed = "seven";
                       ^
```

The everyday types:

| Type | Holds | Example |
|---|---|---|
| `int` | whole numbers, up to about 2.1 billion | `int books = 7;` |
| `long` | much bigger whole numbers | `long views = 9000000000L;` |
| `double` | numbers with a decimal point | `double fine = 12.5;` |
| `boolean` | `true` or `false` | `boolean late = true;` |
| `char` | one character, in single quotes | `char grade = 'A';` |
| `String` | text, in double quotes | `String title = "The Hobbit";` |

The `L` at the end of `9000000000L` says "this number is a `long`". Without it Java reads every whole number in your code
as an `int`, and stops with `error: integer number too large`.

`String` has a capital S because it is a **class**, and the name of a class starts with a capital letter (chapter 9 is
all about classes). The other five are **primitive** types: built into the language itself, not made from a class. And
unlike in maths class, `=` here means "store", not "equals": `stillOut = stillOut - 1;` is perfectly fine (work out the
right side, then store it).

:::picture{name="labelled-jars"}
A variable is a labelled jar: the label is the name, the jar's shape is the type, and only values of that shape fit.
:::
:::

:::step{type=try title="One day at the library" file="03-variables-and-types/Today.java" line="4-12"}
Run it:

```bash run
cd /workspace/03-variables-and-types && java Today.java
```

```text
Books still out: 3
Fines today: 12.5 rupees
7 / 2 = 3, but 7 / 2.0 = 3.5
```

Look at the last line. `7 / 2` is **3**? And `7 / 2.0` is 3.5? Hold that thought: it is the most important rule of
this chapter. First change `borrowed` to 10 and run the file again. The first line now says `Books still out: 6`: you
changed one value, and everything worked out from it follows.

Two rules that everybody breaks once. Break each of them here, read what Java says, and put the line right again:

- **A name has no spaces.** It is made of letters, digits and `_`, and it does not start with a digit. Write
  `int still out = 3;`, and Java says only `error: ';' expected`: after `still` it did not expect one more word. So Java
  programmers glue the words together and give every new word a capital letter: `stillOut`, `fineRupees`. And choose a
  name that says what is inside. In a month, `stillOut` still tells you something, and `x` does not.
- **The first value comes before the first use.** Make line 4 `int borrowed;`, without a value. Line 8 uses it, and Java
  refuses: `error: variable borrowed might not have been initialized`. To **initialize** a variable means to give it its
  first value.
:::

:::step{type=concept title="Dividing whole numbers throws the fraction away"}
When **both** sides of `/` are whole numbers (`int`), Java does **integer division**: it gives back a whole number
and throws the fraction away. Not rounding: just cutting.

| Code | Answer | Why |
|---|---|---|
| `7 / 2` | `3` | both `int`: the .5 is cut off |
| `7 / 2.0` | `3.5` | one side is a `double`, so the answer is too |
| `7 % 2` | `1` | `%` is the remainder: 7 = 2 * 3 + 1 |
| `(double) 7 / 2` | `3.5` | `(double)` turns 7 into 7.0 first |
| `(int) 3.99` | `3` | `(int)` cuts a double down; it does not round |

Writing a type in brackets before a value is a **cast**: "treat this as a double". Cast **before** dividing,
never after: `(double) (7 / 2)` is `3.0`, because the brackets make the division happen first, between two ints,
and the .5 is already gone by the time the cast arrives.
:::

:::step{type=predict title="Guess first"}
:::question
`int onTime = 45; int total = 60;` What is `onTime / total * 100`?
:::
- [x] `0`
- [ ] `75`
- [ ] `75.0`
:::explain
`45 / 60` is integer division: 0.75 is cut down to 0, and `0 * 100` is 0. To get 75.0, make it a double before
dividing: `(double) onTime / total * 100`.
:::
:::

:::step{type=example title="Worked example: an average with one decimal"}
The average of three marks, rounded to one decimal place:

```java
static double average(int a, int b, int c) {
    double avg = (double) (a + b + c) / 3;
    return Math.round(avg * 10) / 10.0;
}

average(70, 75, 80)    // 75.0
average(70, 71, 71)    // 70.7
average(1, 2, 2)       // 1.7
```

1. `(double) (a + b + c)` turns the sum into a double **before** dividing, so nothing is cut off. For 70, 71 and 71,
   `avg` is now `70.66666666666667`.
2. `Math.round(x)` rounds to the nearest whole number. To keep one decimal, multiply by 10 (about 706.67), round (707),
   then divide by `10.0` (70.7). It has to be `10.0`: with a plain `10`, both sides would be whole numbers, and the
   decimal you wanted to keep would be cut off.

Your first task has this shape, with a percentage instead of an average.
:::

:::step{type=example title="Worked example: one case with its own answer"}
Your task has one more thing: a special case, a total of 0. A special case gets its own answer, before the real work
starts. That is a job for `if`, which you met in chapter 2. Here is how a sign on the shelf for new books finds its words:

```java
static String booksLeft(int books) {
    if (books == 0) {
        return "none left";
    }
    return books + " left";
}

booksLeft(0)     // "none left"
booksLeft(3)     // "3 left"
```

1. `books == 0` asks a question: is `books` equal to 0? Asking takes **two** equals signs. A single `=` means "store", and
   Java refuses it here: `error: incompatible types: int cannot be converted to boolean`.
2. `return` gives the answer back **and ends the method**. With 0 books, the last line is never reached.
3. With any other number, Java skips the lines between the braces and carries on below them.

Chapter 4 is all about `if`. For now, this much is enough.
:::

:::step{type=task task=percent title="Your turn: books returned on time"}
Open `Numbers.java` and make `percent(scored, total)` give back `scored` out of `total` as a percentage, rounded to
one decimal. When `total` is 0, give back 0 (dividing by zero makes no sense).

`percent(45, 60)` gives `75.0`, `percent(1, 3)` gives `33.3`, and `percent(7, 0)` gives `0.0`. (The starter says
`return 0;` in a method that promises a `double`: Java quietly widens the `0` to `0.0`, which is why it runs.)

```bash run
cd /workspace/03-variables-and-types && java Numbers.java
```

The first line it prints is `percent(45, 60)`. To see the other two answers, change the numbers in `main` and run the
file again. Then press **Check**.

The usual slips: `scored / total * 100` without a cast gives `0.0` (the integer division from the Guess step); and
forgetting the zero check. That one is a surprise: `7.0 / 0` in Java is not an error but `Infinity`, and rounding
Infinity gives the biggest `long` there is, so `percent(7, 0)` comes out as `9.223372036854776E17`. (`E17` means "times
10 to the power of 17": Java writes very big doubles this way.) Check `total == 0` first.
:::

:::step{type=concept title="Boxes of a fixed size, and money" file="03-variables-and-types/FullBox.java" line="4-8"}
Back to the mystery from the start. `FullBox.java` takes the largest `int`, adds 1, and then prints both numbers bit by
bit:

```bash run
cd /workspace/03-variables-and-types && java FullBox.java
```

```text
2147483647 + 1 = -2147483648
1111111111111111111111111111111
10000000000000000000000000000000
```

Why is it negative? Look at a tiny box of 4 bits, where you can count along. (Java has no box that small, but the rule is
the same.) From the right, the places are worth 1, 2 and 4. The first place on the left is worth **minus 8**: that is how
zeros and ones can stand for a number below 0.

| Bits | What counts | Number |
|---|---|---|
| `0101` | 4 + 1 | 5 |
| `0111` | 4 + 2 + 1 | 7, the largest that fits |
| `1000` | -8 | -8, the smallest that fits |
| `1001` | -8 + 1 | -7 |

Add 1 to `0111`. It goes as with 199 + 1: every full place becomes 0 and carries a 1 to its left. The carry ends in the
first place, so you get `1000`, and that is minus 8. An `int` does the same with 32 bits. The largest one is 31 ones (Java
does not print the 0 in front of them). Add 1, and only the first place is left, the one that is worth minus
2,147,483,648.

This is called **overflow**, and Java does not warn you: it is your job to pick a type that is big enough. A `long` has 64
bits and goes up to 9,223,372,036,854,775,807, about 9 quintillion (9 followed by 18 zeros).

Decimals have their own surprise: `0.1 + 0.2` is `0.30000000000000004`, because a `double` stores numbers in bits too,
and 0.1 has no exact form there. So how should a library store money? **As whole paise in an `int`** (or a `long`). ₹12.50
is `1250` paise. Adding and subtracting whole paise is exact, as long as the total fits in its box, and you only turn it
into rupees when you show it. That is what Shelf does, and your next task is the "show it" part.
:::

:::step{type=concept title="Text and numbers together"}
`+` joins strings, and it works **left to right**. That gives a puzzle worth knowing:

```java
"5" + "5"        // "55"
"5" + 5 + 5      // "555": text first, so every + joins
5 + 5 + "5"      // "105": 5 + 5 is 10 first, then joined with "5"
```

To **format** numbers into text, use `String.format`, with a pattern:

```java
String.format("%.2f", 3.14159)       // "3.14"   two decimals
String.format("%d.%02d", 12, 5)      // "12.05"  %02d pads to two digits with a zero
```

`%d` is a place for a whole number, `%f` for a decimal, and `%02d` means "at least two digits, padded with 0". Java is
strict about this. Give `%d` a `double`, as in `String.format("%d", 12.5)`: that compiles, and then stops the program
with `IllegalFormatConversionException: d != java.lang.Double`. Read it like this: the pattern says `d`, but the value is
a `Double`.
:::

:::step{type=example title="Worked example: minutes as hours and minutes"}
A loan timer stores minutes and shows them as `2h 05m`:

```java
static String duration(int minutes) {
    return String.format("%dh %02dm", minutes / 60, minutes % 60);
}

duration(125)    // "2h 05m"
duration(60)     // "1h 00m"
duration(9)      // "0h 09m"
```

1. `minutes / 60` is integer division: whole hours, fraction thrown away. Here that is exactly what you want.
2. `minutes % 60` is what is left over: the minutes.
3. `%02d` keeps the minutes at two digits, so 5 shows as `05`.

Paise to rupees is the same idea with 100 instead of 60.
:::

:::step{type=task task=format_rupees title="Your turn: late fees in rupees"}
In `Numbers.java`, make `formatRupees(paise)` give back the amount as rupees: the sign `₹`, the rupees, a dot, and
exactly two digits of paise.

`formatRupees(1250)` gives `"₹12.50"`, `formatRupees(5)` gives `"₹0.05"`, and `formatRupees(120000)` gives
`"₹1200.00"`. (No ₹ on your keyboard? Copy it from this page.)

```bash run
cd /workspace/03-variables-and-types && java Numbers.java
```

The second line is `formatRupees(1250)`. Try 5 paise as well: change the 1250 in `main` to 5, and it must print `₹0.05`.
Then press **Check**.

The usual slip: `"₹" + paise / 100 + "." + paise % 100`. It works for 1250, but for 5 paise it gives `₹0.5`, because
`5 % 100` is just `5`, one digit. That is exactly what `%02d` is for.
:::

:::step{type=try title="Shelf asks the person at the desk" file="03-variables-and-types/Ask.java" line="4-8"}
So far your programs only talk. This one listens. Open `Ask.java`:

```java
String name = IO.readln("Who brings a book back? ");
String answer = IO.readln("How many days late? ");

int daysLate = Integer.parseInt(answer);
System.out.println(name + " pays " + daysLate * 2 + " rupees.");
```

```bash run
cd /workspace/03-variables-and-types && java Ask.java
```

It shows the first question and then **waits for you**. Type a name in the terminal and press Enter. Then type 7 and press
Enter:

```text
Who brings a book back? Riya
How many days late? 7
Riya pays 14 rupees.
```

1. `IO.readln("...")` shows the question, waits until somebody has typed a line, and gives that line back.
2. What comes back is always a `String`. You typed 7, and `answer` holds the text `"7"`. Java cannot multiply a text:
   `answer * 2` stops with `error: bad operand types for binary operator '*'`.
3. `Integer.parseInt(answer)` turns the text into a number. `Integer`, with a capital I, is a class that belongs to `int`
   and helps it out (more about it in chapter 11).

Now run it again, and answer the second question with the word `seven`:

```text
Exception in thread "main" java.lang.NumberFormatException: For input string: "seven"
```

`parseInt` only takes a whole number written in digits, so it refuses `12.5` too. How a program stays friendly when somebody
types nonsense is the story of chapter 13.

`IO` is new in Java 25. Older programs, and most books, ask with a **Scanner**. It does the same job:

```java
Scanner in = new Scanner(System.in);
System.out.print("Who brings a book back? ");
String name = in.nextLine();
```

It needs `import java.util.Scanner;` at the top of the file. `System.in` is what comes in from the keyboard, just as
`System.out` is what goes out to the screen.
:::

:::step{type=predict title="Quick check (1 of 3)"}
:::question
What is `10 / 4` in Java?
:::
- [ ] `2.5`
- [ ] `3`
- [x] `2`
:::explain
Both are `int`, so the fraction is cut off (not rounded): 2.
:::
:::

:::step{type=predict title="Quick check (2 of 3)"}
:::question
What does `5 + 5 + "5"` give?
:::
- [ ] `"555"`
- [x] `"105"`
- [ ] `15`
:::explain
`+` works left to right: `5 + 5` is the number 10, then `10 + "5"` joins into `"105"`.
:::
:::

:::step{type=predict title="Quick check (3 of 3)"}
:::question
Why does Shelf store ₹12.50 as the `int` 1250?
:::
- [x] Whole paise add up exactly
- [ ] Java has no type for numbers with a decimal point
- [ ] A `double` is too small for prices
:::explain
A `double` holds decimals, and huge ones, but most fractions, even 0.1, only nearly, and those small errors add up. A sum
of whole paise is exact.
:::
:::

:::step{type=deep-dive title="Go deeper: var, BigDecimal and the eight primitives"}
**var.** Since Java 10 you can let Java work out a local variable's type: `var count = 3;` is an `int`. The type is
still fixed; you just do not write it. Use it when the type is obvious from the right-hand side.

**BigDecimal.** For money with decimals, banks use `java.math.BigDecimal`: `new BigDecimal("0.1").add(new
BigDecimal("0.2"))` is exactly `0.3`. It is slower and wordier, which is why whole paise in a `long` is also popular.

**Eight primitives.** Java has exactly eight primitive types: `byte`, `short`, `int`, `long` (whole numbers of 8,
16, 32 and 64 bits), `float`, `double` (decimals), `char` and `boolean`. Everything else, including `String`, is an
object, built from classes.

**Overflow on purpose.** `Math.addExact(Integer.MAX_VALUE, 1)` throws `ArithmeticException: integer overflow`
instead of wrapping around, for code that must never get it silently wrong.
:::

:::step{type=recap title="What you can do now"}
You can now:

- Declare variables with a type (`int`, `long`, `double`, `boolean`, `char`, `String`), a good name and a first value.
- Avoid integer division surprises with a cast, and round with `Math.round`.
- Explain why a full `int` turns negative, and why money is stored as whole paise.
- Join text and numbers with `+`, and format numbers with `String.format`.
- Ask a question with `IO.readln`, and turn the answer into a number with `Integer.parseInt`.

:::photo{src="/lesson-images/java/java-03-sketch.webp" alt="Sketchnote: Variables and types. A variable has a name, a type and a value; the type never changes, and javac checks it before running. Flow: int onTime = 45, 45 / 60 is 0, cast to double then divide, 0.75 times 100, 75.0. Remember: int divided by int cuts the fraction off, 7 / 2 is 3; cast before dividing, never after; Integer.MAX_VALUE + 1 wraps around to a negative number; Shelf keeps money as whole paise, 1250 is 12.50 rupees." ai="true"}
One page of notes for this chapter.
:::

Next, chapter 4: making decisions, so Shelf knows when a book is late.
:::

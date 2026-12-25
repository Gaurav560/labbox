:::step{type=story title="Your first day on someone else's code"}
Here is what a first week as a Java developer really looks like. You will not start with an empty file. You will
open a project somebody else wrote, somebody who has since left, and you will be asked to fix one bug and build
one feature, without breaking anything else.

That is this chapter. Shelf's previous developer left two things behind: a `Book` class with a bug that makes the
same book appear twice, and a half-finished monthly report for the library's spending. Everything you need is in
the eighteen chapters behind you.

:::mission
Fix the inherited `Book` class, then write `Report.monthly`, which turns a month of messy spending data into one
clear report.
:::
:::

:::step{type=try title="The book that appears twice" file="19-capstone/Book.java" line="26-35"}
Open `Book.java` and run its `main`:

```java
Book a = new Book("978-0261102217", "The Hobbit");
Book b = new Book("978-0261102217", "The Hobbit");
Set<Book> shelf = new HashSet<>();
shelf.add(a);
shelf.add(b);
```

```bash run
cd /workspace/19-capstone && javac -d out *.java && java -cp out Book
```

```text
equal: true
same hash code: false
books in the set: 2
```

The first value of each book is its **ISBN**, the long number you find at the barcode on the back of a book. Every
edition of a book in the world has its own.

So the two books are **equal**: the ISBN is the same, and the `equals` that the previous developer wrote compares exactly
that. Yet a set, which keeps one of each, holds **two**. The middle line is the clue. To see why it matters, you need to
know how a `HashSet` finds anything at all.
:::

:::step{type=concept title="First the shelf, then the book"}
This is the Long Room of Trinity College Library in Dublin. For a long time its shelves held about 200,000 of the
library's oldest books. (Most of them have been moved out for now, so that the old building can be restored.) Look at the
end of each bookcase: a column of letters runs up it, `aa`, `bb`, `cc`..., one for each shelf.

:::photo{src="/lesson-images/java/long-room-library.webp" alt="The Long Room of the Old Library at Trinity College Dublin: a long hall with a curved wooden ceiling, tall bookcases on both sides, each bay marked with letters, and marble busts along the aisle" credit="Diliff" license="CC BY-SA 4.0" source="https://commons.wikimedia.org/wiki/File:Long_Room_Interior,_Trinity_College_Dublin,_Ireland_-_Diliff.jpg"}
The Long Room, Trinity College Dublin. Each bookcase is an address, and the letters running up its end name every shelf in it, so a librarian goes straight to the right place.
:::

A librarian looking for a book does not walk past 200,000 spines. The catalogue says which **bookcase and shelf**,
and they only search there. Call that place a "bay". A `HashSet` (and a `HashMap`, chapter 11) works the same way:

1. It asks the object for its `hashCode()`: a number that says which bay to look in.
2. Only inside that bay does it compare with `equals`.

So the rule every Java class must keep is: **objects that are equal must have the same hash code**. `Book` broke it.
It has its own `equals`, but it still uses the hash code that every class gets from `Object` (chapter 10). That one knows
nothing about ISBNs: two objects nearly always get two different numbers, whatever is inside them. So the two equal books
were sent to two different bays, the set never compared them, and it kept both.
:::

:::step{type=example title="Worked example: equals and hashCode, always together"}
A member card is equal to another when the member number matches:

```java
@Override
public boolean equals(Object o) {
    if (this == o) return true;
    if (!(o instanceof Card other)) return false;
    return number == other.number;
}

@Override
public int hashCode() {
    return Integer.hashCode(number);
}
```

1. Somebody may compare a card with anything at all, so the parameter is an `Object` (chapter 10). `this == o` asks: is it
   the very same object? Then the answer is `true` at once.
2. `o instanceof Card other` asks: is it a card? If so, it is called `other` from here on. The `!` in front turns the
   question round: everything that is **not** a card gives `false`.
3. The last line decides what "the same card" means: the same `number`.
4. `hashCode` is built from **exactly the same field**. Equal cards then always get the same number, and land in the same
   bay.

Put two cards with the number 17 into a `HashSet`: `a.equals(b)` gives `true`, and the set holds one card.

Which number do you give back? For an `int` field, Java has `Integer.hashCode(number)`. A text brings its own:
`name.hashCode()`. And for one or more fields of any type there is `Objects.hash(a, b, ...)`, which needs
`import java.util.Objects;` at the top of the file.

Write one, write both: that is one of the oldest rules in Java. (Records, chapter 9, write both for you.)
:::

:::step{type=task task=fix_book title="Your turn: fix the inherited Book"}
`Book` says two books are equal when their ISBNs match, but a `HashSet` keeps both copies, and a `HashMap` cannot find
a book by an equal key. Add what is missing. Keep the fix small: it is one method.

```bash run
cd /workspace/19-capstone && javac -d out *.java && java -cp out Book
```

When it is right, `same hash code: true` and `books in the set: 1`. Then press **Check**.

The usual slips: building the hash code from the title as well as the ISBN (two copies with slightly different
titles would then be equal but land in different bays: use exactly the field `equals` uses); or forgetting
`@Override` and misspelling the name, `hashcode` with a small c, which quietly adds a new method that nobody calls.
:::

:::step{type=concept title="A plan before code"}
The report is the biggest method you have written, and that is exactly when to stop and plan, in plain words,
before any code. Open `MonthlyReport.java`: it is a record (chapter 9) of five values. Then the plan:

1. Read every line (chapter 16). The header is line 1, so the data starts at line 2.
2. For each line: a blank line is no mistake, so skip it and say nothing. Split every other line with `split(",", -1)`. If
   the category is empty or the amount is not a number (chapter 13's try and catch), remember the **line number**, and leave
   the row out.
3. From the good rows: add the total, count them, and total per category with `merge`.
4. Work out the average (0 when there are no good rows). Round to two decimals, also each total per category (chapter 16's
   walk through a map), and return one `MonthlyReport`.

Every step is a chapter you have done. The only new trick is the line numbers.
:::

:::step{type=example title="Worked example: rows with their line numbers"}
```java
List<String> lines = Files.readAllLines(path);
for (int i = 1; i < lines.size(); i++) {
    int lineNumber = i + 1;
    String line = lines.get(i);
    if (line.isBlank()) {
        continue;
    }
    System.out.println(lineNumber + ": " + line);
}
```

`readAllLines` keeps blank lines in the list, so `i + 1` always matches the line number someone sees in an editor,
even after a blank line.

:::trace{title="four lines of a file"}
| i | lineNumber | line | prints | note |
|---|---|---|---|---|
| 1 | 2 | 2026-03-02,food,120 | 2: 2026-03-02,food,120 | Index 1 is line 2: the header was line 1. |
| 2 | 3 | (blank) | (nothing) | Blank: skipped, but it still uses a number. |
| 3 | 4 | 2026-03-03,,45 | 4: 2026-03-03,,45 | So this row is line 4, as an editor shows it. |
:::
:::

:::step{type=predict title="Guess first"}
:::question
Which of these rows are **bad lines** for the report?

```text
date,category,amount
2026-03-02,food,120
2026-03-03,,45
2026-03-03,travel,abc
2026-03-04,rent,18000
```
:::
- [ ] Only line 4 (`abc`)
- [ ] Lines 1, 3 and 4
- [x] Lines 3 and 4
:::explain
Line 3 has no category and line 4 has no number, so neither can go in the report. The header is not data, so it is
never a bad line. Reporting **which** lines were skipped lets someone fix the file instead of wondering why the
totals look low.
:::
:::

:::step{type=try title="Size up the data"}
Before writing code against a file, look at it. A few small terminal programs help:

```bash run
cd /workspace/19-capstone && wc -l expenses.csv && cut -d, -f2 expenses.csv | sort | uniq -c | sort -rn
```

```text
46 expenses.csv
     18 food
     10 travel
      7 fun
      5 shopping
      2 bills
      2 
      1 rent
      1 category
```

How to read that command: `wc -l` counts the lines, 46. Then a chain of programs works on the file, and each `|` hands the
output of one program to the next.

- `cut -d, -f2` cuts every line at its commas and keeps the second piece, the category.
- `sort` puts equal words next to each other. That is needed, because `uniq -c` counts only neighbours.
- `sort -rn` puts the biggest number at the top.

The two without a name are the blank line and the row with no category. `category` itself is the header. Of the 46 lines,
one is the header, one is blank and three are bad (one has no category, one no amount, and one says `abc`). So your report
should find 41 good rows.
:::

:::step{type=task task=monthly_report title="Your turn: the monthly report"}
In `Report.java`, make `monthly(path)` give back a `MonthlyReport` with:

| Field | Value |
|---|---|
| `total` | the sum of the good amounts, rounded to 2 decimals |
| `count` | how many good rows |
| `average` | total divided by count, rounded to 2 decimals, or `0` when there are none |
| `perCategory` | the total per category, rounded to 2 decimals |
| `badLines` | the line numbers of the bad rows, each number once: the category is empty, the amount is no number, or the row has not exactly three pieces. A blank line is skipped, not reported, but it still counts as a line |

For the five lines in "Guess first", it gives a total of `18120.0`, a count of `2`, an average of `9060.0` and bad
lines `[3, 4]`. Right now the starter prints zeros, `null` and `[]`. On the real file:

```bash run
cd /workspace/19-capstone && javac -d out *.java && java -cp out Report
```

```text
total 30086.0, 41 rows, average 733.8
rent 18000.0, food 2262.5
bad lines [16, 24, 32]
```

Then press **Check**. The usual slip: counting line numbers yourself and forgetting the blank line 9. Every bad
line after it then comes out one too small, `[15, 23, 31]`. The worked example's `i + 1` over `readAllLines`
avoids it, because the blank line stays in the list.
:::

:::step{type=try title="One more round: a test that guards your report"}
Both tasks are done, and Check does not look at this step. It is here because a real team would not stop yet. In a month
somebody changes `Report`, and nobody remembers the blank line 9. You know the answer from chapter 18: a test.

**1. Bring the report into a project that can run tests.** Chapter 18's project can. This copies your two files into it, and
`sed -i '1i ...'` writes a package line above the first line of each copy:

```bash run
cd /workspace/19-capstone && cp Report.java MonthlyReport.java ../18-testing/src/main/java/shelf/ && cd ../18-testing/src/main/java/shelf && sed -i '1i package shelf;' Report.java MonthlyReport.java && head -3 MonthlyReport.java
```

```text
package shelf;
import java.util.List;
import java.util.Map;
```

**2. Write the test.** In the file list, open `18-testing/src/test/java/shelf`, make a new file there called
`ReportTest.java`, and give it this:

```java
package shelf;

import static org.junit.jupiter.api.Assertions.assertEquals;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import org.junit.jupiter.api.Test;

class ReportTest {
    @Test
    void aBadRowIsNamedByItsLine() throws IOException {
        Path file = Files.createTempFile("month", ".csv");
        Files.write(file, List.of(
                "date,category,amount",
                "2026-03-02,food,120",
                "",
                "2026-03-03,travel,abc"));
        assertEquals(List.of(4), Report.monthly(file).badLines());
    }
}
```

The test brings its own small file. `Files.createTempFile` makes an empty one in the computer's folder for temporary files,
and `Files.write` puts four lines into it. The third one is blank, so the bad row is line 4.

**3. Run all the tests of the project:**

```bash run
cd /workspace/18-testing && mvn -o -q test
```

Silence means green. (Is a test called `noThirdRenewal` red? It belongs to chapter 18: its first task is still waiting for
you.) Now make sure that your new test **can** fail. In the copy, `18-testing/src/main/java/shelf/Report.java`, make the line
number one too small, and run the tests again. The test must say
`expected: <[4]> but was: <[3]>`. Put it back, and your report is guarded.

Want to go on? Write a second test on your own: a file with only the header. What should `count` and `average` be?
:::

:::step{type=try title="On your own: which books are late?"}
Every evening, before the library closes, the librarian has one question: which books should be back by now, who has them, and
what does that cost? For 30 March 2026, Shelf should answer:

```text
Riya: Persuasion, 27 days late, 100 rupees
Kabir: The Hobbit, 8 days late, 19 rupees
Asha: Dune, 7 days late, 14 rupees
Total: 133 rupees
```

Books, members, loans and late fees: that was the plan for Shelf in chapter 1, and in your program they finally meet. The pieces are
there: who has which book (chapter 16), the 21 days that a book goes home for (chapter 9), the price of a late one (chapter 18).
This time there is no Check and no TODO: where your program stands, and what is in it, you decide. Only the results are fixed:

| Situation | What Shelf says |
|---|---|
| some books are late | one line for each, the longest delay first, and the total |
| a book is due on that very day, like Riya's `Emma` below | it is not late, so it is not on the list |
| nobody can read the day of a loan | `Line 6 left out: Arjun,Matilda,9 March` on `System.err`, and all the other books still count |
| no book is late | `No late books.` instead of the total |
| the file does not exist | only `File not found: missing.csv` on `System.err`, and exit code 1 |

The desk now writes down the day of every loan, too. This makes its file:

```bash run
cat > /workspace/loans.csv <<'END'
member,title,borrowed
Asha,Dune,2026-03-02
Kabir,The Hobbit,2026-03-01
Riya,Emma,2026-03-09
Riya,Persuasion,2026-02-10
Arjun,Matilda,9 March
Asha,Treasure Island,2026-03-20
END
```

Your program gets the file and the day; without a day, it takes today. Ours is called `LateBooks`. In this chapter's folder, beside
the report, you try it like this:

```bash
cd /workspace/19-capstone && javac -d out *.java
# the list above:
java -cp out LateBooks /workspace/loans.csv 2026-03-30
# No late books.
java -cp out LateBooks /workspace/loans.csv 2026-03-01
# File not found: missing.csv, and exit 1:
java -cp out LateBooks missing.csv; echo "exit $?"
```

(In chapter 18's project, beside `Fines`, it is `mvn -o -q compile`, and then `java -cp target/classes shelf.LateBooks` with the
same words behind it.)

One thing is new. `LocalDate.parse("2026-03-02")` makes a date from a text, and throws a `DateTimeParseException` (from
`java.time.format`) when it cannot.

One warning. You will probably meet `incompatible types: possible lossy conversion from long to int`. Java counts days in a
`long`, and `lateFee` wants an `int`: the cast from chapter 3 helps.

If you like, guard Riya's `Emma` with a test (chapter 18). A test sees only what a method gives back: which of yours could it
ask? Take as long as you want, tomorrow as well. One way to write it is further down, in "Go deeper: where Java goes from here".
:::

:::step{type=predict title="Quick check (1 of 3)"}
:::question
Two objects are `equals`. What must be true of their `hashCode()`?
:::
- [x] They must be the same
- [ ] They must be different
- [ ] Nothing: a set asks only `equals`
:::explain
Equal objects must give the same hash code. A `HashSet` asks for that number first, and only then compares with `equals`. With
two different numbers it looks in the wrong bay, and never compares them at all.
:::
:::

:::step{type=predict title="Quick check (2 of 3)"}
:::question
What is the safest first step when fixing someone else's class?
:::
- [ ] Tidy up the code, so that you can read it better
- [x] Run it small, and see exactly how it fails
- [ ] Change the line that looks wrong, and see if it helps
:::explain
Seeing the exact failure (chapter 6) points you to the one thing to change, and keeps the fix small and safe. Tidying first
changes code that works, and a guess can hide the bug instead of removing it.
:::
:::

:::step{type=predict title="Quick check (3 of 3)"}
:::question
Two different books happen to have the same hash code. Is that a bug?
:::
- [x] No: `equals` tells the two apart
- [ ] Yes: every object needs its own number
- [ ] Yes: the set would keep only one of them
:::explain
The hash code only picks the bay, and one bay can hold several books (that is called a collision). There `equals` compares
them and finds that they differ, so the set keeps both. It is the other way round that must never happen: equal objects with
different numbers.
:::
:::

:::step{type=deep-dive title="Go deeper: where Java goes from here"}
**One way to write `LateBooks`.** Look here after your own try. Yours may look different and be just as good. Ours stands in
chapter 18's project, as `src/main/java/shelf/LateBooks.java`:

```java
package shelf;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.NoSuchFileException;
import java.nio.file.Path;
import java.time.LocalDate;
import java.time.format.DateTimeParseException;
import java.time.temporal.ChronoUnit;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;

public class LateBooks {
    record Loan(String member, String title, LocalDate due) {
        int daysLate(LocalDate today) {
            return (int) ChronoUnit.DAYS.between(due, today);
        }
    }

    static List<Loan> read(Path path) throws IOException {
        List<String> lines = Files.readAllLines(path);
        List<Loan> loans = new ArrayList<>();
        for (int i = 1; i < lines.size(); i++) {
            String line = lines.get(i);
            if (line.isBlank()) continue;
            String[] parts = line.split(",", -1);
            try {
                loans.add(new Loan(parts[0], parts[1], LocalDate.parse(parts[2]).plusDays(21)));
            } catch (DateTimeParseException | ArrayIndexOutOfBoundsException e) {
                System.err.println("Line " + (i + 1) + " left out: " + line);
            }
        }
        return loans;
    }

    static List<Loan> late(List<Loan> loans, LocalDate today) {
        return loans.stream()
                .filter(loan -> loan.daysLate(today) > 0)
                .sorted(Comparator.comparing(Loan::due))
                .toList();
    }

    public static void main(String[] args) throws IOException {
        LocalDate today = args.length > 1 ? LocalDate.parse(args[1]) : LocalDate.now();
        try {
            List<Loan> list = late(read(Path.of(args[0])), today);
            int total = 0;
            for (Loan loan : list) {
                int days = loan.daysLate(today);
                int fee = Fines.lateFee(days);
                total += fee;
                System.out.println(loan.member() + ": " + loan.title() + ", "
                        + days + " days late, " + fee + " rupees");
            }
            System.out.println(list.isEmpty() ? "No late books." : "Total: " + total + " rupees");
        } catch (NoSuchFileException e) {
            System.err.println("File not found: " + args[0]);
            System.exit(1);
        }
    }
}
```

- **It stands beside `Fines`.** The price of a late book is written there already, and tested. A copy in a second folder would be
  right today, and wrong on the day when the library changes its fees in only one of the two.
- **A `Loan` knows the day when its book is due**, not the day when it was borrowed. So the longest delay is simply the earliest due
  day. And DVDs, which go home for 7 days (chapter 10), could join the list with a small change in `read`.
- **`late` does not ask what day it is.** `main` hands it the day. So a test can try Riya's `Emma` on 30 March and again on
  31 March, whatever day it really is.
- **First the filter, then the fee.** We took the filter out to see what happens: `Treasure Island`, which is not due yet, stopped
  the program with `days late cannot be negative: -11`.

This is the test, in `LateBooksTest.java`:

```java
@Test
void dueTodayIsNotLate() {
    List<LateBooks.Loan> emma = List.of(new LateBooks.Loan("Riya", "Emma", LocalDate.of(2026, 3, 30)));
    assertEquals(List.of(), LateBooks.late(emma, LocalDate.of(2026, 3, 30)));
    assertEquals(emma, LateBooks.late(emma, LocalDate.of(2026, 3, 31)));
}
```

**Where to go next.** You now know the Java that professional code is made of. The natural next steps:

- **Spring Boot**, LabBox's next Java course: Java's most popular framework for web back ends. Its controllers are
  classes, its services are interfaces, its data are records, its errors are exceptions, its builds are Maven and its
  tests are JUnit. You have met every one.
- **A database.** A file like `loans.txt` is fine for one desk. When many people write at the same moment, programs keep
  their data in a database, and ask for it in a language of its own, **SQL**. LabBox's course for it is SQL from zero.
- **Concurrency**: threads, and Java 21's virtual threads, which let one program serve thousands of people at once.
- **The JVM itself**: memory, garbage collection, and why a Java program gets faster the longer it runs.

And Duke, the waving mascot from chapter 1, has been on every one of those journeys since Java was announced, in 1995.
:::

:::step{type=recap title="Course complete"}
You can now:

- Read code you did not write: run it small, compare what it does with what it should do, and add only what is missing.
- Keep `equals` and `hashCode` together, and explain how a `HashSet` finds things.
- Plan a multi-part method in plain words first, then build it from parts you know.
- Write Java from your first `println` to packages, Maven, tests and a real report.

:::photo{src="/lesson-images/java/java-18-sketch.webp" alt="Sketchnote: The capstone. Equal objects must have the same hash code; hashCode picks the bay, equals picks the book. Flow: read every line, line number = i + 1, bad row note the line, good row add it up, one MonthlyReport. Remember: write equals, write hashCode, always together; run someone else's code small before changing it; plan in plain words, then write the code; report bad data, never drop it silently." ai="true"}
One page of notes for this chapter.
:::

That is Java from zero, all nineteen chapters. Shelf started as two lines of `println`. Now it reads real files, says which
lines in them are broken, and you know how to build it, test it and hand it to somebody. Well done.
:::

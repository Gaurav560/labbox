:::step{type=story title="What happens to Shelf's data when you close it?"}
Everything Shelf has learned so far vanishes the moment the program ends. Every list, every map, every `Book`
object lives in memory, and a program gives its memory back when it ends. Run it again, and Shelf remembers nothing.

Before disks were cheap, data lived on punched cards, one record per card. This is how the US government kept its
records in 1959: a warehouse of boxes of cards. A CSV file is the same idea, one record per line, on a storage chip
the size of a fingernail.

:::photo{src="/lesson-images/java/punched-cards.webp" alt="A black and white photo of a huge warehouse filled with rows of stacked boxes of IBM punched cards" credit="U.S. National Archives and Records Administration" license="Public domain" source="https://commons.wikimedia.org/wiki/File:IBM_card_storage.NARA.jpg"}
IBM punched cards in storage at a US federal records centre, 1959. Each card held one record, the way each line of a CSV file holds one record today.
:::

Real programs keep their data in **files**, and one of the most common kinds of data file is the humble CSV: plain
text, one record per line, values separated by commas. (The letters stand for comma-separated values.) Spreadsheets,
banks and shop tills can all export one.

Today Shelf reads a real CSV, a month of the library's spending, and becomes a **command-line program**: a tool
people run from the terminal with their own file and options, like `javac` and `git`.

:::mission
Write `readTotals`, which adds up a messy CSV per category, and the `Summary` program, which prints the top
categories, with a friendly message when the file is missing.
:::
:::

:::step{type=try title="Read a whole file" file="15-files-and-cli/Members.java" line="9-18"}
Open `Members.java`, and look at `members.txt` next to it: a name and a number of books on each line, and one
blank line.

```java
Path path = Path.of("members.txt");
List<String> lines = Files.readAllLines(path);
System.out.println(lines.size() + " lines");
for (String line : lines) {
    if (line.isBlank()) {
        continue;
    }
    String[] parts = line.split(",");
    System.out.println(parts[0] + " has " + parts[1] + " books");
}
```

```bash run
cd /workspace/15-files-and-cli && java Members.java
```

```text
4 lines
Asha has 2 books
Kabir has 0 books
Riya has 5 books
```

- `Path.of("members.txt")` names a file. A bare name means "in the folder I am running in".
- `Files.readAllLines(path)` reads the whole file into a `List<String>`, one string per line.
- `continue` skips the rest of this lap of the loop: the blank line is counted in the 4, but never printed.
:::

:::step{type=concept title="When the file is not there" file="15-files-and-cli/Members.java" line="8-10"}
Look at the first line of `main`: it says `throws IOException`. Chapter 13 explained why: reading a file can fail for
reasons that are not bugs, so Java makes you decide what to do. Here, `main` passes the problem on. What happens when
nobody handles it? Try it. This line hides the file under another name, runs the program, and brings the file back:

```bash run
cd /workspace/15-files-and-cli && mv members.txt away.txt; java Members.java; mv away.txt members.txt
```

```text
Exception in thread "main" java.nio.file.NoSuchFileException: members.txt
	at java.base/sun.nio.fs.UnixException.translateToIOException(UnixException.java:92)
...
	at java.base/java.nio.file.Files.readAllLines(Files.java:3122)
	at Members.main(Members.java:10)
```

Where `...` stands, we cut out ten lines. They are all inside Java's own libraries. The two lines that help you are the
first one, which says what went wrong and names the file, and the last one, which is your own: `Members.java`, line 10.

A stack trace is fine for you. For someone who just ran your tool with a typo in the file name, it is frightening.
A good command-line program catches `NoSuchFileException` and says one clear sentence instead. That is half of
your second task.
:::

:::step{type=concept title="CSV: one record per line"}
Open `expenses.csv`. It starts like this:

```text
date,category,amount
2026-03-01,rent,18000
2026-03-01,fun,600
```

The first line is the **header**: the names of the columns, not data. Every other line is one record, and
`split(",")` cuts it into its three values.

But this file is real, which means it is messy. Scroll down, and you will find a blank line, an amount that says
`abc`, a row with no amount, and a row with no category. And here is a trap in `split`:

```java
"2026-03-07,food,".split(",")        // [2026-03-07, food]
"2026-03-07,food,".split(",", -1)    // [2026-03-07, food, ]
```

By default, `split` silently **drops empty pieces at the end**, so the missing amount makes the row look like it
has only two columns. Passing `-1` keeps them, so every row has three pieces and you can check each one.

:::picture{name="file-lines"}
A file is a ribbon of lines: the header first, then one record on each line.
:::
:::

:::step{type=example title="Worked example: count the rows per category"}
Not the totals (that is your task), but the same skeleton: how many rows name each category? (Only to read; it is not
in your project.)

```java
static Map<String, Integer> rowsPerCategory(Path path) throws IOException {
    List<String> lines = Files.readAllLines(path);
    Map<String, Integer> counts = new HashMap<>();
    for (int i = 1; i < lines.size(); i++) {
        String[] parts = lines.get(i).split(",", -1);
        if (parts.length != 3 || parts[1].isBlank()) {
            continue;
        }
        counts.merge(parts[1], 1, Integer::sum);
    }
    return counts;
}
```

We ran it on `expenses.csv`:

```text
{bills=2, travel=10, rent=1, food=18, fun=7, shopping=5}
```

1. The loop starts at 1: line 0 is the header.
2. Rows without exactly three pieces (like the blank line) and rows with no category are skipped.
3. `merge(key, 1, Integer::sum)` is chapter 15's way to count: put 1 if the key is new, otherwise add 1 to the old
   value.
4. This method never looks at the amount. So the row that says `abc` is still counted under `travel`, and the row with no
   amount under `food`. For a sum of money, those rows have to go too. That part is yours.
:::

:::step{type=predict title="Guess first"}
:::question
What is `"a,b,".split(",").length`?
:::
- [ ] `1`
- [x] `2`
- [ ] `3`
:::explain
Empty pieces at the end are dropped, so you get `[a, b]`. `"a,b,".split(",", -1)` keeps the empty piece and has
length 3.
:::
:::

:::step{type=example title="Worked example: walk through a finished map"}
Your task ends with one more job: when all the rows are in, change every value in the map. How do you visit every pair of a
map? You walk through its keys. (Only to read; it is not in your project.)

The library moves to a new building, and all the shelf numbers go up by 10:

```java
Map<String, Integer> shelfOf = new HashMap<>();
shelfOf.put("Dune", 3);
shelfOf.put("Emma", 1);
shelfOf.put("It", 2);

for (String title : shelfOf.keySet()) {
    shelfOf.put(title, shelfOf.get(title) + 10);
}
System.out.println(shelfOf);
```

```text
{Dune=13, It=12, Emma=11}
```

1. `keySet()` gives all the keys of the map. The loop takes one key on each lap.
2. `get(title)` reads the old value. `put` with a key that is already there **replaces** its value (chapter 11).
3. Changing a value on the way is fine. A **new** key is not: with `put(title + " (new)", ...)` in the loop, Java stopped
   with a `ConcurrentModificationException` (we tried it).

The same loop also prints a map your own way: `System.out.println(title + ": shelf " + shelfOf.get(title));` gives lines
like `Dune: shelf 13`.
:::

:::step{type=task task=read_totals title="Your turn: totals from a messy CSV"}
Open `Expenses.java` and make `readTotals(path)` give back a map of each category to its total amount, rounded to two
decimals:

- skip the header, blank lines, rows without three pieces, rows with no category, and amounts that
  `Double.parseDouble` cannot read (chapter 13's try and catch);
- round each total when it is finished, after the last row, because sums of decimals can grow a tail: `0.1 + 0.2` is
  `0.30000000000000004` (chapter 3), and a total must say `0.3`;
- a file with only the header gives an empty map;
- a missing file throws `NoSuchFileException`, which `Files.readAllLines` already does for you.

On `expenses.csv`, `rent` is `18000.0`.

```bash run
cd /workspace/15-files-and-cli && javac -d out *.java && java -cp out Expenses
```

Right now it prints `0 categories, rent null`; when it works, `6 categories, rent 18000.0` (the row with no
category, `2026-03-15,,350`, is skipped, so there is no seventh, empty category). Then press **Check**.

The usual slip: `split(",")` without `-1`. The row `2026-03-07,food,` then has only two pieces, and reading
`parts[2]` crashes with `ArrayIndexOutOfBoundsException`, unless you check the length first, as the worked example
does. Another one: writing `"expenses.csv"` inside `readTotals`. Read the file you are given, `path`. Check hands your
method other files.
:::

:::step{type=concept title="A program people can run" file="15-files-and-cli/Args.java" line="3-12"}
`main` has had a parameter all along: `String[] args`. It holds the **words typed after the program's name**. Open
`Args.java`:

```bash run
cd /workspace/15-files-and-cli && java Args.java expenses.csv --top 2
```

```text
3 words
args[0] = expenses.csv
args[1] = --top
args[2] = 2
```

Every word arrives as a `String`, even `2`: turn it into a number with `Integer.parseInt`. Now run it with no
words at all, and then ask the terminal how it ended:

```bash run
cd /workspace/15-files-and-cli && java Args.java; echo "exit $?"
```

```text
0 words
Usage: java Args.java <words>
exit 2
```

Two more habits of real command-line tools:

- **Problems go to `System.err`**, not `System.out`. A program has two ways to speak: `System.out` for its results, and
  `System.err` for its problems. Both show in the terminal.
- **The exit code** says how it went: `System.exit(0)` (or just ending) means success; any other number means
  failure. `$?` in the terminal shows the last one. Scripts, and LabBox's own checks, read it.

Why two ways to speak? In a terminal, `> saved.txt` sends the results of a program into a file instead of the screen.
Watch what happens to the two lines from before:

```bash run
cd /workspace/15-files-and-cli && java Args.java > saved.txt; echo "in the file:"; cat saved.txt
```

```text
Usage: java Args.java <words>
in the file:
0 words
```

The result went into the file. The problem stayed on the screen, where the person sees it at once.
:::

:::step{type=task task=summary_cli title="Your turn: the Summary program"}
Open `Summary.java` and make it a real tool:

- `args[0]` is the CSV file; `--top N` after it chooses how many categories to print, and the default is 3. When there
  are fewer categories than that, print them all;
- your `readTotals` already does the reading. It lives in another class, so call it with that class's name in front:
  `Expenses.readTotals(...)`;
- print the categories with the biggest totals first. Chapter 15's ranking gives you their names (write `Double` where it
  had `Integer`), and the map still knows the total of each name. One category per line, as `category: amount` with two
  decimals (`%.2f`), and nothing else;
- for a missing file, print `File not found: <the path>` to `System.err` (no stack trace) and end with exit code 1.

And when someone types no words at all? That is up to you, and Check does not look at it. A `Usage:` line and exit code
2, as in `Args.java`, is the polite answer.

Two things before you start. This file has no imports yet. `Path` and `NoSuchFileException` live in `java.nio.file`, and
`IOException` lives in `java.io`. And put the reading **and** the printing inside `try { }`: the map you make there is gone
after its closing brace (chapter 5). For every other trouble with a file, `main` can say `throws IOException`, as in
`Members.java`.

```bash run
cd /workspace/15-files-and-cli && javac -d out *.java && java -cp out Summary expenses.csv --top 2
```

```text
rent: 18000.00
shopping: 4095.00
```

Then try a file that is not there:

```bash run
cd /workspace/15-files-and-cli && java -cp out Summary missing.csv; echo "exit $?"
```

```text
File not found: missing.csv
exit 1
```

Then press **Check**.

The usual slips: printing the error with `System.out` (it works on screen, but it is the wrong channel, and the
check looks at `System.err`); printing the message but forgetting `System.exit(1)`, so the exit code stays 0; or
reading `args[2]` without checking that `--top` was given at all (no `--top` must mean 3, not a crash).
:::

:::step{type=predict title="Quick check (1 of 3)"}
:::question
You run `java Report.java june.csv 5`. What is `args[1]`?
:::
- [x] `"5"`, a `String`
- [ ] `5`, an `int`
- [ ] `"june.csv"`, a `String`
:::explain
`args[0]` is the first word after the file name of the program, `june.csv`. Every word is a `String`, even one made of
digits: `Integer.parseInt` turns it into a number.
:::
:::

:::step{type=predict title="Quick check (2 of 3)"}
:::question
Why do error messages go to `System.err`?
:::
- [ ] Writing to `System.err` also ends the program
- [ ] `System.err` gives the program exit code 1
- [x] A person sees them, even with `> out.txt`
:::explain
`>` sends only the normal output into the file, so what is written to `System.err` still reaches the person. It does not
end the program and does not change the exit code: that is the job of `System.exit(1)`.
:::
:::

:::step{type=predict title="Quick check (3 of 3)"}
:::question
A program ends with `System.exit(1)`. What does that tell a script that ran it?
:::
- [x] Something went wrong
- [ ] It worked: 1 stands for yes
- [ ] It skipped one bad row
:::explain
0 means success; any other exit code means failure. What exactly went wrong is up to the program: its words are for
people, and the number is for scripts.
:::
:::

:::step{type=deep-dive title="Go deeper: big files, writing files and text encodings"}
**Big files.** `readAllLines` loads the whole file into memory. For a file of 10 GB, read it a line at a time with
`Files.lines(path)`, which gives a lazy stream (chapter 14). The file stays open while the stream runs, so it goes into
chapter 13's try-with-resources, and Java closes it at the end:

```java
try (Stream<String> lines = Files.lines(Path.of("expenses.csv"))) {
    System.out.println(lines.filter(l -> l.contains(",food,")).count());
}
```

We ran it, and it printed `18`: the 18 rows of food, read one at a time.

**Writing.** `Files.writeString(Path.of("report.txt"), text)` writes a file in one line; `Files.write(path, lines)`
writes a list of lines.

**Encodings.** A file is a row of numbers, not letters. An **encoding** says which numbers stand for which letter. Java
18 and later read and write **UTF-8** by default, the encoding that has room for the writing of practically every
language, Hindi and Tamil included, and for emoji. Older programs often took whatever the computer was set to, and
garbled anything that was not English.

**Real CSV is harder.** A value can contain a comma inside quotes (`"Mumbai, India"`), which a plain `split` cuts
in half. Production code uses a CSV library for that.
:::

:::step{type=recap title="What you can do now"}
You can now:

- Read a text file with `Path.of` and `Files.readAllLines`, and handle a missing file.
- Parse a messy CSV: skip the header and bad rows, and use `split(",", -1)` to keep empty values.
- Count and add per key with `merge`.
- Write a command-line program: read `args`, send errors to `System.err`, and end with a meaningful exit code.

:::photo{src="/lesson-images/java/java-15-sketch.webp" alt="Sketchnote: Files and the command line. A file keeps data after the program ends; a command-line program reads the words typed after its name. Flow: java Summary expenses.csv, Files.readAllLines, skip the header and bad rows, add up per category, rent: 18000.00. Remember: split with a comma and -1 keeps empty values at the end; every word in args is a String; errors go to System.err, in one clear line; exit code 0 means success, other numbers mean trouble." ai="true"}
One page of notes for this chapter.
:::

Next, chapter 17: packages, jar files and Maven, so Shelf can grow from a folder of files into a real project.
:::

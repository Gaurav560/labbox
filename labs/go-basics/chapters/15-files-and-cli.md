:::step{type=story title="What makes a program a real tool?"}
`git`, `docker`, `go` itself: the tools developers use every day are command-line programs. You type a name, some
options and a file, and they do one job well, with clear messages when something is wrong. Many of them, `docker` for
example, are written in Go, because Go builds one single program file that needs nothing else to be installed.

A **command-line program** (or **CLI**, command-line interface) is one you run by typing its name in a terminal,
like `go run` itself, instead of clicking in a window.

Today Parcel's depot gets its first real tool: it reads a month of the depot's spending from a **CSV** file (comma
separated values: a plain text table, one row per line, the columns separated by commas) and prints the biggest
categories. Along the way you will discover why `-top 2` must come **before** the file name, and why
`go run` tells you one exit code while the terminal says another.

:::mission
Write `ReadTotals`, which adds up a messy CSV per category, and the `summary` tool, which prints the top categories with
a `-top` flag and a friendly message for a missing file.
:::
:::

:::step{type=try title="Read a file, line by line" file="15-files-and-cli/readfile.go" line="12-35"}
Open `readfile.go`:

```go
f, err := os.Open("expenses.csv")
if err != nil {
	fmt.Println("could not open:", err)
	return
}
defer f.Close()

scanner := bufio.NewScanner(f)
n := 0
for scanner.Scan() {
	n++
	if n <= 3 {
		fmt.Println(n, scanner.Text())
	}
}
if err := scanner.Err(); err != nil {
	fmt.Println("reading stopped early:", err)
}
fmt.Println(n, "lines")
```

```bash run
cd /workspace/15-files-and-cli && go run readfile.go
```

```text
1 date,category,amount
2 2026-03-01,rent,18000
3 2026-03-01,fun,600
46 lines
open nope.csv: no such file or directory
```

Line by line (`readfile.go`, lines 13 to 34):

- Line 13: `os.Open` (from the package `os`, "operating system") opens a file and, Go style, gives back the file
  **and** an error (chapter 7). The path `expenses.csv` has no folder in it, so Go looks in the folder the terminal
  is in, which is why the command starts with `cd`.
- Line 18: `defer f.Close()` (chapter 13) closes it whatever happens, written right where it was opened. An open file
  holds on to a small resource of the operating system, and a program that forgets to close files can run out.
- Line 20: `bufio.NewScanner(f)` makes a **scanner** (from `bufio`, "buffered input and output") that reads one line
  at a time, so even a huge file never has to fit in memory. It takes any `io.Reader` (chapter 12), and an open file
  is one.
- Line 22: `scanner.Scan()` reads the next line and gives `true`, or `false` when there is nothing more to read, so
  `for scanner.Scan()` loops over every line (chapter 5's loop with only a condition). `scanner.Text()` is the
  line, without its new-line character.
- Lines 24 and 25 print only the first three lines, numbered.
- Lines 28 to 30 ask why the loop ended. `Scan` also gives `false` when the reading goes wrong, and that looks exactly
  like the end of the file. `scanner.Err()` tells you: `nil` at the real end, otherwise the error.
- Line 31 prints the count: `46 lines`, the blank line included.
- Line 33: a missing file is an ordinary error, whose message names the file: `open nope.csv: no such file or
  directory`.

Do not leave out `scanner.Err()`. We wrote a file with three lines, the second one 70,000 letters long. The scanner takes
lines up to 64 KB (65,536 bytes), so it stopped after the first line: the count was 1, and `Err` said
`bufio.Scanner: token too long`. A program that does not ask would have reported one line, and nobody would have noticed
that the rest was missing.
:::

:::step{type=concept title="CSV: one record per line" file="15-files-and-cli/expenses.csv" line="1-9"}
`expenses.csv` has a **header** (the first line, naming the columns), then one purchase per line: date, category,
amount. It is real, which means it is messy: a blank line (line 9), an amount that is empty (line 16) or says `abc`
(line 24), and a row with no category (line 32).

```text
date,category,amount
2026-03-01,rent,18000
2026-03-07,food,
```

There is one more trap that real CSV has. A value that itself contains a comma is written in double quotes:
`2026-03-05,"snacks, jelly",30` is **three** values, and the middle one is `snacks, jelly`. Cutting at every comma gets
that wrong. We tried both on that line:

| Tool | What it gave | Pieces |
|---|---|---|
| `strings.Split(line, ",")` | `"2026-03-05"`, `"\"snacks"`, `" jelly\""`, `"30"` | 4, wrong |
| `csv.NewReader(...).Read()` | `"2026-03-05"`, `"snacks, jelly"`, `"30"` | 3, right |

So use Go's CSV reader, from the package `encoding/csv`:

```go
r := csv.NewReader(f)    // f is the open file
r.FieldsPerRecord = -1   // allow rows with too few values, instead of an error
row, err := r.Read()     // one row as a []string; err is io.EOF at the end of the file
```

- Without `FieldsPerRecord = -1`, the reader expects every row to have as many values as the first one: a short row
  gave `record on line 3: wrong number of fields`. With `-1`, short rows come back as they are, and you skip them
  yourself.
- Blank lines are skipped by the reader itself: our test text had one, and `Read` went straight past it.
- At the end of the file, `Read` returns the sentinel error `io.EOF` ("end of file", from the package `io`). Loop with
  `for { ... }` and `break` when `errors.Is(err, io.EOF)`.
- Any other error means that the file cannot be read properly: a quote that is never closed, a broken disk, a folder where
  a file should be. Give this error back and stop. Do not `continue` after it: for a folder, `Read` gave us the same error
  every time, and a loop with `continue` was still running when we stopped it after 5 seconds.

Then `strconv.ParseFloat(amount, 64)` reads the amount: `210.5` comes back as `210.5`, while `abc` and an empty
amount `""` both give an `invalid syntax` error, so those rows are skipped. (The 64 means "fit it in a `float64`".)

To tell "missing file" from other problems, check the error: `errors.Is(err, fs.ErrNotExist)` (chapter 13's
`errors.Is`, and the `io/fs` package, "file system"). It still works after you wrap the error with `%w`; we tried
both.

:::picture{name="file-lines"}
A file is a ribbon of lines: the header first, then one record on each line.
:::
:::

:::step{type=task task=read_totals title="Your turn: totals from a messy CSV" file="15-files-and-cli/expenses.go" line="4-9"}
`ReadTotals(path)` in `expenses.go` reads such a file and gives back a map: each category with its total, rounded to 2
decimals. On `expenses.csv`, `rent` is `18000`, and there are 6 categories. These are the rules for a messy file:

| In the file | What `ReadTotals` does |
|---|---|
| the header, and blank lines | skips them |
| a row with fewer than three values | skips it and reads on |
| a row with an empty category | skips it |
| an amount that is empty or not a number | skips that row |
| `"snacks, jelly"` in quotes | counts it as one category, `snacks, jelly` |
| nothing but the header | gives an empty map and `nil` |
| a quote that is never closed | gives `nil` and the error of `Read`: the rest of the file cannot be read |
| no such file at all | gives `nil` and the error from `os.Open`, so that `errors.Is(err, fs.ErrNotExist)` is `true` |

You have seen every piece already: a file that is opened and closed, the CSV reader with its loop, `ParseFloat`, adding up
in a map (chapter 10) and rounding (chapter 3). What is left for you is the order. Write it down in words first: what
happens once before the loop, what for every row, and what once after it? (Round at the end: 0.1 and 0.2 together should
be 0.3.)

```bash run
cd /workspace/15-files-and-cli && go run run.go
```

The line should read `18000 6 <nil>`: rent's total, how many categories, and no error. To see a single rule at work, do what
Check will do: make a small file of your own next to `expenses.csv`, for example `try.csv` with a header and two or three
rows, and add `fmt.Println(expenses.ReadTotals("try.csv"))` to `run.go`. Then press **Check**. It writes a small file for
every rule of the table and reads it with your function.

The usual slips, each one tried on this lab's machine:

- Cutting rows with `strings.Split`: everything on `expenses.csv` comes out right, but the quoted
  `"snacks, jelly"` rows are 4 pieces and are skipped, so Check finds an empty map where it wanted `42.25`.
- Forgetting the empty-category test: a category called `""` appears with 350, and `run.go` shows 7 categories.
- `break` on every error of `Read`, and not only on `io.EOF`. For a file with one good row and then a quote that is never
  closed, we got the total of the good row and no error, as if the file ended there.
- Forgetting to skip the header turns out not to matter here: its amount is the word `amount`, which `ParseFloat`
  refuses, so the header is skipped anyway. Skip it on purpose all the same: a header that happens to look like a
  number would be counted.
:::

:::step{type=try title="Arguments and flags" file="15-files-and-cli/args.go" line="12-21"}
Open `args.go`. It prints what the program was given:

```go
fmt.Println(len(os.Args), os.Args[1:])
top := flag.Int("top", 3, "how many categories to show")
flag.Parse()
fmt.Println("top:", *top, "files:", flag.Args())
if flag.NArg() == 0 {
	fmt.Fprintln(os.Stderr, "usage: go run args.go [-top N] <file.csv>")
	os.Exit(2)
}
```

```bash run
cd /workspace/15-files-and-cli && go run args.go -top 2 expenses.csv
```

```text
4 [-top 2 expenses.csv]
top: 2 files: [expenses.csv]
```

The words typed after a program's name are its **arguments**. Words that start with `-`, like `-top 2`, are
**flags** (also called options): settings with a name.

- Line 13: `os.Args` is a slice of strings, 4 here: first the program itself (with `go run`, a temporary file that Go
  built), then the three words that you typed. So `os.Args[1:]` (chapter 7's slice of a slice) is just your words.
- Line 14: `flag.Int("top", 3, "how many categories to show")` declares a flag called `-top` that holds an int, with
  a default of 3 and a description. It gives back a **pointer** to an int (chapter 11), which is why line 16 prints
  `*top`: the value at that address, filled in later.
- Line 15: `flag.Parse()` reads the flags from `os.Args` and fills them in.
- Line 16: `flag.Args()` is what is left over after the flags: the file names. `flag.Arg(0)` is the first of them, or `""`
  when there is none, and `flag.NArg()` in line 17 says how many there are.

Now put the file **first**:

```bash run
cd /workspace/15-files-and-cli && go run args.go expenses.csv -top 2
```

```text
4 [expenses.csv -top 2]
top: 3 files: [expenses.csv -top 2]
```

`flag` stops at the first word that is not a flag, so `-top 2` became two more file names and `top` stayed 3.
Options before arguments, always. (Many other tools accept flags after the file names too, because they use other flag
libraries. Go's own `flag` package keeps this simple rule.)
:::

:::step{type=concept title="Errors to stderr, and exit codes" file="15-files-and-cli/args.go" line="17-20"}
Run it with no file, and ask the terminal how it ended:

```bash run
cd /workspace/15-files-and-cli && go run args.go; echo "exit $?"
```

```text
1 []
top: 3 files: []
usage: go run args.go [-top N] <file.csv>
exit status 2
exit 1
```

`;` runs one command after another, and `$?` is the terminal's name for the exit code of the command that just
ended, so `echo "exit $?"` prints it.

- Every program has two output streams. **Standard output** is where `fmt.Println` writes. **Standard error** is a
  second stream for problems: `fmt.Fprintln(os.Stderr, ...)` writes there (`Fprintln` is `Println` to a stream you
  choose). Both appear in the terminal, but when someone saves the normal output to a file
  (`go run args.go > out.txt`), the problems still show on screen instead of hiding in the file.
- Line 19, `os.Exit(2)`, ends the program at once with **exit code** 2. Scripts and other programs read it: 0 means
  success, anything else failure. (Deferred calls do **not** run after `os.Exit`.)
- And the curious last two lines: `go run` noticed your program's exit code 2 (`exit status 2`), then itself exited
  with 1. A program that was built with `go build` hands over its own code: we built `args.go` and started the program
  itself, and the last line was `exit 2`.
:::

:::step{type=predict title="Guess first"}
:::question
`ReadTotals` gives you a map with the totals. The tool should print the two biggest categories. What do you get when you
loop over the map with `range` and print the first two?
:::
- [ ] The two biggest: a map keeps its values in order
- [x] Any two, and next time perhaps two others
- [ ] The two categories that came first in the file
:::explain
Map order is random (chapter 10), so the first two are any two. A slice has an order. So put the names into a slice and
sort that, as in the next step.
:::
:::

:::step{type=example title="Worked example: names in the order of their numbers"}
Which two depots have the fewest parcels waiting? The numbers are in a map (only to read, it is not in your folder):

```go
waiting := map[string]int{"Pune": 12, "Goa": 3, "Agra": 7, "Kochi": 5}
cities := []string{}
for city := range waiting {
	cities = append(cities, city)
}
slices.SortFunc(cities, func(a, b string) int {
	return cmp.Compare(waiting[a], waiting[b])
})
for _, city := range cities[:min(2, len(cities))] {
	fmt.Printf("%s: %d\n", city, waiting[city])
}
```

```text
Goa: 3
Kochi: 5
```

1. The first loop puts the names, the keys of the map, into a slice.
2. `slices.Sort` (chapter 9) would sort the names by the alphabet. `slices.SortFunc` (chapter 10) lets **you** decide. It
   shows two names, `a` and `b`, to your function, again and again, until all are in order. A negative answer puts `a`
   first, a positive one puts `b` first, and 0 means that the two are equal.
3. `cmp.Compare(x, y)`, from the package `cmp`, gives exactly such an answer: -1 when `x` is smaller, 1 when it is bigger,
   0 when both are the same. It works for ints, for floats and for strings. Here it compares the two **numbers**, not the
   names.
4. The function has no name. It stands right where it is needed, and so it can use `waiting`: a closure, as in chapter 10.
5. `cities[:min(2, len(cities))]` takes the first two, or all of them when there are fewer (chapter 9).
:::

:::step{type=task task=summary_cli title="Your turn: the summary tool" file="15-files-and-cli/summary/main.go" line="1-7"}
Now the depot gets its tool. Its code goes into `summary/main.go`, and this is how people will use it:

```bash run
cd /workspace/15-files-and-cli && go run ./summary -top 2 expenses.csv
```

```text
rent: 18000.00
shopping: 4095.00
```

- `-top N` says how many categories to print. Without it, three. When the file has fewer than N, all of them.
- The categories with the biggest totals come first, one on each line, as `category: amount` with two decimals.
- A missing file gives `File not found: <the path>` on standard error, no panic and no stack trace, and the program ends
  with exit code 1.

This file has no `//go:build ignore` line: it is a real `package main` in its own folder, so you run the folder,
`go run ./summary`, not a file. It can import your `ReadTotals` from the package one folder up, by its import path
`labbox/lab/15-files-and-cli` (chapter 14).

`ReadTotals` does the reading, so three jobs are left for `main`. It finds out what the user wants (as in `args.go`). It
says what went wrong, when something did. And it puts the categories in order and prints them. The worked example has the
smallest numbers first. What do you change to get the biggest first?

Try your tool without `-top` as well; the third line is `fun: 3250.00`. Then try a file that is not there:

```bash run
cd /workspace/15-files-and-cli && go run ./summary nope.csv
```

It should print `File not found: nope.csv`. The line `exit status 1` below it comes from `go run`. Then press **Check**. It
builds your tool with `go build` and runs it on a CSV file of its own, which has five categories, also with `-top 10`.

The usual slips, each one tried on this lab's machine:

- `log.Fatal(err)` or `panic(err)` for the missing file. Both stop the program, but the user reads
  `2026/12/23 22:10:43 read totals: open nope.csv: no such file or directory`, or a whole stack trace, instead of your one
  friendly line.
- `go run ./summary expenses.csv -top 2` prints three lines and not two: the flag stands behind the file name.
- No `flag.Parse()`: nobody has read the words that the user typed, so `flag.Arg(0)` is empty. The tool says
  `File not found:` with nothing behind it, although the file is there.
:::

:::step{type=predict title="Quick check (1 of 3)"}
:::question
Why write `defer f.Close()` right after opening a file?
:::
- [ ] Without it, the program does not compile
- [ ] It loads the whole file, and then closes it at once
- [x] The file is then closed however the function ends
:::explain
`defer` runs on every way out: normal returns, early returns and panics. Go does not force you to close a file, so it is
easy to forget.
:::
:::

:::step{type=predict title="Quick check (2 of 3)"}
:::question
What is `os.Args[0]`?
:::
- [x] The program itself
- [ ] The first word that the user typed after the program
- [ ] The number of words that the user typed
:::explain
The user's words start at `os.Args[1]`. With flags, use `flag.Args()`.
:::
:::

:::step{type=predict title="Quick check (3 of 3)"}
:::question
How do you check that an error means "the file does not exist"?
:::
- [ ] `err == fs.ErrNotExist`
- [ ] `err.Error() == "no such file or directory"`
- [x] `errors.Is(err, fs.ErrNotExist)`
:::explain
The error from `os.Open` has `fs.ErrNotExist` inside, together with the name of the file. So `==` gives `false`, and
`errors.Is` finds it (chapter 13). The text is `open nope.csv: no such file or directory`, so the comparison of the texts
is false too.
:::
:::

:::step{type=deep-dive title="Go deeper: a logbook, go build and cross-compiling" file="15-files-and-cli/logbook.go" line="13-30"}
**A logbook.** Your tools read files and arguments. They do not yet ask the person at the keyboard, and they cannot add a
line to a file that exists. `logbook.go` does both. Here `echo` sends the line in; start the program without the part before
the `|`, and it waits until you type a line and press Enter.

```bash run
cd /workspace/15-files-and-cli && echo "Van 7 has a flat tyre" | go run logbook.go && cat logbook.txt
```

```text
What happened today? 2026-12-24 Van 7 has a flat tyre
```

You see your own date there. Run it again, and the file has two lines.

- Line 15: `os.Stdin`, the **standard input**, is what comes from the keyboard or from a `|`. It is an `io.Reader`, like an
  open file, so the same scanner reads it.
- Line 20: `os.WriteFile` (chapter 14) replaces a file. `os.OpenFile` lets you say what you want, joined with `|`: write at
  the end (`O_APPEND`), make the file when there is none (`O_CREATE`), open it for writing only (`O_WRONLY`).
- Line 26 turns a moment into text. Go has no codes like YYYY for this. You write down how one fixed moment would look, and
  Go puts yours in its place. That moment is 2 January 2006, 15:04:05. (In the American order these are 1, 2, 3, 4, 5, 6:
  the month, the day, the hour after noon, the minute, the second, the year.) We tried `Format("YYYY-MM-DD")`, and it
  printed `YYYY-MM-DD`.
- The same pattern reads a date. `time.Parse("2006-01-02", "2026-03-01")`, the first day in `expenses.csv`, gave a value that
  can count: `Weekday()` said `Sunday`, and 30 days later, with `AddDate(0, 0, 30)`, it was the 31st of March. For
  `"2026-02-30"` we got an error: `day out of range`.

**go build.** `go build -o /tmp/summary ./summary` leaves a single program file (`-o` says where). You can copy it to
another Linux machine with the same kind of processor and run it there, with nothing else installed. On this lab's machine
it was about 2.6 MB.

**Cross-compiling.** Building a program for a different operating system or processor than the one you are on is
called **cross-compiling**. `GOOS=windows GOARCH=amd64 go build ./summary` sets two settings for one command (the
target system, Windows, and the processor family, `amd64`) and builds a Windows `.exe` from Linux. We did it on this
lab's machine: about 2.7 MB, with nothing extra installed. It took 25 seconds, because Go first compiled its own library
for Windows; after that, less than one second. This is a big reason why so many tools are written in Go: one laptop builds
the program for every system its users have.
:::

:::step{type=recap title="What you can do now"}
You can now:

- Open and read a file line by line with `os.Open`, `bufio.Scanner` and `defer f.Close()`, and ask `scanner.Err()` at the
  end.
- Parse messy CSV rows and tell a missing file apart with `errors.Is(err, fs.ErrNotExist)`.
- Read arguments and flags with `os.Args` and the `flag` package, flags first.
- Put the keys of a map in the order of their values with `slices.SortFunc`.
- Write a real tool: problems to `os.Stderr`, and a meaningful exit code with `os.Exit`.
- With "Go deeper": read a line from the keyboard, and add it to a file with the date in front.

:::photo{src="/lesson-images/go/go-15-notes.webp" alt="Handwritten notes about files and command-line tools in Go: os.Open then defer Close, bufio.Scanner reads line by line, errors.Is with fs.ErrNotExist, flag.Int for options, flags before file names, errors to os.Stderr, os.Exit with a code" ai="true"}
One page of notes for this chapter.
:::

Next, chapter 16: goroutines and channels, the reason Go was created.
:::

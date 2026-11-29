:::step{type=story title="What makes a program a real tool?"}
`git`, `docker`, `go` itself: the tools developers use every day are command-line programs. You type a name, some
options and a file, and they do one job well, with clear messages when something is wrong. A huge number of them are
written in Go, because Go builds a single file that runs anywhere, with nothing else to install.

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

:::step{type=try title="Read a file, line by line" file="15-files-and-cli/readfile.go" line="12-31"}
Open `readfile.go`:

```go
f, err := os.Open("expenses.csv")
if err != nil {
	fmt.Println("could not open:", err)
	return
}
defer f.Close()

scanner := bufio.NewScanner(f)
for scanner.Scan() {
	n++
	...
}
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

Line by line (`readfile.go`, lines 13 to 31):

- Line 13: `os.Open` (from the package `os`, "operating system") opens a file and, Go style, gives back the file
  **and** an error (chapter 7). The path `expenses.csv` has no folder in it, so Go looks in the folder the terminal
  is in, which is why the command starts with `cd`.
- Line 18: `defer f.Close()` (chapter 13) closes it whatever happens, written right where it was opened. An open file
  holds on to a small resource of the operating system, and a program that forgets to close files can run out.
- Line 20: `bufio.NewScanner(f)` makes a **scanner** (from `bufio`, "buffered input and output") that reads one line
  at a time, so even a huge file never has to fit in memory. It takes any `io.Reader` (chapter 12), and an open file
  is one.
- Line 22: `scanner.Scan()` reads the next line and gives `true`, or `false` when the file has ended, so
  `for scanner.Scan()` loops over every line (chapter 5's loop with only a condition). `scanner.Text()` is the
  line, without its new-line character.
- Lines 24 and 25 print only the first three lines, numbered; line 28 prints the count: `46 lines`, the blank line
  included.
- Line 30: a missing file is an ordinary error, whose message names the file: `open nope.csv: no such file or
  directory`.
:::

:::step{type=concept title="CSV: one record per line"}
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

Then `strconv.ParseFloat(amount, 64)` reads the amount: `210.5` comes back as `210.5`, while `abc` and an empty
amount `""` both give an `invalid syntax` error, so those rows are skipped. (The 64 means "fit it in a `float64`".)

To tell "missing file" from other problems, check the error: `errors.Is(err, fs.ErrNotExist)` (chapter 13's
`errors.Is`, and the `io/fs` package, "file system"). It still works after you wrap the error with `%w`; we tried
both.

:::picture{name="file-lines"}
A file is a ribbon of lines: the header first, then one record on each line.
:::
:::

:::step{type=task task=read_totals title="Your turn: totals from a messy CSV" file="15-files-and-cli/expenses.go" line="4-8"}
Open `expenses.go` and make `ReadTotals(path)` give back a map of each category to its total, rounded to 2 decimals.
Skip the header, blank lines, rows without three values or with no category, and amounts that are not numbers. A
missing file returns the error from opening it.

On `expenses.csv`, `rent` is `18000`, and there are 6 categories.

Your steps, in words:

1. Open the file with `os.Open`. On an error, return `nil` and the error (wrapped with `%w` if you like).
   Then `defer` closing it.
2. Make a CSV reader on the file and set `FieldsPerRecord` to `-1`. Make an empty map for the totals.
3. Loop: read a row; stop at `io.EOF`; skip a row with any other error.
4. Skip the first row (the header), a row with fewer than 3 values, and a row whose category (`row[1]`) is empty.
5. Read the amount (`row[2]`) with `strconv.ParseFloat`; skip the row if that fails. Otherwise add it to the total
   for its category.
6. After the loop, round every total to 2 decimals (chapter 3's way, with 100), and return the map and `nil`.

```bash run
cd /workspace/15-files-and-cli && go run run.go
```

The line should read `18000 6 <nil>`: rent's total, how many categories, and no error. Then press **Check**. It also
tries a file with quoted commas, an empty file with only the header, and a missing file.

The usual slips, each one tried on this lab's machine:

- Cutting rows with `strings.Split`: everything on `expenses.csv` comes out right, but the quoted
  `"snacks, jelly"` rows are 4 pieces and are skipped, so Check finds an empty map where it wanted `42.25`.
- Forgetting the empty-category test: a category called `""` appears with 350, and `run.go` shows 7 categories.
- Forgetting to skip the header turns out not to matter here: its amount is the word `amount`, which `ParseFloat`
  refuses, so the header is skipped anyway. Skip it on purpose all the same: a header that happens to look like a
  number would be counted.
:::

:::step{type=try title="Arguments and flags" file="15-files-and-cli/args.go" line="12-21"}
Open `args.go`. It prints what the program was given:

```bash run
cd /workspace/15-files-and-cli && go run args.go -top 2 expenses.csv
```

```text
4 [-top 2 expenses.csv]
top: 2 files: [expenses.csv]
```

The words typed after a program's name are its **arguments**. Words that start with `-`, like `-top 2`, are
**flags** (also called options): settings with a name.

- Line 13: `os.Args` is a slice of strings holding every word, and `os.Args[0]` is the program itself (with
  `go run`, a temporary file Go built), so `os.Args[1:]` (chapter 7's slice of a slice) is the user's words: 4 in all.
- Line 14: `flag.Int("top", 3, "how many categories to show")` declares a flag called `-top` that holds an int, with
  a default of 3 and a description. It gives back a **pointer** to an int (chapter 11), which is why line 16 prints
  `*top`: the value at that address, filled in later.
- Line 15: `flag.Parse()` reads the flags from `os.Args` and fills them in.
- Line 16: `flag.Args()` is what is left over after the flags: the file names.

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

:::step{type=concept title="Errors to stderr, and exit codes"}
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
  with 1. A program built with `go build` gives its own code exactly: we built the summary tool and ran it on a
  missing file, and `$?` was `1`, its own code.
:::

:::step{type=predict title="Guess first"}
:::question
`go run tool.go data.csv -verbose`. Does `flag` see `-verbose`?
:::
- [ ] Yes
- [x] No: it stops at `data.csv`, the first word that is not a flag
:::explain
Put flags before the file names: `go run tool.go -verbose data.csv`.
:::
:::

:::step{type=task task=summary_cli title="Your turn: the summary tool" file="15-files-and-cli/summary/main.go" line="1-7"}
Open `summary/main.go`, a program of its own in a sub-folder, and make it a real tool:

- `-top N` chooses how many categories to print (default 3), and the CSV file comes after it;
- print the categories with the biggest totals first, one per line, as `category: amount` with two decimals;
- for a missing file, print `File not found: <the path>` to standard error (no panic, no stack trace) and exit with
  code 1.

This file has no `//go:build ignore` line: it is a real `package main` in its own folder, so you run the folder,
`go run ./summary`, not a file. It can import your `ReadTotals` from the package one folder up, by its import path
`labbox/lab/15-files-and-cli` (chapter 14).

Your steps, in words:

1. Import `errors`, `flag`, `fmt`, `io/fs`, `os`, `slices` (or `sort`) and the expenses package.
2. Declare the `-top` flag (default 3), call `flag.Parse()`, and take the path with `flag.Arg(0)`.
3. Call `ReadTotals(path)`. If the error is a missing file, print the message to `os.Stderr` and `os.Exit(1)`. Any
   other error: print it to `os.Stderr` and exit with 1 too.
4. Put the category names in a slice and sort it by total, biggest first. `slices.SortFunc` with a function that
   compares two names' totals works; so does `sort.Slice`.
5. Print the first `*top` names (or all of them, if there are fewer) with `fmt.Printf("%s: %.2f\n", ...)`.

```bash run
cd /workspace/15-files-and-cli && go run ./summary -top 2 expenses.csv
```

```text
rent: 18000.00
shopping: 4095.00
```

Without `-top` it prints three lines, the third `fun: 3250.00`. Then try `go run ./summary nope.csv`: one line,
`File not found: nope.csv`. Then press **Check**. The check builds your tool with `go build` and runs it on its own
CSV file, so the exit code it sees is your tool's own.

The usual slip: `log.Fatal(err)` or `panic(err)` for the missing file. Both stop the program, but print the wrong
words (and `panic` a stack trace), so Check asks for the one friendly line.
:::

:::step{type=predict title="Quick check (1 of 3)"}
:::question
Why write `defer f.Close()` right after opening a file?
:::
- [x] So it is closed however the function ends, and never forgotten
- [ ] Because Go requires it
:::explain
`defer` runs on every way out: normal returns, early returns and panics.
:::
:::

:::step{type=predict title="Quick check (2 of 3)"}
:::question
What is `os.Args[0]`?
:::
- [ ] The first word the user typed
- [x] The program itself
:::explain
The user's words start at `os.Args[1]`. With flags, use `flag.Args()`.
:::
:::

:::step{type=predict title="Quick check (3 of 3)"}
:::question
How do you check that an error means "the file does not exist"?
:::
- [ ] `err == "no such file"`
- [x] `errors.Is(err, fs.ErrNotExist)`
:::explain
The error from `os.Open` wraps `fs.ErrNotExist`, and `errors.Is` finds it (chapter 13).
:::
:::

:::step{type=deep-dive title="Go deeper: go build, cross-compiling and os.ReadFile"}
**go build.** `go build -o summary ./summary` leaves a single program file you can copy to another Linux machine and
run, with nothing else installed (`-o` names the file). On this lab's machine it was about 2.6 MB.

**Cross-compiling.** Building a program for a different operating system or processor than the one you are on is
called **cross-compiling**. `GOOS=windows GOARCH=amd64 go build ./summary` sets two settings for one command (the
target system, Windows, and the processor family, `amd64`) and builds a Windows `.exe` from Linux. We did it on this
lab's machine: about 2.7 MB, in a few seconds, with nothing extra installed. This is a big reason so many tools are
written in Go: one laptop builds the program for every system its users have.

**os.ReadFile.** For small files, `data, err := os.ReadFile(path)` reads everything at once, as `[]byte`
(chapter 8).
:::

:::step{type=recap title="What you can do now"}
You can now:

- Open and read a file line by line with `os.Open`, `bufio.Scanner` and `defer f.Close()`.
- Parse messy CSV rows and tell a missing file apart with `errors.Is(err, fs.ErrNotExist)`.
- Read arguments and flags with `os.Args` and the `flag` package, flags first.
- Write a real tool: problems to `os.Stderr`, and a meaningful exit code with `os.Exit`.

:::photo{src="/lesson-images/go/go-15-notes.webp" alt="Handwritten notes about files and command-line tools in Go: os.Open then defer Close, bufio.Scanner reads line by line, errors.Is with fs.ErrNotExist, flag.Int for options, flags before file names, errors to os.Stderr, os.Exit with a code" ai="true"}
One page of notes for this chapter.
:::

Next, chapter 16: goroutines and channels, the reason Go was created.
:::

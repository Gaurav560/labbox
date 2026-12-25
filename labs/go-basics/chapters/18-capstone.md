:::step{type=story title="Can you turn a messy month into one clear answer?"}
Parcel is a real company now, with depots in Pune, Mumbai and Delhi. Every delivery ends up as a line in
`deliveries.csv`: the parcel, its depot, its weight and how many minutes it took. At the end of each month, someone has
to answer simple questions: how much did we deliver, how fast, from which depot, and which lines in the file are
broken?

The developer who started the report left before finishing it. You have the file, a half-written `report.go`, and
everything from the last seventeen chapters: files, structs, maps, errors, a fair tie rule and a plan. This is exactly
the kind of job a new Go developer is given in their first week.

:::mission
Write `DepotReport`, which reads the month's deliveries into one `Report`, and `BusiestDepot`, which names the depot
that shipped the most, fairly.
:::
:::

:::step{type=try title="Size up the data first" file="18-capstone/deliveries.csv" line="1-12"}
Before you write code for a file, look at it. A few classic terminal tools help:

```bash run
cd /workspace/18-capstone && wc -l deliveries.csv && cut -d, -f2 deliveries.csv | sort | uniq -c | sort -rn
```

```text
12 deliveries.csv
      4 Pune
      3 Mumbai
      2 Delhi
      2 
      1 depot
```

These are standard Linux tools, not Go, joined by `|` (a **pipe**: the output of one tool becomes the input of the
next):

- `wc -l deliveries.csv` counts the lines: `12` (`wc` is "word count", `-l` means lines only).
- `cut -d, -f2` takes field 2 of every line, where fields are separated (`-d`, the delimiter) by commas: the depot.
- `sort` puts the depots in order so equal ones sit together, `uniq -c` counts each run of equal lines, and the last
  `sort -rn` puts the biggest count first (`-r` reverse, `-n` by number).

The two blank depots are one blank line and one row with no depot; `depot` is the header. Open the file, and you will
also find a weight of `abc` (line 6) and a row with no minutes (line 10). One minute of looking, and you already know
three kinds of bad rows that your code must handle. Next month's file may have a fourth kind: a row with too few values
or with too many.
:::

:::step{type=concept title="A plan before code" file="18-capstone/report.go" line="4-11"}
Open `report.go`. The result is already designed for you, as a struct:

```go
type Report struct {
	Delivered int            // how many good rows
	TotalKg   int            // their total weight
	AvgMins   float64        // their average delivery time, rounded to 1 decimal; 0 when there are none
	PerDepot  map[string]int // kilograms per depot
	BadLines  []int          // line numbers (the header is line 1) of rows that cannot be used
}
```

And the office has decided which rows it does not want to count. A row is **bad** when it does not have exactly four values, when it
has no depot, or when its weight or its minutes are not a whole number.

This is the biggest function in the course, and that is exactly when to stop and plan, in plain words, before any code. A plan
is a handful of sentences. This one belongs to a tool that you know, the summary of chapter 15:

1. What does the user want? The number behind `-top`, and the name of the file.
2. Read the totals. No such file? Say so, and stop.
3. Put the categories in order, the biggest total first.
4. Print the first ones. When there are fewer, print them all.

There is no Go in it. But every sentence became a few lines of code, and after each one you could run the program and look. And you
see at once where something can go wrong: in the second one.

Now write a plan for the depot report, on paper, or as comments in `report.go`. Three questions help:

- What has to be there **before** the first line is read?
- What happens with **one line**? Some are good, some are bad, and some are neither.
- What can you only do **after** the last line?

Every sentence of your plan will be something that you have done in an earlier chapter. The only new trick is keeping the line
numbers, and the next step shows that one.

Why read lines and split them with `strings.Split`, when chapter 15 used Go's CSV reader? This file has no quoted
values, so splitting at commas is safe here, and reading line by line makes the line numbers easy to keep. For a CSV
file from somewhere else, where a value might contain a comma in quotes, chapter 15's reader is the safer choice.
:::

:::step{type=example title="Worked example: rows with their line numbers"}
This loop prints every row of a file with its line number (only to read, it is not in your folder). `f` is the open file:

```go
scanner := bufio.NewScanner(f)
line := 0
for scanner.Scan() {
	line++
	text := strings.TrimSpace(scanner.Text())
	if line == 1 || text == "" {
		continue
	}
	fmt.Println(line, text)
}
if err := scanner.Err(); err != nil {
	fmt.Println("reading stopped early:", err)
}
```

`line++` comes first in the loop, before any `continue`. So **every** line is counted, blank ones included, before
the code decides to skip it, and the number always matches what someone sees in an editor.
`strings.TrimSpace` (chapter 7) removes stray spaces, so a line holding only spaces counts as blank.

The last three lines are for the day when the file cannot be read to its end. Here, a line longer than 64 KB is enough
(chapter 15): the loop ends in the middle of the file, as if everything were fine. In a report that would be the worst
mistake of all: rows that are missing, and nobody knows. A function gives such an error back to its caller.

:::trace{title="four lines of a file"}
| line | text | prints | note |
|---|---|---|---|
| 1 | id,depot,weight_kg,minutes | (nothing) | The header is line 1, not data. |
| 2 | P-101,Pune,4,35 | 2 P-101,Pune,4,35 | The first real row. |
| 3 | (blank) | (nothing) | Blank: skipped, but it still counts. |
| 4 | P-104,Mumbai,abc,25 | 4 P-104,Mumbai,abc,25 | So this row is line 4, as an editor shows it. |
:::
:::

:::step{type=predict title="Guess first"}
:::question
Which of these rows are **bad lines** for the report?

```text
id,depot,weight_kg,minutes
P-1,Pune,4,30
P-2,,3,20
P-3,Goa,x,10
P-4,Goa,6,50
```
:::
- [ ] Only line 4, because of its `x`
- [ ] Lines 1, 3 and 4
- [x] Lines 3 and 4
:::explain
Line 3 has no depot and line 4 has no number for its weight, so neither can go in the report. The header is not data,
so it is never a bad line.
:::
:::

:::step{type=task task=depot_report title="Your turn: the depot report" file="18-capstone/report.go" line="13-18"}
Now build it. `DepotReport(path)` in `report.go` reads the file and gives back one `Report` and an error. Your own plan is your
guide, and these are the exact rules:

| In the file | In the report |
|---|---|
| a good row | one more delivery. Its weight belongs to the total, and to its depot |
| a bad row, whatever is wrong with it, and also when two things are wrong | only its line number, once, in `BadLines` |
| a blank line | nothing. But it is a line of the file, so it counts for the numbers of all lines after it |
| the header | nothing. It is line 1 |
| not a single good row | an average of 0, and an **empty** map, never `nil` (chapters 9 and 14) |
| not a single bad row | an **empty** slice, never `nil` |
| there is no such file, or it cannot be read to its end | the function gives back the error |

The average is rounded to one decimal: 10, 11 and 11 minutes give `10.7`. And the five lines of "Guess first" give 2 delivered,
10 kg, an average of `40` minutes, `PerDepot` `map[Goa:6 Pune:4]` and the bad lines `[3 4]`. (Save them in a file of your own, such
as `try.csv`, and give its name to `DepotReport` in `run.go`. With so few lines you can follow everything by hand.)

It is the longest function of this course, so do not write it in one go. Take one sentence of your plan after the other, and run the
program after each one. The hints of this task have our plan. Look at it when you are stuck, or afterwards, to compare.

```bash run
cd /workspace/18-capstone && go run run.go
```

```text
7 delivered, 48 kg, 40.7 min on average <nil>
map[Delhi:9 Mumbai:13 Pune:26] busiest: Pune
bad lines: [6 7 10]
```

This is what `run.go` prints when both tasks of this chapter are done. (Until `BusiestDepot` works, the second line ends
in `busiest:` with nothing after it.) We checked the numbers by hand: the seven good rows weigh
4 + 12 + 7 + 9 + 2 + 6 + 8 = 48 kg, and they took 35 + 50 + 40 + 60 + 15 + 45 + 40 = 285 minutes. 285 divided by 7 is
40.71, so 40.7.

Then press **Check**. It writes small files of its own, one for every rule above. One of them has a line of 70,000
letters: your function may read all of it or give back an error, but it must not lose rows without a word.

The usual slips, each one tried on this lab's machine:

- Counting a line only after the test for blank lines: every line after the blank one is one short, and the bad lines
  come out as `[5 6 9]` instead of `[6 7 10]`.
- Dividing the two ints before converting: `285 / 7` is `40` (chapter 3), so the average shows `40.0`.
- Leaving `BadLines` or `PerDepot` at `nil`. A nil slice looks fine until a file has no bad lines; a nil map panics at the
  first good row (chapter 10).
:::

:::step{type=task task=busiest_depot title="Your turn: the busiest depot, fairly" file="18-capstone/report.go" line="20-23"}
`BusiestDepot(r)`, in the same file, gets a finished report and names the depot with the most kilograms:

- Pune with 26 kg, Mumbai with 13 and Delhi with 9 give `"Pune"`.
- On a tie, the name that sorts first wins: Pune and Goa with 7 kg each give `"Goa"`.
- With no depots at all, the answer is `""`.

You have solved this puzzle before, with boxes and tape. What was the danger with the order of a map, and what made the
answer fair?

```bash run
cd /workspace/18-capstone && go run run.go
```

The second line should now end in `busiest: Pune`. There is no tie in this file, so add one to the `main` of `run.go`,
with the two depots in both orders, as in chapter 10:

```go
fmt.Println(report.BusiestDepot(report.Report{PerDepot: map[string]int{"Pune": 7, "Goa": 7}}))
fmt.Println(report.BusiestDepot(report.Report{PerDepot: map[string]int{"Goa": 7, "Pune": 7}}))
```

Run it five or six times. Both lines must say `Goa` every time. Then press **Check**. It asks about every map 100 times.
:::

:::step{type=try title="On your own: one answer for many months" file="18-capstone/run.go" line="12-17"}
`deliveries.csv` was March. April is over too, and Parcel has a new depot in Goa. The office asks its questions again, this time
about both months together. `run.go` knows only one file. For two, the answer would be:

```text
10 delivered, 84 kg, 32.7 min on average
busiest: Mumbai
deliveries.csv, bad lines: [6 7 10]
april.csv, bad lines: [4]
```

Look at the second line. In March Pune was the busiest depot, and in April it was Goa. Mumbai was never first, and yet it shipped
the most.

This time there is no Check and no TODO. Which pieces you need, where they live, and what happens in which order, you decide
(chapters 9, 10, 14 and 15 hold some that fit). Only the results are fixed:

| Your program gets | It says |
|---|---|
| any number of files | one answer for all of them, and a line for each file that has bad lines |
| 7 deliveries of March (40.7 min) and 3 of April (14.0 min) | `32.7 min`, the average of all ten. The average of the two averages is 27.4, and that is wrong |
| the same file twice | the file counts once |
| a file that is not there | nothing but `open may.csv: no such file or directory`, on standard error. A sum without May would look right, and nobody would know |
| no file | one line that says how to use it, on standard error |

This is April:

```bash run
cd /workspace/18-capstone && cat > april.csv <<'END'
id,depot,weight_kg,minutes
P-201,Goa,20,10
P-202,Pune,1,12
P-203,Delhi,,30
P-204,Mumbai,15,20
END
```

Our program lives in a folder `months`, so we start it like this:

```bash
cd /workspace/18-capstone
# the four lines above:
go run ./months deliveries.csv april.csv
# 3 delivered, 36 kg, 14.0 min on average:
go run ./months april.csv april.csv
# open may.csv: no such file or directory:
go run ./months deliveries.csv may.csv
```

One warning. If Go says `found packages main (months.go) and report (report.go)`, then your program stands right beside
`report.go`, and a folder holds only one package. Give it a folder of its own, as in chapter 15.

`report.go` is yours, so change it if that helps. Press **Check** afterwards: it still watches over the old report. And if you
like, write a test for the new part (chapter 17). Take as long as you want, tomorrow as well. One way to write it all is further
down, in "Go deeper: where Go goes from here".
:::

:::step{type=predict title="Quick check (1 of 3)"}
:::question
Line 3 of a file is blank. Which line number does the row right after it have in the report?
:::
- [x] `4`
- [ ] `3`
- [ ] `2`
:::explain
Blank lines are skipped, not reported, but they still count, so the number matches what an editor shows.
:::
:::

:::step{type=predict title="Quick check (2 of 3)"}
:::question
Nothing was delivered: 0 minutes in 0 rows. What do you get when you turn both into `float64` and divide?
:::
- [ ] `0`
- [x] `NaN`, "not a number"
- [ ] A panic, because Go refuses to divide by zero
:::explain
Only ints panic when you divide by zero (chapter 3). With floats, zero divided by zero gives `NaN`, and any other number
divided by zero gives `+Inf` or `-Inf`. Nobody wants to read `NaN min on average`, so look at the count first and leave
`AvgMins` at 0.
:::
:::

:::step{type=predict title="Quick check (3 of 3)"}
:::question
Why return `[]int{}` rather than `nil` for "no bad lines"?
:::
- [ ] Because the length of a `nil` slice is not 0
- [ ] Because a program panics when it loops over `nil`
- [x] Because in JSON it becomes `[]` and not `null`
:::explain
Inside Go the two behave alike: both have the length 0, and a loop over either runs no lap at all. But a report travels
on to other programs as JSON (chapter 14), and one that expects a list may stumble over `null`.
:::
:::

:::step{type=deep-dive title="Go deeper: where Go goes from here"}
**One way to answer for many months.** Look here after your own try. Yours may look different and be just as good. In our
`report.go`, the struct `Report` has one more field, `TotalMins int`. `DepotReport` fills it in behind its loop, with the sum of the
minutes that it needs for the average anyway. And at the end of the file stands a new function:

```go
// Total adds up the reports of several files. The bad lines stay with their own reports:
// a line number means nothing without its file.
func Total(reports []Report) Report {
	sum := Report{PerDepot: map[string]int{}, BadLines: []int{}}
	for _, r := range reports {
		sum.Delivered += r.Delivered
		sum.TotalKg += r.TotalKg
		sum.TotalMins += r.TotalMins
		for depot, kg := range r.PerDepot {
			sum.PerDepot[depot] += kg
		}
	}
	if sum.Delivered > 0 {
		sum.AvgMins = math.Round(float64(sum.TotalMins)/float64(sum.Delivered)*10) / 10
	}
	return sum
}
```

And this is the program, `months/main.go`:

```go
// Several months in one answer. Run it with: go run ./months deliveries.csv april.csv
package main

import (
	"fmt"
	"os"

	slicetools "labbox/lab/09-more-slices"
	report "labbox/lab/18-capstone"
)

func main() {
	paths := slicetools.Unique(os.Args[1:])
	if len(paths) == 0 {
		fmt.Fprintln(os.Stderr, "usage: go run ./months <file.csv> ...")
		os.Exit(2)
	}
	reports := []report.Report{}
	for _, path := range paths {
		r, err := report.DepotReport(path)
		if err != nil {
			fmt.Fprintln(os.Stderr, err)
			os.Exit(1)
		}
		reports = append(reports, r)
	}

	sum := report.Total(reports)
	fmt.Printf("%d delivered, %d kg, %.1f min on average\n", sum.Delivered, sum.TotalKg, sum.AvgMins)
	fmt.Println("busiest:", report.BusiestDepot(sum))
	for i, r := range reports {
		if len(r.BadLines) > 0 {
			fmt.Printf("%s, bad lines: %v\n", paths[i], r.BadLines)
		}
	}
}
```

- **`Total` gets finished reports, and no file names.** So its test needs no files: we made two reports by hand, one with 7 deliveries
  and 285 minutes, one with 3 and 42, and asked for 32.7.
- **The average needs the minutes of all deliveries**, and `Report` did not have them: 40.7 times 7 is 284.9 and not 285, because
  40.7 is rounded. So a report carries its minutes along now, and Check stayed green.
- **First read everything, then print.** So a file that is missing stops the program before the first number is on the screen.
- **`Unique` is the function from chapter 9**, used as it is. Reading every file in a goroutine of its own (chapter 16) would be
  right too, but for a handful of small files it is not worth it.

**Where to go next.** You now know the Go that real programs are made of. The natural next steps:

- **Web servers.** `net/http` in the standard library is a production web server: `http.HandleFunc("/parcels", ...)`
  and `http.ListenAndServe(":8080", nil)`, with chapter 14's JSON and chapter 16's goroutines. Every request runs in one of
  its own, and brings a context along.
- **Packages of other people.** Drivers for databases, tools for the terminal, clients for every cloud: you find them on
  pkg.go.dev, and chapter 14 shows how one gets into your module.
- **Generic types.** Chapter 9's functions had a type parameter. A type can have one too. We wrote
  `type Recent[T any] struct { Max int; Items []T }`, with a method `Add` that keeps only the last `Max` items.
  `Recent[string]{Max: 2}` got `P-101`, `P-102` and `P-103`, and had `[P-102 P-103]` in the end. The same type with `int`
  keeps the last weights.

**Two more ideas for your report:**

1. Write a table of tests for `DepotReport` (chapter 17): one row for each kind of bad line, a file with only the header, a
   missing file. A `Report` has a map and a slice in it, so compare two of them with `reflect.DeepEqual`.
2. Think about a weight of `-5`. `strconv.Atoi` takes it, and the rules above say nothing about it. In a real job this is
   the moment to ask the depot, before you decide anything in code.

Docker, Kubernetes and much of the cloud's machinery are written in exactly this language.

What a report like this is worth: at the end of every month, someone would otherwise open the file in a spreadsheet,
fix or delete broken rows by hand, and add up the columns, with every chance of a mistake. Your program does it in
milliseconds, the same way every time, and names the exact lines a person must look at.
:::

:::step{type=recap title="Course complete"}
You can now:

- Size up a data file before coding, and plan a big function in plain words first.
- Keep line numbers while reading a file, and report broken rows, and a file that broke off, instead of hiding them.
- Combine files, structs, maps, errors and a fair tie rule into one real program.
- Write Go from your first `go run` to packages, JSON, command-line tools, goroutines and tests.

:::photo{src="/lesson-images/go/go-18-notes.webp" alt="Handwritten notes for the Go capstone: look at the data first, a plan in words, count every line even blank ones, report the bad lines, empty not nil, a tie rule makes it fair, Go from zero complete" ai="true"}
One page of notes for this chapter.
:::

That is Go from zero, all eighteen chapters. Parcel started as two `fmt.Println` lines. Now it reads a month of real,
messy data, gives one clear answer, and says which lines a person must look at. On the way you have also written a
command-line tool, goroutines and tests of your own. Well done.
:::

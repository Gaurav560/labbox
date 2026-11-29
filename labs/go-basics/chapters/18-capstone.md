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

:::step{type=try title="Size up the data first"}
Before writing code against a file, look at it. Two classic terminal tools help:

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
the three kinds of bad row your code must handle.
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

This is the biggest function in the course, and that is exactly when to stop and plan, in plain words, before any code:

1. Open the file (chapter 15) and read it line by line, counting line numbers as you go.
2. Skip the header and blank lines. Split each other line into its four parts (chapter 8).
3. A row is **bad** when it has no depot, or a weight or minutes that `strconv.Atoi` refuses (chapter 7). Note its
   line number and move on.
4. For a good row: count it, add its weight and minutes, and add its weight to its depot (chapter 10).
5. At the end, the average (0 when nothing was delivered, chapter 3's guard), rounded to one decimal.

Every step is a chapter you have done. The only new trick is keeping the line numbers.

Why read lines and split them with `strings.Split`, when chapter 15 used Go's CSV reader? This file has no quoted
values, so splitting at commas is safe here, and reading line by line makes the line numbers easy to keep. For a CSV
file from somewhere else, where a value might contain a comma in quotes, chapter 15's reader is the safer choice.
:::

:::step{type=example title="Worked example: rows with their line numbers"}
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
```

`line++` comes first in the loop, before any `continue`. So **every** line is counted, blank ones included, before
the code decides to skip it, and the number always matches what someone sees in an editor.
`strings.TrimSpace` (chapter 7) removes stray spaces, so a line holding only spaces counts as blank.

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
- [ ] Only line 4 (`x`)
- [x] Lines 3 and 4
- [ ] Lines 1, 3 and 4
:::explain
Line 3 has no depot and line 4 has no number for its weight, so neither can go in the report. The header is not data,
so it is never a bad line.
:::
:::

:::step{type=task task=depot_report title="Your turn: the depot report" file="18-capstone/report.go" line="13-18"}
In `report.go`, finish `DepotReport(path)`. For the five lines in "Guess first", it gives 2 delivered, 10 kg, an
average of 40.0 minutes, `PerDepot` of `map[Goa:6 Pune:4]` and bad lines `[3 4]`.

Two more rules: a file with only the header gives an **empty** map and slice, never `nil` (chapters 9 and 14), and a
missing file returns the error from `os.Open`.

Your steps, in words, following the plan:

1. Import `bufio`, `math`, `os`, `strconv` and `strings`. Open the file; on an error, return `Report{}` and the
   error. `defer` closing it.
2. Make the report with an empty map and an empty slice already in it:
   `Report{PerDepot: map[string]int{}, BadLines: []int{}}`. Keep a separate total of minutes, starting at 0.
3. Read line by line with a scanner, counting lines first, as in the worked example. Skip line 1 and blank lines.
4. Split the line at commas. Fewer or more than 4 parts, or an empty depot: append the line number to `BadLines` and
   `continue`.
5. Read the weight and the minutes with `strconv.Atoi`. If either fails: a bad line, `continue`.
6. A good row: add 1 to `Delivered`, the weight to `TotalKg` and to the depot's entry, the minutes to your total.
7. After the loop: if anything was delivered, the average is the minutes total divided by `Delivered`, as
   `float64`s, rounded to one decimal (chapter 3). Return the report and `nil`.

```bash run
cd /workspace/18-capstone && go run run.go
```

```text
7 delivered, 48 kg, 40.7 min on average <nil>
map[Delhi:9 Mumbai:13 Pune:26] busiest: Pune
bad lines: [6 7 10]
```

We checked these numbers by hand: the seven good rows weigh 4 + 12 + 7 + 9 + 2 + 6 + 8 = 48 kg, and took
35 + 50 + 40 + 60 + 15 + 45 + 40 = 285 minutes, and 285 divided by 7 is 40.71, so 40.7. Before you start, `run.go`
prints `0 delivered, 0 kg, 0.0 min on average <nil>`, `map[] busiest:` and `bad lines: []`. (Until `BusiestDepot`
works, the second line ends in `busiest:` with nothing after it.) Then press **Check**.

The usual slips:

- Counting a line only after the blank-line test: every line after the blank one is one short, and the bad lines
  come out as `[5 6 9]` instead of `[6 7 10]`. Check tries a file with a blank line just before a bad row.
- Dividing the two ints before converting: `285 / 7` is `40` (chapter 3), so the average shows `40.0`.
- Starting `BadLines` as `nil` (`var bad []int`): every report with a bad line works, but the header-only file gives
  `nil`, and Check asks for an empty slice.
:::

:::step{type=task task=busiest_depot title="Your turn: the busiest depot, fairly" file="18-capstone/report.go" line="20-23"}
In `report.go`, make `BusiestDepot(r)` return the depot with the most kilograms. On a tie, the name that sorts first
wins; with no depots at all, `""`.

Remember chapter 10: map order is random, so without a tie rule two depots with the same weight could swap places from
run to run. It is the same pattern as chapter 10's `Busiest`, walking `r.PerDepot` this time. The check calls it 20
times per case, including a tie between Pune and Goa at 7 kg each (Goa must win: G comes before P).

Run `go run run.go` again: the second line now ends in `busiest: Pune`. Then press **Check**.
:::

:::step{type=predict title="Quick check (1 of 3)"}
:::question
A blank line sits at line 3 of the file. What number does the row after it get?
:::
- [ ] 3
- [x] 4
:::explain
Blank lines are skipped, not reported, but they still count, so the number matches what an editor shows.
:::
:::

:::step{type=predict title="Quick check (2 of 3)"}
:::question
Nothing was delivered. What should `AvgMins` be?
:::
- [x] `0`
- [ ] `NaN`, from 0 divided by 0
:::explain
Dividing a float by zero gives NaN in Go. Check the count first, as in chapter 3.
:::
:::

:::step{type=predict title="Quick check (3 of 3)"}
:::question
Why return `[]int{}` rather than `nil` for "no bad lines"?
:::
- [ ] `nil` does not compile
- [x] An empty slice says "none" clearly, and encodes to JSON as `[]`, not `null`
:::explain
Both have length 0, but callers and other systems (chapter 14's JSON) treat them differently.
:::
:::

:::step{type=deep-dive title="Go deeper: where Go goes from here"}
You now know the Go that real programs are made of. The natural next steps:

- **Web servers.** `net/http` in the standard library is a production web server: `http.HandleFunc("/parcels", ...)`
  and `http.ListenAndServe(":8080", nil)`, with chapter 14's JSON and chapter 16's goroutines (one per request,
  automatically).
- **context.** The `context` package carries deadlines and cancellation through goroutines, so a slow request can be
  stopped cleanly.
- **Generics.** `func Max[T int | float64](xs []T) T` writes one function for many types: `T` stands for "int or
  float64", chosen at each call. We ran it: `Max([]int{4, 12, 7})` gave `12` and `Max([]float64{2.5, 1.5})` gave
  `2.5`. Generics were Go 1.18's biggest addition (2022).
- **Tests for this report.** Chapter 17's table-driven tests fit it well: a row for each kind of bad line, a
  header-only file, a missing file.

Docker, Kubernetes and much of the cloud's machinery are written in exactly this language, by people who started where
you started: with `go run`.

What a report like this is worth: at the end of every month, someone would otherwise open the file in a spreadsheet,
fix or delete broken rows by hand, and add up the columns, with every chance of a mistake. Your program does it in
milliseconds, the same way every time, and names the exact lines a person must look at.
:::

:::step{type=recap title="Course complete"}
You can now:

- Size up a data file before coding, and plan a big function in plain words first.
- Keep line numbers while reading a file, and report broken rows instead of hiding them.
- Combine files, structs, maps, errors and a fair tie rule into one real program.
- Write Go from your first `go run` to packages, JSON, command-line tools, goroutines and tests.

:::photo{src="/lesson-images/go/go-18-notes.webp" alt="Handwritten notes for the Go capstone: look at the data first, a plan in words, count every line even blank ones, report the bad lines, empty not nil, a tie rule makes it fair, Go from zero complete" ai="true"}
One page of notes for this chapter.
:::

That is Go from zero, all eighteen chapters. Parcel started as two `fmt.Println` lines; it ends as a tested tool that
reads real files and does many things at once. Well done.
:::

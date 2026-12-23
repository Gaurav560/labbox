:::step{type=story title="Can you turn a messy month into one clear answer?"}
Mixtape has listeners now, and they keep asking the same question: what did I really listen to this month? So the app
keeps a record. Each time someone stops listening, it adds one line to a file, `listening.csv`: the date, what it was
(songs, podcasts, radio or audiobooks), and for how many minutes. At the end of the month, Mixtape wants to send every
listener a short report: how long you listened, to what, and how long at a time.

There is one problem. A phone's battery dies in the middle of a song, a train goes into a tunnel, and a line is
written with a piece missing. The report must not stop at such a line, and it must not hide it either: it has to say
**which** lines are broken, so that somebody can look at them.

The developer who started the report left before finishing it. You have one listener's November, a half-written
`report.js`, and everything from the last eighteen chapters: files, loops, objects, array methods, errors and a plan.
A new developer could well get a job like this one in their first weeks.

:::mission
Write `readTotals`, the minutes per category, then `monthlyReport`: the total, the count, the average, the minutes per
category and the line numbers of every broken row.
:::
:::

:::step{type=try title="Size up the data first"}
Before writing code for a file, look at the file. Four classic terminal tools help, `wc`, `cut`, `sort` and `uniq`:

```bash run
cd /workspace/18-capstone && wc -l listening.csv && cut -d, -f2 listening.csv | sort | uniq -c | sort -rn
```

```text
51 listening.csv
     25 songs
      9 radio
      9 podcasts
      5 audiobooks
      2 
      1 category
```

`wc -l` counts the lines: 51. `cut -d, -f2` takes the second column (`-d,` means "columns are separated by commas",
`-f2` means "field 2"), the category. `sort` puts equal ones next to each other, `uniq -c` counts each run of equal
lines, and the last `sort -rn` puts the biggest count first (`-n` sorts by number, `-r` turns the order around). The
`|` between them, a **pipe**, passes each tool's output to the next.

Two of the counts are not about listening. `category` is the header. And the 2 with nothing after it means two lines
with no category: line 12, which is completely blank, and line 19, a row with its category missing. Two more problems
hide in the minutes, where this count cannot see them: line 28 says `unknown`, and line 40 has nothing after its last
comma. Open `listening.csv` in the editor and find those four lines.

So: 51 lines, minus the header, the blank line and 3 bad rows, leaves 46 good rows. Remember that number. When your
report is ready, it should count the same.
:::

:::step{type=concept title="A plan before code"}
This is the biggest function in the course, and that is exactly when to stop and plan, in plain words, before any
code:

1. Read every line of the file (chapter 17), keeping each line's **number**.
2. Skip the header and blank lines. Split each other line into date, category and minutes.
3. A row is **bad** when its category is empty, or when its minutes are not a number. No text at all is not a number
   either (chapter 14). Note the line number of each bad row.
4. From the good rows: the total (chapter 11's `reduce`), the count, the average (0 when there are none), and the
   total per category (chapter 10's counting pattern). Round each result to two decimals. Chapter 3 rounded to one
   decimal by multiplying and dividing by 10; for two decimals, use 100.

Every step comes from a chapter you have done. The only new trick is the line numbers.

:::picture{name="funnel" concept="A plan before code"}
Three numbers pour in, and one total comes out.
:::
:::

:::step{type=example title="Worked example: rows with their line numbers"}
```js
const lines = fs.readFileSync("listening.csv", "utf8").split("\n");
lines.forEach((line, i) => {
  if (i === 0 || line.trim() === "") {
    return;
  }
  console.log(i + 1, line);
});
```

`forEach` is an array method like chapter 11's: it calls your function once for each item. It builds no new list, so it
fits when you only want to **do** something with each item. It hands your function the item **and its index**.

The index counts blank lines too, so `i + 1` always matches the line number someone sees in an editor. On our file, the
lines around the blank one print as `11 2026-11-06,radio,20` and then `13 2026-11-07,songs,74.9` (we ran it): there is
no 12, and nothing after it is counted wrong. `return` inside the function ends the work for this one line, and
`forEach` goes on with the next, like `continue` in a loop. A `for` loop with `i` does the same job; use the one you
like better.

:::trace{title="four lines of a file"}
| i | line | prints | note |
|---|---|---|---|
| 0 | date,category,minutes | (nothing) | The header is line 1, not data. |
| 1 | 2026-11-02,songs,42.5 | 2 2026-11-02,songs,42.5 | Index 1 is line 2. |
| 2 | (blank) | (nothing) | Blank: skipped, but it still uses a number. |
| 3 | 2026-11-03,,18 | 4 2026-11-03,,18 | So this row is line 4, as an editor shows it. |
:::
:::

:::step{type=predict title="Guess first"}
:::question
Which of these rows are **bad lines** for the report?

```text
date,category,minutes
2026-11-02,songs,42.5
2026-11-03,,18
2026-11-03,podcasts,unknown
2026-11-04,radio,25
```
:::
- [ ] Only line 4
- [x] Lines 3 and 4
- [ ] Lines 1, 3 and 4
:::explain
Line 3 has no category and line 4 has no number, so neither can go in the report. The header is not data, so it is
never a bad line. Reporting **which** lines were skipped lets someone fix the file, instead of wondering why the totals
look low.
:::
:::

:::step{type=task task=read_totals title="Your turn: minutes per category"}
Open `report.js` and make `readTotals(path)` give back an object with the minutes of each category, rounded to two
decimals. Skip the header, blank lines, rows with no category, and rows whose minutes are missing or not a number.

On `listening.csv`, `readTotals("listening.csv").songs` is `1285.1`. The file's own run only prints the report, so ask
for the totals directly:

```bash run
cd /workspace/18-capstone && node -e 'console.log(require("./report.js").readTotals("listening.csv"))'
```

Before you start it prints `{}`. A finished `readTotals` prints (we ran one):

```text
{ songs: 1285.1, podcasts: 378.3, radio: 180.5, audiobooks: 241 }
```

Your categories may stand in another order; that is just as right. `node -e` runs the JavaScript written after it,
without a file.

If the podcasts come out as `378.30000000000007` and the audiobooks as `240.99999999999997`, your adding is fine. That
is chapter 3's `0.1 + 0.2` again, and only the rounding is missing. Then press **Check**.
:::

:::step{type=task task=monthly_report title="Your turn: the monthly report"}
In `report.js`, make `monthlyReport(path)` give back an object with these five properties, in any order:

| Property | Value |
|---|---|
| `total` | the minutes of all good rows together, rounded to 2 decimals |
| `count` | how many good rows |
| `average` | total divided by count, rounded to 2 decimals, or `0` when there are no good rows |
| `perCategory` | the minutes per category, rounded to 2 decimals |
| `badLines` | the line numbers of rows with no category, or with minutes that are missing or not a number; blank lines are skipped, not reported |

For the five lines in "Guess first", it gives a total of `67.5`, a count of `2`, an average of `33.75` and bad lines
`[3, 4]`. On the whole month:

```bash run
cd /workspace/18-capstone && node report.js
```

```text
total 2084.9, 46 rows, average 45.32
  songs: 1285.1
  podcasts: 378.3
  radio: 180.5
  audiobooks: 241
bad lines [19,28,40]
```

There are the 46 good rows you counted, and the three bad lines you found by eye. Before you start it prints
`total 0, 0 rows, average 0` and `bad lines []`. The last lines of the file, already written, do the printing:
`Object.entries` (chapter 10's Go deeper) turns `perCategory` into pairs, a name and its minutes, one pair for each lap
of the loop. Then press **Check**.

The usual slips, each one tried on this file and against the real check:

- Testing the minutes with `Number.isNaN` alone. Line 40's missing minutes become `Number("")`, which is `0`, so it
  counts as a good row: the report says `47 rows, average 44.36` and `bad lines [19,28]`. Chapter 14's trap, in real
  data. The check has a small file with exactly this row.
- Removing the blank lines first (with `filter`) and numbering what is left. Every line after the blank one comes out
  one too small, `bad lines [18,27,39]`, and the check tells you that the blank line has a number too.
- Dividing without looking at the count. In a month with no good rows, `0 / 0` makes the average `NaN`.
:::

:::step{type=predict title="Quick check (1 of 3)"}
:::question
`lines.forEach((line, i) => ...)`: a blank line sits at index 2. What line number is the row at index 3?
:::
- [ ] 2
- [ ] 3
- [x] 4
:::explain
The line number is always the index plus 1, and blank lines still take a place in the list.
:::
:::

:::step{type=predict title="Quick check (2 of 3)"}
:::question
There are no good rows at all. What should the average be?
:::
- [x] `0`
- [ ] `NaN`
- [ ] It should throw an error
:::explain
`0 / 0` is `NaN`, which would spoil anything it touches (chapter 14). And a month without listening is not a mistake, so
there is no reason to throw an error. Check the count first.
:::
:::

:::step{type=predict title="Quick check (3 of 3)"}
:::question
What is the safest first step with a file you have never seen?
:::
- [ ] Write the whole report, then see what comes out
- [ ] Open it and delete the broken lines by hand
- [x] Look at it: count its lines and its values
:::explain
A minute with `wc` and `uniq -c` shows the shape and the mess, so your code handles both from the start. Broken lines
deleted by hand are gone without a trace, and next month's file has new ones.
:::
:::

:::step{type=deep-dive title="Go deeper: another file, and where JavaScript goes from here"}
**The same report for another file.** Nothing in your two functions knows about music. Each row needs a date, a
category and a number, whatever they are about. `expenses.csv`, in the same folder, is a month of a small company's
spending, in rupees. `report.js` takes the name of a file as its first word (chapter 17's `process.argv`), so try it:

```bash run
cd /workspace/18-capstone && node report.js expenses.csv
```

```text
total 30086, 41 rows, average 733.8
  rent: 18000
  fun: 3250
  travel: 930.5
  food: 2262.5
  bills: 1548
  shopping: 4095
bad lines [16,24,32]
```

A new file, a new subject, new broken lines, and not one line of code changed. That is what a good function gives you.

**Three more jobs, if you want practice.** Nothing checks them, and you know everything they need:

- Print the category with the most minutes first (chapter 11's `sort`, on the list that `Object.entries` gives).
- `node report.js missing.csv` ends in a long stack trace. Give it chapter 17's friendly message and exit code.
- Put the five lines of "Guess first" into a small file and write `report.test.js` for it (chapter 18). To compare what
  two arrays hold, use `assert.deepEqual(report.badLines, [3, 4])`: `assert.equal` would compare their addresses
  (chapter 12), and fail.

**What comes next.** You now know the JavaScript that real code is made of. The natural next steps:

- **Servers.** LabBox's course **Express, a real API** builds Hivelog, the web API of a beekeepers' cooperative, with
  Node: routes that answer with JSON, made of the functions and objects you know.
- **The browser.** The DOM lets JavaScript change a web page: `document.querySelector("button").addEventListener(...)`.
  Frameworks like React build on exactly the functions, objects and arrays you know.
- **TypeScript.** JavaScript with types that are checked before the program runs. It would have marked the call
  behind chapter 2's `NaN min`, `describe("Neon Lanes")` with no seconds, while you were still typing. Many large
  JavaScript projects use it today.

And it all started with ten days of work at Netscape in 1995.
:::

:::step{type=recap title="Course complete"}
You can now:

- Size up a data file before coding, and plan a big function in plain words first.
- Keep line numbers while reading a file, and report broken rows instead of hiding them.
- Combine files, loops, objects, array methods and error handling into one real program.
- Write JavaScript from your first `console.log` to modules, async code, command-line tools and tests.

:::photo{src="/lesson-images/javascript/js-18-sketch.webp" alt="Sketchnote: Capstone, the monthly report. Look at the data first, plan in plain words, then build: read, check, keep the good rows, report the bad lines. Flow: size up the file, read lines with their numbers, sort good rows from bad, total, count and average, report the bad lines. Remember: the line number is the index plus 1, blank lines count; an empty amount is bad, though Number of empty text is 0; no good rows means the average is 0, not NaN; report broken rows instead of hiding them." ai="true"}
One page of notes for this chapter.
:::

That is JavaScript from zero, all nineteen chapters. Mixtape started as two `console.log` lines. It ends as programs
that read real files, say clearly what is wrong with them, and come with tests of their own. Well done.
:::

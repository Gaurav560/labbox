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
cd /workspace/19-capstone && wc -l listening.csv && cut -d, -f2 listening.csv | sort | uniq -c | sort -rn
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
cd /workspace/19-capstone && node -e 'console.log(require("./report.js").readTotals("listening.csv"))'
```

Before you start it prints `{}`. A finished `readTotals` prints (we ran one):

```text
{ songs: 1285.1, podcasts: 378.3, radio: 180.5, audiobooks: 241 }
```

Your categories may stand in another order; that is just as right. `node -e` runs the JavaScript written after it,
without a file.

If the podcasts come out as `378.30000000000007` and the audiobooks as `240.99999999999997`, your adding is fine. That
is chapter 3's `0.1 + 0.2` again, and only the rounding is missing. Then press **Check**.

The check uses small files of its own, and in some of them a battery died in the middle of a line. One line says only
`2026-03-02,radio`, without its last comma, and one has nothing but the date. One says `20 min`, which is not a number,
although it starts with one. All of these are rows to skip. And one file ends right behind its last row, with no new line
after it: that row is good.
:::

:::step{type=task task=monthly_report title="Your turn: the monthly report"}
In `report.js`, make `monthlyReport(path)` give back an object with these five properties, in any order:

| Property | Value |
|---|---|
| `total` | the minutes of all good rows together, rounded to 2 decimals |
| `count` | how many good rows |
| `average` | total divided by count, rounded to 2 decimals, or `0` when there are no good rows |
| `perCategory` | the minutes per category, rounded to 2 decimals |
| `badLines` | the line numbers of rows with no category, or with minutes that are missing or not a number, each number once; blank lines are skipped, not reported |

For the five lines in "Guess first", it gives a total of `67.5`, a count of `2`, an average of `33.75` and bad lines
`[3, 4]`. On the whole month:

```bash run
cd /workspace/19-capstone && node report.js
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
`Object.entries` (chapter 10) turns `perCategory` into pairs, a name and its minutes, one pair for each lap
of the loop. Then press **Check**.

The usual slips, each one tried on this file and against the real check:

- Testing the minutes with `Number.isNaN` alone. Line 40's missing minutes become `Number("")`, which is `0`, so it
  counts as a good row: the report says `47 rows, average 44.36` and `bad lines [19,28]`. Chapter 14's trap, in real
  data. The check has a small file with exactly this row.
- Removing the blank lines first (with `filter`) and numbering what is left. Every line after the blank one comes out
  one too small, `bad lines [18,27,39]`, and the check tells you that the blank line has a number too.
- Dividing without looking at the count. In a month with no good rows, `0 / 0` makes the average `NaN`.
:::

:::step{type=concept title="The date column: real dates" file="19-capstone/days.js" line="4-23"}
Your report is finished, and it never looked at the first column. For JavaScript, `"2026-11-01"` is text, ten
characters. Text cannot tell you that this day was a Sunday, or how far it is from another day. A **Date** can. Open
`days.js`, which starts like this:

```js
const first = new Date("2026-11-01");
const last = new Date("2026-11-30");
const oneDay = 24 * 60 * 60 * 1000;
console.log(first);
console.log((last - first) / oneDay, "days from the first to the last");
```

```bash run
cd /workspace/19-capstone && node days.js
```

```text
2026-11-01T00:00:00.000Z
29 days from the first to the last
Sunday, 1 November 2026
{
  Sunday: 10,
  Monday: 8,
  Tuesday: 5,
  Wednesday: 7,
  Thursday: 5,
  Friday: 6,
  Saturday: 8
}
```

1. **From text to a date.** `new Date("2026-11-01")` reads it. Always write year, month, day, in this order and with
   these dashes. With nothing in the brackets, `new Date()` is this very moment.
2. **The difference.** Inside, a Date is one number: the milliseconds since the start of 1970 (chapter 13). So you can
   subtract two dates. The result is in milliseconds too, 2505600000 here, and dividing by the milliseconds of one day
   gives the 29.
3. **For people.** `Intl.DateTimeFormat` writes a date the way your readers know it. `"en-IN"` stands for English in
   India. `"en-US"` writes the same day as `Sunday, November 1, 2026`, and `"de-DE"` as `Sonntag, 1. November 2026`.
4. **A new question.** The same tool can give only the weekday. The end of the file counts the lines for each one, with
   chapter 10's pattern. Sunday has the most, 10, and no line of the file says "Sunday". The dates know it. Look twice
   before you call Sunday the winner, though: November 2026 had five Sundays and only four Saturdays, so on both days
   it is two lines a day.

**The trap: which day, and where?** `new Date("2026-11-01")` means midnight in **UTC**, the world's reference time. At
that moment it is half past five in the morning in India, and in New York it is still the evening of 31 October. This
command lets Node believe that the computer stands in New York. `getDate()` asks for the day of the month:

```bash run
TZ=America/New_York node -e 'console.log(new Date("2026-11-01").getDate())'
```

```text
31
```

With `TZ=Asia/Kolkata`, India's time, the same line prints `1`. You would never see this bug at home, and a listener
in New York would see it every day. For a day without a time, stay with UTC all the way, as `days.js` does:
`timeZone: "UTC"` when you write it, and `getUTCDate()` instead of `getDate()`.

**With a time.** Write it behind a `T`: `new Date("2026-11-01T18:30")` is half past six in the evening, on the clock of
the place where the program runs. (Only a date alone means UTC. That is an old mistake in the language, kept because
too many web pages rely on it.) `getHours()` gives you the `18`, and `Intl.DateTimeFormat` with
`{ dateStyle: "medium", timeStyle: "short" }` writes both parts: `1 Nov 2026, 6:30 pm`.

Two more surprises, both tried in the lab. Months count from 0, so `first.getUTCMonth()` is `10` in November. And a
wrong date gives no error: `new Date("nope")` is `Invalid Date`, and `new Date("2026-02-30")` quietly becomes 2 March.

**The new way.** Because of such traps, JavaScript got a second tool for dates, `Temporal`. Node has it since version
26, and in December 2026 the newest version of every big browser has it too. `Temporal.PlainDate.from("2026-11-01")`
is a day, without a time and without a place, and `"2026-02-30"` is refused with a `RangeError`. Most code you read
will still use `Date` for years.
:::

:::step{type=try title="On your own: the longest streak" file="19-capstone/listening.csv" line="2-19"}
The first reports are out, and Mixtape's listeners have a new wish: a **streak**. How many days in a row did I listen, at my
best? A day counts when it has 30 minutes or more. The report cannot tell them, because it never looks at the dates. So Mixtape
needs one more program:

```bash
cd /workspace/19-capstone && node streak.js listening.csv
```

```text
9 days in a row, from 1 Nov 2026 to 9 Nov 2026
```

This time there is no Check and no TODO. The new file, `19-capstone/streak.js`, is yours from its first line. Where it gets the
rows, which functions it has and how it writes the dates is for you to decide. Only the answers are fixed:

| Situation | The answer |
|---|---|
| several lines for one day | their minutes belong together. Exactly 30 is enough, even as 5.1 + 11.2 + 13.7 |
| a broken line | it does not count, just as in your report |
| lines that are not in order | the same answer as for lines in order |
| 30 November, then 1 December | these are days in a row |
| two streaks of the same length | the first of them |
| no day with 30 minutes | `No streak yet`, and no error |

This makes an empty month, and a small file with three of these cases in it. (Everything before the word `END` goes into the
file.)

```bash run
cd /workspace/19-capstone && head -1 listening.csv > empty.csv && cat > small.csv <<'END'
date,category,minutes
2026-12-02,songs,40
2026-11-30,songs,20
2026-12-01,podcasts,5.1
2026-12-01,songs,11.2
2026-12-01,radio,13.7
2026-11-30,radio,15
2026-12-05,songs,90
END
```

```bash
node streak.js small.csv; node streak.js empty.csv
```

```text
3 days in a row, from 30 Nov 2026 to 2 Dec 2026
No streak yet
```

Do you get another number for November? Then the number tells you what is still missing:

| Your number | Look here |
|---|---|
| 30 | every day counts, the short ones too |
| 11 | line 19 counts, although it has no category |
| 8 | you count the steps from one day to the next. Nine days have only eight steps between them |
| 7 | each line stands alone, but the minutes of one day belong together |
| 1 | two Dates are compared with `===`. Each one is an object of its own, like the arrays in chapter 12, so they are never equal |

Chapters 3, 8, 10, 11 and 17 hold pieces that fit, and `days.js` has the dates. If you change `report.js` on the way, press
**Check** at the end: the report must still be right. And if you like, turn `small.csv` into a test (chapter 18). Take as long
as you want, tomorrow as well.

One way to do it is further down, in "Go deeper: another file, and where JavaScript goes from here".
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

:::step{type=concept title="JavaScript on your own computer"}
In this course everything was installed for you. At home you do it once, and then the computer is yours to program.
**All commands in this step are for your own computer, not for the lab.** There are four things to set up.

**1. Node.** On the page `nodejs.org/en/download`, take the version marked **LTS** ("long-term support"). It gets
repairs for two and a half years. In December 2026 that is Node 26, the one you used here.

| Your computer | What to do |
|---|---|
| Windows | Download the installer, a file that ends in `.msi`, and run it. |
| macOS | Download the installer, a file that ends in `.pkg`, and run it. |
| Linux, and macOS too if you like | Use `nvm`, with the two lines below. It installs Node, and can switch between versions. |

```bash
curl -o- https://raw.githubusercontent.com/nvm-sh/nvm/v0.42.0/install.sh | bash
nvm install 26
```

Open a new terminal after the first of these two lines, so that it knows `nvm`. Whichever way you took, two questions
show that it worked. Each one prints a version number:

```bash
node --version
npm --version
```

On Windows, the terminal may refuse `npm` with the words "running scripts is disabled on this system". Then type
`npm.cmd` instead of `npm`, and `npx.cmd` instead of `npx`, also in the commands below.

**2. An editor.** Visual Studio Code is free: `code.visualstudio.com/Download`. Make a folder for your code, open it
with **File > Open Folder**, and open a terminal inside the editor with **View > Terminal**. Then everything works as
it did here: you write `hello.js` and run `node hello.js`. Paths that start with `/workspace` belong to the lab; at
home, the terminal is in your own folder already. To take a file of this course home, copy its text into a file with
the same name.

**3. A formatter.** It puts spaces, line breaks and semicolons in order, so you never have to think about them.
**Prettier** is a well-known one. In the folder of your project:

```bash
npm init -y
npm install --save-dev --save-exact prettier
npx prettier . --write
```

`--save-dev` notes in `package.json` that this is a tool for the people who write the program, not a part of the
program itself. `npx` starts a tool that npm has installed in this folder. We gave it this file:

```js
const songs=["Monsoon Drive",  "Neon Lanes"]
let total = 0
for(const song of songs){
console.log( song )
  }
```

and got this one back:

```js
const songs = ["Monsoon Drive", "Neon Lanes"];
let total = 0;
for (const song of songs) {
  console.log(song);
}
```

**4. A linter.** It reads your code without running it, and points at likely mistakes. The best-known one is **ESLint**:

```bash
npm init @eslint/config@latest
npx eslint .
```

The first command asks some questions. For files like the ones in this course, the answers are: JavaScript, "To check
syntax and find problems", CommonJS, "None of these" for the framework, no TypeScript, and Node instead of Browser
(the space bar ticks and unticks a box). Let it install what it needs, with npm. Then we changed `console.log(song)`
in the file above to `console.log(title)`, and ESLint said:

```text
  2:5   error  'total' is assigned a value but never used  no-unused-vars
  3:12  error  'song' is assigned a value but never used   no-unused-vars
  4:15  error  'title' is not defined                      no-undef
```

Line 4, column 15: a wrong name, like the ones you hunted in chapter 6. This time it was found before the program ran
once. Both tools can work while you type: in VS Code, install the extensions **Prettier - Code formatter** and
**ESLint**.
:::

:::step{type=deep-dive title="Go deeper: another file, and where JavaScript goes from here"}
**One way to write `streak.js`.** Look here after your own try. Yours may look different and be just as good.

```js
// The longest streak: node streak.js listening.csv
const { readRows } = require("./report.js");

const ENOUGH = 30; // minutes a day
const ONE_DAY = 24 * 60 * 60 * 1000; // in milliseconds

// The days that count, the earliest first: ["2026-11-01", "2026-11-02", ...]
function goodDays(rows) {
  const minutes = {};
  for (const row of rows.filter((r) => r.good)) {
    minutes[row.date] = (minutes[row.date] ?? 0) + row.minutes;
  }
  return Object.keys(minutes)
    .filter((day) => Math.round(minutes[day] * 100) / 100 >= ENOUGH)
    .sort();
}

// The longest row of days: { length, first, last }
function longestStreak(rows) {
  let best = { length: 0 };
  let current = { length: 0 };
  for (const day of goodDays(rows)) {
    if (current.length > 0 && new Date(day) - new Date(current.last) === ONE_DAY) {
      current = { ...current, length: current.length + 1, last: day };
    } else {
      current = { length: 1, first: day, last: day };
    }
    if (current.length > best.length) {
      best = current;
    }
  }
  return best;
}

if (require.main === module) {
  const { length, first, last } = longestStreak(readRows(process.argv[2] ?? "listening.csv"));
  if (length === 0) {
    console.log("No streak yet");
  } else {
    const forPeople = new Intl.DateTimeFormat("en-IN", { dateStyle: "medium", timeZone: "UTC" });
    const show = (day) => forPeople.format(new Date(day));
    console.log(`${length} ${length === 1 ? "day" : "days"} in a row, from ${show(first)} to ${show(last)}`);
  }
}

module.exports = { longestStreak };
```

- **The rows come from `report.js`.** Ours has a function `readRows(path)`, which gives back one object for every row:
  `{ lineNumber, date, category, minutes, good }`. Both tasks use it, and for the streak we only added its name to
  `module.exports`. So a single place decides what a broken line is, and the report and the streak can never disagree. If yours
  reads the file in the middle of `monthlyReport`, give that part a function of its own first, and let **Check** tell you whether
  the report is still right.
- **First the days, then the streak.** `goodDays` makes a short list of days, in order. After that, `longestStreak` only has to
  ask whether a day follows the one before it.
- **Texts are sorted, Dates are subtracted.** `sort()` compares texts (chapter 8), and here that is right, because every date has
  the same length and begins with the year. For the distance between two days it takes real Dates.
- **The rounding saves a day.** 5.1 + 11.2 + 13.7 is `29.999999999999996` in JavaScript (chapter 3). Without `Math.round`, the
  listener loses 1 December, and `small.csv` gives `1 day in a row`.
- **`longestStreak` prints nothing.** So a test can ask it: `assert.equal(longestStreak(readRows("small.csv")).length, 3)`.

Now look at 10 November once more. The listener had 29.6 minutes on that day, and line 19, the broken one, belongs to it. With its
30 minutes the streak would be 11 days long. That is why a good report names its broken lines: somebody may want to repair them.

**The same report for another file.** Nothing in your two functions knows about music. Each row needs a date, a
category and a number, whatever they are about. `expenses.csv`, in the same folder, is a month of a small company's
spending, in rupees. `report.js` takes the name of a file as its first word (chapter 17's `process.argv`), so try it:

```bash run
cd /workspace/19-capstone && node report.js expenses.csv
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

**Three more jobs, if you want practice.** You know everything they need:

- Print the category with the most minutes first (chapter 11's `sort`, on the list that `Object.entries` gives).
- `node report.js missing.csv` ends in a long stack trace. Give it chapter 17's friendly message and exit code.
- Put the five lines of "Guess first" into a small file and write `report.test.js` for it (chapter 18). To compare what two
  arrays hold, use `assert.deepEqual(report.badLines, [3, 4])`.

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
- Read a text like `2026-11-01` as a real date, count days, and write a date the way people know it.
- Set up Node, an editor, a formatter and a linter on your own computer.
- Write JavaScript from your first `console.log` to modules, async code, command-line tools and tests.

:::photo{src="/lesson-images/javascript/js-18-sketch.webp" alt="Sketchnote: Capstone, the monthly report. Look at the data first, plan in plain words, then build: read, check, keep the good rows, report the bad lines. Flow: size up the file, read lines with their numbers, sort good rows from bad, total, count and average, report the bad lines. Remember: the line number is the index plus 1, blank lines count; an empty amount is bad, though Number of empty text is 0; no good rows means the average is 0, not NaN; report broken rows instead of hiding them." ai="true"}
One page of notes for this chapter.
:::

That is JavaScript from zero, all nineteen chapters. Mixtape started as two `console.log` lines. It ends as programs
that read real files, say clearly what is wrong with them, and come with tests of their own. Well done.
:::

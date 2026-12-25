:::step{type=story title="Can you build a real report from a messy month?"}
Nineteen chapters ago, Pocket said its first words. Since then it has learned to count, decide, loop, clean text,
remember things in files, survive bad data and run from the command line. Now it gets its final job, the one every
money app is really for: **the monthly report**. How much did you spend? On what? What was the biggest thing? And
which lines of the file were too broken to trust?

This chapter works like a real job. First you fix code a colleague left behind. Then you build a feature from a
written **contract**. You read a small finished report, you make a plan, and from there nobody tells you which line comes
next: you have everything you need.

:::mission
Fix the inherited `over_budget`, then write `monthly_report`, which turns a real, messy CSV file into a complete
report.
:::
:::

:::step{type=try title="Code someone else left behind" file="20-capstone/budget.py" line="1-11"}
Open `budget.py`. A colleague wrote `over_budget` before leaving the team. It should give back the **sorted** list
of categories whose spending is **above** their budget. Its tests are failing.

(In its first line, `totals: dict`, `budgets: dict` and `-> list` are type hints, and the line in three quotes is a
docstring: notes for whoever reads the code, from chapter 13. Python does not check them.)

Try it:

```bash run
cd /workspace/20-capstone && python3 -c "from budget import over_budget; print(over_budget({'food': 500}, {'food': 400, 'travel': 100}))"
```

```text
Traceback (most recent call last):
  File "<string>", line 1, in <module>
  File "/workspace/20-capstone/budget.py", line 9, in over_budget
    if totals[category] >= budgets[category]:
       ~~~~~~^^^^^^^^^^
KeyError: 'travel'
```

A crash: there is a budget for travel, but no travel spending yet. And when every category does have spending:

```bash run
cd /workspace/20-capstone && python3 -c "from budget import over_budget; print(over_budget({'food': 500, 'travel': 50}, {'food': 400, 'travel': 100}))"
```

```text
None
```

`None` instead of `['food']`. Reading code you did not write, finding *all* its bugs (not just the first one),
and fixing them without breaking what works: that is a big part of a developer's real job. You have every tool:
tracebacks (chapter 6), dictionaries and `get` (chapter 9), boundaries (chapters 4 and 18), and `sort` versus
`sorted` (chapter 8).
:::

:::step{type=task task=fix_budget title="Your turn: fix the inherited code"}
Fix `over_budget(totals, budgets)` in `budget.py`. There are **three** bugs. When it is right:

- `over_budget({"food": 500, "travel": 50}, {"food": 400, "travel": 100})` gives `["food"]`.
- A category with a budget but no spending is simply not over: no crash.
- Spending **exactly** the budget is not over: `over_budget({"food": 400}, {"food": 400})` gives `[]`.
- A category without a budget cannot be over one: `over_budget({"food": 500, "rent": 900}, {"food": 400})` gives
  `["food"]`.
- The result is always a sorted list.

You have seen two of the bugs at work. The third one hides: neither of the two commands shows it. To find it, hold
each of the five sentences above against the code and ask "is this true here?". (For the fourth one it is: the loop goes
through `budgets`, so a category without a budget never comes up. Keep it that way.)

Fix one bug at a time, and run this after each one. It makes the two calls from the last step again:

```bash run
cd /workspace/20-capstone && python3 -c "from budget import over_budget; print(over_budget({'food': 500}, {'food': 400, 'travel': 100})); print(over_budget({'food': 500, 'travel': 50}, {'food': 400, 'travel': 100}))"
```

When both calls are right, it prints:

```text
['food']
['food']
```

For the other sentences, change the numbers and the names in the command and run it again. Then press **Check**. If
something is still wrong, the message shows the call it tried, what came back and what should have come back.
:::

:::step{type=concept title="The contract for monthly_report"}
Real features start with a description of what they must do: a **contract**. Here is Pocket's. `monthly_report(path)`
reads a CSV file with the columns `date,category,amount` and gives back a dictionary with exactly these keys:

| Key | Holds | For the small file below |
|---|---|---|
| `total` | the sum of the good amounts, rounded to 2 | `18120.0` |
| `count` | how many good rows | `2` |
| `average` | total / count, rounded to 2; `0.0` if there are none | `9060.0` |
| `biggest` | `{"category": ..., "amount": ...}` of the largest, or `None` | `{"category": "rent", "amount": 18000.0}` |
| `per_category` | `{category: total}`, each rounded to 2 | `{"food": 120.0, "rent": 18000.0}` |
| `bad_lines` | the **file line numbers** of rows skipped | `[3, 4]` |

A row is **bad** when its category is empty, or its amount is missing or not a number. Only spaces count as empty too,
and a row cut short after the date has neither value, so it is bad as well. A negative amount is not bad: it is a refund
(chapter 5), and it counts like any other number. An amount of 0 is a number too. Bad rows are skipped and their line numbers remembered, so a person can
go and fix the file. Line numbers count the header as line 1, and blank lines count too,
exactly like the line numbers in your editor.

The rounding is there for chapter 3's tiny leftovers: 0.1 and 0.2 in one category must give `0.3`, and not
`0.30000000000000004`. Round once, at the very end. An amount may have more than two decimals, and a sum that is rounded
after every step moves away from the right one: 1.114 and 2.224 are 3.338 together, so the category gets `3.34`. Round
after each of them, and it is `3.33`.

The small file has five lines. It is in this chapter's folder, as `five.csv`:

```text
date,category,amount
2026-03-02,food,120
2026-03-03,,45
2026-03-03,travel,abc
2026-03-04,rent,18000
```
:::

:::step{type=predict title="Guess first"}
:::question
In that five-line file, which lines are bad?
:::
- [ ] `[2, 3]`
- [ ] `[3]`
- [x] `[3, 4]`
:::explain
Line 1 is the header. Line 3 has an empty category; line 4 has the amount `abc`. Lines 2 and 5 are good: food 120
and rent 18000, so the total is 18120.0 from 2 rows.
:::
:::

:::step{type=example title="Worked example: a smaller report, in two parts" file="20-capstone/walks.py" line="5-27"}
Before you build the big one, read a small one that is finished. Somebody writes down their steps every day, in
`walks.csv`, and not every line is right:

```text
day,steps
Mon,4200
Tue,lots

Wed,8100
Thu,
Fri,5000
```

`walks.py` makes a report of it. Run it, then open it in the editor and read along:

```bash run
cd /workspace/20-capstone && python3 walks.py
```

```text
{'days': 3, 'best': ('Wed', 8100), 'bad_lines': [3, 6]}
```

1. **It has two parts.** `read_walks` only reads the file, and separates the good rows from the bad ones. `walk_report`
   only sums up, and never sees the mess. Each part is small enough to understand, and to try on its own.
2. **Good rows are kept in a clean shape**, as pairs like `('Mon', 4200)`. After that, the second part needs no more
   than `len` and `max`.
3. **`reader.line_num` is new.** It is the number of the line the reader has just finished. Line 4 is blank:
   `DictReader` skips it without a word, but `line_num` counts it. So Thursday is reported as line 6, and in your
   editor it is line 6.
4. **`continue` jumps straight to the next row** (chapter 5). We took it out to see what happens: Tuesday
   was kept too, with Monday's 4200 steps, because `steps` still held the number of the row before.
5. **The empty case comes before `max`.** `best` starts as `None` and changes only if there is at least one good row.

Pocket's report has the same two parts. In its rows two things can be wrong instead of one, and it has more to say at
the end.
:::

:::step{type=example title="Worked example: plan before you type"}
A feature this size is easier when you plan it in plain words first, and then turn each line into code. Start with the
parts, and with what each one hands to the next:

| Part | It gets | It gives back |
|---|---|---|
| read the file | the path | the good rows as `(category, amount)` pairs, and the line numbers of the bad ones |
| sum up | those pairs | the total, the count, the average, the biggest and the total of each category |
| `monthly_report` | the path | one dictionary, with everything the other two found |

Now the steps, almost all of them things you have done before:

1. Open the file with `with open(path, newline="")` and `csv.DictReader` (chapter 15). Keep the reader in a variable,
   because you need its `line_num`.
2. For each row, clean the category with `.strip()` (chapter 7). There is a trap here. In a row cut short after the
   date, the category is not an empty text but `None`, and `None.strip()` stops with `AttributeError: 'NoneType' object
   has no attribute 'strip'`. `(row["category"] or "").strip()` is safe: `or` gives you what stands on its left, unless
   that is `None` or empty. Then it gives you what stands on its right, here an empty text.
3. Turn the amount into a number with `float`, inside a `try` (chapter 14).
4. No category, or no number? Then the row is bad: remember its line number and `continue`.
5. Otherwise, keep `(category, amount)` in the list of good rows.
6. After the loop, sum up: the total with `sum`, the count with `len`, the biggest with `max` and a `key` (chapter 11),
   the total of each category with the adding-up pattern from chapter 9.
7. Round last, not on the way (chapter 3). Then build the dictionary. A file without good rows gives zeros, `None` and
   empty collections (chapter 10's empty cases).

One long function or three short ones? The check only calls `monthly_report`, so both are fine. Short ones make a
mistake easier to find, because you can try each part alone (chapter 2's advice).
:::

:::step{type=task task=monthly_report title="Your turn: the monthly report"}
Write `monthly_report(path)` in `report.py`, following the contract above exactly. Do not write it all at once.

**First the reading.** When the loop over the file is written, put one try-out line after it: `print(good, bad_lines)`, with
the names that you chose. Then run the function on the small file, where you know every answer:

```bash run
cd /workspace/20-capstone && python3 -c "from report import monthly_report; print(monthly_report('five.csv'))"
```

With only the reading done, we get `[('food', 120.0), ('rent', 18000.0)] [3, 4]`, and then `None`, because nothing is given
back yet. Is it the same for you? Then take the line `print(good, bad_lines)` out again: it has done its job.

**Then the summing up.** The same command now prints the whole report:

```text
{'total': 18120.0, 'count': 2, 'average': 9060.0, 'biggest': {'category': 'rent', 'amount': 18000.0}, 'per_category': {'food': 120.0, 'rent': 18000.0}, 'bad_lines': [3, 4]}
```

(The order of the keys does not matter.) Then on a real month:

```bash run
cd /workspace/20-capstone && python3 -c "from report import monthly_report; r = monthly_report('expenses.csv'); print(r['count'], r['total'], r['average'], r['bad_lines'])"
```

```text
41 30086.0 733.8 [16, 24, 32]
```

41 good rows out of 44: line 16 has no amount, line 24 says `abc`, and line 32 has no category (the row that showed up
as `''` in chapters 15 and 19; the contract now calls it bad). The check also tries a file with a blank line in the
middle (line numbers must still match the file), a file with only the header, amounts that need rounding, amounts with
three decimals, a category of only spaces, a row cut short after the date, an amount of 0, and a file with nothing but
refunds. The biggest of -50 and -20 is -20.

The usual slip, and it is a sneaky one: counting lines yourself with `enumerate(reader, start=2)` (chapter 11). It
looks right, but `expenses.csv` has a blank line (line 9), which `DictReader` skips without telling you, so every count
after it is one too small. We tried it: `[15, 23, 31]` instead of `[16, 24, 32]`. `reader.line_num` counts the lines the
file really has. Other slips: forgetting `.strip()` on the category, so a category of only spaces counts as good;
giving back `733.8048780487804` because the average was never rounded; or calling `max` on an empty list for a
header-only file.

Then press **Check**. When both tasks pass, you have finished Python from zero.
:::

:::step{type=try title="Both pieces, working together"}
You repaired `over_budget`, and you wrote `monthly_report`. Look at what the first one wants and what the second one
gives: `over_budget` needs the totals of each category, and that is exactly the report's `per_category`. So they fit
together, although two different people wrote them. Give a few categories a budget:

```bash run
cd /workspace/20-capstone && python3 -c "from report import monthly_report; from budget import over_budget; r = monthly_report('expenses.csv'); print(over_budget(r['per_category'], {'food': 2000, 'travel': 1000, 'fun': 3000, 'gifts': 500}))"
```

```text
['food', 'fun']
```

Food came to 2262.5 and fun to 3250.0, both above their budget. Travel stayed under it. Nobody spent anything on gifts,
and that is no longer a crash.

`monthly_report` knows about files and nothing about budgets. `over_budget` knows about budgets and nothing about
files. Between them travels one plain dictionary, and the contract says what is in it. Large programs are built
exactly like this: many small pieces, each with a clear contract.
:::

:::step{type=try title="On your own: the month on one page" file="20-capstone/report.py" line="5"}
The friends who split the bills with you (chapter 14) ask where all the money went in March. Pocket knows, but it answers with a
dictionary, and they see nothing but brackets. They wish for one page that anybody understands at a glance:

```text
Total: ₹30,086.00 in 41 payments

rent         ₹18,000.00  ████████████████████
shopping      ₹4,095.00  █████
fun           ₹3,250.00  ████
food          ₹2,262.50  ███
bills         ₹1,548.00  ██
travel          ₹930.50  █

Not counted, please repair these lines: 16, 24, 32
```

This time there is no Check and no TODO. You begin with an empty file, `20-capstone/show_report.py`, and what goes into it is for
you to decide. Only the results are fixed:

| Situation | What the page shows |
|---|---|
| several categories | one line for each, the most expensive first. Two with the same total stand from A to Z |
| their bars | 20 blocks for the first one. The others in proportion, to the nearest whole block: half the money, half the bar |
| a total of zero or less, because of refunds | the line has no bar |
| every line of the file is good | the sentence about repairs is not there |
| not one good line | `No payments in this file.` instead of the total |
| the file does not exist | only `File not found: missing.csv`, on the error channel, and exit code 1 |

When it works, this prints the page above:

```bash
cd /workspace/20-capstone && python3 show_report.py expenses.csv
```

For the rare cases, this makes two small files. One has only the header, the other nothing but refunds. (Everything before the
word `END` goes into the file.)

```bash run
cd /workspace/20-capstone && head -1 expenses.csv > empty.csv && cat > refunds.csv <<'END'
date,category,amount
2026-04-02,food,-50
2026-04-05,travel,-20
END
```

```bash
python3 show_report.py empty.csv; python3 show_report.py refunds.csv; python3 show_report.py missing.csv; echo "exit code $?"
```

```text
No payments in this file.
Total: ₹-70.00 in 2 payments

travel          ₹-20.00
food            ₹-50.00
File not found: missing.csv
exit code 1
```

How wide your columns are is a matter of taste. (Copy the block `█` from this page, or take a `#`.)

One warning. You will probably meet `TypeError: can't multiply sequence by non-int of type 'float'`. Your program has asked for
a text 4.55 times, and Python repeats a text only a whole number of times.

Chapters 3, 7, 11, 12 and 19 hold pieces that fit. If you like, write a test for the bars too (chapter 18). It sees only what a
function gives back: which of yours could it ask? Take as long as you want, tomorrow as well. At the end, `> march.txt` behind the
command puts the page into a file for your friends.

One way to do it is further down, in "Go deeper: make Pocket yours, and where to go from here".
:::

:::step{type=try title="Pocket on your own computer"}
Everything you wrote in this course is yours, and none of it needs this website. This step is for **your own computer**, not
for the lab machine. Nothing in it is checked, so take your time.

**1. Install Python.** It is free, and it comes from [python.org/downloads](https://www.python.org/downloads/). On
24 December 2026 the newest version there is 3.15.3. Your lab machine has 3.12, and that is no problem: we ran both programs
of this chapter on 3.15.3 too, and got the same answers.

| Your computer | What to install | How to see that it works, in a terminal |
|---|---|---|
| Windows | the **Python install manager** | `python --version` |
| macOS | the installer for macOS. At the end, double-click **Install Certificates.command** in the folder that opens: web addresses need it | `python3 --version` |
| Linux | usually nothing, because Python is there already | `python3 --version` |

The first time you type `python` on Windows, the install manager fetches the newest Python by itself. And remember the one
difference: what was `python3` in this course is `python` on Windows.

**2. Get an editor.** Visual Studio Code is free, and many Python programmers use it:
[code.visualstudio.com](https://code.visualstudio.com/). Open its Extensions view and install the extension called
**Python**, by Microsoft.

**3. Take Pocket home.** Make a folder `pocket` on your computer and open it in the editor with **File > Open Folder**. Then
bring four files of this chapter over, one after the other: `report.py`, `budget.py`, `five.csv` and `expenses.csv`. Open the
file here, click into it, select everything with **Ctrl+A** and copy it with **Ctrl+C**. Paste it into a new file on your
computer, and save that one under the same name. (On a Mac, the Cmd key takes the place of Ctrl.)

**4. Run it.** Choose **Terminal > New Terminal** in the editor. The terminal opens in your folder, so you need no `cd`. On
Windows, begin the line with `python`:

```bash
python3 -c "from report import monthly_report; print(monthly_report('five.csv'))"
```

Do you see the dictionary with the total of 18120.0? Then Pocket lives on your computer now.

**5. Give the project its own environment** before you install packages for it, just as in chapter 17:

| | macOS and Linux | Windows |
|---|---|---|
| make it | `python3 -m venv .venv` | `python -m venv .venv` |
| switch it on | `source .venv/bin/activate` | `.venv\Scripts\activate` |
| install the test tool | `python -m pip install pytest` | `python -m pip install pytest` |

Two messages are worth knowing. On Ubuntu and Debian Linux, the first line may ask for one more package: install
`python3-venv`, as it says. On Windows, PowerShell may refuse to run the second line. Python's documentation gives the cure,
which you need only once: `Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser`.
:::

:::step{type=predict title="Quick check (1 of 3)"}
:::question
Why remember the line numbers of bad rows instead of just skipping them?
:::
- [ ] `DictReader` needs them to go on after a bad row
- [ ] The total would be wrong without them
- [x] So a person can find and fix those rows in the file
:::explain
Skipping keeps the report working; reporting the line numbers lets someone repair the data. Silently dropping data
is how real reports end up quietly wrong.
:::
:::

:::step{type=predict title="Quick check (2 of 3)"}
:::question
What should the average be for a file with only the header line?
:::
- [x] `0.0`
- [ ] An error
- [ ] `None`
:::explain
The contract says `0.0` when there are no good rows: dividing by a count of zero would crash (chapter 6), so the
empty case is checked first.
:::
:::

:::step{type=predict title="Quick check (3 of 3)"}
:::question
The inherited `over_budget` ended with `return result.sort()`, and it gave back `None`. Why?
:::
- [ ] The list was empty, and an empty list counts as `None`
- [x] `.sort()` changes the list itself and gives back `None`
- [ ] `sort` only works on numbers, not on text
:::explain
`return` hands back what stands after it, and `.sort()` gives back `None` (chapter 8). The function `sorted` gives back
a new, sorted list, so it can stand after `return`.
:::
:::

:::step{type=deep-dive title="Go deeper: make Pocket yours, and where to go from here"}
**One way to write `show_report.py`.** Look here after your own try. Yours may look different and be just as good.

```python
# The month on one page: python3 show_report.py expenses.csv
import argparse
import sys

from report import monthly_report


def format_price(amount):
    return f"₹{amount:,.2f}"


def bar(amount, biggest):
    """20 blocks for the biggest amount, fewer for the others."""
    if amount <= 0:
        return ""
    return "█" * round(20 * amount / biggest)


def page(report):
    """The page as a list of lines."""
    if report["count"] == 0:
        lines = ["No payments in this file."]
    else:
        lines = [f"Total: {format_price(report['total'])} in {report['count']} payments", ""]
        ranking = sorted(report["per_category"].items(), key=lambda pair: (-pair[1], pair[0]))
        biggest = ranking[0][1]
        for category, amount in ranking:
            lines.append(f"{category:<10} {format_price(amount):>12}  {bar(amount, biggest)}")
    if report["bad_lines"]:
        numbers = ", ".join([str(number) for number in report["bad_lines"]])
        lines.append("")
        lines.append(f"Not counted, please repair these lines: {numbers}")
    return lines


def main():
    parser = argparse.ArgumentParser(description="The month on one page")
    parser.add_argument("path", help="the CSV file with the expenses")
    args = parser.parse_args()
    try:
        report = monthly_report(args.path)
    except FileNotFoundError:
        print(f"File not found: {args.path}", file=sys.stderr)
        sys.exit(1)
    for line in page(report):
        print(line)


if __name__ == "__main__":
    main()
```

- **`page` gives back a list of lines, and only `main` prints.** So a test can hand `page` a small dictionary, and count the
  blocks with `lines[2].count("█")`.
- **`page` knows the contract of `monthly_report`, and nothing about files.** `monthly_report` stayed as it was. If your payments
  come from somewhere else one day, the page stays as it is, too.
- **`bar` asks first whether the amount is above zero.** We left that question out to see what happens: in `refunds.csv`, food got
  50 blocks. Minus divided by minus is plus, so the biggest refund drew the longest bar.
- **`format_price` stands here once more**, with its two lines. A copy of chapter 17's `money.py` in this folder and an `import`
  are just as right, and better as soon as a second program wants it.
- **The columns have fixed widths**, 10 and 12. A longer name pushes its own line to the right. `max(len(name) for name in
  report["per_category"])` finds the longest one, and with that number in `width`, `{category:<{width}}` fits every name.

**More ideas for Pocket.** Pick one, keep it small, and run it after every few lines, as you have done all along.

- **Your own month.** Write down what you spend for a week, in a CSV file with the same three columns, and print your page of it.
  Real data finds the mistakes that made-up data does not.
- **Only the top.** Give the page an option `--top 3`, as in chapter 19.
- **A Pocket that remembers.** The `Pocket` of chapter 16 forgets everything when the program ends. Give it a method that saves
  its expenses to a file, and one that reads them back (chapter 15).
- **Less typing.** Copy a few payment messages from your phone into a text file, and let a pattern find the amounts and the dates
  (chapter 17).

**Where people go next.** You can now write real Python programs: read data, clean it, analyse it, test it and run it as a
tool. From here, there are many roads:

- **More Python on LabBox:** the AI courses *Build your own AI agent from scratch*, *RAG and vector databases*,
  *LangChain* and *LangGraph* are written in Python.
- **Data:** `pandas` turns this whole chapter into a few lines (`pd.read_csv("expenses.csv").groupby("category")`)
  and `matplotlib` draws charts of it. You will know your way around: they take in files, lists and dictionaries, and
  give you objects with attributes and methods.
- **Web:** the *FastAPI* course on LabBox turns functions like yours into a web API that other programs can call, one
  chapter at a time.
- **Databases:** when the data outgrows a CSV file, it moves into a database. *SQL from zero* on LabBox teaches you to ask
  one questions, and the *FastAPI* course uses one from Python.
- **Automation:** small scripts that rename files, fill spreadsheets or check websites: the everyday superpower
  that makes Python so loved.

The most important habit is the one you have practised for nineteen chapters: make something small work, check it,
then make it a little better.
:::

:::step{type=recap title="What you can do now"}
You have finished **Python from zero**. You can now:

- Write programs from the very first line, run them, and read every error from the bottom up.
- Work with numbers, text, lists, dictionaries, tuples and sets, and reshape data with sorting and comprehensions.
- Handle real-world mess: exceptions, files, CSV and JSON data, and bad rows reported instead of crashing.
- Organise code into functions, classes and modules; prove it works with tests; and ship it as a command-line tool.
- Read a written contract, plan the parts, and build them one by one until they fit together.
- Set up Python on your own computer, and run your programs there.

:::photo{src="/lesson-images/python/py-19-sketch.webp" alt="Sketchnote: The monthly report. Read the file, skip the bad rows and remember their line numbers, then sum, count and group what is left. Flow: csv.DictReader, reader.line_num, bad row note the line, good row keep it, total, biggest and per category. Remember: read code you did not write as carefully as your own; fix every bug, not just the first one; report bad data, never drop it silently; make it work, check it, then make it better." ai="true"}
One page of notes for this chapter.
:::

Well done. Pocket is yours.
:::

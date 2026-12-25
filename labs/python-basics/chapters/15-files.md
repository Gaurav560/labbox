:::step{type=story title="Where does your data go when the program ends?"}
Run any program from this course, close it, and run it again. Everything it knew is gone: every variable, every
list, every total. Variables live in the computer's memory, and memory is wiped the moment a program ends.

So how does a notes app remember yesterday's notes? How does a bank remember your balance? They **write it down**
somewhere that survives: a **file** on disk (or a database, which is files underneath). Today Pocket learns to
write its records to a file and to read a whole month of real expenses back.

:::photo{src="/lesson-images/python/hard-drive.webp" alt="An opened laptop hard drive showing its shiny disk and the arm that reads it" credit="Evan-Amos" license="CC BY-SA 3.0" source="https://commons.wikimedia.org/wiki/File:Laptop-hard-drive-exposed.jpg"}
Inside a hard drive: the shiny disk keeps your files as tiny magnetic patterns, even with the power off. Memory forgets when a program ends; this does not.
:::

:::mission
Write `save_lines`, which saves lines of text to a file, and `read_totals`, which reads a real CSV file of
expenses, survives its messy rows, and adds up each category.
:::
:::

:::step{type=concept title="Opening, reading and writing a file"}
Working with a file always has three moments: **open** it, **read or write**, **close** it. Python's `with`
statement does the opening and, crucially, the closing for you:

```python
with open("diary.txt", "w") as f:
    f.write("jelly 15\n")
```

`open(path, mode)` gives back a **file object**, here named `f`: Python's handle on the open file, with methods
like `write` and `read`. A **path** is the file's name, with the folders leading to it if it is not in the current
folder. The **mode** says what you want to do:

| Mode | Means | If the file exists | If it does not |
|---|---|---|---|
| `"r"` (the default) | read | read it from the start | `FileNotFoundError` |
| `"w"` | write | **empties it first** | creates it |
| `"a"` | append | adds to the end | creates it |

When the indented block ends, `with` closes the file, even if an error happened inside. Closing matters: until a
file is closed, what you wrote may still be waiting in memory, not on disk.

One detail that catches everyone: `f.write(...)` writes **exactly** what you give it. It does not add a new line
like `print` does, so you add `"\n"` yourself.

:::picture{name="file-lines"}
A text file is a stack of lines: you can write them in, add more at the end, and read them back one by one.
:::
:::

:::step{type=try title="Pocket's diary" file="15-files/diary.py" line="2-11"}
Open `diary.py`. It opens the same file three times: to write, to add a line, and to read.

```python
with open("diary.txt", "w") as f:
    f.write("jelly 15\n")
    f.write("bus 30\n")

with open("diary.txt", "a") as f:
    f.write("lunch 120\n")

with open("diary.txt") as f:
    for line in f:
        print(line.strip().split())
```

The last part is how you **read** a text file: a `for` loop over the open file gives you one line per lap. Run it:

```bash run
cd /workspace/15-files && python3 diary.py
```

```text
['jelly', '15']
['bus', '30']
['lunch', '120']
```

A file called `diary.txt` has appeared in the folder: open it in the editor. Now the curious part: run the
program **again**. Do you get six lines now? No, the same three. The `"w"` at the start empties the file every
time; only the `"a"` part adds. Change the first `"w"` to `"a"`, run it twice, and watch the diary grow. (You can leave
it like that: no check reads `diary.py`.)

One thing to know about reading: `for line in f:` gives you each line **with** its `"\n"` at the end. If you print it as
it is, an empty line follows each one. `line.strip()` takes the `"\n"` off, together with any spaces around the text.
(When you want the whole file at once, `f.read()` gives it to you as one long string.)
:::

:::step{type=example title="Worked example: write a list, one item per line"}
To save a list of strings, loop over it and write each one with its own new line:

```python
def save_names(path, names):
    with open(path, "w") as f:
        for name in names:
            f.write(f"{name}\n")
    return len(names)

save_names("guests.txt", ["Asha", "Ravi"])    # gives back 2
```

1. `"w"` because saving means "this is the whole content now": any old content is replaced.
2. One `write` per name, each ending in `"\n"`, so the file has one name per line.
3. It gives back how many it wrote, so the caller knows what happened.

An empty list gives an empty file, and `0`.
:::

:::step{type=predict title="Guess first"}
:::question
A file `notes.txt` contains three lines. You run `with open("notes.txt", "w") as f: f.write("new\n")`. What is in
the file now?
:::
- [ ] The three old lines, then `new`
- [x] Only `new`
- [ ] `new`, then the three old lines
:::explain
Opening with `"w"` empties the file first. To keep the old lines and add one, use `"a"`.
:::
:::

:::step{type=task task=save_lines title="Your turn: save some lines"}
Open `file_tools.py` and make `save_lines(path, lines)` write each string from `lines` to the file at `path`, one
per line (each followed by a new line), replacing anything that was there. Every string goes in just as it is: its spaces
belong to it, and an empty one makes an empty line. The function gives back how many lines it wrote.

`save_lines("report.txt", ["food: 200.00", "travel: 40.50"])` gives `2`, and the file then contains exactly
those two lines. `save_lines("empty.txt", [])` gives `0` and leaves an empty file.

```bash run
cd /workspace/15-files && python3 -c "from file_tools import save_lines; print(save_lines('report.txt', ['food: 200.00', 'travel: 40.50']))" && cat report.txt
```

(`cat report.txt` prints the file, so you see exactly what landed in it.) Then press **Check**.

The usual slips: forgetting `"\n"`, so the file holds one long line, `food: 200.00travel: 40.50`; opening with
`"a"`, so running it twice doubles the lines; or returning nothing, so the caller gets `None` instead of the count.
:::

:::step{type=concept title="CSV: a table in a text file" file="15-files/expenses.csv" line="1-5"}
Open `expenses.csv`. It is a whole month of Pocket's spending:

```text
date,category,amount
2026-03-01,rent,18000
2026-03-01,fun,600
2026-03-02,travel,150
2026-03-03,food,210.5
```

**CSV** means "comma-separated values": the first line names the columns, and every other line is one row, with a
comma between the values. Spreadsheets, banks and shops export data like this every day.

It looks like `line.split(",")` would be enough. It is not. A value can itself contain a comma, inside quotes:

```text
2026,"snacks, jelly",30
```

`split(",")` cuts that into `['2026', '"snacks', ' jelly"', '30']`: four pieces, quotes and all. Python's `csv`
module understands the quoting rules and gives `['2026', 'snacks, jelly', '30']`. Never split CSV by hand.

The best tool is `csv.DictReader`: it reads the header line and gives you every row as a **dictionary** (chapter
9), with the column names as keys:

```python
import csv
with open("expenses.csv", newline="") as f:
    for row in csv.DictReader(f):
        print(row["category"], row["amount"])
```

(`newline=""` lets the csv module handle line endings itself; always use it with csv.) Note that every value
arrives as **text**: `row["amount"]` is `"18000"`, not a number, so you convert it with `float(...)`.
:::

:::step{type=try title="How many expenses in a month?" file="15-files/expenses.csv" line="1"}
Count them:

```bash run
cd /workspace/15-files && python3 -c "import csv; rows = list(csv.DictReader(open('expenses.csv', newline=''))); print(len(rows)); print(rows[0])"
```

```text
44
{'date': '2026-03-01', 'category': 'rent', 'amount': '18000'}
```

44 rows, each a dictionary of text values. (The file has 46 lines: the header, 44 rows, and one empty line,
which `DictReader` skips by itself.) Now scroll through the file in the editor and look closely: real data is
never perfect. Find the row where the amount is **empty** (line 16), and the one where it says **abc** (line 24).
Your next function must survive both, exactly like `safe_sum` in chapter 14.
:::

:::step{type=task task=read_totals title="Your turn: totals from a real file"}
In `file_tools.py`, make `read_totals(path)` read a CSV file with the columns `date,category,amount` and give back
a dictionary of the total amount per category, each rounded to 2 decimals.

- Use `csv.DictReader`, so quoted values with commas work.
- Skip any row whose amount is missing or not a number, and go on with the next one. You have the tools for that: put
  the conversion under `try` (chapter 14), and under `except` leave the row with `continue` (chapter 5). A category with
  nothing but such rows is not in the answer at all.
- A refund, such as `-50`, is a number like any other (chapter 5), and so is `0`: it is added up with the rest.
- With the month in `expenses.csv`: `read_totals("expenses.csv")["rent"]` is `18000.0`, and `["shopping"]` is
  `4095.0`. A file with only the header line gives `{}`.

```bash run
cd /workspace/15-files && python3 -c "from file_tools import read_totals; print(read_totals('expenses.csv'))"
```

Then press **Check**.

In your answer you will also see a strange category, `'': 350.0`. Line 32 of the file, `2026-03-15,,350`, has an
amount but **no category**, so its category is the empty string. For this task that is fine: the row is added up
under `''`, and the check does not mind. Deciding what a program *should* do with a row like that is part of the
capstone in chapter 20.

The usual slips: splitting lines by hand (the check also reads a file where the category is `"snacks, jelly"`, in
quotes); one `try` around the whole loop, or `break` instead of `continue`, so that the reading ends at the first bad
row and everything below it is lost; and forgetting to round. Totals of decimals pick up chapter 3's tiny leftovers: we
added 0.1, 0.2 and 0.3 and got `0.6000000000000001`.

Which errors to catch? In this file both bad amounts are text (`""` and `"abc"`), so `float(...)` raises
`ValueError`. A row cut short, like `2026-03-20,food` with no amount column at all, gives `None` for the amount,
and `float(None)` raises a different one: `TypeError: float() argument must be a string or a real number, not
'NoneType'`. One line catches both: `except (TypeError, ValueError):` (chapter 14).
:::

:::step{type=try title="JSON: save a whole dictionary, and get it back" file="15-files/save_json.py" line="4-20"}
A CSV file holds one table, and every value in it comes back as text. But much of what a program knows has another shape.
Think of all that Pocket knows about one person: a name, a budget, and a **list** of expenses. No table fits that. For such
data there is **JSON**, a text format that almost every programming language can read and write. Open `save_json.py`:

```python
pocket = {
    "owner": "Asha",
    "budget": None,
    "expenses": [
        {"name": "lunch", "amount": 120, "paid": True},
        {"name": "bus", "amount": 40.5, "paid": False},
    ],
}

with open("pocket.json", "w") as f:
    json.dump(pocket, f, indent=2)

with open("pocket.json") as f:
    loaded = json.load(f)

print(loaded == pocket)
print(loaded["expenses"][0]["amount"] + 10)
```

```bash run
cd /workspace/15-files && python3 save_json.py
```

```text
True
130
```

1. `json.dump(pocket, f)` writes the whole dictionary into the open file, in one call. `indent=2` is there for human eyes:
   it gives every value a line of its own.
2. `json.load(f)` reads the file and gives you a dictionary again, with the list inside. The first line of the output says
   that it is equal to the one you saved.
3. The second line shows what CSV cannot do: `120` came back as a **number**. No `float(...)` this time.

Now open `pocket.json` in the editor. It looks almost like Python:

```json
{
  "owner": "Asha",
  "budget": null,
  "expenses": [
    {
      "name": "lunch",
      "amount": 120,
      "paid": true
    },
    {
      "name": "bus",
      "amount": 40.5,
      "paid": false
    }
  ]
}
```

Python's `None` is called `null` here, `True` and `False` have small letters, and text always stands in double quotes. A file
that breaks these rules, for example with a comma after the last value, stops `json.load` with a `JSONDecodeError`. That is a
kind of `ValueError`, so you can catch it as in chapter 14.

JSON knows fewer types than Python, so two things change on the way. (`dumps` and `loads` do the same work with a text
instead of a file. The **s** stands for "string".)

```bash run
python3 -c "import json; text = json.dumps({1: (2, 3), 'paid': True}); print(text); print(json.loads(text))"
```

```text
{"1": [2, 3], "paid": true}
{'1': [2, 3], 'paid': True}
```

The key `1` came back as the text `'1'`, because in JSON every key is a text. And the tuple `(2, 3)` came back as a list.

Now you: add a third expense to `pocket` in the program, run it again, and look at the file once more. (No check reads
`save_json.py`, so you can leave it in.)

When do you take which? CSV for one table, which people can open in a spreadsheet. JSON for data with a shape of its own,
and whenever programs talk to each other: in chapter 19 a web server will answer you in JSON.
:::

:::step{type=predict title="Quick check (1 of 3)"}
:::question
What does `with` do for you?
:::
- [ ] It reads the whole file into memory at once, which is faster
- [x] It closes the file when the block ends, even after an error
- [ ] It creates the file first if it is not there yet
:::explain
`with` guarantees that the file is closed. (Creating a file is the job of the mode, `"w"` or `"a"`.) Closing also sends
off everything you wrote, so nothing is left waiting in your program's memory.
:::
:::

:::step{type=predict title="Quick check (2 of 3)"}
:::question
Reading a CSV with `csv.DictReader`, what type is `row["amount"]`?
:::
- [x] `str`
- [ ] `float`
- [ ] `int`
:::explain
Everything in a text file is text. Convert it yourself with `float(...)`, and handle the rows where that fails.
:::
:::

:::step{type=predict title="Quick check (3 of 3)"}
:::question
What does `f.write("rice")` followed by `f.write("bus")` put in the file?
:::
- [x] One line: `ricebus`
- [ ] Two lines: `rice` and `bus`
:::explain
`write` adds no new line of its own. Write `"rice\n"` and `"bus\n"` to get two lines.
:::
:::

:::step{type=deep-dive title="Go deeper: one row at a time with yield, encodings and paths" file="15-files/one_by_one.py" line="5-15"}
**One value at a time.** `return` gives back one answer and ends the function. With `yield` in its place, a function can
give back **many** values, one after the other, and it waits in between. `one_by_one.py` reads the month like that, to find
the first bill:

```python
def rows(path):
    with open(path, newline="") as f:
        for row in csv.DictReader(f):
            print("  reading:", row["date"], row["category"])
            yield row


for row in rows("expenses.csv"):
    if row["category"] == "bills":
        print("The first bill:", row["amount"])
        break
```

```bash run
cd /workspace/15-files && python3 one_by_one.py
```

```text
  reading: 2026-03-01 rent
  reading: 2026-03-01 fun
  reading: 2026-03-02 travel
  reading: 2026-03-03 food
  reading: 2026-03-04 food
  reading: 2026-03-05 bills
The first bill: 649
```

Six of the 44 rows were read, and no more. Each time the `for` loop wants another row, `rows` runs on until its `yield`,
hands the row over, and stands still until it is asked again. After the `break`, nobody asks. Such a function is called a
**generator**. It never keeps more than one row in memory, so it works just as well on a file with a hundred million rows.

You have met things of this kind before. An open file gives you its lines one by one, and `zip` and `enumerate` (chapter 11)
do the same with their pairs. The common name is **iterator**: something you can ask for the next item. A `for` loop does
the asking for you, and `next(...)` does it by hand, once.

**Encoding.** A text file is stored as bytes. To turn bytes back into characters, Python needs the file's
**encoding**, and the world's standard is UTF-8 (chapter 7's Go deeper). If you do not name one, Python 3.15 and newer
use UTF-8. Older versions, such as the 3.12 in your lab, use what the computer is set to, and on some computers that is
not UTF-8. Professional code says it explicitly: `open(path, encoding="utf-8")`, so the program works the same on every
computer and with every version.

**Paths.** `"expenses.csv"` means "in the current folder". Python's `pathlib` module treats paths as objects:

```python
from pathlib import Path
p = Path("15-files") / "expenses.csv"
p.exists()          # True or False
p.read_text()       # the whole file as one string
```
:::

:::step{type=recap title="What you can do now"}
You can now:

- Open files with `with open(path, mode)`, knowing `"r"`, `"w"` (empties first) and `"a"` (adds).
- Write lines yourself with `"\n"`, and read a file line by line with `strip()`.
- Read CSV files properly with `csv.DictReader`, getting each row as a dictionary of text values.
- Survive messy real data by skipping rows that are not valid.
- Save dictionaries and lists as JSON with `json.dump`, and read them back with `json.load`.

:::photo{src="/lesson-images/python/py-14-sketch.webp" alt="Sketchnote: Files. Variables vanish when a program ends; a file on disk keeps its data until you change it. Flow: with open(path, newline), csv.DictReader(f), each row a dictionary, float of the amount, skip rows that fail. Remember: w empties the file first, a adds to the end; write() adds no new line, write the newline yourself; with closes the file, even after an error; amounts arrive as text, convert them with float()." ai="true"}
One page of notes for this chapter.
:::

Next, chapter 16: classes, so you can design your own kinds of values.
:::

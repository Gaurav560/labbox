:::step{type=story title="Who wrote print, and do you have to write everything yourself?"}
You never wrote `print`, `len`, `sorted` or `csv.DictReader`. Somebody else did, years ago, and you just used
them. That is the secret of how programmers build big things quickly: **they reuse code**. Their own code, split
into tidy files. Python's own huge collection of tools. And more than half a million free packages that other
people share online.

Pocket's code is growing too. Today you split it into files that import each other, use Python's built-in
**standard library**, and install a package from the internet into a safe, private space.

:::mission
Move Pocket's money helpers into a module of their own, `money.py`, and let the standard library work out the
median of your spending.
:::
:::

:::step{type=concept title="Every Python file is a module" file="16-modules/tracker.py" line="6-12"}
A **module** is simply a Python file. Any `.py` file can use the functions of another one with `import`. Say
`money.py` contains a function `format_price`. There are two ways to use it from `tracker.py`, in the same folder:

```python
import money
money.format_price(120)          # name the module, then the function

from money import format_price
format_price(120)                # bring the name in directly
```

The first keeps it obvious where each name comes from; the second is shorter. Both are everywhere in real code.
You have used the first style since chapter 15: `import csv`, then `csv.DictReader`.

Open `tracker.py`. Right now `format_price` is defined inside it:

```python
def format_price(amount):
    return f"₹{amount:,.2f}"


spent = [120, 45.5, 1250]
for amount in spent:
    print(format_price(amount), "=", round(amount * 100), "paise")
```

That works, but every other program that wants to show money would have to copy the function. Copies drift apart:
someone fixes a bug in one copy and the others stay broken. A module is the cure: one definition, imported wherever it
is needed.

Run it to see what it prints today:

```bash run
cd /workspace/16-modules && python3 tracker.py
```

```text
₹120.00 = 12000 paise
₹45.50 = 4550 paise
₹1,250.00 = 125000 paise
```

After your task, the output must be exactly the same. Only *where* the code lives changes. Programmers call this
**refactoring**.
:::

:::step{type=concept title="How does Python find a module?"}
When Python meets `import money`, it goes looking. Press Play to follow the search:

:::diagram{name="import-search"}
Python checks the modules it already loaded, then your script's folder, then the standard library, then installed packages.
:::

So right now, in this chapter's folder, `16-modules`:

```bash run
cd /workspace/16-modules && python3 -c "import money"
```

```text
Traceback (most recent call last):
  File "<string>", line 1, in <module>
ModuleNotFoundError: No module named 'money'
```

That is the last step of the search: no `money.py` anywhere. Once you create it next to `tracker.py`, step 2 finds
it.

The order also explains a trap that catches almost everyone once. Name a file of your own `random.py`, write
`import random` in it, and Python finds **your** file before it gets to its own `random` module, so `random.choice`
fails. Never give a file the name of a module you want to import.

One more thing worth knowing: `import` **runs the module's file**, from the top, the first time it is imported.
That is how the functions get defined. It also means any `print` at the top level of a module runs on import:
chapter 19 shows how to keep modules quiet.
:::

:::step{type=example title="Worked example: one module, two programs"}
Here is the shape of your task, with distances instead of money. A file `units.py`:

```python
def km_to_miles(km):
    return round(km * 0.621371, 2)
```

And two programs that both use it, `trip.py` and `run.py`:

```python
from units import km_to_miles
print(km_to_miles(42.195))    # a marathon: 26.22
```

1. The conversion is written **once**, in `units.py`.
2. Each program imports what it needs.
3. Fix or improve `km_to_miles`, and every program that imports it gets the fix.

Notice that `units.py` itself prints nothing: a module offers functions; the programs decide what to do with
them.

One word on `round`, because you need it in a minute. With a second number it keeps that many decimals:
`round(26.22, 1)` is `26.2`. Without one it goes to the nearest **whole** number and gives back an `int`:
`round(26.99)` is `27`. That is not the same as `int(26.99)`, which cuts the decimals off and gives `26`.
:::

:::step{type=task task=money_module title="Your turn: a money module"}
Give Pocket a module of its own for money:

1. Create a new file `money.py` in the `16-modules` folder (the **New file** button above the file list, or
   `touch money.py` in the terminal).
2. Move `format_price(amount)` into it, and add `to_paise(amount)`, which gives back the amount in whole paise
   as an `int`: `to_paise(45.5)` gives `4550`, and `to_paise(0.29)` gives `29`. The last line of `tracker.py` works
   the paise out already: that is the idea to give a name and a home.
3. In `tracker.py`, delete its own `format_price` and import both functions from `money` instead, and use
   `to_paise` for the paise.

Run the tracker, and then ask your new function for the two amounts above:

```bash run
cd /workspace/16-modules && python3 tracker.py && python3 -c "from money import to_paise; print(to_paise(45.5), to_paise(0.29))"
```

```text
₹120.00 = 12000 paise
₹45.50 = 4550 paise
₹1,250.00 = 125000 paise
4550 29
```

The first three lines are the ones from the beginning of the chapter, not one letter different. When you see all four,
press **Check**.

The usual slips: keeping the old `format_price` in `tracker.py` as well (the check asks you to delete it, so
there is one definition); naming the file `money.py.py` or putting it in another folder (then
`ModuleNotFoundError: No module named 'money'`); or `int(...)` in `to_paise`. The check tries two amounts that bite:
`0.29 * 100` is really `28.999999999999996` (chapter 3's tiny leftovers), and `int` cuts that down to `28`. With `4.35`
it is the same trouble: `434`, and not `435`.
:::

:::step{type=concept title="The standard library: batteries included"}
Python ships with hundreds of modules ready to import, no installing needed. People call this "batteries
included". A few you will use again and again:

| Module | Gives you | Example | Answer |
|---|---|---|---|
| `statistics` | averages and spread | `statistics.median([120, 45, 900])` | `120` |
| `math` | maths functions | `math.sqrt(16)` | `4.0` |
| `datetime` | dates and times | `date(2026, 11, 22).strftime("%A")` (`%A` means "the weekday's name") | `'Sunday'` |
| `random` | random choices | `random.choice(["jelly", "cookie"])` | either one |
| `re` | patterns in text | `re.findall(r"\d+", "2 pens, 15 cards")` | `['2', '15']` |
| `csv`, `json` | data files | chapter 15 | |
| `pathlib` | file paths | chapter 15 | |

The **median** is the middle value once the numbers are sorted. With an even count, it is the average of the two
middle ones: the median of `[1, 2, 3, 4]` is `2.5`. Money apps like it because one huge expense (rent, say) does
not drag it around the way it drags the average.

Before writing a tool yourself, it is always worth asking: "is this already in the standard library?" Very often,
it is.
:::

:::step{type=task task=median_spend title="Your turn: the median spend"}
Open `stats_tools.py` and make `median_spend(amounts)` give back the median of the amounts, using the `statistics`
module, or `None` for an empty list. The statistics module refuses an empty list: we tried it, and it raised
`statistics.StatisticsError: no median for empty data`. So check for an empty list first.

`median_spend([120, 45, 900])` gives `120`, `median_spend([1, 2, 3, 4])` gives `2.5`, and `median_spend([])` gives
`None`.

```bash run
cd /workspace/16-modules && python3 -c "from stats_tools import median_spend; print(median_spend([120, 45, 900]), median_spend([1, 2, 3, 4]), median_spend([]))"
```

Then press **Check**.
:::

:::step{type=try title="Dates you can count with, and a little luck: datetime and random" file="16-modules/month_facts.py" line="6-17"}
The dates in Pocket's file are text, like everything in a CSV file (chapter 15). A text has no weekday, and you cannot
subtract one text from another. Two modules from the table make more of the month. Open `month_facts.py` (the
`expenses.csv` from chapter 15 is in this folder too). It reads the rows, and then it goes on like this:

```python
first = datetime.strptime(rows[0]["date"], "%Y-%m-%d")
last = datetime.strptime(rows[-1]["date"], "%Y-%m-%d")

print("The first:", first.strftime("%A %d %B %Y"))
print("The last:", last.strftime("%A %d %B %Y"))
print("Days between them:", (last - first).days)

pick = random.choice(rows)
print("Do you still have this receipt?", pick["date"], pick["category"])
```

Run it three times, and compare the last lines:

```bash run
cd /workspace/16-modules && python3 month_facts.py
```

```text
The first: Sunday 01 March 2026
The last: Tuesday 31 March 2026
Days between them: 30
Do you still have this receipt? 2026-03-24 travel
```

1. **`strptime` makes a date out of a text.** Its second argument, the format, says how the text is written: `%Y` is the
   year with four digits, `%m` the month as a number, `%d` the day. The minus signs stand for themselves. (The **p** is for
   "parse", which means to read something and take it apart.)
2. **`strftime` makes a text out of a date**, in any form you like. (The **f** is for "format".) `%A` is the name of the
   weekday, `%B` the name of the month. The time of day works in the same way, in both directions: `%H:%M` is the hour and
   the minute, as in `18:45`. And `datetime.now()` is this very moment.
3. **One date minus another** is a length of time, and `.days` gives its whole days. Python knows how long every month is,
   and which years are leap years.
4. **`random.choice(rows)`** picks one item of a list, and every item has the same chance. That is how people check a large
   pile of receipts: not all of them, only a few, picked by chance. `random.randint(1, 6)` throws a die: a whole number from
   1 to 6, with both ends included.

A text that does not fit the format stops with a `ValueError`, so you can catch it (chapter 14). We tried two:
`"31/03/2026"` gives `time data '31/03/2026' does not match format '%Y-%m-%d'`, and `"2026-02-30"` gives
`day is out of range for month`.

Now ask something of your own: how many days are left until a day you look forward to? Put its year, month and day into
this line. (A `date` is a day without a time. `date.today()` is today.)

```bash run
python3 -c "from datetime import date; print((date(2027, 8, 15) - date.today()).days, 'days')"
```
:::

:::step{type=concept title="Patterns in text: the module re" file="16-modules/messages.py" line="4-15"}
You pay with your phone, and the bank sends a message: `Paid Rs 450 to Fresh Mart on 2026-03-03.` Money apps read such
messages, so that nobody has to type every expense. But how does a program get the `450` out? You cannot know the text, or
where in it the number will stand. You know only its **shape**: the letters `Rs`, a space, then digits.

A shape like that, written down, is called a **regular expression**, or **regex** for short. The module `re` looks for it
in a text. Open `messages.py`:

```python
for message in messages:
    found = re.search(r"Rs (\d+)", message)
    if found:
        print("paid:", found.group(1))
    else:
        print("no payment:", message)
```

```bash run
cd /workspace/16-modules && python3 messages.py
```

```text
paid: 450
no payment: Your parcel arrives on 2026-03-04.
paid: 1299
```

Read the pattern `Rs (\d+)` sign by sign:

| Sign | Means |
|---|---|
| `Rs` and a space | exactly these characters |
| `\d` | one digit |
| `+` | one or more of what stands right before it, so `\d+` is a number of any length |
| `(` and `)` | remember what stands between them: it becomes **group** 1 |

1. `re.search` finds the first place in the text where the pattern fits. If it fits nowhere, as in the message about the
   parcel, it gives back `None`. That is why the `if` comes first. Without it, the program stops with
   `AttributeError: 'NoneType' object has no attribute 'group'`.
2. `found.group(1)` is what the brackets remembered. It is still text: `int(...)` makes a number of it.
3. The `r` before the quotes means "raw": Python leaves the backslash alone, so that `re` gets to see it. Write it in front
   of every pattern.

Look closely at the texts you really get before you trust a pattern. From `Rs 1,299.50` this one takes only the `1`, because a
comma is no digit. `Rs ([\d,.]+)` takes all of it: square brackets mean "any one of these signs".

Now a second pattern. A date in these messages has four digits, a minus, two digits, a minus and two digits. `{4}` means
"exactly four of what stands right before it", and `re.findall` gives back **every** place that fits, as a list:

```bash run
python3 -c "import re; print(re.findall(r'\d{4}-\d{2}-\d{2}', 'Paid Rs 450 on 2026-03-03, refund on 2026-03-09.'))"
```

```text
['2026-03-03', '2026-03-09']
```

Try it in the program: in `messages.py`, replace `Rs (\d+)` by `(\d{4}-\d{2}-\d{2})`. Which three dates should it find? (You
can leave it like that: no check reads `messages.py`.)

A third function, `re.fullmatch`, is for checking what somebody typed: the **whole** text has to fit the pattern. But a
pattern knows only shapes. `2026-99-99` has the shape of a date, and only `strptime` from the last step notices that it is
none. And where a simpler tool does the job, take the simpler tool: `"Rs" in message` finds a word, `csv` reads tables, and
`json` reads JSON.
:::

:::step{type=concept title="Packages from the internet, in a private space"}
Beyond the standard library is **PyPI**, the Python Package Index: a free online library of more than half a
million packages that people share. `requests` for talking to websites, `pandas` for data tables, `django` for
web apps. You install them with **pip**, Python's package installer.

But installing everything into one shared Python soon goes wrong: project A needs version 1 of a package, project
B needs version 2. The answer is a **virtual environment**: a private folder with its own Python and its own
packages, one per project.

Make one, outside your project, in the computer's folder for temporary files, `/tmp`:

```bash run
cd /tmp && python3 -m venv .venv && . .venv/bin/activate && which python
```

```text
/tmp/.venv/bin/python
```

1. `python3 -m venv .venv` creates the environment in a folder called `.venv`.
2. `. .venv/bin/activate` switches your terminal into it: from now on `python` and `pip` mean the private ones.
3. `which python` asks which file runs when you type `python`: the one inside `.venv`.

Look at your prompt. It starts with `(.venv)` now, `(.venv) learner@python-basics:/tmp$`: that is how the terminal
reminds you that you are inside.
:::

:::step{type=try title="Install a package, and switch back"}
Your lab machine can reach PyPI, so you can install a real package into the private space:

```bash run
. /tmp/.venv/bin/activate && pip install requests
```

(The first part switches the environment on, in case you opened a new terminal. If you are inside already, it changes
nothing.) pip prints a line for every file it fetches, because `requests` needs four other packages and pip brings them
too. The last line says what is installed now. Your version numbers can be newer:

```text
Successfully installed certifi-2026.11.20 charset_normalizer-3.5.3 idna-3.22 requests-2.34.2 urllib3-2.8.1
```

Now the proof that the space really is private. This line asks the private Python for the version of `requests`,
switches the environment **off** with `deactivate`, and then asks the normal Python for the same package:

```bash run
cd /workspace && . /tmp/.venv/bin/activate && python -c "import requests; print(requests.__version__)" && deactivate && python3 -c "import requests"
```

```text
2.34.2
Traceback (most recent call last):
  File "<string>", line 1, in <module>
ModuleNotFoundError: No module named 'requests'
```

The private Python has it, the normal one does not: the error is the proof, not a mistake of yours.

Look at the prompt once more: `(.venv)` is gone. That matters. Inside an environment you have only what you installed
there, so a terminal you leave inside it cannot find other tools, such as the test tool of the next chapter. When you are
done, type `deactivate`.
:::

:::step{type=predict title="Quick check (1 of 3)"}
:::question
After `from money import format_price`, how do you call it?
:::
- [ ] `money.format_price(120)`
- [ ] `import format_price(120)`
- [x] `format_price(120)`
:::explain
`from ... import ...` brings the name itself in, so you use it directly. With `import money` you would write
`money.format_price(120)`.
:::
:::

:::step{type=predict title="Quick check (2 of 3)"}
:::question
What is the median of `[3, 1, 100]`?
:::
- [ ] `34.67`
- [ ] `1`
- [x] `3`
:::explain
Sorted, the numbers are 1, 3, 100: the middle one is 3. The average would be 34.67, pulled up by the 100.
:::
:::

:::step{type=predict title="Quick check (3 of 3)"}
:::question
Why use a virtual environment for each project?
:::
- [x] Two projects can need different versions of the same package
- [ ] Python starts faster when it has fewer packages to load
- [ ] pip can install packages only inside an environment
:::explain
A virtual environment keeps a project's packages separate from everyone else's, so each project gets exactly the
versions it needs, and nothing you install for one can break another.
:::
:::

:::step{type=deep-dive title="Go deeper: packages, requirements and the empty folder trick"}
**Packages.** A folder of modules is a **package**. Put `money.py` and `dates.py` inside a folder `pocket/`, add
a file `__init__.py` (it can be empty), and you can write `from pocket.money import format_price`. Big projects
are trees of packages.

**Recording what you installed.** `pip freeze > requirements.txt` writes every installed package and its exact
version to a file. Anyone can recreate your environment with `pip install -r requirements.txt`. Every serious
Python project has a file like this (or a `pyproject.toml`, the newer standard).

**Never commit `.venv`.** The environment folder is big and specific to one computer. You share the
requirements file instead, and everyone builds their own environment from it.

**Luck is not secrecy.** The module `random` is right for games and for picking samples. Its numbers can be worked out in
advance, though, so Python's documentation warns against using it for anything that must stay secret. For passwords and
keys there is the module `secrets`: `secrets.token_hex(8)` gives a text that nobody can guess.
:::

:::step{type=recap title="What you can do now"}
You can now:

- Split a program into modules and use them with `import module` or `from module import name`.
- Explain how Python searches for a module, and what `ModuleNotFoundError` means.
- Reach for the standard library first: `statistics`, `math`, `datetime`, `random`, `csv`, `json`, `pathlib`.
- Turn a text into a date with `strptime`, count the days between two dates, and pick something at random.
- Find a number or a date in a longer text with a pattern and `re`.
- Create a virtual environment, install packages into it with pip, and know why each project gets its own.

:::photo{src="/lesson-images/python/py-16-sketch.webp" alt="Sketchnote: Modules and pip. Every Python file is a module; import runs it once and lets you use its functions. Flow: import money, already loaded, your script's folder, the standard library, installed packages. Remember: from money import to_paise brings in one name; look in the standard library before writing a tool; a virtual environment keeps each project's packages apart; round(0.29 * 100) is 29, int() would give 28." ai="true"}
One page of notes for this chapter.
:::

Next, chapter 18: testing, so you can prove your code works, and keep it working.
:::

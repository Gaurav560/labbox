:::step{type=story title="Which category eats most of your money, and how often?"}
Here is a question Pocket cannot answer yet: this month, which kind of spending happened **most often**? Food four
times? Travel twice? And a second one: show me every food expense, then every travel expense, each group in its
own list.

You can already answer both with a plain dictionary and a loop (chapter 9). But programs count and group things
so often that Python ships two tools made for exactly these jobs: **Counter**, which counts, and **defaultdict**,
which groups. Both live in `collections`. That is a **module**, a file of ready-made code that you bring in with `import`.
It belongs to the **standard library**, the big set of modules that comes with every Python, so there is nothing to
install. (Chapter 17 is all about modules.)

:::mission
Write `top_categories`, which ranks Pocket's categories by how many expenses each has, and `names_by_category`,
which groups the expense names under their category.
:::
:::

:::step{type=concept title="Counter: a dictionary that counts" file="12-counting-and-grouping/month.py" line="6-16"}
In chapter 9 you counted with a dictionary, like this (lines 6 to 10 of `month.py`):

```python
counts = {}
for c in categories:
    counts[c] = counts.get(c, 0) + 1
```

It works, and every Python programmer has written it hundreds of times. So in January 2009, Raymond Hettinger, one
of Python's core developers, added a tool for exactly this to the `collections` module. It shipped in Python 3.1 and
2.7. It is called **Counter**:

```python
from collections import Counter

tally = Counter(categories)
```

What happens when that line runs: `Counter` loops over whatever you give it (here a list of six strings), and for
each item it adds 1 to that item's count. The result **is a dictionary**: the keys are the items, the values are
how many times each one appeared. Everything you know about dictionaries still works on it: `tally["food"]`,
`for k, v in tally.items()`, `len(tally)`.

It adds two things a plain dictionary does not have:

1. **A missing key counts as 0.** `tally["cinema"]` gives `0`, not a `KeyError`: anything you never saw, you saw
   zero times.
2. **`most_common(n)`** gives back the `n` biggest counts as a list of `(item, count)` pairs, biggest first.

Run it:

```bash run
cd /workspace/12-counting-and-grouping && python3 month.py
```

```text
{'food': 3, 'travel': 2, 'bills': 1}
Counter({'food': 3, 'travel': 2, 'bills': 1})
3 0
[('food', 3), ('travel', 2)]
{'food': ['lunch', 'dinner'], 'travel': ['auto']}
```

The first line is the chapter 9 way, the second is `Counter`: the same counts, in one line. The third line shows
`tally["food"]` (3) and `tally["cinema"]` (0, no crash). The fourth is `most_common(2)`. The last line is the
second tool of this chapter, coming soon.

Counting machines are older than computers. For the 1890 census of the United States, Herman Hollerith built a
tabulator that read punched cards, one card per person. Metal pins pressed down on the card; where there was a
hole, a pin passed through into a cup of mercury, closed an electric circuit, and moved the hand of a counting
dial forward. The 1890 machines had 40 of these dials, and clerks used them to count nearly 63 million people.

:::photo{src="/lesson-images/python/hollerith-dials.webp" alt="Four rows of round counting dials with clock-like hands, mounted in a wooden frame" credit="Marcin Wichary" license="CC BY 2.0" source="https://commons.wikimedia.org/wiki/File:Hollerith_census_machine_dials.mw.jpg"}
The counting dials of a Hollerith census machine. Each card moved forward the dials that matched its holes: counting, built from electric circuits.
:::

Check yourself: `Counter(["a", "b", "a"])["a"]` is `2`, and `["z"]` on the same counter is `0`.
:::

:::step{type=example title="Worked example: the top two, ties A to Z"}
A class votes on where to go for its trip. Which places got the most votes? This is the exact pattern your first
task needs, on a different problem. (Only to read; it is not in your project.)

```python
from collections import Counter

votes = ["zoo", "fort", "zoo", "beach", "fort", "lake"]
c = Counter(votes)
print(c.most_common(2))
print(sorted(c.items(), key=lambda pair: (-pair[1], pair[0]))[:2])
```

We ran it in the lab:

```text
[('zoo', 2), ('fort', 2)]
[('fort', 2), ('zoo', 2)]
```

Step by step:

1. `Counter(votes)` counts: zoo 2, fort 2, beach 1, lake 1.
2. `most_common(2)` gives zoo, then fort. Zoo and fort **tie** on 2, and `most_common` keeps tied items in the
   order it **first saw them**. Zoo was the first vote, so zoo comes first. That is a rule about the data's order,
   not about the places.
3. When you want a rule you choose (here, ties in alphabetical order), you sort yourself. `c.items()` gives the
   `(place, count)` pairs: `[('zoo', 2), ('fort', 2), ('beach', 1), ('lake', 1)]`.
4. The key is chapter 11's two-rule key: `(-pair[1], pair[0])`. `pair[1]` is the count, and the minus puts the
   biggest first. `pair[0]` is the place, so equal counts go A to Z: fort before zoo.
5. `[:2]` keeps the first two pairs.

Counter does the counting; `sorted` with a key does the ranking. Your first task is this, with Pocket's categories.
:::

:::step{type=predict title="Guess first"}
:::question
`c = Counter(["food", "travel", "food"])`. What is `c["bills"]`?
:::
- [ ] A `KeyError`, because bills was never counted
- [x] `0`
- [ ] `None`
:::explain
A Counter treats anything it never saw as seen zero times. We ran it: `c["bills"]` gave `0`, and printing `c`
afterwards still showed `Counter({'food': 2, 'travel': 1})`: asking does not add bills to the counter.
:::
:::

:::step{type=try title="Count whole dictionaries?" file="12-counting-and-grouping/counting.py" line="4-14"}
Open `counting.py`. `MONTH` holds nine of Pocket's expenses, each a dictionary with a name, a category and an amount.

Before your task, see what happens if you give `Counter` the expenses themselves instead of their categories. Try
it in the terminal:

```bash run
cd /workspace/12-counting-and-grouping && python3 -c "from collections import Counter; from counting import MONTH; print(Counter(MONTH))"
```

You get a crash that ends like this:

```text
TypeError: unhashable type: 'dict'
```

A dictionary's keys must be values that never change, like strings, numbers and tuples (chapter 10 showed the same
rule for sets). A dictionary can change, so it can never be a key, and `Counter(MONTH)` would need every expense to be a key. Python
calls a value that can be a key **hashable**. The fix is to count the thing you care about, one per expense:

```python
Counter(e["category"] for e in MONTH)
```

That is chapter 11's comprehension, without the square brackets: it hands `Counter` one category at a time.
:::

:::step{type=task task=top_categories title="Your turn: the busiest categories"}
In `counting.py`, make `top_categories(expenses, n)` give back the `n` categories with the most expenses, as a list
of `(category, count)` pairs, the most first. Categories with the same count come in alphabetical order.

In `MONTH`, food has 4 expenses, travel 2, bills 2 and fun 1. So `top_categories(MONTH, 2)` gives
`[('food', 4), ('bills', 2)]`: bills and travel tie on 2, and bills comes first in the alphabet.

Step by step:

1. Count the categories with `Counter`, one category per expense.
2. Sort the counter's items with the worked example's key.
3. Keep the first `n`.

```bash run
cd /workspace/12-counting-and-grouping && python3 -c "from counting import top_categories, MONTH; print(top_categories(MONTH, 2))"
```

It prints `None` until you write it. Then press **Check**. It also tries `n = 10` (more than there are categories:
you get all four) and an empty list.

The usual slips (we tried each against the check):

- `return counts.most_common(n)` gives `[('food', 4), ('travel', 2)]`: travel was seen before bills, so it wins
  the tie. A rule you need must be in the key.
- `key=lambda pair: (pair[1], pair[0])` with `reverse=True` also gives travel: `reverse` flips the names as well,
  Z to A. Put the minus on the count only.
:::

:::step{type=concept title="defaultdict: a dictionary that fills in missing keys" file="12-counting-and-grouping/month.py" line="18-23"}
Now the second job: **grouping**. For each category, a list of its expense names. With a plain dictionary you
would write:

```python
groups = {}
for e in expenses:
    groups[e["category"]].append(e["name"])
```

Run that on `MONTH` and it stops at the first expense with `KeyError: 'travel'`. The first time a category shows
up, there is no list under it yet, so there is nothing to append to. The usual fix is an `if` to create the list
first. Python's fix is **defaultdict**.

`defaultdict(list)` is a dictionary with one extra rule: when you ask for a key that is not there, it does not
raise a `KeyError`. It calls the function you gave it (here `list`), stores the result under that key, and hands
it to you. `list()` makes a new empty list, so a missing category gets its own empty list, and `.append` works the
very first time. Press Play to watch two food expenses go in:

:::diagram{name="defaultdict-steps"}
list() is called once per new key, never again for that key.
:::

Lines 19 to 23 of `month.py` do exactly this:

```python
groups = defaultdict(list)
groups["food"].append("lunch")
groups["food"].append("dinner")
groups["travel"].append("auto")
print(dict(groups))
```

The dictionary is empty at first, and nobody made a list for food or for travel. Still, all three names found their
place. The last line of the output was:

```text
{'food': ['lunch', 'dinner'], 'travel': ['auto']}
```

(`dict(groups)` turns it into a plain dictionary for printing, and for giving back: the code that receives it
does not need to know about defaultdict.)

Grouping is one of the oldest jobs in information work. A post office sorts every letter into the pigeonhole for
its address: one hole per address, letters added one at a time, in the order they arrive.

:::photo{src="/lesson-images/python/mail-pigeonholes.webp" alt="A postal clerk holding a stack of letters reaches up to drop one into a wall of labelled blue pigeonholes" credit="U.S. Navy photo by Mass Communication Specialist Seaman Apprentice Joshua Mann" license="Public domain" source="https://commons.wikimedia.org/wiki/File:US_Navy_070116-N-2908M-001_Postal_Clerk_3rd_Class_Justin_Richard_from_Pensacola,_Fla.,_sorts_the_ship%27s_mail_aboard_USS_Theodore_Roosevelt_(CVN_71).jpg"}
A postal clerk sorting a ship's mail in 2007, one pigeonhole per address. groups[address].append(letter) is the same move, and a defaultdict adds a new hole the first time an address turns up.
:::

Two things to be careful about:

- **Give it the function, not a list.** `defaultdict(list)`, not `defaultdict(list())`. You hand over the
  function for it to call later, the way chapter 11's `key=len` handed `sorted` the function `len`. With
  `list()` you hand over an empty list, and Python says so: `TypeError: first argument must be callable or None`.
- **Just reading a missing key adds it.** We ran this in the lab:

  ```python
  groups = defaultdict(list)
  print("cinema" in groups)    # False
  print(groups["cinema"])      # []
  print(dict(groups))          # {'cinema': []}
  ```

  Looking up `cinema` with square brackets created an empty group. `in` and `.get()` never create anything, so
  use them when you only want to ask.

`defaultdict` came first: Guido van Rossum, Python's creator, proposed it on the Python developers' mailing list in
February 2006, and it shipped in Python 2.5 that September. Counter followed three years later.
:::

:::step{type=concept title="Careful: one list for every key"}
There is a shortcut that looks right and is badly wrong. `dict.fromkeys(keys, value)` makes a dictionary with every
key set to `value`. So why not make all the empty lists at once?

```python
groups = dict.fromkeys(["travel", "food", "bills", "fun"], [])
```

Because `[]` is evaluated **once**: Python makes one empty list and stores that same list under every key. It is
chapter 8's surprise again, `yours = mine`: several names, one list.

:::diagram{name="fromkeys-shared"}
fromkeys shares one list between every key; defaultdict(list) calls list() once for each new key.
:::

We filled it with `MONTH` in the lab. Every category ended up holding every name:

```text
{'travel': ['bus pass', 'lunch', 'electricity', 'auto', 'dinner', 'phone', 'movie', 'lunch', 'groceries'],
 'food': ['bus pass', 'lunch', 'electricity', 'auto', 'dinner', 'phone', 'movie', 'lunch', 'groceries'], ...}
```

(We split the line in two to fit it here.) We also asked `groups["food"] is groups["travel"]`, and got `True`. `==` asks
whether two lists hold the same things; `is` asks whether they are the very same list. They are: one list, four names
for it. `defaultdict(list)` does not have this problem, because it calls `list()` again for every new key. In
chapter 13 you meet a famous cousin of this trap, in a function's default value.
:::

:::step{type=task task=names_by_category title="Your turn: names, grouped by category"}
In `counting.py`, make `names_by_category(expenses)` give back a dictionary: each category maps to the list of its
expense names, in the order they appear in `expenses`. Give back a plain `dict`.

For `MONTH`:

```text
{'travel': ['bus pass', 'auto'], 'food': ['lunch', 'dinner', 'lunch', 'groceries'], 'bills': ['electricity', 'phone'], 'fun': ['movie']}
```

Food has lunch twice: there were two lunches, and both belong in the list.

Step by step:

1. Make a `defaultdict` that creates a new empty list for a missing key.
2. Loop over the expenses and append each name to the list under its category.
3. Give back `dict(...)` of it.

```bash run
cd /workspace/12-counting-and-grouping && python3 -c "from counting import names_by_category, MONTH; print(names_by_category(MONTH))"
```

Then press **Check**. It also tries an empty list (the answer is `{}`) and checks that the expenses you were given
did not change.

The usual slips (each one is recognised by the check):

- a plain `{}`: `KeyError: 'travel'` on the first expense;
- `defaultdict(list())`: `TypeError: first argument must be callable or None`;
- `dict.fromkeys(..., [])`: every category gets all nine names;
- `defaultdict(set)` and `.add`: the order is lost, and the second lunch disappears, because a set keeps one of
  each (chapter 10);
- giving back the `defaultdict` itself: the groups are right, but it keeps its extra rule, and the task asks for a plain
  `dict`.
:::

:::step{type=predict title="Quick check (1 of 3)"}
:::question
`c = Counter(["b", "a", "b", "a", "c"])`. What does `c.most_common(1)` give?
:::
- [ ] `[('a', 2)]`
- [x] `[('b', 2)]`
- [ ] `('b', 2)`
:::explain
`a` and `b` tie on 2, and `most_common` keeps ties in the order it first saw them: `b` came first. And it always
gives back a list, even for one pair.
:::
:::

:::step{type=predict title="Quick check (2 of 3)"}
:::question
Why is it `defaultdict(list)` and not `defaultdict([])`?
:::
- [x] It needs a function to call, so that each new key gets a new list
- [ ] Both do the same, and `list` is only the clearer way to write it
- [ ] With `[]`, every key would get a list that cannot change
:::explain
`list` is a function that makes a new empty list each time it is called. `[]` would be one list, made once, and
Python refuses it: `first argument must be callable or None`.
:::
:::

:::step{type=predict title="Quick check (3 of 3)"}
:::question
`g = defaultdict(list)`, then `print(g["x"])`. What is in `g` now?
:::
- [ ] Nothing, printing does not change it
- [ ] Nothing, because it raised a `KeyError`
- [x] The key `x`, with an empty list
:::explain
Square brackets on a missing key create it, with a new empty list: we ran it, and `print(g)` then showed
`defaultdict(<class 'list'>, {'x': []})`. Use `"x" in g` or `g.get("x")` to ask without
creating anything.
:::
:::

:::step{type=deep-dive title="Go deeper: counter maths, setdefault, and GROUP BY"}
**Counters add up.** Two counters can be added and subtracted, which is handy for comparing months. We ran this in
the lab:

```python
march = Counter(["food", "food", "travel"])
april = Counter(["food", "bills"])
march + april             # Counter({'food': 3, 'travel': 1, 'bills': 1})
march - april             # Counter({'food': 1, 'travel': 1})
(march + april).total()   # 5
```

Subtraction drops anything that would go to zero or below (bills was 0 in March, minus 1). `.total()` (Python 3.10
and newer) adds up all the counts. `.update(items)` counts more items into an existing counter.

**setdefault.** Plain dictionaries have a method that does defaultdict's trick once:
`groups.setdefault("food", []).append("lunch")` gives back the list under food, creating it first if it is missing.
You will see it in older code. A defaultdict is clearer when every key works that way.

**Counting and grouping at scale.** The same two ideas run whole industries. In SQL, `SELECT category, COUNT(*)
FROM expenses GROUP BY category` is a Counter, run inside a database over millions of rows. In data analysis, the
pandas library's `value_counts()` and `groupby()` are the same jobs on tables. Python also has
`itertools.groupby`, which looks similar but only groups items that are **next to each other**, so it needs sorted
input; for everyday grouping, defaultdict is the safer choice.

**Hashable keys.** Counter and defaultdict are dictionaries, so their keys must be hashable: strings, numbers, and
tuples of those. To count pairs, count tuples: `Counter((e["category"], e["amount"]) for e in MONTH)`.
:::

:::step{type=recap title="What you can do now"}
You can now:

- Count anything in one line with `Counter(...)`, and read a missing count as 0.
- Rank counts with `sorted(c.items(), key=...)` when you need your own tie rule; `most_common` keeps ties in the
  order it first saw them.
- Group items into lists with `defaultdict(list)` and `append`, passing the function `list`, not a list.
- Spot the shared-list trap: `dict.fromkeys(keys, [])` gives every key the same list.

**One more problem, if you like:** [The words customers use most](/labs/challenges?chapter=d06-top-words), about twelve minutes. The text says only what must come out.

Next, chapter 13: functions in depth, with defaults, any number of arguments, and that famous trap.
:::

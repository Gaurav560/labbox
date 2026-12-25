:::step{type=story title="Can you write a whole loop in one line?"}
Here is a four-line loop you could already write: start an empty list, loop, check a condition, append. Python
programmers write that loop so often that the language has a shorter way to say it, in **one line** that reads
almost like English: "the amounts, for each amount in the week, if it is over 100".

And there is a second everyday question: sorting things that are not plain numbers. How do you sort expenses by
their amount? Words by their length? Customers by name? One small idea, the **key**, answers all of them.

:::mission
Write `large_expenses`, which picks out the big ones in one line, and `by_amount`, which sorts Pocket's expenses
biggest first.
:::
:::

:::step{type=concept title="Sorting by anything with key" file="11-sorting-and-comprehensions/spends.py" line="2-15"}
You know `sorted(amounts)` and `reverse=True` from chapter 8. Python sorts numbers by size, and text by the
alphabet (with one surprise, further down). But what if you want words by their **length**?

Sorting by one chosen value is older than Python. An **IBM card sorter** sorted punched cards. They look like the
loom's cards in chapter 5, but their holes stand for data, such as a customer's number, and not for a weaving
pattern. The machine read one chosen column of each card and dropped the card into one of thirteen pockets: twelve
for the twelve possible marks in a column, and one for cards that fitted none of them. It sorted hundreds of cards a
minute. To sort by a different thing, the operator chose a different column: exactly what `key` does.

:::photo{src="/lesson-images/python/card-sorter.webp" alt="An IBM 82 punched card sorter: a long grey machine with a row of open pockets for sorted cards" credit="leighklotz" license="CC BY 2.0" source="https://commons.wikimedia.org/wiki/File:IBM_82_Card_Sorter.jpg"}
An IBM 82 card sorter at the Computer History Museum. The row of open pockets along the front is where the cards landed, sorted by the one column the operator picked, the way key picks the one thing Python compares.
:::

```python
words = ["samosa", "pav", "biryani"]
sorted(words, key=len)      # ['pav', 'samosa', 'biryani']
```

`key=len` means: "before comparing two items, pass each one through `len`, and compare **those** answers". Python
compares 6, 3 and 7, puts them in order, and gives back the original words in that order. The key can be any
function that takes one item and gives back something comparable.

Now the surprise. For Python, **every capital letter comes before every small one** (you met this in chapter 4 with
`"Zebra"` and `"apple"`). So a list that mixes both comes out in an odd order, and a key puts it right:

```python
fruits = ["banana", "Apple", "cherry", "Date"]
sorted(fruits)                  # ['Apple', 'Date', 'banana', 'cherry']
sorted(fruits, key=str.lower)   # ['Apple', 'banana', 'cherry', 'Date']
```

`str.lower` is the `.lower()` you know from chapter 7, written as a function you can hand over: no brackets, because
you do not call it yourself, `sorted` does. Python compares the words in small letters, and gives them back exactly as
they were. Use it whenever you sort names that people typed.

Open `spends.py` and run it to see sorting and the rest of this chapter in action:

```bash run
cd /workspace/11-sorting-and-comprehensions && python3 spends.py
```

```text
[45, 80, 120, 300, 900]
[900, 300, 120, 80, 45]
[120, 45, 900, 300, 80]
[240, 90, 1800, 600, 160]
[120, 900, 300]
['pav', 'samosa', 'biryani']
```

Line three proves `sorted` left the original list alone. Lines four and five come from comprehensions, which you meet
later in this chapter.
:::

:::step{type=concept title="lambda: a tiny function, right where you need it"}
To sort expenses by their amount, you need a key function that takes one expense and gives back its amount. You
could write one with `def`:

```python
def get_amount(expense):
    return expense["amount"]

sorted(expenses, key=get_amount)
```

For a one-line job like that, Python lets you write the function **inline**, without a name. It is called a
**lambda**:

```python
sorted(expenses, key=lambda e: e["amount"])
```

Read `lambda e: e["amount"]` as "a function that takes `e` and gives back `e["amount"]`". Everything after the
colon is what it returns; there is no `return` word. Use lambdas for tiny jobs like keys; anything longer deserves
a proper `def` with a name.

To sort by two things, give back a **tuple**: Python compares tuples item by item, so
`key=lambda e: (e["category"], e["amount"])` sorts by category, and by amount within each category. And a minus
sign flips a number's order: `key=lambda e: -e["amount"]` puts the biggest first.
:::

:::step{type=example title="Worked example: biggest first, ties by name"}
Here is a sort with two rules, on a list of shop items:

```python
items = [
    {"name": "toast", "price": 15},
    {"name": "cake", "price": 40},
    {"name": "bun", "price": 15},
]
sorted(items, key=lambda i: (-i["price"], i["name"]))
# cake (40), then bun and toast (both 15, so alphabetical)
```

1. The key gives each item a tuple: cake becomes `(-40, "cake")`, toast `(-15, "toast")`, bun `(-15, "bun")`.
2. Python compares the first parts: -40 is the smallest, so cake comes first (the minus made "biggest price"
   come first).
3. Toast and bun tie on -15, so Python looks at the second part: `"bun"` comes before `"toast"`.

Two rules in one key. Your second task uses exactly this idea with expenses.
:::

:::step{type=try title="max and min take a key too" file="11-sorting-and-comprehensions/sorting.py" line="2-8"}
Often you do not need the whole list in order. You only want the biggest item, or the smallest. `max` and `min` do
that, and they take the same `key`.

Open `sorting.py`. At the top is `WEEK`: one week of Pocket's expenses, each one a dictionary. Ask for the biggest
expense, and for the name of the smallest:

```bash run
cd /workspace/11-sorting-and-comprehensions && python3 -c "from sorting import WEEK; print(max(WEEK, key=lambda e: e['amount'])); print(min(WEEK, key=lambda e: e['amount'])['name'])"
```

```text
{'name': 'rent', 'amount': 9000}
bus
```

1. The key says what to compare: the amounts. Without it, `max(WEEK)` stops with `TypeError: '>' not supported between
   instances of 'dict' and 'dict'`: Python cannot know which of two dictionaries is "bigger".
2. You get back the **whole item**, not its amount. That is why the first line shows the complete dictionary. Add
   `['name']` after the closing bracket, as in the second one, to read a single value from it.
3. If several items share the biggest amount, you get the first of them.
4. An empty list has no biggest item. `max` then stops with a `ValueError`, key or not, so check for an empty list
   first, as you did in `min_max` in chapter 10.

You will use this again in chapter 16 (the biggest expense in a pocket) and in the capstone.
:::

:::step{type=try title="zip and enumerate: two lists side by side, and a number in front" file="11-sorting-and-comprehensions/top_list.py" line="2-10"}
Something you have sorted often ends up as a **top list**: 1 rent, 2 books, 3 bus. And data does not always arrive as
dictionaries. Sometimes the names stand in one list, and the amounts in another. Python has a small helper for each of the
two. Open `top_list.py`:

```python
names = ["books", "rent", "bus"]
amounts = [120, 9000, 40]

for name, amount in zip(names, amounts):
    print(name, "cost", amount)

pairs = sorted(zip(names, amounts), key=lambda pair: -pair[1])
for place, pair in enumerate(pairs, start=1):
    print(place, pair[0], pair[1])
```

```bash run
cd /workspace/11-sorting-and-comprehensions && python3 top_list.py
```

```text
books cost 120
rent cost 9000
bus cost 40
1 rent 9000
2 books 120
3 bus 40
```

1. **`zip(names, amounts)`** goes through both lists at the same time. The first lap gets the first item of each, the
   second lap the second item of each. The two arrive as a tuple, so you can unpack them (chapter 10) right in the `for`
   line: `for name, amount in ...`.
2. Such pairs can be sorted like anything else. `pair[1]` is the amount, and the minus puts the biggest first.
3. **`enumerate(pairs, start=1)`** counts along while the loop runs: every lap gets a number and an item. Without
   `start=1` it begins at 0, like the positions of a list.

In chapter 5 you wrote `for i in range(len(week))` to have the position and the amount. Now you can write
`for i, amount in enumerate(week):` and get both at once. That is how you will see it in most Python code.

`zip` has one habit you must know. Here the amount of the bus is missing:

```bash run
cd /workspace/11-sorting-and-comprehensions && python3 -c "names = ['books', 'rent', 'bus']; amounts = [120, 9000]; print(list(zip(names, amounts))); print(list(zip(names, amounts, strict=True)))"
```

```text
[('books', 120), ('rent', 9000)]
Traceback (most recent call last):
  File "<string>", line 1, in <module>
ValueError: zip() argument 2 is shorter than argument 1
```

`zip` stops where the shorter list ends, and it does not say a word: the bus is simply gone. With `strict=True` Python
refuses instead. Write it whenever both lists must have the same length. (`list(...)` is only there to show the pairs: by
itself, `zip` hands them out one by one, when a loop asks for them.)
:::

:::step{type=concept title="List comprehensions: a loop in one line"}
Here is a loop you can already write, and the same thing as a **list comprehension**:

```python
# the loop
big = []
for a in amounts:
    if a > 100:
        big.append(a)

# the comprehension
big = [a for a in amounts if a > 100]
```

Read the comprehension in this order: **for** each `a` in `amounts`, **if** `a > 100`, **keep** `a`. The part at
the front is what goes into the new list; it can be any expression: `[a * 2 for a in amounts]` doubles every
amount, `[e["name"] for e in expenses]` picks out every name. The `if` part is optional.

Press Play to watch Python work through one:

:::diagram{name="comprehension-steps"}
For each item: test the condition, work out the expression, collect the answer.
:::

Comprehensions always build a **new** list; the original is never touched.
:::

:::step{type=predict title="Guess first"}
:::question
What is `[a // 100 for a in [120, 45, 900] if a > 100]`?
:::
- [ ] `[120, 900]`
- [ ] `[1, 0, 9]`
- [x] `[1, 9]`
:::explain
The `if` keeps only 120 and 900 (45 is not over 100). Then the expression at the front, `a // 100`, turns them
into `1` and `9`.
:::
:::

:::step{type=task task=large_expenses title="Your turn: the big ones, in one line"}
Open `sorting.py` and make `large_expenses(expenses, limit)` give back the **names** of the expenses whose amount
is greater than `limit`, in their original order. Each expense looks like `{"name": "rent", "amount": 9000}`.

With the week's expenses in the file, `large_expenses(WEEK, 500)` gives `["rent", "phone"]`. Try to write it as one
list comprehension.

```bash run
cd /workspace/11-sorting-and-comprehensions && python3 -c "from sorting import large_expenses, WEEK; print(large_expenses(WEEK, 500))"
```

Then press **Check**. It also tries a limit of `120`: books and lunch cost exactly 120, which is not *greater*, so
the answer is `["rent", "phone"]`.

The usual slips: keeping the whole dictionaries, so you see `[{'name': 'rent', 'amount': 9000}, {'name': 'phone',
'amount': 599}]` (the part at the front of a comprehension decides what goes into the new list, and here that is only
the name); or `>=`, which lets the 120s in.
:::

:::step{type=task task=by_amount title="Your turn: biggest first"}
In `sorting.py`, make `by_amount(expenses)` give back a **new** list of the expenses sorted by amount, biggest
first, and expenses with the same amount in alphabetical order of their name. The list it was given must not
change.

`[e["name"] for e in by_amount(WEEK)]` gives `["rent", "phone", "books", "lunch", "bus"]`: books and lunch both cost
120, so books comes first.

```bash run
cd /workspace/11-sorting-and-comprehensions && python3 -c "from sorting import by_amount, WEEK; print([e['name'] for e in by_amount(WEEK)])"
```

Then press **Check**.

Two slips worth seeing (we tried both):

- `key=lambda e: (e["amount"], e["name"])` with `reverse=True` reverses **both** rules, so the names come out
  backwards: `['rent', 'phone', 'lunch', 'books', 'bus']`. Use the minus sign on the amount only.
- `key=lambda e: e["amount"]` with `reverse=True` gives the right answer for `WEEK`, by luck: Python keeps
  equal items in their original order (see Go deeper), and books happens to come before lunch in `WEEK`. The
  check also sorts a list where toast comes before bun, and there this version answers toast, bun. A rule you
  need must be in the key.
:::

:::step{type=predict title="Quick check (1 of 3)"}
:::question
What does `sorted(["bb", "a", "ccc"], key=len, reverse=True)` give?
:::
- [ ] `["a", "bb", "ccc"]`
- [ ] `["ccc", "a", "bb"]`
- [x] `["ccc", "bb", "a"]`
:::explain
`key=len` compares lengths 2, 1 and 3; `reverse=True` puts the longest first.
:::
:::

:::step{type=predict title="Quick check (2 of 3)"}
:::question
What is `[n * n for n in range(4)]`?
:::
- [x] `[0, 1, 4, 9]`
- [ ] `[1, 4, 9, 16]`
- [ ] `[0, 2, 4, 6]`
:::explain
`range(4)` gives 0, 1, 2 and 3, and each is squared: 0, 1, 4, 9.
:::
:::

:::step{type=predict title="Quick check (3 of 3)"}
:::question
What does `lambda e: e["amount"]` give back for `{"name": "jelly", "amount": 15}`?
:::
- [ ] `"jelly"`
- [ ] The whole dictionary
- [x] `15`
:::explain
A lambda returns whatever comes after its colon: here, the value under `"amount"`.
:::
:::

:::step{type=deep-dive title="Go deeper: other comprehensions, and when not to use them"}
Comprehensions come in other shapes too:

```python
{a for a in amounts}                       # a set comprehension
{e["name"]: e["amount"] for e in WEEK}     # a dict comprehension
sum(a for a in amounts if a > 100)         # a generator: no list is even built
```

The last one is worth knowing: without square brackets, Python produces the values one at a time and `sum` adds
them as they come, so no list is ever stored. For very large data, that saves memory.

**When not to.** A comprehension is lovely for one simple filter and one simple expression. Once you need several
conditions, nested loops, or a comment to explain it, go back to a plain `for` loop: code is read far more often
than it is written, and a clear loop beats a clever line.

**Stable sorting.** Python's sort is *stable*: items that compare equal keep their original order, even with
`reverse=True`. That is why you can sort by name first and then by amount, and the names stay alphabetical
within each amount. It is also why the amount-only sort above looked right for `WEEK`.
:::

:::step{type=recap title="What you can do now"}
You can now:

- Sort by anything with `key=`, biggest first with `reverse=True` or a minus sign, and by two rules with a tuple.
- Sort names that mix capital and small letters with `key=str.lower`.
- Pick the biggest or smallest item with `max` and `min` and a `key`.
- Go through two lists side by side with `zip`, and number the laps of a loop with `enumerate`.
- Write tiny functions inline with `lambda`.
- Turn a filter-and-collect loop into one line: `[expr for x in items if condition]`.
- Know when a plain loop is clearer than a clever comprehension.

:::photo{src="/lesson-images/python/py-11-sketch.webp" alt="Sketchnote: Sorting and comprehensions. key= tells sorted what to compare; a list comprehension builds a new list in one line. Flow: for a in amounts, if a > 100, keep a * 2, collect it, a new list. Remember: sorted(words, key=len) sorts by length; lambda e: e[amount] is a tiny function; a tuple key sorts by two rules, minus amount then name; if a loop gets complicated, keep the plain for loop." ai="true"}
One page of notes for this chapter.
:::

**More small problems, if you like**, about twelve minutes each: [The longest practice streak](/labs/challenges?chapter=d16-streak) and [Booked hours](/labs/challenges?chapter=d09-merge-ranges). The text says only what must come out, and Check tells you whether it does.

Next, chapter 12: counting and grouping, with two tools from the standard library that count and group in one line.
:::

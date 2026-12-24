:::step{type=story title="Which customers came on both days?"}
A small bookshop keeps a list of who visited on Monday and who visited on Tuesday. The owner asks a simple question:
"Who came on **both** days?" With what you know, you would write a loop inside a loop, checking every Monday name
against every Tuesday name. It works. It is also slow and fiddly.

Python has a collection that answers that question in **one line**, and answers "is this name here?" almost
instantly even for millions of names. It also has a tiny collection for small, fixed groups of values, like a
date or a receipt line. Today: **sets** and **tuples**, two small tools with special powers.

:::mission
Write `common_items`, which finds what two lists share, and `min_max`, which gives back two answers at once.
:::
:::

:::step{type=concept title="Tuples: small groups that never change" file="10-tuples-and-sets/receipt_line.py" line="2-6"}
A **tuple** is like a list in round brackets, with one difference: it can never change. Open `receipt_line.py`:

```python
line = ("Veg sandwich", 2, 45.0)
name, quantity, price = line
print(name, "x", quantity, "=", quantity * price)
print(line[0], len(line))
line[1] = 3
```

Tuples are for a **fixed group** of values that belong together: one receipt line (name, quantity, price), a
point `(3, 4)`, a date `(2026, 11, 22)`. You read them by position like a list, but changing one fails.

The second line shows the best trick of tuples, **unpacking**: put several names on the left of `=`, and each
gets one value, in order. It reads far better than `line[0]`, `line[1]`, `line[2]`.

Run it:

```bash run
cd /workspace/10-tuples-and-sets && python3 receipt_line.py
```

```text
Veg sandwich x 2 = 90.0
Veg sandwich 3
Traceback (most recent call last):
  File "/workspace/10-tuples-and-sets/receipt_line.py", line 6, in <module>
    line[1] = 3
    ~~~~^^^
TypeError: 'tuple' object does not support item assignment
```

Unpacking worked, reading worked, changing failed, exactly as promised. That refusal is a feature: a tuple you
pass around cannot be changed by accident somewhere else.
:::

:::step{type=example title="Worked example: returning two answers"}
Here is where tuples shine every day. A function can only `return` one value, but that value can be a tuple, so
a function can effectively give back **several answers**:

```python
def first_and_last(names):
    if not names:
        return (None, None)
    return (names[0], names[-1])

first, last = first_and_last(["Asha", "Ravi", "Meera"])
print(first, last)     # Asha Meera
```

1. The function packs two values into one tuple.
2. The caller unpacks them straight into two names.
3. For an empty list there is no first or last, so it returns `(None, None)`: still two values, so the caller's
   unpacking still works.

Python also has `min(...)` and `max(...)` built in: `min([72, 45, 90])` is `45` and `max(...)` is `90`. On an
empty list they stop with `ValueError: min() iterable argument is empty`, which is why an empty check comes
first. (An **iterable** is anything you can go through with a `for` loop: a list, a tuple, a string. You will meet the
word in many of Python's messages.)

A neat bonus of unpacking: swapping two variables needs no temporary variable. `a, b = b, a` swaps them.
:::

:::step{type=task task=min_max title="Your turn: smallest and largest together"}
Open `sets_tuples.py` and make `min_max(numbers)` give back a tuple `(smallest, largest)`, or `(None, None)` for
an empty list.

`min_max([72, 45, 90])` gives `(45, 90)`, and `min_max([])` gives `(None, None)`.

```bash run
cd /workspace/10-tuples-and-sets && python3 -c "from sets_tuples import min_max; low, high = min_max([72, 45, 90]); print(low, high)"
```

Then press **Check**.

The usual slips: calling `min` and `max` before the empty check (the `ValueError` above); returning `None`
alone for an empty list, which breaks the caller's `low, high = ...` with
`TypeError: cannot unpack non-iterable NoneType object`; or returning `(max, min)` the wrong way round.
:::

:::step{type=concept title="Sets: each thing once, and instant questions" file="10-tuples-and-sets/visits.py" line="2-9"}
A **set** is a collection where every item appears **at most once**, and order does not exist. You write it with
curly braces, or make one from a list with `set(...)`:

```python
{1, 2, 2, 3}           # {1, 2, 3}: the extra 2 simply vanishes
set(["pen", "pen"])    # {'pen'}
```

Three things make sets special:

- **No duplicates.** Turning a list into a set removes repeats.
- **No order.** A set has no first item and no positions. A set of strings may even print in a different order
  each time the program runs (we ran `print({"Asha", "Ravi", "Meera"})` three times and got three orders), so
  when you want a predictable order, wrap it in `sorted(...)`.
- **Set maths.** Sets understand "both", "either" and "only". Here `a` is the set of Monday's visitors, and `b` the set
  of Tuesday's:

| Code | Means | Answer |
|---|---|---|
| `a & b` | in both | `{'Meera', 'Ravi'}` |
| `a \| b` | in either | `{'Asha', 'Kabir', 'Meera', 'Ravi'}` |
| `a - b` | in `a` but not in `b` | `{'Asha'}` |

Each answer is a set again, as its curly braces show. So its items can stand in another order on your screen, and when
you want a list in alphabetical order, you write `sorted(a & b)`.

:::picture{name="guest-list"}
A set is a guest list: each name is on it once, and nobody cares in which order the names were written.
:::
:::

:::step{type=try title="Who came when?" file="10-tuples-and-sets/visits.py" line="2-9"}
Run the shop's question:

```bash run
cd /workspace/10-tuples-and-sets && python3 visits.py
```

```text
4 3
['Asha', 'Meera', 'Ravi']
both days: ['Meera', 'Ravi']
either day: ['Asha', 'Kabir', 'Meera', 'Ravi']
only Monday: ['Asha']
```

The first line says it all: four visits on Monday, but only three different people, because Asha came twice.
Every question after that is one line.

Now ask one of your own: who came on all three days? Below `tuesday`, add the line `wednesday = ["Meera", "Kabir"]`. At
the end of the file, print the sorted answer of three sets with two `&` between them. It should be `['Meera']`. (You can
leave both lines in: no check reads `visits.py`.)

:::photo{src="/lesson-images/python/venn-window.webp" alt="A stained glass window with three overlapping coloured circles, in memory of John Venn" credit="Schutz (window by Maria McClafferty)" license="CC BY-SA 2.5" source="https://commons.wikimedia.org/wiki/File:Venn-stainedglass-gonville-caius.jpg"}
John Venn drew overlapping circles like these in 1880 to show what belongs to both groups, to either, or to only one: exactly what &, | and - just did. His Cambridge college remembers him with this window.
:::
:::

:::step{type=try title="A set that grows: have I seen this before?" file="10-tuples-and-sets/first_visit.py" line="2-16"}
Up to now each set was made in one go, from a finished list. A set can also grow, one item at a time. That is how
programs answer one of the most common questions there is: **have I seen this before?**

The shop wants to greet everybody who comes for the first time today. Open `first_visit.py`:

```python
visits = ["Asha", "Ravi", "Asha", "Meera", "Ravi"]
seen = set()

for name in visits:
    if name in seen:
        print(name, "again")
    else:
        print(name, "is new")
        seen.add(name)

print(len(seen), "different people")

seen.discard("Ravi")
seen.discard("Kabir")
print(sorted(seen))
```

```bash run
cd /workspace/10-tuples-and-sets && python3 first_visit.py
```

```text
Asha is new
Ravi is new
Asha again
Meera is new
Ravi again
3 different people
['Asha', 'Meera']
```

1. `seen = set()` makes an **empty** set. You cannot write `{}` for it: empty curly braces make an empty dictionary
   (chapter 9).
2. `seen.add(name)` puts one item into the set. If it is in there already, nothing changes, because a set keeps each
   item once. (Lists have `append`, sets have `add`: a set has no end where something could be appended.)
3. `name in seen` is the quick question. When Asha comes back, she is in the set, so the program prints `Asha again`.
4. `seen.discard("Ravi")` takes an item out. Kabir was never in the set, and `discard` does not mind that. The method
   `remove` is stricter: `seen.remove("Kabir")` stops with `KeyError: 'Kabir'`.
:::

:::step{type=predict title="Guess first"}
:::question
What does `sorted(set([3, 1, 3, 2, 1]))` give?
:::
- [ ] `[3, 1, 2]`
- [x] `[1, 2, 3]`
- [ ] `[1, 1, 2, 3, 3]`
:::explain
The set keeps each number once (`{1, 2, 3}`), and `sorted` turns it into a list in order. Note that the original
order, 3 then 1, is lost: sets do not keep order. When you need "each once, in the original order", use the loop
from chapter 8 instead.
:::
:::

:::step{type=task task=common_items title="Your turn: what both lists share"}
In `sets_tuples.py`, make `common_items(a, b)` give back a **sorted list** of the items that appear in both
lists, each once.

`common_items(["bread", "cookie", "mint"], ["mint", "bread", "jelly"])` gives `["bread", "mint"]`, and
`common_items([1, 2, 2, 3], [2, 2, 4])` gives `[2]`.

Three moves: turn both into sets, keep what is in both, and give back a sorted list. (`sorted` accepts a set
and always gives back a list.)

```bash run
cd /workspace/10-tuples-and-sets && python3 -c "from sets_tuples import common_items; print(common_items(['bread', 'cookie', 'mint'], ['mint', 'bread', 'jelly']))"
```

Then press **Check**. The usual slips: returning the set itself (the check wants a sorted list), or
`list(...)` without `sorted`, which gives the right items in an unpredictable order.
:::

:::step{type=concept title="Why sets are so fast"}
Remember chapter 8's warning, that `in` on a list checks the items one by one? A set does not search: like a
dictionary's keys (chapter 9), it uses each item's **hash** to jump straight to where the item would be. Here is
the difference, measured on the lab machine: the numbers 0 to 99,999 in a list and in a set, and the question
`99_999 in ...` asked 1,000 times. (`99_999` is how Python lets you write 99,999 with a separator.) That number
is the last one, so the list must check all 100,000 items every time:

| Collection | Time for 1,000 lookups |
|---|---|
| a set | 0.025 milliseconds |
| a list | 827 milliseconds |

That is over **30,000 times faster**. The exact times change from run to run and machine to machine; the
enormous gap does not. For three items you will never notice. For a list of every customer, every
order, every word in a book, it is the difference between instant and painfully slow.

So the rule of thumb: when the main question is "is this thing in my collection?", use a set.
:::

:::step{type=predict title="Quick check (1 of 3)"}
:::question
Which line fails?
:::
- [x] `t = (1, 2, 3); t[0] = 9`
- [ ] `t = (1, 2, 3); print(t[0])`
- [ ] `a, b, c = (1, 2, 3)`
:::explain
Tuples cannot change, so assigning to `t[0]` raises a `TypeError`. Reading and unpacking are fine.
:::
:::

:::step{type=predict title="Quick check (2 of 3)"}
:::question
What is `len({"pen", "pen", "mint"})`?
:::
- [x] `2`
- [ ] `3`
:::explain
A set keeps each item once, so the second `"pen"` disappears: two items.
:::
:::

:::step{type=predict title="Quick check (3 of 3)"}
:::question
`a = {1, 2, 3}` and `b = {2, 3, 4}`. What is `sorted(a - b)`?
:::
- [ ] `[4]`
- [x] `[1]`
- [ ] `[1, 4]`
:::explain
`a - b` is "in `a` but not in `b`": only `1`. The items in either but not both would be `a ^ b`, which is `{1, 4}`.
:::
:::

:::step{type=deep-dive title="Go deeper: the comma makes the tuple"}
A surprise: the brackets do not make a tuple, the **comma** does.

```python
type((45, 90))    # <class 'tuple'>
type((45))        # <class 'int'>: just a number in brackets
type((45,))       # <class 'tuple'>: one item needs a trailing comma
```

That is also why `a, b = 1, 2` works without any brackets: `1, 2` is already a tuple.

One more thing worth knowing: sets can only hold values that never change (like dictionary keys): numbers, strings,
tuples. A set of lists is not allowed. That is the price of being fast.
:::

:::step{type=recap title="What you can do now"}
You can now:

- Group fixed values in a tuple, read them by position, and unpack them into names.
- Return several answers from one function as a tuple, and swap values with `a, b = b, a`.
- Remove duplicates and ask "both / either / only" with sets and `& | -`.
- Start with `set()`, let it grow with `add`, and take an item out with `discard`.
- Choose a set when the main question is "is it in there?", because it is thousands of times faster than a list.

:::photo{src="/lesson-images/python/py-10-sketch.webp" alt="Sketchnote: Tuples and sets. A tuple is a fixed group of values that never changes; a set holds each item once, with no order. Flow: Monday visitors, set(monday), and set(tuesday), sorted, both days Meera and Ravi. Remember: low, high = min_max(nums) unpacks a tuple; a and b in both, a or b in either, a minus b only in a; a set has no order, use sorted() to show it; in on a set is fast, on a long list it is slow." ai="true"}
One page of notes for this chapter.
:::

Next, chapter 11: sorting and comprehensions, the shortest way to reshape a whole list.
:::

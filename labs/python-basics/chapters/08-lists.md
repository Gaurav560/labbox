:::step{type=story title="How does your music app know what plays next?"}
Your music app has a queue. Your chat app has a list of messages. A shop has a cart. A cricket scoreboard has
the batting order. Different apps, the same idea underneath: **many things, kept in order, in one place**.

Before music apps, there was the **jukebox**: a machine in a café or a hall, holding dozens of records in
numbered slots. You put in a coin and pressed the number of a song, and it joined the line of songs waiting to
play. Numbered slots, and a line of choices played in order: both are lists.

:::photo{src="/lesson-images/python/jukebox.webp" alt="An old wooden jukebox cabinet with a glass window and chrome bars, standing in a wood-panelled room" credit="Ɱ" license="CC BY-SA 4.0" source="https://commons.wikimedia.org/wiki/File:Wurlitzer_jukebox.jpg"}
A Wurlitzer jukebox. Behind the glass sit its records, each in a numbered slot, the way each item in a Python list sits at a numbered position.
:::

In Python that idea is a **list**, and you have already met small ones: `[120, 80, 100]`. Today you see how
lists really behave: how to add and remove things, how to sort them, and one famous surprise that catches
almost every beginner (and plenty of professionals).

:::mission
Write `remove_duplicates`, which keeps each item once, and `top_n`, which finds the biggest amounts without
spoiling the original list.
:::
:::

:::step{type=concept title="A list keeps many values in order"}
A list is written with square brackets, items separated by commas:

```python
cart = ["rice", "mint", "bread"]
amounts = [120, 45, 900]
mixed = ["rice", 15, True]      # allowed, but rarely a good idea
empty = []
```

Strings and lists are both **sequences**: things in a fixed order, each with a position. So `len`, positions, slices
and `in`, which you learned for strings in chapter 7, work on lists in the same way:

```python
len(cart)        # 3
cart[0]          # "rice": positions start at 0
cart[-1]         # "bread": the last one
cart[1:3]        # ["mint", "bread"]: a slice is a new list
"rice" in cart   # True
```

The methods are another matter. `.upper()`, `.strip()` and `.split()` belong to texts, and a list does not have them:
`cart.upper()` stops with `AttributeError: 'list' object has no attribute 'upper'`. A list has methods of its own, and
you meet them in a moment.

And there is one big difference. Strings never change. Lists **can**: you can add, remove and replace items in
the same list. Programmers say lists are **mutable**.

:::picture{name="egg-box"}
A list is like an egg box: numbered slots in a row, and you can take out or put in an egg at any slot.
:::
:::

:::step{type=try title="Fill a cart" file="08-lists/cart.py" line="2-12"}
Open `cart.py`. It changes one cart, and looks at it after every change:

```python
cart = ["rice", "mint", "bread"]
print(cart, len(cart))

cart.append("eggs")
print(cart)

cart.remove("mint")
print(cart)

print(cart[0], cart[-1], cart[1:3])
print("rice" in cart, "salt" in cart)
```

What do you think is in the cart at the end? Run it:

```bash run
cd /workspace/08-lists && python3 cart.py
```

```text
['rice', 'mint', 'bread'] 3
['rice', 'mint', 'bread', 'eggs']
['rice', 'bread', 'eggs']
rice eggs ['bread', 'eggs']
True False
```

Follow the cart as it changes: `append("eggs")` added at the end, `remove("mint")` took the mint out, and the
whole time it was the **same list**, changing in place.

Now add two lines of your own at the end of the file: `cart.insert(0, "salt")`, and under it `print(cart)`. What will the
last line show? Guess before you run it. (You can leave both lines in: no check reads `cart.py`.)
:::

:::step{type=concept title="The list toolbox"}
Here are the tools you will use every day. All of them change the list in place:

| Code | Does | `cart` afterwards (from `["rice", "mint"]`) |
|---|---|---|
| `cart.append("eggs")` | adds at the end | `["rice", "mint", "eggs"]` |
| `cart.insert(0, "salt")` | adds at a position | `["salt", "rice", "mint"]` |
| `cart.remove("rice")` | removes the first match | `["mint"]` |
| `cart.pop()` | removes the last and gives it back | `["rice"]`, and gives back `"mint"` |
| `del cart[0]` | removes the item at a position | `["mint"]` |
| `cart[0] = "cookie"` | replaces one item | `["cookie", "mint"]` |
| `cart.extend(["jam", "salt"])` | adds several | `["rice", "mint", "jam", "salt"]` |

Two things to know:

- `remove` and `cart[5]` on an item or a position that does not exist both stop with an error:
  `ValueError: list.remove(x): x not in list` and `IndexError: list index out of range`. Check with `in` or `len`
  first when you are not sure.
- These methods change the list and give back `None` (except `pop`, which gives back what it took). So
  `cart = cart.append("x")` is a classic bug: it stores `None` in `cart`.
:::

:::step{type=example title="Worked example: build a new list as you go"}
Very often you do not change a list: you **build a new one** from it, with a loop and `append`. Here is a
function that keeps only the big expenses:

```python
def big_ones(amounts):
    result = []
    for amount in amounts:
        if amount > 500:
            result.append(amount)
    return result

big_ones([120, 900, 45, 600])    # gives back [900, 600]
```

It is chapter 5's before / inside / after pattern, with a list as the answer:

1. **Before:** an empty list, `result = []`.
2. **Inside:** for each amount, `append` it when it passes the test.
3. **After:** return the finished list. The original list is untouched.

The order is kept, because the loop visits the items in order and `append` always adds at the end.
:::

:::step{type=predict title="Guess first"}
:::question
In the loop above, the test is `if amount > 500`. Which test would keep each item **only once**, building the
`result` list as you go?
:::
- [ ] `if amount in amounts`
- [ ] `if result.count(amount) > 1`
- [x] `if amount not in result`
:::explain
`result` holds what you have kept so far. Append an item only when it is **not in** `result` yet, and every
item lands there once, in the order it first appeared. (`result.count(amount)` says how often the amount
stands in `result`. In an empty list that is 0, never more than 1, so that test would let nothing in at all.)
:::
:::

:::step{type=task task=remove_duplicates title="Your turn: each item once"}
Open `lists.py` and make `remove_duplicates(items)` give back a new list with each item once, in the order
they first appeared. The list it was given stays as it was.

`remove_duplicates([3, 1, 3, 2, 1])` gives `[3, 1, 2]`, and `remove_duplicates(["rice", "cookie", "rice"])` gives
`["rice", "cookie"]`.

```bash run
cd /workspace/08-lists && python3 -c "from lists import remove_duplicates; print(remove_duplicates([3, 1, 3, 2, 1]))"
```

Then press **Check**.

The usual slips: testing `if item in items` (every item is in the list it came from, so everything is kept);
or, if you already know sets, `list(set(items))`. A set removes duplicates but does not promise any order: we got
`[1, 2, 3]` for the numbers above, not `[3, 1, 2]`. Chapter 10 explains why.
:::

:::step{type=concept title="Sorting, and a list with two names" file="08-lists/same_list.py" line="2-5"}
Python can sort a list in two ways, and the difference matters:

```python
amounts = [300, 45, 900]
sorted(amounts)          # gives back a NEW list: [45, 300, 900]; amounts is unchanged
amounts.sort()           # sorts amounts ITSELF, and gives back None
```

Add `reverse=True` to either one for biggest first. And remember the classic bug from the toolbox:
`result = amounts.sort()` stores `None`.

Now the famous surprise. Open `same_list.py`:

```python
mine = ["rice", "mint"]
yours = mine
yours.append("cake")
print(mine)
```

Did you expect `["rice", "mint"]`? It prints `['rice', 'mint', 'cake']`. The line `yours = mine` does **not**
copy the list. It gives the **same** list a second name. Both names point at one list in memory, so a change
through one name shows through the other.

:::diagram{name="shared-list"}
Two names, one list: = shares it; a.copy() makes a second, separate list.
:::

When you really want a separate list, ask for a copy: `yours = mine.copy()` (or `sorted(mine)`, which also
makes a new list). This matters most inside functions: a function that sorts the list it was given changes the
caller's list too, which is rude and causes very confusing bugs.
:::

:::step{type=try title="See two names, one list" file="08-lists/same_list.py" line="2-5"}
Run it and see for yourself:

```bash run
cd /workspace/08-lists && python3 same_list.py
```

```text
['rice', 'mint', 'cake']
```

Now change `yours = mine` to `yours = mine.copy()` and run it again: `mine` stays `['rice', 'mint']`. One method
call, two completely different programs. (You can leave the copy in: no check reads `same_list.py`.)
:::

:::step{type=task task=top_n title="Your turn: the biggest amounts"}
In `lists.py`, make `top_n(numbers, n)` give back the `n` biggest numbers, biggest first, **without changing**
the list it was given.

`top_n([72, 45, 90, 66], 2)` gives `[90, 72]`. Asking for more than there are gives them all, still the biggest
first: `top_n([5, 1], 5)` gives `[5, 1]`. And `n = 0` gives `[]`.

You need two tools from this chapter: a sort that makes a **new** list, biggest first, and a slice that keeps
the first `n` items.

```bash run
cd /workspace/08-lists && python3 -c "from lists import top_n; m = [72, 45, 90, 66]; print(top_n(m, 2), m)"
```

The second thing printed must still be `[72, 45, 90, 66]`. Then press **Check**.

The usual slips (we tried them): `numbers.sort(reverse=True)`, which gives the right answer but reorders the
caller's list (the check notices); `sorted(numbers)[:n]`, which keeps the *smallest* `n`; and
`sorted(numbers)[-n:]`, which looks clever but gives `[72, 90]` (smallest first) and, for `n = 0`, the whole
list, because `[-0:]` is the same as `[0:]`.
:::

:::step{type=predict title="Quick check (1 of 3)"}
:::question
What does `nums = [3, 1, 2]; result = nums.sort(); print(result)` print?
:::
- [ ] `[1, 2, 3]`
- [x] `None`
- [ ] `[3, 1, 2]`
:::explain
`.sort()` sorts the list itself and gives back `None`. Use `sorted(nums)` when you want the sorted list as a
value.
:::
:::

:::step{type=predict title="Quick check (2 of 3)"}
:::question
After `a = [1, 2]`, `b = a`, `b.append(3)`, what is `a`?
:::
- [x] `[1, 2, 3]`
- [ ] `[1, 2]`
:::explain
`b = a` gives the same list a second name. Appending through `b` changes the one list both names share.
:::
:::

:::step{type=predict title="Quick check (3 of 3)"}
:::question
What is `[10, 20, 30, 40][1:3]`?
:::
- [ ] `[10, 20, 30]`
- [ ] `[20, 30, 40]`
- [x] `[20, 30]`
:::explain
The slice starts at position 1 (`20`) and stops before position 3: `[20, 30]`.
:::
:::

:::step{type=deep-dive title="Go deeper: why in gets slow, and lists inside lists"}
**How `in` works on a list.** To answer `"x" in my_list`, Python checks the items one by one from the start.
For three items, that is instant. For a million items checked a million times, it adds up. In chapter 10 you
will meet **sets**, which answer `in` almost instantly however big they are, and see real timings.

**Lists inside lists.** An item of a list can itself be a list, like the weeks of a month in chapter 5. That is how you
store a small table:

```python
week = [["Mon", 120], ["Tue", 450]]
week[1]        # ["Tue", 450]
week[1][0]     # "Tue"
```

Read `week[1][0]` left to right: the item at 1, then *its* item at 0. In chapter 9 you will see a clearer way
to store records like these, with names instead of positions.

**Copies of copies.** `.copy()` makes a **shallow** copy: a new outer list, but the inner lists are still
shared. We tried it: after `a = [[1], [2]]`, `b = a.copy()` and `b[0].append(9)`, `a` is `[[1, 9], [2]]`. For
lists of lists, `copy.deepcopy(...)` (from the `copy` module, `import copy` first) copies everything. You will rarely need it; when a change
seems to appear in two places at once, remember this page.
:::

:::step{type=recap title="What you can do now"}
You can now:

- Make lists, read them by position and slice, and ask `in`.
- Change a list in place with `append`, `insert`, `remove`, `pop` and `[i] = ...`.
- Build a new list with a loop and `append`, keeping the order.
- Sort with `sorted(...)` (new list) or `.sort()` (in place, gives back `None`), and copy before you change a
  list someone gave you, because `b = a` is one list with two names.

:::photo{src="/lesson-images/python/py-08-sketch.webp" alt="Sketchnote: Lists. A list keeps values in order, at positions from 0; unlike a string, a list can change in place. Flow: result = [], for item in items, test the item, result.append(item), return result. Remember: sorted(a) gives a new list, a.sort() gives back None; b = a is one list with two names; a.copy() makes a second, separate list; never change a list a caller gave you, copy it." ai="true"}
One page of notes for this chapter.
:::

**More small problems, if you like**, about ten minutes each: [The runner-up score](/labs/challenges?chapter=d04-second-best) and [Whose turn on call?](/labs/challenges?chapter=d08-rotate). The text says only what must come out, and Check tells you whether it does.

Next, chapter 9: dictionaries, where you find things by name instead of by position.
:::

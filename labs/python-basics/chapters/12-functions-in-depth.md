:::step{type=story title="How can print take one thing, or five, or none?"}
`print("hi")` takes one value. `print("a", 1, True, 2.5)` takes four. `print()` takes none, and prints an empty
line. And `print("a", "b", sep="-")` takes a setting by **name**. Your functions from chapter 2 could only do one
of those things: a fixed number of inputs, in a fixed order.

Today you learn the tricks `print` uses: **defaults**, **named arguments**, and **any number of arguments**. You
also meet one of the most famous traps in Python, one that has fooled experienced developers in real products,
and you will fix it yourself.

:::mission
Fix `add_item`, a function with a famous hidden bug, and write `total`, which adds any number of prices and takes
an optional discount by name.
:::
:::

:::step{type=concept title="Defaults and named arguments"}
A parameter can have a **default value**, used when the caller leaves it out:

```python
def greet(name, greeting="Hello"):
    return f"{greeting}, {name}!"

greet("Asha")                       # 'Hello, Asha!'
greet("Asha", "Namaste")            # 'Namaste, Asha!'
greet(greeting="Hi", name="Ravi")   # 'Hi, Ravi!'
```

The last call uses **named arguments** (also called keyword arguments): you say which parameter gets which value,
so the order no longer matters. Named arguments make calls easier to read, especially for settings:
`total(100, 50, discount=10)` says what 10 means; `total(100, 50, 10)` does not.

Two rules, and what Python says when you break them (we tried both):

- Parameters with defaults come **after** those without. `def g(a=1, b):` stops with
  `SyntaxError: parameter without a default follows parameter with a default`.
- In a call, named arguments come **after** the plain ones. `print(sep="-", "a")` stops with
  `SyntaxError: positional argument follows keyword argument`. ("Positional" means given by position, the plain
  kind; "keyword" is Python's word for named.)
:::

:::step{type=example title="Worked example: any number of arguments"}
Put a `*` before a parameter, and it collects **all** the plain arguments into one tuple:

```python
def average_of(*numbers):
    if not numbers:
        return 0
    return sum(numbers) / len(numbers)

average_of(10, 20)          # 15.0
average_of(1, 2, 3, 4)      # 2.5
average_of()                # 0
```

1. `*numbers` collects whatever was passed: `(10, 20)`, then `(1, 2, 3, 4)`, then `()`.
2. Inside, `numbers` is an ordinary tuple, so `sum`, `len` and loops all work.

Now the clever part. Any parameter written **after** the `*` parameter can only be given **by name**, because all
the plain arguments were already swallowed by the star:

```python
def show(*args, sep=" "):
    ...
```

(The three dots stand for the body of the function: what it does is not important here.) That is exactly how `print(..., sep="-")` works. It also protects callers from mistakes: in the next task,
`total(100, 50, 10)` adds 10 as a third price, and only `discount=10` means a discount.
:::

:::step{type=task task=total title="Your turn: any number of prices"}
Open `functions.py` and write `total(*prices, discount=0)`: the sum of all the prices, minus `discount` percent,
rounded to 2 decimals, always a float.

- `total(100, 50)` gives `150.0`.
- `total(100, 50, discount=10)` gives `135.0` (10% off 150).
- `total(100, 50, 10)` gives `160.0`: 10 is a third price here, because the discount can only be given by name.
- `total()` gives `0.0`.

```bash run
cd /workspace/12-functions-in-depth && python3 -c "from functions import total; print(total(100, 50), total(100, 50, discount=10), total(100, 50, 10), total())"
```

It should print `150.0 135.0 160.0 0.0`. (Did you notice the folder? It is called `12-functions-in-depth`, and this is
chapter 13. Chapter 12 joined the course later, in a folder with the number 11b, and the other folders kept their old
names. So from here on, a folder's number is one lower than its chapter's.)

Then press **Check**. It also tries `total(10, discount=33)`, which is `6.7` (33% off 10 is 6.70), and
`total(0.99, 0.99, 0.99, discount=33)`, which is `1.99`. So round only once, at the very end: with every price rounded
first, it would be `1.98`.

"Minus 10 percent" means multiply by `(1 - 10 / 100)`, which is 0.9. The usual slip is subtracting the number
itself: `sum(prices) - discount` gives `140` for the second example, ten rupees off instead of ten percent. And
because `discount / 100` is a float, the multiply version always gives back a float, even for `total()`.
:::

:::step{type=concept title="Where do names live?" file="12-functions-in-depth/scope.py" line="2-12"}
Open `scope.py`. There is a `total` outside the function, and another `total` inside it:

```python
total = 100


def add_tip(amount):
    total = amount + 10
    print("inside:", total)
    return total


add_tip(50)
print("outside:", total)
```

Before you run it: does `add_tip(50)` change the outside `total` to 60?

```bash run
cd /workspace/12-functions-in-depth && python3 scope.py
```

```text
inside: 60
outside: 100
```

No. A variable created inside a function is **local**: it lives only while the function runs, and it is a
different variable from any outside one with the same name. The function's `total` is born when `add_tip` starts
and disappears when it returns. That separation is a gift: you can name things inside a function freely without
breaking the rest of your program.

But what if the function should **add to** the outside `total`? Try what everybody tries first: in the function, change
`total = amount + 10` to `total = total + amount`, save, and run the file again. Python stops, with this last line:

```text
UnboundLocalError: cannot access local variable 'total' where it is not associated with a value
```

Read it slowly. `total = ...` stands in the function, so `total` is a local name there, on both sides of the `=`. The
right side is worked out first, and at that moment the local `total` has no value yet. The outside one does not help: the
function's own name hides it.

The clean way for a function to affect the outside world is the one you already know: hand it what it needs as an
argument, let it **return** the new value, and let the caller store that. (Put the line back as it was, or leave it: no
check reads `scope.py`.)
:::

:::step{type=concept title="The famous trap: a default list" file="12-functions-in-depth/functions.py" line="4-7"}
Now the trap. Open `functions.py` and look at `add_item`:

```python
def add_item(item, basket=[]):
    basket.append(item)
    return basket
```

It looks harmless: "add the item to the basket, or to a new empty basket if none was given". Call it twice:

```python
add_item("mint")     # ['mint']
add_item("bread")    # ['mint', 'bread']   ... wait, what?
```

The second customer got the first customer's mint! Here is why. A default value is created **once**, when Python
reads the `def` line, not each time the function is called. A value that can change in place, like a list, is
called **mutable** (chapter 8), and that is why this trap is called "the mutable default". So every call without a basket shares the **same**
list, and it keeps growing. It is chapter 8's "two names, one list", hidden inside a function.

:::diagram{name="default-list"}
The default list is made once, when def runs, and every call without a basket shares it.
:::

The standard fix is a pattern every Python developer knows: use `None` as the default, and make a fresh list
**inside** the function when nothing was given:

```python
def log(message, history=None):
    if history is None:
        history = []
    history.append(message)
    return history
```

`is None` is the right way to ask "was nothing given?". A new list is now made on every call that needs one.
:::

:::step{type=predict title="Guess first"}
:::question
With the buggy `add_item`, what does a **third** call, `add_item("eggs")`, give back?
:::
- [ ] `['eggs']`
- [ ] An error
- [x] `['mint', 'bread', 'eggs']`
:::explain
All three calls share the one default list made when `def` ran, so it keeps everything ever added to it. It
gets stranger: we printed all three calls on one line, `print(add_item("mint"), add_item("bread"),
add_item("eggs"))`, and saw `['mint', 'bread', 'eggs']` three times. All three answers are the same list, and by
the time `print` shows them, it holds all three items.
:::
:::

:::step{type=task task=add_item title="Your turn: fix the basket that never empties"}
Fix `add_item` in `functions.py`, so every call without a basket starts with its own, new, empty basket.

- `add_item("mint")` gives `["mint"]`, and then `add_item("bread")` gives `["bread"]`.
- With a basket given, it still adds to that basket: `add_item("jelly", ["mint"])` gives `["mint", "jelly"]`.

Use the pattern from the trap step.

```bash run
cd /workspace/12-functions-in-depth && python3 -c "from functions import add_item; print(add_item('mint')); print(add_item('bread'))"
```

Then press **Check**.

The usual slip: `if not basket:` instead of `if basket is None:`. It passes the first two lines, but a caller who
passes their own **empty** basket loses it: `not []` is also `True`, so the function makes a new list, and we
saw the caller's basket stay `[]`. `is None` asks exactly "was nothing given?". The check tries an empty basket too.
:::

:::step{type=concept title="Type hints: say what goes in and what comes out" file="12-functions-in-depth/hints.py" line="2-17"}
You have written more than twenty functions by now. In a month you will come back to one of them and ask: does it want a
list or a dictionary? And what does it give back when there is nothing to find? You would have to read its whole body
again. Python lets you write the answers down, right where the function begins. Open `hints.py`:

```python
def cheapest(prices: dict[str, float]) -> str | None:
    """Give back the name with the lowest price, or None when there are no prices."""
    if not prices:
        return None
    return min(prices, key=lambda name: prices[name])
```

The notes in the first line are **type hints**. After a parameter come a colon and the type it should have. After the arrow
`->` comes the type that the function gives back:

| Hint | Read it as |
|---|---|
| `amount: int` | a whole number |
| `names: list[str]` | a list of texts |
| `prices: dict[str, float]` | a dictionary: the keys are texts, the values are numbers |
| `percent: float = 10` | a number, and 10 if the caller leaves it out |
| `-> str \| None` | gives back a text, or `None` |

(Where a hint says `float`, a whole number is fine too.) The text in three quotes is the **docstring**: one sentence that
says what the function does.

Now the interesting question: does Python check the hints? `double` in the same file asks for an `int`, and line 15 gives it
a text. What will happen? Guess, then run it:

```bash run
cd /workspace/12-functions-in-depth && python3 hints.py
```

```text
90
4545
pen
Help on function cheapest in module __main__:

cheapest(prices: dict[str, float]) -> str | None
    Give back the name with the lowest price, or None when there are no prices.
```

No complaint at all. `"45" * 2` is `4545`, just as it would be without hints: Python reads them and does not act on them.
Then who are they for?

1. **For people.** The last lines come from `help(cheapest)`. It shows the first line and the docstring, so nobody has to
   read the body to use the function.
2. **For tools.** A type checker reads your code without running it, and compares every call with the hints. The best known
   one is `mypy`. (It is a package, and chapter 17 shows how to install packages.)
3. **For libraries.** Some, such as the web framework FastAPI, read the hints while your program runs, and use them to
   check the data that comes in.

We gave this file to `mypy`. It found the mistake in line 15, without running anything:

```text
hints.py:15: error: Argument 1 to "double" has incompatible type "str"; expected "int"  [arg-type]
Found 1 error in 1 file (checked 1 source file)
```

Try it on a function you know. How would the first line of chapter 8's `top_n(numbers, n)` look with hints? Write it down
before you read on. It gets a list of numbers and a whole number, and gives back a list of numbers:
`def top_n(numbers: list[float], n: int) -> list[float]:`.

No check in this course asks for hints. Use them whenever a first line leaves a question open.
:::

:::step{type=predict title="Quick check (1 of 3)"}
:::question
With `def greet(name, greeting="Hello")`, what does `greet("Asha", greeting="Hi")` give?
:::
- [x] `'Hi, Asha!'`
- [ ] `'Hello, Asha!'`
- [ ] An error
:::explain
A named argument replaces the default for that call.
:::
:::

:::step{type=predict title="Quick check (2 of 3)"}
:::question
Inside `def f(*nums)`, what is `nums` when you call `f(4, 5)`?
:::
- [ ] `[4, 5]`
- [ ] `4`
- [x] `(4, 5)`
:::explain
A starred parameter collects the arguments into a tuple.
:::
:::

:::step{type=predict title="Quick check (3 of 3)"}
:::question
`x = 5`, then a function does `x = 99` inside it and is called. What is `x` outside afterwards?
:::
- [x] `5`
- [ ] `99`
:::explain
The `x` inside the function is a separate, local variable. The outside `x` is untouched.
:::
:::

:::step{type=deep-dive title="Go deeper: **kwargs, global, and functions as values"}
**Named arguments of any kind.** Two stars collect any **named** arguments into a dictionary:

```python
def show(*args, **kwargs):
    print(args, kwargs)

show(1, 2, city="Pune")     # (1, 2) {'city': 'Pune'}
```

You will see `*args, **kwargs` in libraries that pass arguments along to other functions.

**global.** A function *can* change an outside variable if it declares `global total` first. Professional code
almost never does: functions that quietly change things outside themselves are hard to understand and test.
Return a value instead.

**Functions are values.** A function is an object like any other: you can store it in a variable, put it in a
list, or pass it to another function. You already did this in chapter 11: `key=len` passed the function `len`
itself, without calling it.
:::

:::step{type=recap title="What you can do now"}
You can now:

- Give parameters defaults, and call functions with named arguments.
- Accept any number of arguments with `*args`, and make settings name-only by putting them after it.
- Explain local variables: names inside a function live and die with the call.
- Avoid the mutable default trap with `None` and a fresh list inside the function.
- Say what a function takes and gives back with type hints and a docstring, and look at both with `help(...)`.

:::photo{src="/lesson-images/python/py-12-sketch.webp" alt="Sketchnote: Functions in depth. A default value is made once, when def runs; a default list is shared by every call that leaves it out. Flow: def add_item(item, basket=None), if basket is None, basket = a new empty list, basket.append(item), a new basket each call. Remember: *prices collects any number of arguments in a tuple; after *prices, discount can only be given by name; names made inside a function are local; return a value instead of changing outside names." ai="true"}
One page of notes for this chapter.
:::

That is the end of Part 2. Pocket can hold, find, count, sort and reshape data. Next, Part 3: real programs,
starting with errors you can catch and handle.
:::

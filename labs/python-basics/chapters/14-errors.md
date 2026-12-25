:::step{type=story title="What should Pocket do when someone types abc as an amount?"}
Real people type real things. Somebody enters `abc` as the price of lunch. A file arrives with an empty line. A
friend sends `1,200` with a comma. Your program has two choices: **crash** with a traceback, or **notice, say
something useful, and carry on**.

You already know how to read errors (chapter 6). Today you learn to **raise** your own, with messages that help,
and to **catch** the ones you expect, so one bad value never brings Pocket down. This is the difference between a
script that works on your laptop and a program other people can use.

:::mission
Write `to_number`, which turns text into a number or explains clearly why it cannot, and `safe_sum`, which adds up
the good values and reports the bad ones.
:::
:::

:::step{type=concept title="Exceptions: Python's way of saying stop"}
When Python cannot carry on, it **raises an exception**: an object that describes what went wrong. If nobody
handles it, the program stops and prints the traceback. You have met a whole family of them in this course:

| Exception | Means | Where |
|---|---|---|
| `SyntaxError` | the code is not valid Python | chapter 1 |
| `NameError` | a name that does not exist | chapter 1 |
| `TypeError` | the wrong kind of value, like `"5" + 5` | chapters 2 and 3 |
| `ValueError` | the right kind, but a bad value, like `int("12.5")` | chapter 3 |
| `ZeroDivisionError` | dividing by zero | chapter 6 |
| `IndexError` | a position that does not exist | chapter 7 |
| `KeyError` | a dictionary key that does not exist | chapter 9 |
| `FileNotFoundError` | a file that is not there | coming in chapter 15 |

Each has a **name** (the kind of problem) and a **message** (the details). The name is what your code uses to
decide what to do; the message is for the person reading it.

:::picture{name="fire-alarm"}
An exception is a fire alarm: something raises it, and it rings all the way up until someone handles it.
:::
:::

:::step{type=try title="Text that is a number, and text that is not"}
`float(...)` turns text into a number when it can. Try three kinds of text:

```bash run
python3 -c "print(float(' 7 '), float('2.5')); float('abc')"
```

```text
7.0 2.5
Traceback (most recent call last):
  File "<string>", line 1, in <module>
ValueError: could not convert string to float: 'abc'
```

Two surprises worth noticing. `float(" 7 ")` happily ignores the spaces around a number. And `float("abc")`
raises a `ValueError` whose message even quotes the bad text. What about the friend's `1,200` from the story? We
tried it: `ValueError: could not convert string to float: '1,200'`. Python does not guess that the comma separates
thousands. Python's own messages are good; your job today is
to make yours just as helpful.
:::

:::step{type=concept title="try and except: handle it and carry on"}
An exception stops the program, unless your code **catches** it. Put the line that may fail under `try:`, and under
`except` what to do when it does. Press Play to follow what Python does when an error happens inside `try`:

:::diagram{name="try-except-flow"}
Inside try, an error jumps straight to the matching except; then the program carries on after it.
:::

Here is the pattern in a loop, skipping the values that are not numbers:

```python
for text in ["120", "abc", "80"]:
    try:
        amount = float(text)
        print("ok:", amount)
    except ValueError:
        print("skipped:", text)
print("done")
```

```text
ok: 120.0
skipped: abc
ok: 80.0
done
```

The bad value did not stop the loop: it was handled, and the next value was tried. A program that asks people with
`input()` works in the same way. Put the line with `int(answer)` in chapter 5's little till under `try`, and after a wrong
word it simply asks again.

One rule matters more than any other: **catch only the errors you expect, by name**. In other people's code you will
also see `except:` with no name behind it, or `except Exception:`. Both catch nearly everything, your own slips
included. We tried it on the loop above. We misspelled `float` as `flaot`, and wrote `except:` alone:

```text
skipped: 120
skipped: abc
skipped: 80
done
```

Every amount is skipped, the good ones too, and nothing tells you why. With `except ValueError:` the same slip stops the
program on the first lap, with `NameError: name 'flaot' is not defined. Did you mean: 'float'?`. That looks less
friendly, and it is much better: you know what to repair. So in both tasks of this chapter, **Check** wants to see the
name of the error after `except`.
:::

:::step{type=predict title="Guess first"}
:::question
What happens here?

```python
try:
    x = 1 / 0
except ValueError:
    print("caught")
```
:::
- [ ] It prints `caught`
- [x] It stops with a `ZeroDivisionError`
- [ ] It prints nothing, and the program goes on
:::explain
`except ValueError` only catches `ValueError`s. Dividing by zero raises a `ZeroDivisionError`, which this block
does not match, so it is not caught and the program stops. That is exactly what you want when the error is one
you did not expect.
:::
:::

:::step{type=concept title="raise: say exactly what is wrong"}
Not refusing bad input can cost a spaceship. In 1999 NASA's **Mars Climate Orbiter** was lost because one program
on the ground produced its numbers in pound-force seconds (an American unit) while the navigation software read
them as newton seconds (the metric unit), which differ by a factor of about 4.45. No code checked the units,
nothing raised an error, and the craft flew too close to Mars and was destroyed.

:::photo{src="/lesson-images/python/mars-climate-orbiter.webp" alt="An artist's drawing of the Mars Climate Orbiter spacecraft, with a gold body, a long solar panel and a dish antenna, above Mars" credit="NASA/JPL/Corby Waste" license="Public domain" source="https://commons.wikimedia.org/wiki/File:Mars_Climate_Orbiter_2.jpg"}
An artist's drawing of the Mars Climate Orbiter. It was lost in 1999 because a wrong value was accepted quietly; a check that raised an error at the hand-over would have stopped the mistake where it began.
:::

Your functions can raise exceptions too, with `raise`, the kind of exception, and a message:

```python
def parse_age(text):
    age = int(text)
    if age < 0:
        raise ValueError(f"age cannot be negative: {age}")
    return age
```

`parse_age("30")` gives `30`. `parse_age("-4")` stops with:

```text
ValueError: age cannot be negative: -4
```

Why raise instead of returning something like `-1` or `None`? Because a wrong answer that *looks* fine travels
far through a program before anyone notices (a quiet bug, chapter 6). An exception stops right at the cause, with
a message that names the bad value. A good error message answers three questions: **what** was wrong, **which**
value, and ideally **what to do**.

:::

:::step{type=example title="Worked example: catch one error, raise a better one"}
Sometimes Python's own error is accurate but unhelpful for *your* users. You can catch it and raise a clearer one
in its place. Here is a function that reads a quantity:

```python
def to_quantity(text):
    try:
        return int(text)
    except ValueError:
        raise ValueError(f"'{text}' is not a whole number of items") from None
```

1. `try:` runs the indented code and watches for exceptions.
2. If `int(text)` raises a `ValueError`, Python jumps straight to the matching `except ValueError:` block.
3. That block raises a new `ValueError` with a message in Pocket's words. `from None` hides the original error.
   Without it, we saw Python print both tracebacks, joined by the line "During handling of the above exception,
   another exception occurred", which is accurate but confusing for a user.
4. If nothing goes wrong, the `except` block never runs, and the number is returned.

Your first task has exactly this shape.
:::

:::step{type=task task=to_number title="Your turn: a number, or a clear reason"}
Open `errors.py` and make `to_number(text)` give back the text as a `float`, or raise a `ValueError` with the
message `'<text>' is not a number` (the bad text in single quotes).

- `to_number(" 7 ")` gives `7.0`, and `to_number("2.5")` gives `2.5`.
- `to_number("abc")` raises `ValueError: 'abc' is not a number`.

```bash run
cd /workspace/14-errors && python3 -c "from errors import to_number; print(to_number(' 7 ')); to_number('abc')"
```

Then press **Check**.

The usual slips: returning `None` instead of raising (the caller then gets a quiet wrong value, chapter 6's
whisper); letting Python's own message through, `could not convert string to float: 'abc'`, or writing one with other
words (the check looks for the words of the task, `'abc' is not a number`, with the bad text in single quotes); or
`except:` without a name, or `except Exception:`. They hide your own slips as well, so **Check** does not accept them, even
when the answers are right.
:::

:::step{type=try title="What did the error say?" file="14-errors/split_bill.py" line="2-13"}
When you catch an error, its message is not lost. Your code can keep it and show it. Friends split a few bills. Open
`split_bill.py`, which uses the `to_number` you have just written:

```python
from errors import to_number

bills = [("900", 3), ("abc", 3), ("900", 0)]

for amount, people in bills:
    try:
        share = to_number(amount) / people
        print("each pays", share)
    except ValueError as error:
        print("skipped:", error)
    except ZeroDivisionError:
        print("skipped: nobody is there to pay")
```

```bash run
cd /workspace/14-errors && python3 split_bill.py
```

```text
each pays 300.0
skipped: 'abc' is not a number
skipped: nobody is there to pay
```

1. `except ValueError as error:` catches the exception and gives it a name. `error` is the very object that `raise` made
   in `to_number`, and printing it shows its message. Those are your own words on the second line of the screen. (The name
   is yours to choose. It can be used only inside this block.)
2. One `try` can have several `except` blocks, one for each kind of trouble. Python goes through them from top to bottom
   and runs the first one that fits, and only that one. `900 / 0` raises a `ZeroDivisionError`: the first block does not
   fit, the second does.
3. When two kinds should be treated the same way, one block is enough. Put both names in round brackets:
   `except (ValueError, ZeroDivisionError):`. You need that in chapter 15.

This is what the beginning of the chapter asked for: notice it, say something useful, and carry on.
:::

:::step{type=task task=safe_sum title="Your turn: add the good, report the bad"}
In `errors.py`, make `safe_sum(values)` add up every value that is a number and collect the ones that are not.
It gives back a tuple: `(total, bad_values)`, where the total is a float. The bad values stand in the list just as they
came in, in the same order, and one that comes twice is in it twice.

- `safe_sum(["10", "x", "2.5", ""])` gives `(12.5, ["x", ""])`.
- `safe_sum([])` gives `(0.0, [])`.

Use your `to_number` inside a `try`, and catch the `ValueError` it raises, by its name again.

```bash run
cd /workspace/14-errors && python3 -c "from errors import safe_sum; print(safe_sum(['10', 'x', '2.5', '']))"
```

Then press **Check**. Notice the empty string `""` lands in the bad list: `float("")` raises
`ValueError: could not convert string to float: ''`.

The usual slips (we tried them): one `try` around the whole loop, so the first bad value ends the loop and you get
`(10.0, ['x'])`; keeping the error in the list instead of the value; or starting the total at `0` instead of `0.0`, so
`safe_sum([])` gives `(0, [])`, a whole number.
:::

:::step{type=predict title="Quick check (1 of 3)"}
:::question
Which exception does `{"jelly": 15}["cookie"]` raise?
:::
- [x] `KeyError`
- [ ] `ValueError`
- [ ] `IndexError`
:::explain
A missing dictionary key raises a `KeyError`. A missing list position raises an `IndexError`.
:::
:::

:::step{type=predict title="Quick check (2 of 3)"}
:::question
Why is `except Exception:` around a whole program usually a bad idea?
:::
- [ ] It makes every line of the program run more slowly
- [ ] It catches the first error only, and lets the next ones through
- [x] It hides real bugs as well, such as a misspelled name
:::explain
Catching everything also catches the mistakes you did not expect, so they vanish instead of showing up. Catch only
the specific exceptions you know how to handle.
:::
:::

:::step{type=predict title="Quick check (3 of 3)"}
:::question
In a `try` block, the first line raises an exception. Do the other lines of the `try` block run?
:::
- [x] No: Python jumps straight to the matching `except`
- [ ] Yes: they all run, and then the `except` block does
:::explain
The moment an exception is raised, the rest of the `try` block is skipped.
:::
:::

:::step{type=deep-dive title="Go deeper: else, finally, and your own exceptions"}
A `try` statement has two more optional parts:

```python
try:
    amount = float(text)
except ValueError:
    print("not a number")
else:
    print("ok:", amount)      # runs only when nothing went wrong
finally:
    print("checked", text)    # runs always, error or not
```

`finally` is for clean-up that must happen no matter what: closing a connection, deleting a temporary file.
(For files, chapter 15's `with` does that job for you.)

**Your own exceptions.** Big programs define their own kinds, so callers can catch exactly theirs:

```python
class BudgetError(Exception):
    pass

raise BudgetError("food budget is 0")
```

You will learn what `class` means in chapter 16. **Exception hierarchy:** every exception kind belongs to a family
tree; `except Exception` catches almost everything below it, which is exactly why it is so dangerous.
:::

:::step{type=recap title="What you can do now"}
You can now:

- Name the common exceptions and what each one means.
- Raise your own with `raise ValueError("...")` and a message that names the bad value.
- Catch the errors you expect with `try` / `except`, and keep going.
- Show what went wrong with `except ValueError as error`, and answer each kind of trouble in an `except` of its own.
- Catch only what you expect, by name, so real bugs still show up.

:::photo{src="/lesson-images/python/py-13-sketch.webp" alt="Sketchnote: Errors. raise stops the program with a clear message; try and except catch an error you expected, so the program goes on. Flow: try, float of abc, ValueError raised, except ValueError, note it and carry on. Remember: a good message names the bad value; catch only the errors you expect; except ValueError does not catch ZeroDivisionError; raising beats returning a wrong value quietly." ai="true"}
One page of notes for this chapter.
:::

**More small problems, if you like**, about ten minutes each: [Seats in rows](/labs/challenges?chapter=d05-chunks) and [How long did the build take?](/labs/challenges?chapter=d19-duration). The text says only what must come out, and Check tells you whether it does.

Next, chapter 15: files, so Pocket can remember things after the program ends.
:::

:::step{type=story title="Why does every program have functions?"}
Count how many times a shop's billing app says "Hello, ..." to a customer, or works out a total. Thousands of
times a day. Do you think someone wrote those instructions out thousands of times?

No. They wrote them **once**, gave them a name, and then used that name over and over. That named, reusable
piece of a program is a **function**. Everything big in programming is made of small functions, the way a
long book is made of sentences.

The idea is older than electric computers. In 1843 **Ada Lovelace** published, step by step, how Charles
Babbage's Analytical Engine, a mechanical calculating machine that was designed but never finished, could work
out a series of numbers called Bernoulli numbers. She wrote the steps down once, and the machine was meant to
repeat them for each number in the series. Her table of steps is often called the first published computer
program.

:::photo{src="/lesson-images/python/ada-lovelace.webp" alt="A watercolour portrait of Ada Lovelace in a purple and white dress with a dark lace shawl, holding a fan" credit="Alfred Edward Chalon" license="Public domain" source="https://commons.wikimedia.org/wiki/File:Ada_Lovelace_portrait.jpg"}
Ada Lovelace, around 1840, a few years before she wrote that program: one set of steps, written once and
followed again and again, which is exactly what a function is.
:::

Today Pocket gets its first three functions: one to greet you, and two little helpers for its sums.

:::mission
Write `greet`, which builds a greeting for any name, then `add` and `is_even`, two helpers Pocket will need.
:::
:::

:::step{type=concept title="A function: a name for some instructions" file="02-functions/greet.py" line="4-6"}
You have already used a function: `print`. You never saw how `print` works inside; you just wrote its name,
put something in the brackets, and it did its job. Now you will write your own.

Here is a small function that doubles a number:

```python
def double(x):
    return x * 2
```

Every part has a job:

- `def` means "I am **def**ining a function". It is a keyword: a word Python reserves for itself.
- `double` is the function's **name**. You choose it, and you use it later to run the function.
- `(x)` lists the **parameters**: the inputs the function expects. Here there is one, called `x`.
- The `:` at the end says "the body comes next".
- The **body** is every line below that is **indented**: pushed to the right, by 4 spaces by custom (the
  editor adds them when you press Tab or Enter after the `:`). Python knows which lines belong to the function
  only by that indentation; the first line that is not pushed right is outside it again.
- `return x * 2` works out `x * 2` and **hands the answer back**. It is the function's result.

Writing a `def` does not run anything. It only teaches Python a new word. The function runs when you **call**
it, by writing its name with brackets:

```python
double(4)     # gives back 8
double(10)    # gives back 20
```

The value you put in the brackets, like `4`, is called an **argument**. When the function runs, the parameter
`x` holds that argument.

:::picture{name="recipe-card"}
A function is like a recipe card: a name, the inputs, the steps, and what you get at the end.
:::
:::

:::step{type=example title="Worked example: follow one call"}
Let's watch a function that builds text, call by call:

```python
def welcome(city):
    return f"Welcome to {city}!"

message = welcome("Pune")
print(message)
```

Run it in your head first: what will it show? Then press **Play** on the drawing below. It follows the same steps
for another call, `greet("Asha")`. That is the function of your first task, and it has exactly this shape:

:::diagram{name="function-call"}
The call jumps into the function, the parameter gets the argument, and return carries the answer back.
:::

Line by line:

1. `def welcome(city):` teaches Python the function. Nothing is printed yet.
2. `welcome("Pune")` calls it. Inside, `city` now holds `"Pune"`.
3. `f"Welcome to {city}!"` is an **f-string** (f for "formatted"): a string with an `f` in front, where anything
   inside curly braces `{ }` is replaced by its value. So it becomes `"Welcome to Pune!"`. Without the `f`, the
   braces stay as they are and you get the text `Welcome to {city}!`.
4. `return` hands that text back. It lands in `message`.
5. `print(message)` shows `Welcome to Pune!`.

Your first task has exactly this shape, with different words.
:::

:::step{type=predict title="Guess first"}
:::question
Open `greet.py`. The body of `greet` is just `pass`, a word that means "do nothing". What does `greet("Asha")`
give back right now?
:::
- [ ] `"Hello, Asha!"`
- [ ] An empty string `""`
- [x] `None`
- [ ] An error
:::explain
A function that ends without a `return` gives back `None`, Python's special value for "nothing". `pass` only
fills the space so the function is not empty; it returns nothing, so you get `None`.
:::
:::

:::step{type=try title="Ask the function yourself" file="02-functions/greet.py" line="4-6"}
You can call a function straight from the terminal, without writing a new file:

```bash run
cd /workspace/02-functions && python3 -c "from greet import greet; print(greet('Asha'))"
```

It prints `None`, as you guessed. Here is how that long command works:

- `python3 -c "..."` runs the Python code inside the double quotes, instead of a file.
- `from greet import greet` means "from the file `greet.py`, bring in the function `greet`". (The first `greet`
  is the file name without `.py`; the second is the function inside it. Here they happen to be the same.)
- `;` stands between two instructions that share one line. In a file, each of them gets a line of its own.
- `print(greet('Asha'))` calls it and prints what comes back.

Now look at the quotes around `'Asha'`. They are single ones. In Python, `'Asha'` and `"Asha"` are the same text, and
you may use either. In this command the double quotes have a job already: they tell the terminal where your piece of
Python begins and where it ends. So inside them, write a text with single quotes.

What happens if you forget it? We typed `greet("Kabir")` into the command. The terminal took the inner quotes away, so
Python saw the bare word Kabir, and searched for something with that name:

```text
NameError: name 'Kabir' is not defined
```

If you ever see that, nothing is wrong with your function. Write `greet('Kabir')`.

Keep this command handy: run it again after each change, with any name you like. (The up arrow on your keyboard brings
the last command back, so you only change the name in it.)
:::

:::step{type=task task=greet title="Your turn: greet someone"}
Make `greet(name)` in `greet.py` give back `"Hello, <name>!"`.

1. Replace `pass` with a `return` line.
2. Build the text with an f-string, putting `name` inside curly braces.
3. Mind the comma after Hello and the exclamation mark: the check compares the text exactly.

So `greet("Asha")` gives `"Hello, Asha!"`, and `greet("Kabir")` gives `"Hello, Kabir!"`. Save the file, then ask your
function three times, the last time with an empty name:

```bash run
cd /workspace/02-functions && python3 -c "from greet import greet; print(greet('Asha')); print(greet('Kabir')); print(greet(''))"
```

```text
Hello, Asha!
Hello, Kabir!
Hello, !
```

(The check tries the empty name too. It needs no special case.) When you see these three lines, press **Check**.

One thing surprises many people here: `python3 greet.py` shows nothing at all, even when your function is right. The
file only **defines** `greet`, and no line in it calls the function. The command above does the calling. You can also
put a line such as `print(greet("Asha"))` at the very bottom of `greet.py` and run the file. That is a good way to try
things out. Only take the line out again before you press **Check**: as long as it is in the file, everybody who uses
the file runs it, and the check is one of them.

The usual slips (we tried them):

- Forgetting the `f`: `return "Hello, {name}!"` gives back the text `Hello, {name}!`, braces and all.
- Printing instead of returning: `print(f"Hello, {name}!")` shows `Hello, Asha!` in the terminal, but the
  function gives back `None`, and the check says so.
- Leaving `pass` in front of your `return` line is harmless, but delete it: it no longer has a job.

:::why
Returning the text (instead of printing it) lets other code use it: a web page, a message, or the checks that
test your work.
:::
:::

:::step{type=concept title="print shows, return gives back" file="02-functions/shout.py" line="2-13"}
Here is the most common beginner confusion in all of Python, and you are about to understand it better than
most people. Open `shout.py`:

```python
def shout_print(word):
    print(word.upper() + "!")


def shout_return(word):
    return word.upper() + "!"


a = shout_print("hello")
b = shout_return("hello")
print("a is", a)
print("b is", b)
```

Two functions that *look* like they do the same thing. (`word.upper()` gives back a copy of the text in capital
letters; chapter 7 explains the dot. `+` between two strings joins them.) One **prints** the result. The other
**returns** it. What ends up in `a` and `b`? (`a = ...` stores a value under the name `a`; chapter 3 explains
these names, called variables.)

Run it and find out:

```bash run
cd /workspace/02-functions && python3 shout.py
```

```text
HELLO!
a is None
b is HELLO!
```

Surprised? Here is what happened:

- `shout_print("hello")` showed `HELLO!` on the screen right away. But it has no `return`, so it gave back
  `None`, and `a` is `None`.
- `shout_return("hello")` showed nothing. It handed `"HELLO!"` back, and that went into `b`.

`print` talks to **the person** at the screen. `return` talks to **the code** that called the function. The
screen cannot do sums or store answers; only returned values can be used again. That is why almost every
function you write will `return` its answer.
:::

:::step{type=example title="Worked example: numbers in, a number out"}
Functions can take more than one parameter. Separate them with commas:

```python
def area(width, height):
    return width * height

area(3, 4)     # gives back 12
```

The first argument goes to the first parameter, the second to the second: `width` is `3` and `height` is `4`.

Functions can also answer yes-or-no questions. Python has two special values for that, `True` and `False`, and
a comparison gives back one of them. `==` means "is equal to" (two equal signs: one `=` means "store",
you will meet it in chapter 3):

```python
def is_ten(n):
    return n == 10

is_ten(10)     # gives back True
is_ten(7)      # gives back False
```

And one new operator for your next task. `%` gives the **remainder** after dividing:

```python
7 % 2     # 1, because 7 = 2 * 3 + 1
8 % 2     # 0, because 8 divides by 2 exactly
9 % 3     # 0
```

A remainder of `0` means "divides exactly". Can you see how that helps with even numbers?

One detail we checked, because it differs between languages: in Python the remainder of a negative number
divided by 2 is still `0` or `1`. `-4 % 2` is `0` and `-7 % 2` is `1` (in C or Java, `-7 % 2` is `-1`).
:::

:::step{type=task task=add title="Your turn: add two amounts"}
Open `math_utils.py` and make `add(a, b)` give back the two numbers added together.

For example, `add(2, 3)` gives `5`, and `add(-1, 1)` gives `0`. The body is one line: `return` and the sum.
Check it in the terminal:

```bash run
cd /workspace/02-functions && python3 -c "from math_utils import add; print(add(2, 3))"
```

Then press **Check**. The usual slip: `print` where `return` should be. The terminal shows `5`, then `None`
(the second line is what the function gave back), and the check says the function gave back `None`.
:::

:::step{type=task task=is_even title="Your turn: is it even?"}
Still in `math_utils.py`, make `is_even(n)` give back `True` when `n` is even and `False` when it is not.

A number is even when dividing it by 2 leaves nothing over. You have two tools from the worked example: `%`
for the remainder, and `==` to compare.

`is_even(4)` gives `True`, `is_even(7)` gives `False`. And what about `0` and negative numbers like `-4`? Try
them in the terminal before you press **Check**: the check tries them too.

```bash run
cd /workspace/02-functions && python3 -c "from math_utils import is_even; print(is_even(4), is_even(7), is_even(0), is_even(-4))"
```

The usual slips: returning the text `"True"` in quotes (that is a string, not the value `True`); or testing
`== 1` and so answering the opposite question, "is it odd?". You do not need an `if` here: the comparison
itself already gives back `True` or `False`.
:::

:::step{type=try title="When the call does not match" file="02-functions/greet.py" line="4"}
What happens if you call a function but forget its argument? Try it:

```bash run
cd /workspace/02-functions && python3 -c "from greet import greet; print(greet())"
```

```text
Traceback (most recent call last):
  File "<string>", line 1, in <module>
TypeError: greet() missing 1 required positional argument: 'name'
```

Read it from the bottom, as you learned in chapter 1. (`"<string>"` stands where a file name usually is: this code
came from the command itself, after `-c`, and not from a file.) `TypeError` is the kind of mistake; the message names
the function, `greet()`, and says exactly what is missing: the argument for the parameter `name`. Python
does not guess. If a function asks for one input, you must give it one.
:::

:::step{type=predict title="Quick check (1 of 3)"}
:::question
What does this program print?

```python
def triple(n):
    return n * 3

print(triple(5))
```
:::
- [ ] `n * 3`
- [x] `15`
- [ ] Nothing: the function was only defined
- [ ] `None`
:::explain
`triple(5)` runs the body with `n` set to `5`, returns `15`, and `print` shows it.
:::
:::

:::step{type=predict title="Quick check (2 of 3)"}
:::question
A function has a `print(...)` line but no `return`. What does calling it give back?
:::
- [x] `None`
- [ ] What it printed
- [ ] An error
:::explain
Printing only shows something on the screen. A function without `return` gives back `None`.
:::
:::

:::step{type=predict title="Quick check (3 of 3)"}
:::question
What is `10 % 3`?
:::
- [x] `1`
- [ ] `3`
- [ ] `3.33`
:::explain
`%` gives the remainder: 10 is 3 times 3, with 1 left over.
:::
:::

:::step{type=deep-dive title="Go deeper: hints, docstrings and why small functions win"}
**Type hints.** In other Python code you will see functions written like this:

```python
def welcome(city: str) -> str:
    return f"Welcome to {city}!"
```

`city: str` says "city should be a string", and `-> str` says "this gives back a string". These are **type
hints**: notes for people and for tools that check your code. Python itself does not check them when it runs:
`welcome(42)` still runs. No task in this course needs them. Chapter 13 shows what they are good for, and much of the
Python you meet at work has them.

**Docstrings.** A string right under the `def` line describes the function. Three quotes `"""` let a string
run over several lines. Tools show it as help, and so does Python: `help(double)` prints it.

```python
def double(x):
    """Give back x times two."""
    return x * 2
```

**Why small functions?** A function that does one job is easy to name, easy to test and easy to reuse. When
you cannot find a short name for a function, it is usually doing too much: split it in two. Professional
developers follow this rule every day.
:::

:::step{type=recap title="What you can do now"}
You can now:

- Define a function with `def`, a name, parameters and an indented body.
- Call it with arguments, and give an answer back with `return`.
- Tell `print` (shows it to a person) from `return` (gives it to the code), and know a function without
  `return` gives back `None`.
- Build text with f-strings, compare with `==`, and find a remainder with `%`.
- Read a `TypeError` that says a call is missing an argument.

:::photo{src="/lesson-images/python/py-02-sketch.webp" alt="Sketchnote: Your first functions. A function is a named piece of code; you call it with arguments, and return gives the answer back. Flow: def greet(name), indented body, return the answer, greet Asha calls it, Hello Asha comes back. Remember: print shows text to a person, return gives it to the code; no return gives back None; an f-string puts the value inside the text; n % 2 == 0 is True for even numbers." ai="true"}
One page of notes for this chapter.
:::

Next, chapter 3: numbers and text in depth, with variables, maths that surprises, and money that looks right.
:::

:::step{type=story title="How would you add up a thousand amounts?"}
Pocket has a month of your spending: maybe 90 amounts. Next year, a thousand. How would you add them up?

Machines have repeated instructions for over two hundred years. A **Jacquard loom** (patented in 1804 by
Joseph-Marie Jacquard in France) weaves patterned cloth by reading **punched cards**: stiff cards with holes in
them, joined into a long chain. Each card controls one row of the cloth: where there is a hole, a thread is lifted.
To weave the same pattern again, the chain of cards simply goes round again: a loop, made of wood and string.

:::photo{src="/lesson-images/python/jacquard-loom.webp" alt="A Jacquard loom in a museum, with a long chain of punched cards hanging beside the threads" credit="Stephencdickson" license="CC BY-SA 4.0" source="https://commons.wikimedia.org/wiki/File:A_Jacquard_loom_showing_information_punchcards,_National_Museum_of_Scotland.jpg"}
A Jacquard loom at the National Museum of Scotland. The long chain hanging beside the threads is the punched cards: one card per row, read one after another, which is exactly what a loop does with the items of a list.
:::

You could write `total = a1 + a2 + a3 + ...` with a thousand names. Nobody does that, because nobody needs to.
You write the instruction **once**, and tell Python: "do this for every amount in the list". That is a
**loop**, and it is the reason computers are so good at boring, repetitive work. They never get tired, and they
never skip a line.

:::mission
Write `count_above`, which counts the big expenses in a list, and `first_negative`, which finds the first
refund.
:::
:::

:::step{type=concept title="for: do it once for every item" file="05-loops/week.py" line="2-7"}
Open `week.py`:

```python
week = [120, 450, 80, 900, 300]

for amount in week:
    print("Spent", amount)

print("Done: that was the whole week.")
```

`week` is a list of five amounts. The loop reads almost like English: "for each amount in week, print it".
Here is exactly what Python does:

1. It takes the first item of the list, `120`, and stores it in the variable `amount`.
2. It runs the indented body with that value: `Spent 120`.
3. It goes back to the top, takes the next item, `450`, stores it in `amount`, and runs the body again.
4. It repeats until there are no items left, then continues after the loop.

Each pass through the body is called an **iteration** (from the Latin word for "again"). You choose the name of the loop variable; `amount` reads
well here, because each item *is* an amount. The `:` and the indented body work exactly as they do for `if`
and functions.

:::picture{name="running-track"}
A loop is a lap around a track: the same route each time, with a new item on every lap, until the list runs out.
:::
:::

:::step{type=try title="Watch it go round" file="05-loops/week.py" line="4-5"}
Run it:

```bash run
cd /workspace/05-loops && python3 week.py
```

```text
Spent 120
Spent 450
Spent 80
Spent 900
Spent 300
Done: that was the whole week.
```

Two lines of loop, five lines of output. The last line prints once, because it is not indented: it is after
the loop, not inside it.

Now add a sixth amount to the list, say `75`, and run it again. You did not touch the loop, yet it did one more
lap. A loop does not care whether the list has five items or five million. (You can leave the 75 in: no check reads
`week.py`.)
:::

:::step{type=example title="Worked example: a running total"}
The most useful loop in the world keeps a **running total**. Start with a variable at `0`, then add each item
to it:

```python
def week_total(amounts):
    total = 0
    for amount in amounts:
        total = total + amount
    return total

week_total([120, 450, 80, 900, 300])    # gives back 1850
```

Press Play and watch `total` grow, lap by lap:

:::trace{title="week_total([120, 450, 80, 900, 300])"}
| amount | total | note |
|---|---|---|
|  | 0 | Before the loop: total starts at zero. |
| 120 | 120 | First lap: 0 + 120. |
| 450 | 570 | 120 + 450. |
| 80 | 650 | 570 + 80. |
| 900 | 1550 | 650 + 900. |
| 300 | 1850 | 1550 + 300. |
|  | 1850 | No amounts left: return 1850. |
:::

Three parts, always in this order:

1. **Before** the loop: set up the answer (`total = 0`).
2. **Inside** the loop: update it with one item (`total = total + amount`).
3. **After** the loop: use the finished answer (`return total`).

Counting works the same way, except you add `1` instead of the amount, and only when a condition is true.
:::

:::step{type=predict title="Guess first"}
:::question
Someone moved `total = 0` *inside* the loop by mistake:

```python
total = 0
for amount in [120, 450, 80]:
    total = 0
    total = total + amount
print(total)
```

What does it print?
:::
- [ ] `650`
- [ ] `0`
- [x] `80`
:::explain
On every lap, `total` is reset to 0 and then gets just that one amount. After the last lap it holds only the
last amount, `80`. Setting up the answer belongs **before** the loop, so it happens once.
:::
:::

:::step{type=task task=count_above title="Your turn: count the big expenses"}
Open `loops.py` and make `count_above(amounts, limit)` give back **how many** amounts are greater than the
limit. The limit itself does not count.

`count_above([350, 720, 400, 900], 400)` gives `2` (720 and 900; 400 is not *greater* than 400), and an empty
list gives `0`.

1. Before the loop, start a counter at `0`.
2. Inside, add 1 when an amount is greater than the limit (an `if` inside the loop, so its body is indented
   twice: 8 spaces).
3. After the loop, return the counter: the `return` lines up with `for`.

```bash run
cd /workspace/05-loops && python3 -c "from loops import count_above; print(count_above([350, 720, 400, 900], 400))"
```

Then press **Check**. The check also tries negative numbers: `count_above([-5, -1, 3], -2)` is `2`.

The usual slips (we tried them): `>=` instead of `>`, which counts the 400 too and answers `3`; and the
`return` indented inside the loop, which ends the function after the very first lap. With the list above that
answers `0`, because the first amount, 350, is not over 400.
:::

:::step{type=concept title="range: counting without a list"}
Sometimes you just want to repeat something a number of times. `range` makes the numbers for you:

```python
for i in range(3):
    print("Hip hip hooray!")
```

That prints the line three times. `range(3)` gives `0, 1, 2`: it starts at **0** and stops **before** 3. That
"stops before" is deliberate, and you will see why in a second.

`range` can also start somewhere else or jump: `range(1, 6)` gives `1, 2, 3, 4, 5`, and `range(0, 10, 3)`
gives `0, 3, 6, 9`.

Here is why it starts at 0. Every item in a list has a **position**, called its **index**, and Python counts
positions from **0**: in `week = [120, 450, 80]`, `week[0]` is `120`, `week[1]` is `450` and `week[2]` is
`80`. So `range(len(week))` gives exactly the right positions, `0, 1, 2`:

```bash run
python3 -c "week = [120, 450, 80]
for i in range(len(week)):
    print(i, week[i])"
```

```text
0 120
1 450
2 80
```

Remember "positions start at 0". It is the cause of one of the most famous bugs in programming, and in
chapter 6 you will hunt one down.
:::

:::step{type=example title="Worked example: stop at the first match"}
Sometimes you do not need every item: you are **searching**, and you can stop as soon as you find what you
want. Here is a function that finds the first expense over ₹1,000:

```python
def first_big(amounts):
    for amount in amounts:
        if amount > 1000:
            return amount
    return None

first_big([120, 1500, 80, 2000])    # gives back 1500
first_big([120, 80])                # gives back None
```

1. The loop looks at each amount in order.
2. The moment one is over 1000, `return amount` ends the **whole function** right there: the loop stops and
   the answer goes back. `2000` is never even looked at.
3. If the loop finishes without finding one, Python reaches the line after the loop: `return None`, Python's
   way of saying "there was nothing to find".

The `return None` is indented to line up with `for`, not with `if`. That position says "after the whole loop",
which is exactly when you know there was no match.
:::

:::step{type=task task=first_negative title="Your turn: find the first refund"}
In Pocket, a refund is a negative amount: money coming back to you. In `loops.py`, make
`first_negative(amounts)` give back the **first** amount below zero, or `None` when there is none.

`first_negative([120, -50, 80, -20])` gives `-50`, and `first_negative([1, 2, 3])` gives `None`. Is `0` a
refund? It is not below zero, so no. Decimals work the same: in `[0.0, -0.5, -3]` the first refund is `-0.5`.

```bash run
cd /workspace/05-loops && python3 -c "from loops import first_negative; print(first_negative([120, -50, 80, -20]))"
```

Then press **Check**.

The most common slip here: an `else: return None` inside the loop, next to the `if`. Then the function gives up
on the very first amount that is not a refund. We tried it: `[120, -50, 80, -20]` gives `None`, because 120
was not negative. "There is nothing to find" is only true **after** the whole loop.
:::

:::step{type=concept title="while: as long as something is true" file="05-loops/savings.py" line="2-11"}
A `for` loop knows its laps before it starts: one for every item of a list, or one for every number of a `range`.
Sometimes nobody knows the number in advance. You put ₹300 aside every month. After how many months do you have ₹1,000?

For questions like that there is `while`. It repeats its body **as long as a condition is true**. Open `savings.py`:

```python
goal = 1000
savings = 0
months = 0

while savings < goal:
    savings = savings + 300
    months = months + 1
    print("Month", months, "saved so far:", savings)

print("Enough after", months, "months.")
```

Three months give only ₹900. So how many will it answer? Guess, then run it:

```bash run
cd /workspace/05-loops && python3 savings.py
```

```text
Month 1 saved so far: 300
Month 2 saved so far: 600
Month 3 saved so far: 900
Month 4 saved so far: 1200
Enough after 4 months.
```

Press Play and watch how the condition decides about every lap:

:::trace{title="Four laps, and a question before each one"}
| savings < goal | savings | months | note |
|---|---|---|---|
|  | 0 | 0 | Before the loop: nothing is saved yet. |
| True | 300 | 1 | 0 is less than 1000, so the body runs: the first lap. |
| True | 600 | 2 | 300 is less than 1000: one more lap. |
| True | 900 | 3 | 600 is less than 1000: one more. |
| True | 1200 | 4 | 900 is still less than 1000, so there is a fourth lap. |
| False | 1200 | 4 | 1200 is not less than 1000. The loop is over, and Python goes on below it. |
:::

1. Python looks at the condition **before every lap**, even before the first one. True: the body runs. False: the loop is
   over.
2. Something in the body must change the answer to that question. Here it is `savings = savings + 300`: every lap brings
   the goal closer.

Now you: change the goal to `1500`. Will it take five months or six? Decide first, then run it. (No check reads
`savings.py`, so you can leave it like that.) It says five: after the fifth lap `savings` is exactly 1500, and 1500 is not
*less* than 1500.

**The loop that never ends.** Without that line, `savings` stays 0, the condition stays true, and the loop runs forever. We
took the line out, sent the output to a file, and stopped the program after 0.4 seconds: it was at month 288,134 already,
and it still said `saved so far: 0`. Every programmer writes such a loop sooner or later. The way out is the one you know
from chapter 3: press **Ctrl+C**. The last line then says `KeyboardInterrupt`, and nothing is broken. (And if such a loop
ever gets into the code of a task: **Check** stops it after a moment, and tells you in which line it stands.)

So which loop do you take? `for` when you go through things or count to a number you know. `while` when you wait until
something is reached.
:::

:::step{type=example title="break, continue, and a loop inside a loop" file="05-loops/month.py" line="2-16"}
Two small words steer a loop from the inside. `continue` skips the rest of this lap and goes straight to the next one.
`break` leaves the loop at once.

And a loop can stand **inside another loop**. You need that as soon as your data has two levels: a month has weeks, and
every week has amounts. Open `month.py`. Pocket goes through three weeks, leaves the refunds out, and gives up on a week as
soon as one amount is over ₹500:

```python
month = [
    [120, -50, 80],
    [450, 900, 300],
    [60, 40],
]

for week in month:
    print("Week:", week)
    for amount in week:
        if amount < 0:
            continue
        if amount > 500:
            print("  too much:", amount)
            break
        print("  fine:", amount)
```

`month` is a list like any other. Its items just happen to be lists themselves: on the first lap of the outer loop, `week`
is `[120, -50, 80]`, and the inner loop goes through those three amounts.

Two of the eight amounts will not be printed on a line of their own. Which two? Guess, then run it:

```bash run
cd /workspace/05-loops && python3 month.py
```

```text
Week: [120, -50, 80]
  fine: 120
  fine: 80
Week: [450, 900, 300]
  fine: 450
  too much: 900
Week: [60, 40]
  fine: 60
  fine: 40
```

1. **The inner loop starts again on every lap of the outer one.** There are three weeks, so it runs three times, each time
   through another list.
2. **`continue` skipped the refund.** The -50 is missing, but the 80 after it is there: only that one lap was cut short.
3. **`break` ended the second week.** After 900, Python never looked at the 300. The third week still came, because `break`
   leaves only the loop it stands in, here the inner one.

Now change `break` to `continue` and run it again. The line `fine: 300` appears: this time the 900 cost only its own lap.
(You can leave it like that: no check reads `month.py`.)

One thing to keep in mind: loops inside loops **multiply**. Four weeks of seven days are 28 laps, which is nothing. A
thousand names, each compared with a thousand others, are a million. In chapter 10 you will meet a faster way to do that.
:::

:::step{type=predict title="Quick check (1 of 3)"}
:::question
What numbers does `range(4)` give?
:::
- [x] 0, 1, 2, 3
- [ ] 1, 2, 3, 4
- [ ] 0, 1, 2, 3, 4
:::explain
`range(4)` starts at 0 and stops before 4: four numbers, 0 to 3.
:::
:::

:::step{type=predict title="Quick check (2 of 3)"}
:::question
In `week = [120, 450, 80]`, what is `week[1]`?
:::
- [ ] `120`
- [ ] `80`
- [x] `450`
:::explain
Positions start at 0, so `week[0]` is 120 and `week[1]` is the second item, 450.
:::
:::

:::step{type=predict title="Quick check (3 of 3)"}
:::question
A `return` runs inside a `for` loop, on its second lap. What happens?
:::
- [x] The function ends immediately, loop and all
- [ ] The loop finishes all its laps, then the function returns
- [ ] Only that lap ends; the loop goes on
:::explain
`return` ends the whole function at once. Nothing after it runs, not even the rest of the loop.
:::
:::

:::step{type=deep-dive title="Go deeper: a program that asks until you say stop" file="05-loops/till.py" line="2-11"}
In chapter 3, `input()` asked you one question. Put it inside a `while` loop, and a program can go on asking. `till.py` in
this chapter's folder is a small till:

```python
total = 0

while True:
    answer = input("Amount (or stop): ")
    if answer == "stop":
        break
    total = total + int(answer)
    print("  so far:", total)

print("You spent", total)
```

The condition of `while True` can never become false, so this loop would run forever. That is on purpose: it has a way out in
the middle, the `break`. Programs that wait for people, such as menus and games, very often have this shape.

```bash run
cd /workspace/05-loops && python3 till.py
```

Type `120`, then `80`, then `stop`, each followed by Enter:

```text
Amount (or stop): 120
  so far: 120
Amount (or stop): 80
  so far: 200
Amount (or stop): stop
You spent 200
```

A word that is not a number, such as `lots`, still stops the program with a `ValueError`. In chapter 14 you will learn how
a program catches that and simply asks again.

**Python already has some loops built in.** `sum(amounts)` adds a list, `max(amounts)` finds the biggest and
`min(amounts)` the smallest. They are loops too, written once by the Python team. Knowing how to write them
yourself means you understand what they do.
:::

:::step{type=recap title="What you can do now"}
You can now:

- Repeat work for every item with `for item in items:`, however long the list.
- Build an answer with the before / inside / after pattern: running totals and counters.
- Count with `range`, knowing positions start at 0 and `range(n)` stops before `n`.
- Stop a search early with `return`, and return `None` when there is nothing to find.
- Repeat with `while` as long as a condition is true, and stop a program that never ends with Ctrl+C.
- Skip a lap with `continue`, leave a loop with `break`, and put one loop inside another.

:::photo{src="/lesson-images/python/py-05-sketch.webp" alt="Sketchnote: Loops. A for loop runs its indented body once for each item in a list, in order, until the list runs out. Flow: total = 0 before, for amount in week, total = total + amount, next item again, return total after. Remember: set up the answer before the loop, not inside it; range(3) gives 0, 1, 2 and stops before 3; list positions start at 0, week[0] is the first item; return inside a loop ends the whole function at once." ai="true"}
One page of notes for this chapter.
:::

**One more problem, if you like:** [The missing token](/labs/challenges?chapter=d15-missing-token), about ten minutes. It comes from LabBox's Challenges: the text says what must come out, Check tells you whether it does, and the way is all yours. (Opening it starts
a clock, for the board of the fastest. There is no hurry: Check does not look at the time.)

Next, chapter 6: finding bugs. Two of Pocket's functions run without crashing, and give wrong answers anyway.
:::

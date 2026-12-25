:::step{type=story title="Weekly challenge: The shared ledger"}
:::character{name="Neha" role="Hostel treasurer"}
Neha's hostel floor keeps a shared ledger in a text file, one line for each payment: `2026-12-01,Asha,-250`. Some lines are typed badly. She wants the balance of each person, and the numbers of the bad lines, so that somebody can go and repair them.
:::

:::mission
Finish `balances(lines)` in `w03-ledger/ledger.py`, then press **Check**: `balances(["2026-12-01,Asha,-250", "oops"])` gives `({"Asha": -250}, [2])`. All the rules, with examples, stand in scene 5; scenes 2 to 4 help you with the idea. The clock started when you opened this challenge: the fastest correct solves are on the challenge board.
:::
:::

:::step{type=concept title="The idea you need"}
What people type is messy, and a program that stops at the first bad line helps nobody. They repair it, start again, and the program stops at the next one. So **every line is judged on its own**: a good one is counted, a bad one is written down with its number, and either way the work goes on.

Two tools help with that. `enumerate(things, 1)` hands you the things of a list one by one, each with its number, counted from 1 as people do. And `int("two")` does not give a wrong number: it raises a `ValueError`. With `try` and `except ValueError`, your program hears of it and decides what to do.

```python
for number, colour in enumerate(["red", "green"], 1):
    print(number, colour)
```

This prints `1 red` and `2 green`.
:::

:::step{type=predict title="Guess first"}
:::question
A line reads `2026-12-01,Ravi,two hundred`. What should happen?
:::
- [ ] Stop with an error
- [x] Record line N as bad and keep going
- [ ] Count it as 0
:::explain
One bad line should not hide everyone else's balance. Report it with its number, so that it gets repaired.
:::
:::

:::step{type=try title="Try it as you go"}
Run your code on an example while you work. Check tries many more:

```bash run
cd /workspace/w03-ledger && python3 -c "from ledger import balances; print(balances(['2026-12-01,Asha,-250', 'oops', '2026-12-02,Ravi,400', '2026-12-03,Asha,100']))"
```

For now this prints `({}, [])`. When your function is right, it prints `({'Asha': -150, 'Ravi': 400}, [2])`.
:::

:::step{type=task task=ledger title="The shared ledger" file="w03-ledger/ledger.py" line="1"}
Finish `balances(lines)` in `w03-ledger/ledger.py`. `lines` is a list of texts. A good line is `date,name,amount`: three parts, with commas and no spaces between them. The amount is a whole number, and it can have a minus sign.

The function returns two things together, `(totals, bad)`:

- `totals` is a dictionary. Under each name stands the sum of that person's amounts, also when it is 0.
- `bad` is a list with the numbers of the bad lines, from top to bottom. The first line has number 1.

A line is **bad** when it does not have exactly three parts, when the name is empty, or when the amount is not a whole number. You need not look at the date. A bad line changes nothing in `totals`: whoever stands only in bad lines is not in there.

A **blank** line has nothing in it, or only spaces. It is skipped and is not bad, but it has a number like every other line.

Take these seven lines:

| Number | Line | |
|---|---|---|
| 1 | `2026-12-01,Asha,-250` | good |
| 2 | `oops` | bad: only one part |
| 3 | `2026-12-02,Ravi,12.5` | bad: not a whole number |
| 4 | | blank |
| 5 | `2026-12-03,,5` | bad: no name |
| 6 | `2026-12-04,Asha,1,200` | bad: four parts |
| 7 | `2026-12-05,Asha,100` | good |

For them, `balances` returns `({"Asha": -150}, [2, 3, 5, 6])`. For an empty list, it returns `({}, [])`.

Then press **Check**.
:::

:::step{type=recap}
- Judge every line on its own, and go on after a bad one.
- Report a problem with a number that people can find in their file.
- Keep `try` and `except` close around the one thing that may fail, and name the error that you expect.
:::

:::step{type=story title="Weekly challenge: The shared ledger"}
:::character{name="Neha" role="Hostel treasurer"}
Neha's hostel floor keeps a shared ledger in a text file: `2026-12-01,Asha,-250`. Some lines are typed badly. She wants each person's balance and a list of the bad lines with their line numbers, so they can be fixed.
:::

:::mission
Solve it in `w03-ledger/ledger.py`, then press Check. The clock started when you opened this challenge: the fastest correct solves are on
the challenge board.
:::
:::

:::step{type=concept title="The idea you need"}
Real input is messy. **Parse each line on its own**, and when one is bad, record it and carry on instead of stopping. `enumerate(lines, 1)` gives line numbers that start at 1, as people count.
:::

:::step{type=predict title="Guess first"}
:::question
A line reads `2026-12-01,Ravi,two hundred`. What should happen?
:::
- [ ] Stop with an error
- [x] Record line N as bad and keep going
- [ ] Count it as 0
:::explain
One bad line should not hide everyone else's balance; report it with its number so it gets fixed.
:::
:::

:::step{type=try title="Try it as you go"}
Run your code on an example in the terminal while you work (the Check runs many more cases):

```bash run
cd /workspace/w03-ledger && python3 -c 'from ledger import balances; print(balances(["2026-12-01,Asha,-250", "2026-12-02,Ravi,400", "2026-12-03,Asha,100"]))'
```
:::

:::step{type=task task=ledger title="The shared ledger" file="w03-ledger/ledger.py" line="1"}
Write `balances(lines)` in `w03-ledger/ledger.py`: each line is `date,name,amount` (amount an integer, maybe negative). Return `(totals, bad)`: `totals` maps name to the sum of amounts; `bad` lists the line numbers (from 1) that do not have three parts, an empty name, or an amount that is not an integer. Blank lines are skipped, not bad.
:::

:::step{type=recap}
- Parse line by line and keep going past bad lines.
- Report problems with line numbers people can find.
- try and except around the risky part only.
:::

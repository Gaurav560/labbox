:::step{type=story title="Twelve photos, then twelve thousand"}
Tara's all-sky camera takes a photo of the whole sky every night, to record the clouds. It names them the way cameras
do: `IMG_0001.JPG`, `IMG_0002.JPG`... Anjali wants them named for what they are, `sky-0001.jpg`, before they go on the
website. Twelve photos you could rename by hand in a few minutes. But the camera has been running for three years. That
is about 1,100 photos already, and every year adds 365 more.

She also wants a small daily report: for each night, how many captures the dishes made. The data is there, one file per
night.

Both jobs are the **same small action, repeated**. That is what loops are for: write the action once, and let the shell
repeat it for every file, whether there are twelve or twelve thousand.

The idea is older than computers. In 1804 Joseph Marie Jacquard built a loom that wove patterns from a chain of punched
cards: one card per row of the fabric, read again and again in a loop. Engineers who later built the first computers
borrowed his punched cards.

:::photo{src="/lesson-images/linux/jacquard-loom.webp" alt="A wooden Jacquard loom with its long chain of punched cards hanging beside the threads" credit="Stephencdickson" license="CC BY-SA 4.0" source="https://commons.wikimedia.org/wiki/File:A_Jacquard_loom_showing_information_punchcards,_National_Museum_of_Scotland.jpg"}
A Jacquard loom and its chain of punched cards.
:::

:::mission
Rename every sky photo with one loop, and write a report script that counts the captures of every night.
:::
:::

:::step{type=concept title="for: once for each item"}
A `for` loop runs the same commands once for each item in a list, with the item in a variable:

```bash run
cd /workspace/11-loops
for t in Jupiter Saturn "Crab Nebula"; do
  echo "Pointing at $t"
done
```

```text
Pointing at Jupiter
Pointing at Saturn
Pointing at Crab Nebula
```

Read it as: **for** each `t` **in** this list, **do** these commands, **done**. (While you type it at the prompt, bash shows
a `>` at the start of the next lines: it is waiting for the `done`.) On one line it needs a `;` where a new line was:
`for t in Jupiter Saturn; do echo "$t"; done`.

The list is usually a **glob** from chapter 2, so the loop runs once per matching file, in alphabetical order:

```bash run
for f in captures/*.csv; do
  echo "$f has $(wc -l < "$f") lines"
done
```

```text
captures/captures-2026-11-17.csv has 213 lines
captures/captures-2026-11-18.csv has 199 lines
captures/captures-2026-11-19.csv has 241 lines
captures/captures-2026-11-20.csv has 252 lines
captures/captures-2026-11-21.csv has 306 lines
captures/captures-2026-11-22.csv has 188 lines
```

Six nights, three lines of code, and sixty nights would take the same three. Notice the quotes around `"$f"` inside the
loop: if a file name ever has a space in it, the loop still works.

:::diagram{name="linux-for-loop"}
The glob makes the list; the body runs once for each name, with the name in the variable.
:::

For a range of numbers, `seq` or braces make the list: `for i in $(seq 1 3)`, or `for i in {1..3}`.

**Check yourself:** what does `for f in *.log; do echo "$f"; done` print in a folder with `a.log` and `b.log`? (Two
lines: `a.log`, then `b.log`.)
:::

:::step{type=concept title="Cutting names apart"}
To rename, you need pieces of a name: from `charts/CHART_north.PNG`, say, only the word `north`. The shell can cut text from
the front and the back of a variable:

| Write | Means | `f=charts/CHART_north.PNG` gives |
|---|---|---|
| `${f#text}` | remove `text` from the **front** | `${f#charts/}` is `CHART_north.PNG` |
| `${f%text}` | remove `text` from the **end** | `${f%.PNG}` is `charts/CHART_north` |

A variable is only text, so you can try this without any such file:

```bash run
f=charts/CHART_north.PNG
echo "${f#charts/}"
echo "${f%.PNG}"
```

```text
CHART_north.PNG
charts/CHART_north
```

For the word in the middle you need two cuts, one from each end. The result of the first goes into a variable, and the second
cuts that one:

```bash run
f=charts/CHART_north.PNG
side=${f#charts/CHART_}
echo "$side"
side=${side%.PNG}
echo "$side"
```

```text
north.PNG
north
```

(To remember which is which: on most keyboards `#` is on the left of `$` and `%` on the right. `#` cuts the left, `%` the
right.)

`basename` and `dirname` do the folder part for you, and `basename` can drop an ending too:

```bash run
basename captures/captures-2026-11-17.csv .csv
dirname captures/captures-2026-11-17.csv
```

```text
captures-2026-11-17
captures
```
:::

:::step{type=example title="Worked example: rename safely, with a dry run first"}
Renaming many files with a loop is powerful, and one typo can scramble all of them. So professionals do a **dry run**
first: the same loop, with `echo` in front of the dangerous command, so it prints what it **would** do.

Make four small star charts to practise on, one for each side of the sky (`touch` makes empty files, which is enough here):

```bash run
cd /workspace/11-loops
mkdir -p charts
touch charts/CHART_north.PNG charts/CHART_east.PNG charts/CHART_south.PNG charts/CHART_west.PNG
```

They should be called `map-north.png` and so on. First the dry run:

```bash run
for f in charts/CHART_*.PNG; do
  side=${f#charts/CHART_}
  side=${side%.PNG}
  echo mv "$f" "charts/map-$side.png"
done
```

```text
mv charts/CHART_east.PNG charts/map-east.png
mv charts/CHART_north.PNG charts/map-north.png
mv charts/CHART_south.PNG charts/map-south.png
mv charts/CHART_west.PNG charts/map-west.png
```

1. The glob gives each file in turn, with its folder in front.
2. Two cuts leave only the part that is worth keeping, `north`.
3. The new name is put together around it: the folder again, `map-`, the word, and the new ending.
4. `echo mv ...` only **prints** the command. Nothing was renamed.

Read the output. Is every line right? Then the same loop without the `echo` does it for real:

```bash run
for f in charts/CHART_*.PNG; do
  side=${f#charts/CHART_}
  side=${side%.PNG}
  mv "$f" "charts/map-$side.png"
done
ls charts
```

```text
map-east.png  map-north.png  map-south.png  map-west.png
```

(At the prompt, the up arrow brings the loop back, so you only have to remove one word.) The same habit works for `rm`, `cp`
and `chmod` in loops.
:::

:::step{type=task task=rename_photos title="Your turn: rename the sky photos"}
Stay in `/workspace/11-loops`, one level above the photos, as in the example. Rename every photo in the folder `photos`, from
`photos/IMG_0001.JPG` to `photos/sky-0001.jpg`: same number, a `sky-` prefix, and a lowercase `.jpg`.

Use one loop, and do a dry run with `echo` first. When all is well, `ls photos` shows `sky-0001.jpg` to `sky-0012.jpg`, and
nothing else. Press **Check**.

If something goes wrong, nothing is lost: `bash /lab/setup/11.sh` puts the twelve photos back as they were (and the capture
files too).

The usual slips, each one tried against the check:

- Cutting only the front. The names become `sky-0001.JPG`, with the capital ending, and Check shows them next to the wanted
  `sky-0001.jpg`. A second loop over the new names can fix the endings.
- Forgetting the folder in the new name. `mv photos/IMG_0001.JPG sky-0001.jpg` moves the photo **out** of `photos`. Check
  notices, and says how to bring them back.
:::

:::step{type=concept title="while, read and functions"}
A `while` loop repeats **as long as** a command succeeds:

```bash run
count=0
while [ $count -lt 3 ]; do
  count=$((count + 1))
  echo "try $count"
done
```

```text
try 1
try 2
try 3
```

Its most common use is reading a file **line by line**, with `read`. `plan.txt` holds tonight's three targets, one on each
line:

```bash run
cd /workspace/11-loops
while read -r line; do
  echo "-> $line"
done < plan.txt
```

```text
-> Crab Nebula
-> Orion Nebula
-> Jupiter
```

(`-r` keeps backslashes as they are; always use it. `< plan.txt` after `done` is what the loop reads from.) Do not use `for`
with `$(cat file)` for this. It splits on every space, not on every line:

```bash run
for word in $(cat plan.txt); do
  echo "-> $word"
done
```

```text
-> Crab
-> Nebula
-> Orion
-> Nebula
-> Jupiter
```

A **function** gives a few lines a name, so you can use them again, with arguments like a script:

```bash run
greet() {
  echo "Hello, $1"
}
greet Anjali
greet operator
```

```text
Hello, Anjali
Hello, operator
```

And `case` picks one branch by matching a value against patterns, tidier than many `elif`s. Each branch ends with `;;`, the
pattern `*` catches everything else, and `esac` (`case` backwards) ends it:

```bash run
dish=dish-2
case "$dish" in
  dish-1) echo "the north dish" ;;
  dish-2) echo "the middle dish" ;;
  *) echo "no such dish: $dish" ;;
esac
```

```text
the middle dish
```
:::

:::step{type=predict title="Guess first"}
:::question
A night file has 213 lines, and its first line is the header `capture_id,dish,target`. What should the report print
for that night?
:::
- [ ] 213
- [ ] 214
- [x] 212
:::explain
The header is not a capture, so one less than the line count: `$((lines - 1))`. Same lesson as chapter 3, now inside a
loop.
:::
:::

:::step{type=task task=daily_report title="Your turn: report.sh" file="11-loops/report.sh" line="5"}
Finish `report.sh` in `/workspace/11-loops`. It gets a folder as `"$1"`, and prints one line for every file
`captures-YYYY-MM-DD.csv` in it, oldest first: the date, a space, and the number of captures. The header line of each file
is not a capture. Other files in the folder do not count.

```bash run
cd /workspace/11-loops
bash report.sh captures
```

For your own folder that should print six lines, the first `2026-11-17 212` and the last `2026-11-22 187`. The check runs it on
two folders that it makes itself. One of them has a space in its name, and in one night nothing was recorded, so the number is
0. Press **Check**.

You have met every piece already: a pattern in a folder whose name comes from a variable (chapter 9: quotes around the
variable, none around the `*`), cutting a name from both ends, `$(wc -l < file)`, and `$(( ))` for the header. The dates are
written so that alphabetical order is also oldest first.

The usual slips, each one tried against the check:

- Printing the line count as it is. Every count is one too high, and Check says the header line is not a capture.
- The whole path in one pair of quotes, `"$1/captures-*.csv"`. Then the `*` is only a star, no file has that name, and `wc`
  says so.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why run a renaming loop with `echo` in front of `mv` first?
:::
- [ ] `mv` then waits for a yes or no before each file
- [ ] If one name is wrong, bash takes the whole loop back
- [x] You read every command before anything is changed
:::explain
A dry run costs one second and catches the typo that would otherwise rename a thousand files wrongly.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
`n=IMG_0042.JPG`. What is `${n#IMG_}`?
:::
- [x] `0042.JPG`
- [ ] `IMG_0042`
- [ ] `0042`
:::explain
`#` removes the text from the front. To also drop `.JPG`, cut from the end with `%`: `${n%.JPG}`.
:::
:::

:::step{type=deep-dive title="Go deeper: empty globs, find with loops, and doing it in parallel"}
**When nothing matches.** If no file matches a glob, bash leaves the pattern as it is, and the loop runs once with the
pattern itself as the name:

```bash run
cd /workspace/11-loops
for f in photos/*.PNG; do echo "found $f"; done
```

```text
found photos/*.PNG
```

The option `nullglob` makes a glob with no matches expand to nothing, so the loop simply does not run. `shopt -s` switches a
bash option on:

```bash run
( shopt -s nullglob; for f in photos/*.PNG; do echo "found $f"; done; echo "done" )
```

```text
done
```

The round brackets run everything inside them in a second, short-lived shell, so the option is gone afterwards. In a script you
do not need them. In your own terminal you do: with `nullglob` left on, `ls *.PNG` in a folder without such files would list
**everything**.

Or check inside the loop: `[ -e "$f" ] || continue` skips names that do not exist.

**Whole trees.** A glob only looks in one folder. For every file in a tree, feed `find` into `while read`:

```bash run
find photos captures -name "*17.csv" | while read -r f; do echo "found $f"; done
```

```text
found captures/captures-2026-11-17.csv
```

**Faster with many cores.** A loop does one file at a time. For slow work (compressing images, say), `xargs -P 4` runs four at
once, on a computer with four cores. (This lab machine has half of one, so here it would not help.) GNU `parallel` can do the same
and more; it is a package of its own, and not installed here.

**Ready-made tools.** Ubuntu has small programs that rename by pattern in one line, `rename` and `mmv` (not installed here).
Knowing the loop means you never depend on them.
:::

:::step{type=recap}
You can now:

- repeat commands for every item, file or number with `for`, and for every line of a file with `while read -r`;
- cut names apart with `${f#front}`, `${f%end}`, `basename` and `dirname`;
- rename many files safely: a dry run with `echo` first, then for real;
- write small functions, use `case`, and handle globs that match nothing.

Next, chapter 12: the environment, PATH, and how programs find their settings.

:::photo{src="/lesson-images/linux/linux-11-notes.webp" alt="Handwritten notes about loops: for f in *.csv; do ...; done; while read -r line; $&#123;f#front&#125;  $&#123;f%end&#125;; dry run: echo mv first; one loop, any number of files" ai="true"}
One page of notes for this chapter.
:::
:::

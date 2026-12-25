:::step{type=story title="Too long to read"}
Every night Tara writes two files. `observations.csv` lists every observation: which dish, which target, for how long,
and how strong the signal was. `app.log` is the diary of the program that drives the dishes: one line for everything it
does, all night.

Anjali needs two answers before the morning meeting: how many observations are in the file, and what happened at the
very end of the night. Opening the files and scrolling would take an hour, and you would still lose count.

In 1967 a young astronomer, **Jocelyn Bell Burnell**, did read her telescope's output by eye: about 30 metres of paper
chart, every day. In it she noticed a tiny, regular "bit of scruff" that turned out to be the first **pulsar** ever
found, a spinning dead star. It was one of the great discoveries of the century, and it took months of careful reading.
On a Linux server, the same kind of question takes one command.

:::photo{src="/lesson-images/linux/jocelyn-bell-burnell.webp" alt="A young Jocelyn Bell Burnell in 1967, with curly hair and dark glasses, smiling at the camera" credit="Roger W Haworth" license="CC BY-SA 2.0" source="https://commons.wikimedia.org/wiki/File:Susan_Jocelyn_Bell_(Burnell),_1967.jpg"}
Jocelyn Bell Burnell in 1967, the year she found the first pulsar.
:::

:::mission
Count the night's observations without opening the file, and save the last 20 lines of the log.
:::
:::

:::step{type=concept title="Five ways to look inside a file"}
`cat` prints a whole file. That is perfect for a short file and terrible for a long one: 1,249 lines fly past and only
the last screenful stays. Linux has a tool for each way of looking:

| Command | Shows | Use it for |
|---|---|---|
| `cat file` | the whole file | short files |
| `head file` | the first 10 lines (`-n 5` for 5) | what the file looks like, its header |
| `tail file` | the last 10 lines (`-n 20` for 20) | the newest lines of a log |
| `less file` | one screen at a time, to scroll and search | reading a long file |
| `wc file` | counts: lines, words, bytes | how big is it? |

Start with the first five lines of the observations:

```bash run
cd /workspace/03-reading-files
head -5 observations.csv
```

```text
obs_id,dish,target,minutes,signal
10001,dish-1,Sun,10,weak
10002,dish-3,Cygnus A,60,strong
10003,dish-3,Crab Nebula,30,weak
10004,dish-3,Saturn,10,good
```

The first line is special: it is the **header**, the names of the columns. A `.csv` file (comma-separated values) is a
table written as text, one row per line, columns separated by commas.

Now the last four lines of the log:

```bash run
tail -n 4 app.log
```

```text
2026-11-24 05:56:32 INFO  capture=20596 dish moved to target
2026-11-24 05:57:39 INFO  capture=20597 calibration done
2026-11-24 05:58:46 INFO  capture=20598 dish moved to target
2026-11-24 05:59:53 INFO  capture=20599 capture saved
```

**less** is the one you will use most on real servers. It opens a file of any size at once, because it only reads what
fits on the screen. It also takes over the whole terminal: there is no prompt, and what you type now goes to `less`. So
learn its keys before you open it, and the last one first:

| Key | Does |
|---|---|
| **q** | quit: back to your prompt |
| **space**, **b** | one page on, one page back |
| **/word** then Enter | search for a word; **n** goes to the next match |
| **G**, **g** | the end of the file, the start |

Open the log. Type `/ERROR` and press Enter, press `n` a few times, and press `q` when you are done:

```bash run
less app.log
```

At the bottom of the screen `less` shows the file's name, then a `:` while there is more to read, and `(END)` on the last
page.

**Check yourself:** which command shows the first line of a file, and only that? (`head -n 1 file`, or `head -1 file`.)
:::

:::step{type=try title="How big is it?"}
`wc` (word count) counts lines, words and bytes:

```bash run
cd /workspace/03-reading-files
wc observations.csv
```

```text
 1249  1951 39549 observations.csv
```

1,249 lines, 1,951 words, 39,549 bytes. `-l` asks for lines only, and you may give several files:

```bash run
wc -l observations.csv app.log
```

```text
 1249 observations.csv
  600 app.log
 1849 total
```

Notice that the file's name is repeated in the answer. When you want **just the number** (to save it, or to use it in a
calculation), give `wc` the file through `<`, so it never learns the name:

```bash run
wc -l < observations.csv
```

```text
1249
```

`ls -lh` shows sizes in a human-friendly way (`-h` for human):

```bash run
ls -lh
```

```text
total 76K
-rw-r--r-- 1 learner learner 34K Dec 23 20:57 app.log
-rw-r--r-- 1 learner learner 39K Dec 23 20:57 observations.csv
```
:::

:::step{type=predict title="Guess first"}
:::question
Another file, `dishes.csv`, has a header line and then one line for each of Tara's three dishes. What does `wc -l < dishes.csv` print?
:::
- [x] 4
- [ ] 3
- [ ] 2
:::explain
`wc -l` counts every line, and the header line with the column names is one of them. So the number of lines is one more than the number
of dishes.
:::
:::

:::step{type=task task=count_observations title="Your turn: count the observations"}
How many observations did Tara record? Write **just the number** into `answer-observations.txt` in
`/workspace/03-reading-files`. Careful with the header. Press **Check**.

You have both pieces: the tool that counts lines, which you have just used, and chapter 1's `echo ... >`, which puts into a file
whatever you tell it to.

The usual slip, tried against the check: `wc -l observations.csv > answer-observations.txt`. It saves
`1249 observations.csv`: the file's name is in it, and the header was counted. Check notices the 1249 and reminds
you about the header.
:::

:::step{type=example title="Worked example: reading a log like an engineer"}
A log is read from the end, because the newest lines are at the bottom, and from the middle when you know what you
are looking for. Here is the start of last night's log:

```bash run
cd /workspace/03-reading-files
head -3 app.log
```

```text
2026-11-23 20:00:00 INFO  capture=20000 data copied to archive
2026-11-23 20:01:07 INFO  capture=20001 calibration done
2026-11-23 20:02:14 INFO  capture=20002 data copied to archive
```

Every log line starts with the date and time, then a **level**: `INFO` (all is well), `WARN` (worth a look), `ERROR`
(something failed). That shape is common to most servers' logs, though each program chooses its own exact layout. (This
log has 23 `ERROR` lines; chapter 4 counts them with one command.)

`cat -n` numbers the lines. Handy when someone says "look at line 500":

```bash run
cat -n observations.csv | head -3
```

```text
     1	obs_id,dish,target,minutes,signal
     2	10001,dish-1,Sun,10,weak
     3	10002,dish-3,Cygnus A,60,strong
```

(The `|` hands the result of `cat -n` to `head -3`, which keeps three lines of it. That is a pipe, the subject of
chapter 4.)

And `sed -n "500,502p"` prints only lines 500 to 502. (`sed` can also change text: chapter 9 does that.)

```bash run
sed -n "500,502p" observations.csv
```

```text
10499,dish-3,Vela Pulsar,10,weak
10500,dish-1,Pleiades,5,good
10501,dish-1,Sun,30,weak
```

**Watching a log live.** The most useful of all on a working server is **`tail -f`** (follow). It shows the last lines,
then **keeps waiting**, and prints each new line the moment it is written. Engineers keep a `tail -f` open in one terminal
during almost every incident.

`app.log` is finished: nobody writes to it any more. So make a small log that can still grow, and follow it:

```bash run
echo "20:00 dish 1 moves" > live.log
tail -f live.log
```

```text
20:00 dish 1 moves
```

The prompt does not come back, because `tail` is waiting for more. Open a second terminal with the **+** beside the
Terminal tab, and add a line from there (`>>` adds to the end of a file):

```bash run
echo "20:01 dish 2 moves" >> /workspace/03-reading-files/live.log
```

Look at the first terminal: the new line is there. Go back to it and press **Ctrl+C**, which stops `tail` and gives you
the prompt again. You can close the second terminal.
:::

:::step{type=task task=last_lines title="Your turn: the end of the night"}
Anjali wants the end of the night on her desk. Save the **last 20 lines** of `app.log` into a new file called
`recent.log`, in `/workspace/03-reading-files`.

`wc -l recent.log` should say 20, and `head -1 recent.log` should be a line from about 5:40 in the morning (ours:
`2026-11-24 05:40:40 INFO  capture=20580 capture saved`). Press **Check**.

Two pieces again. The table at the start of this chapter shows how to ask for the last lines, as many as you like. And the `>`
that you used with `echo` works behind every command: what would have come to the screen goes into the file.

The usual slip, tried against the check: running it a second time with `>>` instead of `>`. `>>` **adds** to the end
of a file (chapter 4), so `recent.log` had 40 lines, and Check said so. `>` replaces the file's contents each time.
:::

:::step{type=concept title="Help when you need it: man pages"}
Nobody remembers every option of every command. Professionals look things up, all the time, with **man** (manual). A man
page opens in `less`, so the keys are the ones you know: space for more, `/word` to search, **`q` to leave**:

```bash run
man wc
```

Its first screen (as wide as your terminal, so your lines may break in other places):

```text
WC(1)                                     User Commands                                     WC(1)

NAME
       wc - print newline, word, and byte counts for each file

SYNOPSIS
       wc [OPTION]... [FILE]...
       wc [OPTION]... --files0-from=F

DESCRIPTION
       Print newline, word, and byte counts for each FILE, and a total line if more than one FILE
       is  specified.   A word is a non-zero-length sequence of printable characters delimited by
```

Every man page has the same parts: **NAME** (one line), **SYNOPSIS** (how to call it: `[...]` means optional, `...`
means "as many as you like"), **DESCRIPTION** and the options, and at the end **EXAMPLES** on many pages.

Don't know the command's name? `man -k` searches the one-line descriptions:

```bash run
man -k "last part"
```

```text
tail (1)             - output the last part of files
```

**Check yourself:** in a synopsis, what does `[FILE]...` tell you? (A file name is optional, and you may give
several.)
:::

:::step{type=try title="Changing a file in the terminal: nano"}
Most of the work on a server is reading, but sooner or later you have to change a line: a setting, a note, a script. In this lab an
editor stands beside the terminal. A real server has nothing but the terminal, so you need an editor that runs inside it. **nano** is
the easiest one, and Ubuntu brings it along. Open a file that does not exist yet:

```bash run
cd /workspace/03-reading-files
nano night-note.txt
```

It takes over the whole terminal, as `less` does. This is its screen (we left out the empty lines in the middle):

```text
  GNU nano 7.2                       night-note.txt

                                    [ New File ]
^G Help       ^O Write Out  ^W Where Is   ^K Cut        ^T Execute    ^C Location
^X Exit       ^R Read File  ^\ Replace    ^U Paste      ^J Justify    ^/ Go To Line
```

The two lines at the bottom are its keys, and `^` means **Ctrl**. You need only two of them to begin. Type these lines first, with
Enter between them; the arrow keys move you around:

```text
23:10 dish 2 stopped for wind
00:40 dish 2 moves again
```

A star has appeared behind the file's name at the top. It means "not saved yet".

1. **Ctrl+O** saves ("write out"). nano asks for the name and suggests the right one, so press Enter. It answers `[ Wrote 2 lines ]`,
   and the star is gone.
2. **Ctrl+X** leaves. If something is not saved, nano asks first, `Save modified buffer?`: `Y` saves it, `N` throws the change away,
   and Ctrl+C takes you back to the text.

You have your prompt again, and a file:

```bash run
cat night-note.txt
```

```text
23:10 dish 2 stopped for wind
00:40 dish 2 moves again
```

Three more, for the day when the file is long:

| You type | It does |
|---|---|
| **F6**, a word, Enter | searches for the word. (The list calls it `^W`. In a browser that is a bad idea: Ctrl+W closes the whole tab.) |
| **Ctrl+K**, then **Ctrl+U** | cuts out a line, and puts it back, here or somewhere else |
| `nano +14 file` | opens the file at line 14, for an error message that says "line 14" |

**If you land in `vi`.** Some commands open an editor for you, and on many systems that is `vi`, or `vim`. Nearly every Unix machine
has it, experts love it, and it puzzles everybody the first time: its keys are commands, not text. (We typed `hello`. It wrote nothing
and opened an empty line, because `o` means "open a line".) What you need to know today is the way out: press **Esc**, type `:q!` and
press Enter. That leaves without saving. Try it once, while nothing depends on it:

```bash run
vi night-note.txt
```

(To write in it: `i`, then your text, then Esc, then `:wq` and Enter to save and leave.)

**Check yourself:** nano asks `Save modified buffer?`, and you are not sure what you changed. What do you press? (`N`. The file stays
as it was.)
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
A log file is 4 GB. Which command lets you start reading it at once?
:::
- [x] `less app.log`
- [ ] `cat app.log`
- [ ] `nano app.log`
:::explain
`less` reads only the part on the screen, so it opens at once, whatever the size. `cat` would send all 4 GB past your eyes, and
an editor like `nano` reads the whole file into memory before you see the first line.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
You want to watch new lines arrive in `app.log` while the dishes move. Which command?
:::
- [ ] `tail -n 100 app.log`
- [x] `tail -f app.log`
- [ ] `head -f app.log`
:::explain
`-f` (follow) keeps the file open and prints each new line as it is written. `Ctrl+C` stops it. Without `-f`, `tail` prints the
last lines of this moment and ends. New lines arrive at the end of a log, so `head` looks in the wrong place.
:::
:::

:::step{type=deep-dive title="Go deeper: text, bytes and very big files"}
**Everything is text.** Linux's tools work on lines of text, which is why logs, settings and data like CSV are kept as
text: every tool can read every file. Binary files (photos, programs) need special tools; `cat` on one prints garbage,
and can confuse the terminal. If that happens, type `reset` and press Enter.

**Lines end with a newline.** A line is the text up to a newline character. That is what `wc -l` counts, and why a
file whose last line has no newline at the end counts one line less than you expect.

**Speed.** `head` and `tail` are fast on any size: `tail` jumps straight to the end of the file instead of reading it
all. `wc -l` reads the whole file, but at hundreds of megabytes a second. Counting the lines of a 4 GB log takes a few
seconds; scrolling it by hand would take a lifetime.

**Compressed logs.** The lines of a log repeat themselves a lot, so it packs well. `gzip` makes a compressed file, and `-k` (keep)
leaves the original where it is:

```bash run
cd /workspace/03-reading-files
gzip -k app.log
ls -lh app.log app.log.gz
```

```text
-rw-r--r-- 1 learner learner  34K Dec 24 01:16 app.log
-rw-r--r-- 1 learner learner 4.1K Dec 24 01:16 app.log.gz
```

An eighth of the size, and nothing is lost. Servers keep their old logs like this, as `app.log.2.gz`. You do not have to unpack such a
file: `zless app.log.gz` opens it as `less` does, `zcat` prints it, and `zgrep` searches it. `gunzip` turns it back into the plain
file. (Whole folders are packed with `tar`: chapter 14.) Remove the practice file:

```bash run
rm app.log.gz
```
:::

:::step{type=recap}
You can now:

- choose the right way to look: `cat` (short), `head` and `tail` (start and end), `less` (long, with search);
- count lines, words and bytes with `wc`, and get just the number with `wc -l < file`;
- read a log from the end, number lines with `cat -n`, print a range with `sed -n`, and follow it live with `tail -f`;
- find help with `man`, `man -k` and `--help`, and read a synopsis;
- change a file on a machine that has only a terminal: `nano` with Ctrl+O and Ctrl+X, and the way out of `vi`, Esc and `:q!`.

Next, chapter 4: pipes, the idea that makes Linux's small tools add up to big ones.

:::photo{src="/lesson-images/linux/linux-03-notes.webp" alt="Handwritten notes about reading files: head, tail -n 20, less; wc -l < file: just the number; the header is not a row; tail -f: watch it live; man wc, then q" ai="true"}
One page of notes for this chapter.
:::
:::

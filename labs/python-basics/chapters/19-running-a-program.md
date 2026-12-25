:::step{type=story title="How do real tools know what you want?"}
When you type `python3 hello.py`, how does `python3` know which file to run? When you type `ls -l`, how does `ls`
know you want the long list? You give them **arguments**: words after the program's name. Every tool developers
use all day (`git`, `pip`, `pytest`) works this way. They do not stop to ask "which file?" with `input()` (chapter 3),
because then nothing else could run them: a script, a timer or a test has nobody at the keyboard.

Today Pocket becomes a real command-line tool. You will run it as `python3 summary.py expenses.csv --top 2`, it
will print your biggest spending categories, give a polite one-line message when something is wrong, and even
write its own help page.

:::mission
Finish `summary.py`, a command-line program that prints the top spending categories from a CSV file, and make it
behave like a professional tool when things go wrong.
:::
:::

:::step{type=concept title="sys.argv: the words after the program's name" file="19-running-a-program/args_demo.py" line="2-5"}
When a program starts, Python puts the words you typed into a list called `sys.argv`. The name comes from the language
C and is short for **arg**ument **v**ector: vector is an old word for a list. Open `args_demo.py`, then run it with some
words after its name:

```bash run
cd /workspace/19-running-a-program && python3 args_demo.py expenses.csv --top 2
```

```text
program: args_demo.py
arguments: ['expenses.csv', '--top', '2']
```

`sys.argv[0]` is the program's own name, and the rest are the arguments, always as **strings**, even the `2`.
Try it with other words, or none at all.

You could pick the arguments out of that list yourself, but checking them properly gets messy fast: which ones are
required, what is a number, what happens when one is missing. Python has a standard module for exactly that job.
:::

:::step{type=example title="Worked example: argparse does the hard work" file="19-running-a-program/convert.py" line="2-9"}
`argparse` (from the standard library, chapter 17) turns a description of your arguments into a full command-line
interface. `convert.py` in this chapter's folder is a small finished program that uses it. It turns kilometres into
miles:

```python
import argparse

parser = argparse.ArgumentParser(description="Convert kilometres to miles")
parser.add_argument("km", type=float, help="the distance in kilometres")
parser.add_argument("--decimals", type=int, default=2, help="how many decimals to show (default 2)")
args = parser.parse_args()

print(round(args.km * 0.621371, args.decimals), "miles")
```

Try it with the length of a marathon:

```bash run
cd /workspace/19-running-a-program && python3 convert.py 42.195 --decimals 1
```

```text
26.2 miles
```

1. `ArgumentParser(description=...)` creates the parser. The description appears in the help page.
2. `add_argument("km", type=float, ...)` adds a **positional** argument: you type only its value, and its place says
   what it is. It is required, and `type=float` turns the text `"42.195"` into a number for you.
3. `add_argument("--decimals", type=int, default=2, ...)` adds an **option**: its name starts with `--`, and you may
   leave it out. Then it has its default, here 2.
4. `help="..."` is one line about the argument, for the person who will use your program. The next step shows where it
   appears.
5. `parse_args()` reads `sys.argv`, checks everything, and gives back `args`, with one attribute per argument:
   `args.km` and `args.decimals`.

Now run it again without `--decimals 1`. It prints `26.22 miles`: nobody said how many decimals, so the default did.
:::

:::step{type=try title="A tool that writes its own help page" file="19-running-a-program/convert.py" line="4-7"}
With `argparse` you get three things for free. The first is a help page. Every program that uses `argparse` has one,
behind `--help`:

```bash run
cd /workspace/19-running-a-program && python3 convert.py --help
```

```text
usage: convert.py [-h] [--decimals DECIMALS] km

Convert kilometres to miles

positional arguments:
  km                   the distance in kilometres

options:
  -h, --help           show this help message and exit
  --decimals DECIMALS  how many decimals to show (default 2)
```

Nobody typed that page. `argparse` built it from the description and the two `help=` lines you have just read. In the
first line, square brackets mean "you may leave this out".

The second is a check of every value. Give it a word where a number belongs:

```bash run
cd /workspace/19-running-a-program && python3 convert.py many
```

```text
usage: convert.py [-h] [--decimals DECIMALS] km
convert.py: error: argument km: invalid float value: 'many'
```

The third is a check for missing arguments. Run `python3 convert.py` with nothing after it: the last line says
`error: the following arguments are required: km`.

Not one traceback: each time a short text for a person, and the program stops. Now you write a program that can do the
same.
:::

:::step{type=task task=summary_top title="Your turn: the top categories"}
Now the tool from the beginning of this chapter. When `summary.py` is finished, anybody can ask Pocket where the money
goes, without reading a line of your code:

| What people type | What the program prints |
|---|---|
| `python3 summary.py expenses.csv --top 2` | the 2 categories with the highest totals |
| `python3 summary.py expenses.csv` | the top 3, because nobody has said another number |
| `python3 summary.py expenses.csv --top 10` | every category, when there are fewer than 10 |
| `python3 summary.py expenses.csv --top two` | no category, only the two lines further down |

Each category gets a line of its own, the highest total first, and nothing else is printed. For the second row of the
table, the whole output is exactly this:

```text
rent: 18000.00
shopping: 4095.00
fun: 3250.00
```

Three things are in `summary.py` already: `argparse`, `sys` (you need it for the next task) and `read_totals` from
chapter 15. (A finished copy of it is in this folder, as `file_tools.py`.) The rest of the file is empty, and how you
fill it is up to you. Try the rows of the table one after the other, beginning with the first:

```bash run
cd /workspace/19-running-a-program && python3 summary.py expenses.csv --top 2
```

With `--top 10`, the last line is `: 350.00`. That is chapter 15's row with no category, still here, and the capstone
deals with it. And a word in the place of the number is refused, just as `convert.py` refused `many` a moment ago:

```bash run
cd /workspace/19-running-a-program && python3 summary.py expenses.csv --top two
```

```text
usage: summary.py [-h] [--top TOP] path
summary.py: error: argument --top: invalid int value: 'two'
```

(The program ends with exit code 2 then, like `convert.py`. The next step explains that number.) When all four rows of
the table work, press **Check**. It asks about another file, with other amounts in it.

Curious? Your own program has a help page now, too: `python3 summary.py --help`.
:::

:::step{type=concept title="Exit codes, and errors that do not scare people"}
Every program, when it ends, hands back a number to whoever started it: its **exit code**. `0` means success;
anything else means something went wrong. You can see it in the terminal with `echo $?` right after a command.
Scripts and other tools rely on it: a test run that exits with 1 tells the build system to stop.

Now think about the person using Pocket. They mistype the file name. Should they see a 10-line traceback? No. A
professional tool:

- prints **one clear line** saying what is wrong, to the error channel (`print(..., file=sys.stderr)`), not to
  normal output (the next step shows what that channel is);
- exits with a non-zero code, with `sys.exit(1)`.

See what your program does today when the file is not there. (`;` means "and then, whatever happened, run this too", so
the second command shows the exit code of the first.)

```bash run
cd /workspace/19-running-a-program && python3 summary.py missing.csv; echo "exit code $?"
```

You get a traceback that ends in `FileNotFoundError: [Errno 2] No such file or directory: 'missing.csv'`. All of it is
true, and none of it is meant for a person who mistyped a name. The exit code is 1 already, because Python itself gives
1 when a program stops with a traceback. After your next task, the same line prints only this:

```text
File not found: missing.csv
exit code 1
```

That is chapter 14's `try` / `except FileNotFoundError`, plus a friendly message and an exit code that you choose
yourself. (argparse already does this for missing arguments: it exits with code 2 and a usage line.)
:::

:::step{type=try title="Two ways out: results and problems"}
A program does not have one way to put text on your screen. It has two. Results go to the **normal output** (its full
name is standard output, `stdout`), and a plain `print` always writes there. Problems go to the **error channel**
(standard error, `stderr`), and `print(..., file=sys.stderr)` writes there. Both end up on the screen, so they look like
one.

You see the difference when somebody wants to keep the results. In the terminal, `> out.txt` after a command means "put
the normal output into this file, not on the screen". This little program prints one line to each channel:

```bash run
cd /workspace/19-running-a-program && python3 -c "import sys; print('rent: 18000.00'); print('2 rows skipped', file=sys.stderr)" > out.txt
```

```text
2 rows skipped
```

The result went into the file. The problem still reached you. Look into the file:

```bash run
cat /workspace/19-running-a-program/out.txt
```

```text
rent: 18000.00
```

With a plain `print` for both, the second line would be in the file too, among the results, and you would not have seen
it.

:::diagram{name="linux-streams"}
The drawing calls them streams, and gives them numbers: 1 is the normal output, 2 is the error channel. (0 is the way in,
where `input()` reads.) Step 3 is the command you have just run. The last two steps send the problems into a file as well.
:::
:::

:::step{type=concept title="Quiet on import: the __main__ check"}
Remember chapter 17: `import` **runs** a module's file. So if `summary.py` does its work at the top level, then
`import summary` from another program (or from a test!) would start reading arguments and printing totals. That
is a nasty surprise.

The fix is one of the most recognisable lines in Python:

```python
def main():
    ...  # read the arguments, do the work

if __name__ == "__main__":
    main()
```

Python sets the variable `__name__` for every module. When you **run** a file (`python3 summary.py`), its
`__name__` is the special string `"__main__"`. When it is **imported**, `__name__` is the module's name,
`"summary"`. So that `if` means: "do the work only when I was run, not when I was imported". Put the program in a
`main()` function, and call it from under that line.

Two small slips make a program go completely silent: no result, and no error either. One is a `main()` that nobody calls,
because the last two lines are missing. The other is a name typed with one underscore, such as `"_main_"`. Both names
have **two** underscores on each side: `__name__` and `"__main__"`.
:::

:::step{type=task task=summary_errors title="Your turn: friendly errors, quiet imports"}
Make `summary.py` behave like a professional tool:

- For a file that does not exist, print `File not found: <path>` to `sys.stderr` and exit with code 1, with no
  traceback.
- `import summary` prints nothing at all: the work runs only under `if __name__ == "__main__":`.

```bash run
cd /workspace/19-running-a-program && python3 summary.py missing.csv; echo "exit code $?"; python3 -c "import summary"
```

The first line should say `File not found: missing.csv`, the exit code should be 1, and the import should print
nothing. Then press **Check**.

The usual slips: printing the message but forgetting `sys.exit(1)`, so the exit code is still 0 and other tools
think it worked; putting the `try` around the whole program, so the error message hides other bugs too (catch
only `FileNotFoundError`, around the `read_totals` call); or leaving the work at the top level, so the import
prints argparse's usage message, `error: the following arguments are required: path`.
:::

:::step{type=try title="One program asks another: data from the web" file="19-running-a-program/ask_rates.py" line="8-21"}
A friend in Germany wants to know what your month cost in euros. The rate changes every day, so nobody can write it into
Pocket once and for all. Pocket has to **ask** for it, as a weather app asks for the weather. One program sends a question,
the **request**. Another one, the **server**, sends back an answer, very often as JSON (chapter 15). That is how most of the
web works.

Your lab machine is not connected to the open internet, so you run both sides yourself. Python has a small web server in
its standard library. (It is there for trying things out, not for a real website.)

**Start the server.** It hands out the files of the folder it is started in. The folder `web` holds one file, `rates.json`,
with rates we made up for this lesson:

```bash run
cd /workspace/19-running-a-program/web && python3 -m http.server 8000 --bind 127.0.0.1
```

```text
Serving HTTP on 127.0.0.1 port 8000 (http://127.0.0.1:8000/) ...
```

The prompt does not come back, and that is right: a server waits for questions until somebody stops it. (`-m` runs a module
as a program. `8000` is the **port**: one machine can run many servers, and each listens at its own number. The last part,
`--bind 127.0.0.1`, lets in only programs from this machine.)

**Ask it a question.** Open a second terminal with the **+** next to the terminal's tab, and run the other side there:

```bash run
cd /workspace/19-running-a-program && python3 ask_rates.py http://localhost:8000/rates.json
```

```text
status: 200
1000 rupees = 10.10 EUR
1000 rupees = 11.80 USD
1000 rupees = 1,790.00 JPY
```

The heart of `ask_rates.py` is three lines long:

```python
with urlopen(address, timeout=5) as answer:
    print("status:", answer.status)
    data = json.load(answer)
```

1. `urlopen` (from `urllib.request`, in the standard library) sends the request. What it gives you can be read like an open
   file, so `json.load` works on it as it did on `pocket.json`. After that, `data` is an ordinary dictionary.
2. The **status** is a number that comes with every answer. `200` means "all is well, here it is".
3. `timeout=5` means: if nothing comes for five seconds, give up. Without it, a server that never answers could keep your
   program waiting for a very long time.

Now let the rate change, as it does in real life. Open `web/rates.json`, put another number after `"EUR"`, save the file and
ask again. Pocket knows the new rate, and nobody has touched the program or the server.

The address says where to ask. `localhost` is the name every machine has for itself, `8000` is the port, and `/rates.json` is
what you want from there. Look into the first terminal now. The server has written down your visit: the time, the request
(`GET` means "give me"), and the status it answered with.

```text
127.0.0.1 - - [23/Dec/2026 23:39:53] "GET /rates.json HTTP/1.1" 200 -
```

**Two things that go wrong every day.** First ask for something that is not there. Then ask at a port where nobody listens:

```bash run
cd /workspace/19-running-a-program && python3 ask_rates.py http://localhost:8000/rate.json; python3 ask_rates.py http://localhost:8001/rates.json
```

```text
The server answered, but with an error: 404 File not found
No answer: <urlopen error [Errno 111] Connection refused>
```

They look alike, and they are two different problems. **404** comes from a server that is running and has nothing under this
address: look for a typo in the last part. **Connection refused** means that no program is listening there at all: is the
server running, and is the port right? `ask_rates.py` catches the two one after the other, `HTTPError` first, because it is a
kind of `URLError` (chapter 16) and Python takes the first `except` that fits. The rest is what you have just built yourself:
one line to the error channel, and exit code 1.

Now go to the first terminal and stop the server with **Ctrl+C**. Ask it for the rates once more: now the right address is
refused too.

**A real address** is only another text in the same call. A service that answers programs like this is called a **web API**.
PyPI, where your packages came from in chapter 17, has one:

```python
with urlopen("https://pypi.org/pypi/requests/json", timeout=10) as answer:
    data = json.load(answer)
print(data["info"]["version"])
```

We ran these lines, and they printed `2.34.2`, the newest version of the package `requests` on that day. PyPI is the one
place on the web that your lab machine can reach. On your own computer the same three lines ask any web API you like: its
documentation tells you the address, and whether you need a key. (The package `requests` itself does this job with less
typing: `requests.get(address, timeout=10).json()`. Python's documentation recommends it to everybody who wants a more
comfortable tool than `urlopen`.)
:::

:::step{type=predict title="Quick check (1 of 3)"}
:::question
For `python3 tool.py data.csv --top 5`, what is `sys.argv[2]`?
:::
- [ ] `"data.csv"`
- [x] `"--top"`
- [ ] `5`
:::explain
`sys.argv` is `["tool.py", "data.csv", "--top", "5"]`: index 2 is `"--top"`, and every item is a string.
:::
:::

:::step{type=predict title="Quick check (2 of 3)"}
:::question
What exit code means a program succeeded?
:::
- [x] `0`
- [ ] `1`
- [ ] `200`
:::explain
`0` means success. Any other number means something went wrong; tools often use 1 for general errors and 2 for
wrong usage.
:::
:::

:::step{type=predict title="Quick check (3 of 3)"}
:::question
In `summary.py`, what is `__name__` when another file does `import summary`?
:::
- [x] `"summary"`
- [ ] `"__main__"`
:::explain
`__name__` is `"__main__"` only for the file you run directly. An imported module's `__name__` is its own name.
:::
:::

:::step{type=deep-dive title="Go deeper: stdin, pipes and making a real command"}
**Pipes.** Command-line tools are built to be chained. `python3 summary.py expenses.csv | head -1` sends Pocket's
output into another program that keeps only the first line. That is why error messages go to `stderr`: they still
reach your screen, but they do not pollute the data flowing through a pipe.

**Reading input.** `sys.stdin` lets a program read text piped into it, so tools can read files *or* the output of
other tools.

**A real command.** Packaging tools (with a `pyproject.toml`, chapter 17's Go deeper) can install your program as
a command, so people type `pocket expenses.csv` instead of `python3 summary.py expenses.csv`. That is exactly how
`pytest` and `pip` are installed.
:::

:::step{type=recap title="What you can do now"}
You can now:

- Read command-line arguments with `sys.argv`, and properly with `argparse` (positional arguments, options,
  defaults, types, and a free `--help`).
- Report errors like a professional tool: one line to `sys.stderr`, which stays on the screen when the results go into a
  file, and `sys.exit(1)`.
- Explain exit codes, and check one with `echo $?`.
- Keep a module quiet on import with `if __name__ == "__main__":`.
- Ask a web server for JSON with `urlopen`, and tell a 404 from a server that is not running.

:::photo{src="/lesson-images/python/py-18-sketch.webp" alt="Sketchnote: Running a program. Arguments are the words typed after the program's name; argparse reads them, checks them and writes --help. Flow: python3 summary.py expenses.csv --top 2, parse_args(), read_totals(path), sort and keep the top 2, two lines, rent and shopping. Remember: exit code 0 means success, any other number means trouble; errors go to sys.stderr, in one clear line; sys.exit(1) stops with a failure code; do the work in main(), called only when the file is run." ai="true"}
One page of notes for this chapter.
:::

That is the end of Part 3. Pocket is a real program now. One chapter left: the capstone, where you put it all
together.
:::

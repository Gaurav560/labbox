:::step{type=story title="It said Deployed. It was not."}
The observatory's website is deployed with a small script: build the pages, copy them into the live folder. Last week
the build failed, and the script did not care: it carried on, copied the half-built site, and printed **Deployed**.
For a day, schools saw a broken page about tonight's sky.

Look at what it does today. The practice folder has a `build.sh` that fails when you ask it to. The two words in front of
`bash` are settings: `NAME=value` in front of a command sets that variable **for this one command only**. So this line means
"run `deploy.sh`, with `BUILD_FAILS` set to `1` and `TARGET` set to `live`":

```bash run
cd /workspace/10-scripts
BUILD_FAILS=1 TARGET=live bash deploy.sh
echo "exit $?"
```

```text
build: error: tonight.html is not valid
Deployed to live
exit 0
```

An error, then "Deployed", then exit code 0, which means success (`$?` holds the exit code of the last command, chapter 4).
Every tool that runs this script believes it. And it gets worse: run it without the `TARGET` setting, and it tries to
delete `/site`, at the very top of the disk.

This chapter is about writing scripts that **check** things and **stop** when something is wrong. A space launch
works the same way: before lift-off, every station answers "go" or "no go", and a single "no go" holds the countdown.

:::photo{src="/lesson-images/linux/launch-control.webp" alt="Rows of engineers at consoles in a large launch control room during a countdown test" credit="NASA" license="Public domain" source="https://commons.wikimedia.org/wiki/File:Firing_Room_3_of_Launch_Control_Center,_Launch_Complex_39_countdown_test_(S69-34332).jpg"}
A launch control room: one "no go" stops the countdown.
:::

:::mission
Write a script that checks a file and reports with the right exit code, and make the deploy script stop at the first
failure.
:::
:::

:::step{type=concept title="Variables, quotes and arguments"}
A script is commands in a file, plus a few things that make it a program. First, **variables**: a name, `=`, a value,
with **no spaces** around the `=`. Read it back with `$`:

```bash run
cd /workspace/10-scripts
target=Jupiter
echo "Tonight: $target"
echo 'Tonight: $target'
```

```text
Tonight: Jupiter
Tonight: $target
```

**Double quotes** keep the text together but still fill in variables. **Single quotes** take everything literally.

Quotes matter most for values with spaces. Without them, the shell splits the value into separate words. Make a file with a
space in its name, and list it without quotes, then with quotes:

```bash run
file="star list.txt"
touch "$file"
ls -l $file
ls -l "$file"
rm "$file"
```

```text
ls: cannot access 'star': No such file or directory
ls: cannot access 'list.txt': No such file or directory
-rw-r--r-- 1 learner learner 0 Dec 23 21:17 'star list.txt'
```

The first `ls` was asked for two files, `star` and `list.txt`. The second was asked for one. The rule professionals follow:
**always write `"$variable"`, in double quotes**, unless you have a reason not to.

**Arguments** are the words after the script's name. Inside the script they are `$1`, `$2` and so on; `$#` is how many
there are, `"$@"` is all of them, and `$0` is the script's own name. The small script `args.sh`, open in the editor, prints
each one:

```bash run
cd /workspace/10-scripts
bash args.sh Jupiter "Crab Nebula"
```

```text
name of script: args.sh
first: Jupiter, second: Crab Nebula
how many: 2
all: Jupiter Crab Nebula
```

Now the same words without the quotes, and look at the second and the third line:

```bash run
bash args.sh Jupiter Crab Nebula
```

```text
name of script: args.sh
first: Jupiter, second: Crab
how many: 3
all: Jupiter Crab Nebula
```

Two more ways to make a value: `$(command)` puts in what a command prints, and `$(( ))` does arithmetic:

```bash run
today=$(date +%Y-%m-%d)
echo "Report for $today"
n=3
echo $((n * 15)) minutes
```

```text
Report for 2026-12-23
45 minutes
```
:::

:::step{type=concept title="Exit codes, tests and if"}
Every command ends with an **exit code** (chapter 4): `0` for success, anything else for failure. Scripts decide what
to do next by looking at it. **`[ ... ]`** is a command whose whole job is to test something and set the exit code. Is there
a file `build.sh` here? And one called `nothere`?

```bash run
cd /workspace/10-scripts
[ -e build.sh ]; echo $?
[ -e nothere ]; echo $?
```

```text
0
1
```

| Test | True when |
|---|---|
| `[ -e FILE ]` | the file exists |
| `[ -f FILE ]` / `[ -d FILE ]` | it is a plain file / a folder |
| `[ -s FILE ]` | it exists and is not empty |
| `[ "$a" = "$b" ]` | two texts are equal (`!=` for not equal) |
| `[ "$n" -gt 5 ]` | a number is greater than 5 (`-lt`, `-eq`, `-ge`, `-le`) |
| `[ ! -e FILE ]` | `!` turns any test around |

The spaces inside the brackets are required: `[` is a command, and its parts are its arguments. Leave one out, and bash
looks for a command with a strange name:

```bash run
[-e build.sh]
```

```text
bash: [-e: command not found
```

The same command also goes by the name `test`: `test -e build.sh` and `[ -e build.sh ]` do exactly the same.

`if` runs a block when a command succeeds. The small script `room.sh` gets a number, how many percent of a disk are used, and
decides between three answers:

```bash run
tail -n 9 room.sh
```

```text
if [ "$1" -ge 95 ]; then
  echo "nearly full: $1%" >&2
  exit 2
elif [ "$1" -ge 80 ]; then
  echo "filling up: $1%" >&2
  exit 1
else
  echo "enough room: $1%"
fi
```

`elif` ("else if") asks a second question when the first answer was no, `else` takes all the rest, and `fi`, the word `if`
backwards, ends the block. `exit N` ends the script at once with exit code N, and `>&2` sends a message to standard error, where
problems belong. Try all three answers:

```bash run
bash room.sh 45; echo "exit $?"
bash room.sh 85; echo "exit $?"
bash room.sh 97; echo "exit $?"
```

```text
enough room: 45%
exit 0
filling up: 85%
exit 1
nearly full: 97%
exit 2
```

Only the first test that is true counts, so their order matters. With the question about 80 in front, 97 would only be "filling up".

**When a script surprises you**, let bash show what it does. `bash -x` prints every command just before it runs, behind a `+`, with
the values filled in:

```bash run
bash -x room.sh 85
```

```text
+ '[' 85 -ge 95 ']'
+ '[' 85 -ge 80 ']'
+ echo 'filling up: 85%'
filling up: 85%
+ exit 1
```

The first question got a no, the second a yes, so the `echo` of that branch ran, and then the `exit`. Use it on your own scripts in
the two tasks of this chapter: it answers "why did it go there?" faster than reading the code again.

For one-line decisions, `&&` runs the next command only on success, and `||` only on failure:

```bash run
test -s site/index.html && echo "not empty"
ls nothere || echo "no such file, carrying on"
```

```text
not empty
ls: cannot access 'nothere': No such file or directory
no such file, carrying on
```

**Check yourself:** what exit code does `[ -e /etc/passwd ]` give? (0: the file exists, so the test succeeds.)
:::

:::step{type=task task=check_file title="Your turn: check_file.sh" file="10-scripts/check_file.sh" line="6"}
Finish `check_file.sh` in `/workspace/10-scripts`. It gets one file name as `"$1"`, and tells whether that file is ready to
use:

| The file | Print | Where | Exit code |
|---|---|---|---|
| exists and is not empty | `OK: NAME` | standard output | 0 |
| does not exist | `MISSING: NAME` | standard error | 1 |
| exists but is empty | `EMPTY: NAME` | standard error | 2 |

(NAME is the name as given.) Names may contain spaces. Everything you need is in the two steps before this one: the tests in
the table, `if` with `elif`, `>&2` and `exit`. Try all three cases:

```bash run
cd /workspace/10-scripts
bash check_file.sh deploy.sh; echo "exit $?"
bash check_file.sh "no such file.txt"; echo "exit $?"
touch "empty one.txt"
bash check_file.sh "empty one.txt"; echo "exit $?"
```

You are done when they end with 0, 1 and 2, each with its own message. Press **Check**.

The usual slips, each one tried against the check:

- `[! -e "$1" ]`, without the space after `[`. Bash looks for a command called `[!`, does not find it, and takes that for
  a "no".
- `file = "$1"`, with spaces around the `=`. That is no longer a variable: bash runs a command called `file`, and `$file`
  stays empty.
- `$1` without quotes. For `no such file.txt` the test then gets three words instead of one, bash complains about "too many
  arguments", and the script prints `OK:` for a file that does not exist.
:::

:::step{type=history title="One missing variable"}
In January 2015 a Linux user reported that running Steam, the popular games app, had **deleted every file he owned**,
including his backups on an external disk. The cause was one line in its shell script:

```bash
rm -rf "$STEAMROOT/"*
```

The script set `STEAMROOT` by working out where it lived. When that went wrong, `STEAMROOT` was **empty**, the line
became `rm -rf "/"*`, and it started deleting everything the user was allowed to delete. One comment in the script, just
above it, read: "Scary!"

:::solved
**Make the shell refuse.** Bash can stop a script at the first command that fails, and at a variable that does not exist.
It takes one line at the top, and the next step shows it. Notice that the second half would not have helped here:
`STEAMROOT` did exist, it held an empty text. For that case there is `${VAR:?message}`, which stops with the message when a
variable is missing **or empty**. Careful scripts also check a path before they delete anything under it.
:::

Bash has been the usual shell of Linux since the early 1990s. Its name is a pun: the "Bourne Again SHell", a free
rewrite of Stephen Bourne's 1979 Unix shell, written by Brian Fox for GNU in 1989.
:::

:::step{type=example title="Worked example: strict mode, and a guard" file="10-scripts/strict.sh" line="3"}
By default, bash carries on after a failing command. Three options change that, and most professional scripts start
with all of them:

| Option | Means |
|---|---|
| `set -e` | stop the script when a command fails |
| `set -u` | using a variable that does not exist is an error (one that exists but is **empty** is not) |
| `set -o pipefail` | a pipeline fails if **any** command in it fails, not just the last |

Written together: `set -euo pipefail`. The script `strict.sh`, open in the editor, starts with that line. Then it prints
`step 1`, runs `false`, a command that does nothing except fail, and would print `step 2`:

```bash run
cd /workspace/10-scripts
bash strict.sh
echo "exit $?"
```

```text
step 1
exit 1
```

It stopped at the failure, and passed the failure on: exit code 1. Now the same script without its `set` line (`grep -v`
leaves that line out, and `bash` runs what comes through the pipe):

```bash run
grep -v '^set' strict.sh | bash
echo "exit $?"
```

```text
step 1
step 2
exit 0
```

(One warning: this line belongs in scripts. If you type `set -e` at the prompt, the next command that fails closes your
terminal.)

**`-u`, and what it does not catch.** `clear_dish.sh` throws away the old calibration files of one dish. The dish comes from
a variable, `DISH`. (It only prints what it would delete, so play with it as you like.)

```bash run
DISH=dish-2 bash clear_dish.sh
```

```text
would delete: calibration/dish-2
```

Without `DISH`, strict mode stops it:

```bash run
bash clear_dish.sh
echo "exit $?"
```

```text
clear_dish.sh: line 5: DISH: unbound variable
exit 1
```

"Unbound" means: no such variable. But now set `DISH` to nothing at all, which is what a missing setting often looks like
when another program passes it on:

```bash run
DISH= bash clear_dish.sh
echo "exit $?"
```

```text
would delete: calibration/
exit 0
```

`DISH` exists, it is only empty, so `-u` has nothing to say, and the script would delete the calibration of **every** dish.
The cure is a guard, one more line under the `set` line. It is in `clear_dish_guarded.sh`:

```bash
: "${DISH:?DISH is not set. Run it like this: DISH=dish-2 bash clear_dish_guarded.sh}"
```

`${DISH:?message}` is the value of `DISH`, or, when `DISH` is missing or empty, the end of the script, with that message on
standard error. The `:` in front is a command that does nothing with its arguments; it is only there because a line has to
start with a command.

```bash run
DISH= bash clear_dish_guarded.sh
echo "exit $?"
```

```text
clear_dish_guarded.sh: line 4: DISH: DISH is not set. Run it like this: DISH=dish-2 bash clear_dish_guarded.sh
exit 1
```

**`pipefail`.** `bash -c '...'` runs the text in the quotes as a small script of its own, handy for trying something. Here is
a pipe whose first command fails, without the option and with it:

```bash run
bash -c 'false | true; echo "pipe exit $?"'
bash -c 'set -o pipefail; false | true; echo "pipe exit $?"'
```

```text
pipe exit 0
pipe exit 1
```

Without `pipefail`, a pipeline whose first command failed still "succeeds", because only the last command's exit code counts.

Now look at the deploy script once more. Without `TARGET`, today, it does this:

```bash run
bash deploy.sh
echo "exit $?"
```

```text
build: 2 pages built
cp: cannot create directory '/site': Permission denied
Deployed to 
exit 0
```

It ran `rm -rf /site`, failed to copy, and still said Deployed. (Harmless here: this machine has no `/site`, and a normal user
may not delete at the top of the disk anyway.)
:::

:::step{type=predict title="Guess first"}
:::question
A script starts with `set -euo pipefail`. Its third line, `./build.sh`, fails with exit code 1. What happens to line 4?
:::
- [ ] It runs, and at the end the script exits with 1
- [ ] It runs, because `./build.sh` is not part of a pipe
- [x] It never runs: the script stops here, with exit code 1
:::explain
`set -e` ends the script at the first command that fails (outside an `if`, `&&` or `||`, where failing is expected), and
the script's exit code tells whoever ran it that something went wrong.
:::
:::

:::step{type=task task=safe_deploy title="Your turn: a deploy that stops" file="10-scripts/deploy.sh" line="4"}
Fix `deploy.sh` in `/workspace/10-scripts`:

1. When a step fails, it must **stop** right there, and end with a failure code. Above all the build: when that fails, nothing
   may be deleted or copied, so that visitors still find the old site.
2. When `TARGET` is not set, **or is set but empty**, it must **refuse to run**: end with a failure code, and never reach
   the `rm`.
3. A normal deploy, `TARGET=live bash deploy.sh`, must still work: the old site removed, the new one copied.

You saw everything it needs in `strict.sh` and `clear_dish_guarded.sh`. Try all four cases:

```bash run
cd /workspace/10-scripts
BUILD_FAILS=1 TARGET=live bash deploy.sh; echo "exit $?"
bash deploy.sh; echo "exit $?"
TARGET= bash deploy.sh; echo "exit $?"
TARGET=live bash deploy.sh; echo "exit $?"
```

You are done when only the last one says Deployed, and only the last one ends with 0. Press **Check**.

The usual slips, each one tried against the check:

- Only `set -e`. A failed build then stops the deploy, and without `TARGET` the script stops too, because `cp` fails. But it
  stops **after** it ran `rm -rf /site`. On a server where the script runs as root, a folder `/site` would be gone. Check
  puts a harmless stand-in for `rm` in the script's way, to see what it was asked to delete.
- Only the strict mode line. A missing `TARGET` is caught, and an empty one runs `rm -rf /site` again.
- A default, `TARGET=${TARGET:-live}`. Then the script deploys although nobody said where to.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why write `"$1"` instead of `$1`?
:::
- [ ] With quotes, bash also checks that the file is really there
- [ ] Without quotes, bash takes `$1` as text, not as a variable
- [x] Without quotes, a name with a space becomes two arguments
:::explain
`ls $1` with `star list.txt` becomes `ls star list.txt`: two files, neither of which exists. `"$1"` keeps it one name.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Your script prints an error message but ends with `exit 0`. Why is that a problem?
:::
- [ ] The message gets lost, because bash shows it only after a failure
- [x] cron, or another script, reads the 0 and believes that all went well
- [ ] Every other script in the same terminal stops as well
:::explain
People read messages; programs read exit codes. A failure must be both: a message on standard error, and a non-zero
exit code.
:::
:::

:::step{type=deep-dive title="Go deeper: shebangs, functions, tidying up and checking your scripts" file="10-scripts/tidy.sh" line="4-5"}
**The shebang.** `#!/usr/bin/env bash` on line one lets you run a script directly (`./deploy.sh`, once it has `x`).
`env` finds bash wherever it is installed. A script written for `sh` (`#!/bin/sh`) must avoid bash-only features: on
Ubuntu `sh` is `dash`, a smaller, faster shell.

**Functions** give a few lines a name, and take arguments like a script does:

```bash
die() { echo "error: $*" >&2; exit 1; }
[ -s report.txt ] || die "report.txt is missing or empty"
```

**Defaults and required values.** You know `${DISH:?message}`, for a value that must be there. Its friend `${LOG_LEVEL:-info}`
means `LOG_LEVEL`, or `info` when it is empty or missing (chapter 12).

**Tidy up, however the script ends.** Many scripts need a temporary file for a moment. An `rm` on the last line is not enough:
in strict mode the script can end at any line, and then it never gets there. `trap 'commands' EXIT` tells bash to run those
commands whenever the script ends: after its last line, after an error, or after Ctrl+C. (Only `kill -9`, chapter 8, gives it no
time.) These are the two lines that matter in `tidy.sh`, open in the editor:

```bash
work=$(mktemp)
trap 'rm -f "$work"; echo "removed $work"' EXIT
```

`mktemp` makes an empty file in `/tmp`, under a name that nobody uses yet, and prints that name. Then the script tries to copy a
report that does not exist:

```bash run
cd /workspace/10-scripts
bash tidy.sh
echo "exit $?"
```

```text
working in /tmp/tmp.VMSDx6An1Z
cat: no-such-report.txt: No such file or directory
removed /tmp/tmp.VMSDx6An1Z
exit 1
```

It never reached its last line, `echo "finished"`, and the temporary file is gone all the same.

**Double brackets.** In other people's scripts you will also meet `[[ ... ]]`, bash's own, newer form of `[ ... ]`. It never
splits a variable into words, and its `==` can compare with a pattern:

```bash run
file="star list.txt"
[[ $file == *.txt ]] && echo "a text file"
```

```text
a text file
```

With single brackets that line fails with "too many arguments", for the reason you know. Only bash and a few other shells have
`[[`; `sh` answers "not found". `[ ]` with quotes works in all of them, which is why this course uses it.

**Check your scripts automatically.** `shellcheck` reads a script and points out missing quotes and many classic traps,
before they bite. `sloppy.sh` in this folder removes the `.tmp` files of a folder. It works on a good day. Run `shellcheck` on
it:

```bash run
cd /workspace/10-scripts
shellcheck sloppy.sh
```

```text

In sloppy.sh line 3:
cd $1
^---^ SC2164 (warning): Use 'cd ... || exit' or 'cd ... || return' in case cd fails.
   ^-- SC2086 (info): Double quote to prevent globbing and word splitting.

Did you mean: 
cd "$1" || exit


In sloppy.sh line 4:
rm -f *.tmp
      ^-- SC2035 (info): Use ./*glob* or -- *glob* so names with dashes won't become options.

For more information:
  https://www.shellcheck.net/wiki/SC2164 -- Use 'cd ... || exit' or 'cd ... |...
  https://www.shellcheck.net/wiki/SC2035 -- Use ./*glob* or -- *glob* so name...
  https://www.shellcheck.net/wiki/SC2086 -- Double quote to prevent globbing ...
```

The first finding is the dangerous one: when the folder does not exist, the `cd` fails, the script goes on, and `rm` deletes
in whatever folder you happen to be. (Those pages explain each finding; they open in your own browser, not in this machine.)
Then try it on your own two scripts. It finds a lot, but not everything: about `deploy.sh` it says nothing, not even before
you repaired it, because it cannot know that an empty `TARGET` is dangerous. Many teams run `shellcheck` on every change.

**When to stop writing bash.** For more than about a hundred lines, or anything with complex data, a language like
Python is easier to read and test. Bash is perfect for gluing commands together.
:::

:::step{type=recap}
You can now:

- use variables (no spaces around `=`), double quotes, `$1`, `$#`, `"$@"`, `$(command)` and `$(( ))`;
- test files and values with `[ ]`, and branch with `if`, `elif`, `else`, `&&` and `||`;
- watch a script work, line by line, with `bash -x`;
- report problems properly: a message on standard error with `>&2`, and a non-zero `exit`;
- write in strict mode, `set -euo pipefail`, guard a required value with `${NAME:?message}`, and know the accident they
  prevent.

Next, chapter 11: loops, so one script can do the same thing to a thousand files.

:::photo{src="/lesson-images/linux/linux-10-notes.webp" alt="Handwritten notes about shell scripts: name=value (no spaces); always &quot;$quote&quot; variables; [ -e file ] && echo yes; errors: echo ... >&2; exit 1; set -euo pipefail" ai="true"}
One page of notes for this chapter.
:::
:::

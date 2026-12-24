:::step{type=story title="Somewhere on this server"}
Two worries from Anjali this morning. The server's disk is filling up faster than it should, and she would like to
know which files are big. And an auditor from the university asked a sharp question: "Is any password written in plain
text anywhere on your server?" Anjali thinks not. The previous engineer, who left in 2024, may have thought differently.

The server has thousands of folders. Opening them one by one is not a plan. Linux has two search tools for this, and you will
use both for years: **find**, which searches for **files** by their name, size, age or type, and **grep -r**, which searches
**inside** files for a piece of text.

Before computers, libraries kept a card for every book in drawers like these, sorted so that any book could be found in
a minute among millions. `find` and `grep` are those drawers for a server, except that you never have to fill them in.

:::photo{src="/lesson-images/linux/card-catalogue.webp" alt="Rows of small wooden drawers of a library card catalogue, each with a brass handle and a label holder" credit="Mark Buckawicki" license="CC0" source="https://commons.wikimedia.org/wiki/File:Wooden_Card_Catalog_Furniture.jpg"}
A library card catalogue.
:::

:::mission
List every file bigger than 1 MB, and find the forgotten password before the auditor does.
:::
:::

:::step{type=concept title="find: search by name, type, size and age"}
`find` walks a folder and everything under it, and prints every path that passes your tests:

```text
find WHERE TESTS...
```

```bash run
cd /workspace/06-finding
find server -name "*.py"
```

```text
server/app/main.py
server/app/handlers/targets.py
server/app/handlers/dishes.py
server/app/handlers/captures.py
server/app/handlers/alerts.py
```

Five Python files, in two different folders, found without opening any of them. (`find` prints them in the order in which
the disk keeps them, so your order may be another. When order matters, add `| sort`, as below.)

Put quotes around the pattern: here `find` needs the `*` itself, so the shell must not expand it first.

| Test | Keeps | Example |
|---|---|---|
| `-name "*.log"` | names matching a pattern | `find server -name "*.log"` |
| `-iname "*.env"` | the same, ignoring case | `find server -iname "*.ENV"` |
| `-type f` / `-type d` | only files / only folders | `find server -type d` |
| `-size +1M` | bigger than 1 MB (`k` for KB, `G` for GB) | `find / -size +1G` |
| `-mtime -7` | changed in the last 7 days (`+30`: more than 30 days ago) | `find logs -mtime +30` |

Tests add up: every test must pass. `find server -type f -name "*.log"` means "files, and named *.log":

```bash run
find server -type f -name "*.log" | sort
```

```text
server/logs/app-2026-11-19.log
server/logs/app-2026-11-20.log
server/logs/app-2026-11-21.log
server/logs/app-2026-11-22.log
server/logs/app-2026-11-23.log
server/logs/archive/app-2026-10.log
```

And how many files are there under `server` in all?

```bash run
find server -type f | wc -l
```

```text
20
```

**Check yourself:** how would you list every folder under `server`? (`find server -type d`.)

What do the quotes really protect? Try it without them. First make a file called `x.log` in the current folder:

```bash run
touch x.log
find . -name *.log
```

```text
./x.log
```

One answer, where there should be seven. The shell had already turned `*.log` into `x.log`, the only matching name in this
folder, so `find` searched for that one name everywhere. With quotes, `find` receives the pattern itself:

```bash run
find . -name "*.log" | wc -l
rm x.log
```

```text
7
```
:::

:::step{type=try title="How is the space used?"}
Before hunting single files, see which folders are heavy. `du` (disk usage) with `-s` (one total per folder) and `-h`
(human sizes):

```bash run
cd /workspace/06-finding
du -sh server/*
```

```text
36K	server/app
3.1M	server/backups
12K	server/config
908K	server/data
2.1M	server/logs
1.6M	server/static
```

`backups`, `logs` and `static` hold most of it. On a real server you would begin at the top, with `sudo du -sh /*`. (`sudo` runs a
command with the administrator's rights, because many folders there are closed to a normal user: chapter 7.) Then go down into the
biggest folder, then the biggest one inside that, and so on: a few steps from "the disk is full" to the exact file. Chapter 9 does
exactly that, on a disk that really is full.
:::

:::step{type=task task=find_big title="Your turn: the big files"}
In `/workspace/06-finding`, use `find` to list every **file** under `server` that is **bigger than 1 MB**, and save the
list into `big-files.txt`, one path per line.

Careful: one file is a little under 1 MB, and does not belong in the list. `cat big-files.txt` should show three paths,
in any order. Press **Check**.

The two tests you need are in the table of the first step, and chapter 4 showed how to send a command's output into a
file.
:::

:::step{type=concept title="grep -r: search inside every file"}
`find` looks at files from the outside. To look **inside** them, give `grep` the option `-r` (recursive) and a folder
instead of a file:

```bash run
cd /workspace/06-finding
grep -r PORT server
```

```text
server/config/app.env:PORT=8080
```

Each answer starts with the file's path, then a colon, then the matching line. With `-n` the line number sits between
them (`sort` only puts the answers in order; `grep -r`, like `find`, follows the disk's own order):

```bash run
grep -rn "INFO" server/logs | sort | head -3
```

```text
server/logs/app-2026-11-19.log:1:2026-11-19 INFO night started
server/logs/app-2026-11-20.log:1:2026-11-20 INFO night started
server/logs/app-2026-11-21.log:1:2026-11-21 INFO night started
```

And with `-l`, grep prints only the **names** of the files that match, once each:

```bash run
grep -rl tara server | sort
```

```text
server/app/legacy/settings.old.conf
server/config/database.env
```

The options from chapter 5 still work: `-i` ignores case, `-v` inverts, `-c` counts per file. And quote the text you
search for when it has spaces or symbols in it.
:::

:::step{type=example title="Worked example: find, then act on what you found"}
Finding is half the job. `find` can also run a command on everything it finds, with `-exec`. Here, the big files with
their sizes:

```bash run
cd /workspace/06-finding
find server -type f -size +1M -exec ls -lh {} \;
```

```text
-rw-r--r-- 1 learner learner 1.5M Dec 23 20:57 server/static/images/milky-way.jpg
-rw-r--r-- 1 learner learner 2.0M Dec 23 20:57 server/logs/archive/app-2026-10.log
-rw-r--r-- 1 learner learner 3.0M Dec 23 20:57 server/backups/db-2026-11-22.sql.gz
```

1. `-exec ls -lh {} \;` runs `ls -lh` once for every file found; `{}` is replaced by the file's path, and `\;` marks
   the end of the command.
2. With `+` instead of `\;`, find gives **all** the paths to one command, which is much faster with many files:
   `find server -name "app-*.log" -exec wc -l {} +`.

The other way to do the same is `xargs`, which turns the text it reads into arguments for a command:

```bash run
find server -name "*.py" | sort | xargs wc -l
```

```text
  2 server/app/handlers/alerts.py
  2 server/app/handlers/captures.py
  2 server/app/handlers/dishes.py
  2 server/app/handlers/targets.py
  1 server/app/main.py
  9 total
```

`xargs` has one weakness you should know. It splits its text at every space, so a name with a space in it falls apart. We
added a file called `old main.py` and ran the same line. It ended with
`wc: server/app/old: No such file or directory` and `wc: main.py: No such file or directory`. `-exec ... {} +` has no such
trouble, because `find` hands over each path in one piece. With `xargs`, use the safe pair
`find ... -print0 | xargs -0 ...`: it puts a character between the names that no file name can contain.

The pattern is the same as with pipes: one tool finds, another acts. On a real server,
`find /var/log -name "*.log" -mtime +30 -delete` is a classic: delete logs older than a month. **Run it without `-delete`
first** and read the list.
:::

:::step{type=predict title="Guess first"}
:::question
`grep -r DB_PASSWORD server` would also match a line like `DB_PASSWORD_FILE=/run/secrets/db`. Why?
:::
- [ ] `-r` makes grep compare only the first letters of a word
- [ ] For grep, a `_` ends a word, exactly like a space
- [x] grep finds the text anywhere, also inside a longer name
:::explain
grep matches text, not words. Searching for `DB_PASSWORD=`, with the equals sign, finds only lines where a password
itself is set. (`-w` makes grep match whole words only.)
:::
:::

:::step{type=task task=find_secret title="Your turn: the forgotten password"}
Somewhere under `server` a file still has a real database password in it, on a line that starts with `DB_PASSWORD=`.
Find the file.

Write its path (as grep shows it, for example `server/...`) into `answer-secret.txt` in `/workspace/06-finding`.
Careful: another file has a line that looks similar but holds no password. Press **Check**.

`grep -r` prints the path, a colon, and the line. Only the path goes into the answer file. (`-l` prints the path alone,
which is handy.)

The usual slip: searching for `DB_PASSWORD` without the `=`. We tried it: it printed two files. One of them was
`server/config/database.env:DB_PASSWORD_FILE=/run/secrets/db`, and that file holds only the place where a password is
kept, not the password. Check recognises that answer and points you to the exact text.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why does `find server -name "*.log"` need the quotes?
:::
- [ ] Without them, find would look only in the folder `server` itself
- [x] Without them, the shell may replace `*.log` before find sees it
- [ ] With them, find also finds names like `APP.LOG`
:::explain
Quotes stop the shell from globbing: if the current folder has a file `app.log`, the shell would hand find that name instead of
the pattern. With quotes, find gets the pattern itself and applies it at every level of the tree.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
What is the difference between `find server -name "*.env"` and `grep -r "PORT" server`?
:::
- [ ] Both look at names, but grep -r goes into the subfolders too
- [x] find looks at the names of files, grep -r looks inside them
- [ ] find looks in one folder, grep -r in the whole tree
:::explain
find never opens a file; it checks names, sizes, types and dates. grep -r opens every file and reads it line by line.
Together they answer almost any "where is it?" question.
:::
:::

:::step{type=deep-dive title="Go deeper: secrets, sizes and speed"}
**Passwords in files are a real danger.** Forgotten credentials in old config files, backups and code are one of the most
common ways servers get broken into. Teams run scanners that grep for patterns of keys and passwords on every change.
When you find one, the fix is not only deleting the file: the password must be **changed**, because you cannot know who
already copied it.

**find's sizes round up.** `-size -1M` means "less than 1 MB", but find first rounds every size **up** to whole
megabytes, so a 900 KB file counts as 1 MB and is not "less than 1". Here is a 900 KB file:

```bash run
cd /workspace/06-finding
ls -lh server/data
```

```text
total 904K
-rw-r--r-- 1 learner learner 900K Dec 23 20:57 cache.bin
-rw-r--r-- 1 learner learner   45 Dec 23 20:57 dishes.csv
```

Ask for files between 500 KB and 1 MB, and `find` prints nothing at all:

```bash run
find server -type f -size +500k -size -1M
```

Kilobytes are the way to ask for a precise range. 1 MB is 1,024 of them:

```bash run
find server -type f -size +500k -size -1024k
```

```text
server/data/cache.bin
```

**Speed.** `find /` on a big server walks millions of files and can take minutes; always start from the smallest folder
you can. Two tools you will meet on other machines (they are not on this one): `locate` answers in a blink by searching a
database of names built every night (so it may be a day old), and `ripgrep` (`rg`) is a much faster `grep -r` for
searching code, which skips files you would not want anyway.

**Errors you can ignore.** Searching folders you may not read prints one "Permission denied" line for each. When you
search the whole server and want only the answers, send those lines away with `2>/dev/null` (chapter 4). Where is the
file that names the distribution (chapter 1)?

```bash run
find / -name os-release 2>/dev/null | sort
```

```text
/etc/os-release
/usr/lib/os-release
```

Do that only when you know which errors to expect. An error you never see is one you cannot fix.
:::

:::step{type=recap}
You can now:

- find files by name, type, size and age with `find`, and combine tests;
- see which folders take the space with `du -sh`;
- search inside every file of a folder with `grep -r`, `-n` and `-l`, and search for exact text like `DB_PASSWORD=`;
- act on what you found with `-exec` and `xargs`, previewing before anything destructive.

Next, chapter 7: who may read, change and run each file, and why it matters.

:::photo{src="/lesson-images/linux/linux-06-notes.webp" alt="Handwritten notes about finding things: find server -name &quot;*.log&quot;; -type f -size +1M; du -sh * | sort -h; grep -rl 'DB_PASSWORD=' .; preview before -delete" ai="true"}
One page of notes for this chapter.
:::
:::

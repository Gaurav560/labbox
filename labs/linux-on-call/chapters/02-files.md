:::step{type=story title="The downloads folder"}
Anjali has a confession: "The downloads folder on the server is a mess. Electricity bills for the dishes, photos of
the sky, a star chart, half-finished uploads. Could you tidy it? And before you change anything else, please make a
backup of the targets folder. If we lose that, we lose the plan for the whole month."

On a laptop you would drag files around with a mouse. On a server there is no mouse, and that turns out to be a
**strength**: one typed command can move a hundred files as easily as one, and the same command works on a folder of a
million files, where dragging would take a week.

Every letter this postwoman carried in London in 1941 had an address: a city, a street, a house. Follow it step by
step, and you reach exactly one door. A file on Linux has an address too, its **path**: folder, folder, file.

:::photo{src="/lesson-images/linux/postwoman.webp" alt="A smiling postwoman in uniform and hat holds out a letter, with a bundle of letters in her hand, in a London street in 1941" credit="Ministry of Information Photo Division" license="Public domain" source="https://commons.wikimedia.org/wiki/File:The_work_of_the_General_Post_Office,_London,_October_1941_D5279.jpg"}
A postwoman in London, 1941: every letter has an address.
:::

:::mission
Tidy the downloads folder with a few commands, and make an exact backup of the targets folder.
:::
:::

:::step{type=concept title="Make, copy, move, delete"}
Six commands do almost all the work with files and folders:

| Command | Does | Example |
|---|---|---|
| `mkdir` | makes a folder | `mkdir photos` |
| `touch` | makes an empty file (or updates its time) | `touch notes.txt` |
| `cp` | copies | `cp tonight.txt tonight-old.txt` |
| `mv` | moves, or renames (the same thing on Linux) | `mv draft.txt final.txt` |
| `rm` | removes a file | `rm upload.tmp` |
| `rmdir` | removes an **empty** folder | `rmdir old` |

`cp` and `mv` take the source first and the destination last. When the destination is a folder, the files go **into**
it, keeping their names: `mv a.txt b.txt photos/` moves both files into `photos`.

There is no recycle bin. **`rm` deletes for good**, at once, without asking. This is the single most important thing to
remember on a Linux server, and the reason experienced people pause for a second before pressing Enter on an `rm`.

`cp` and `mv` have a quiet version of the same danger. If a file with the new name exists already, they **write over it**, and
do not ask either. Try it with two small files:

```bash run
cd /workspace/02-files
echo "old plan" > old.txt
echo "new plan" > new.txt
mv old.txt new.txt
cat new.txt
rm new.txt
```

```text
old plan
```

The new plan is gone, and there was no warning. (`-i` makes them ask first: "Go deeper", near the end of this chapter, shows it.)

With folders you often need an option. Try it with a practice folder inside this chapter's folder:

```bash run
mkdir scratch/a/b
```

```text
mkdir: cannot create directory ‘scratch/a/b’: No such file or directory
```

`mkdir` makes one folder, and there is no `scratch/a` yet to put `b` in. `mkdir -p` makes every missing folder on the
way (p for parents), and `tree` draws the result:

```bash run
mkdir -p scratch/a/b
tree scratch
```

```text
scratch
└── a
    └── b

3 directories, 0 files
```

Copying a folder needs an option too:

```bash run
cp scratch scratch2
```

```text
cp: -r not specified; omitting directory 'scratch'
```

`rmdir` removes only a folder with nothing in it:

```bash run
rmdir scratch
```

```text
rmdir: failed to remove 'scratch': Directory not empty
```

And `rm -r` removes a folder with everything inside:

```bash run
rm -r scratch
ls
```

```text
downloads  targets
```

`cp -r` and `rm -r` work **recursively**: the folder, everything in it, everything in those, all the way down. `rm -r` on
the wrong folder is how people lose a day's work, so read the line twice before you press Enter.

**Check yourself:** what does `mv old.txt new.txt` do when `new.txt` does not exist? And when it does? (It renames `old.txt` to
`new.txt`: moving and renaming are the same operation. If there was a `new.txt`, its old contents are lost.)
:::

:::step{type=try title="Look at the mess"}
```bash run
cd /workspace/02-files
ls downloads
```

```text
 cache-1.tmp              invoice-2026-11-12.pdf   sky-1.jpg  'star chart.pdf'
 cache-2.tmp              invoice-2026-11-18.pdf   sky-2.jpg   upload.tmp
 invoice-2026-11-03.pdf   invoice-2026-11-21.pdf   sky-3.jpg
 invoice-2026-11-07.pdf   notes.txt                sky-4.jpg
```

Fourteen files: six `.pdf`, four `.jpg`, three `.tmp` and `notes.txt`, in alphabetical order, column by column.

Notice `'star chart.pdf'`: `ls` puts quotes around a name that contains a space, to show you where the name starts and
ends. (The other names have a space in front of them only so that they line up with the quoted one.) Spaces in names are
allowed, but every command needs to be told that the space is part of the name, or it sees two names:

```bash run
ls downloads/star chart.pdf
```

```text
ls: cannot access 'downloads/star': No such file or directory
ls: cannot access 'chart.pdf': No such file or directory
```

With quotes it is one name again:

```bash run
ls "downloads/star chart.pdf"
```

```text
'downloads/star chart.pdf'
```

Quotes (or a backslash before the space: `star\ chart.pdf`) keep the name in one piece.
:::

:::step{type=concept title="Patterns: one command for many files"}
The shell has a small superpower called **globbing**: before running a command, it replaces a **pattern** with every
file name that matches it.

| Pattern | Matches |
|---|---|
| `*` | any characters, any number of them (even none) |
| `?` | exactly one character |
| `[abc]` | one of those characters |

```bash run
cd /workspace/02-files
ls downloads/*.pdf
```

```text
 downloads/invoice-2026-11-03.pdf   downloads/invoice-2026-11-18.pdf
 downloads/invoice-2026-11-07.pdf   downloads/invoice-2026-11-21.pdf
 downloads/invoice-2026-11-12.pdf  'downloads/star chart.pdf'
```

```bash run
ls downloads/sky-?.jpg
```

```text
downloads/sky-1.jpg  downloads/sky-2.jpg  downloads/sky-3.jpg  downloads/sky-4.jpg
```

The important part: `ls` never sees the `*`. The **shell** expands it first, then runs `ls` with six names. You can see
the expansion with `echo`, which just prints what it is given:

```bash run
echo downloads/*.tmp
```

```text
downloads/cache-1.tmp downloads/cache-2.tmp downloads/upload.tmp
```

So `rm downloads/*.tmp` is really `rm` with three names. That is also why globbing is worth checking with `echo` or
`ls` first: what you see is exactly what the command will get. A glob handles names with spaces safely, too: each
matching name arrives in one piece. And when **nothing** matches, the pattern stays as it is, and the command looks for a file
with that very name:

```bash run
ls downloads/*.gif
```

```text
ls: cannot access 'downloads/*.gif': No such file or directory
```

So a `*` in an error message means: no file fits this pattern. (Look at the pattern, and at the folder you are in.)

:::diagram{name="linux-glob"}
The shell turns the pattern into the list of matching names, then runs the command with that list.
:::

One more: braces make several words from one pattern, whether or not the files exist:

```bash run
echo {tonight,this-week}.txt
```

```text
tonight.txt this-week.txt
```

**Check yourself:** does `*.jpg` match a hidden file called `.old.jpg`? (No. It does end in `.jpg`, but a `*` at the start
never matches a leading dot. Hidden files are left out, like with `ls`.)
:::

:::step{type=task task=tidy_folder title="Your turn: tidy the downloads"}
Go into `/workspace/02-files/downloads` with `cd`. There:

1. Make two folders: `invoices` and `photos`.
2. Move every `.pdf` file into `invoices`, and every `.jpg` file into `photos`.
3. Delete every `.tmp` file.
4. Leave `notes.txt` where it is.

Five short commands are enough, the `cd` included; you do not need to type a single full file name. Then look at the result with
`ls` and `ls *` (you are still inside `downloads`, so there is no need to name it). Press **Check**.

Everything you need is in the steps above, with one thing more: `mkdir` takes several names at once, just like `mv`. A `*`
pattern stands for every name that fits it, and `mv` takes any number of files when the last word is a folder. Before the `rm`,
look at its pattern with `echo` first. (`star chart.pdf` needs no quotes here, because the glob hands it over in one piece.)

The usual slip, tried in this lab: moving before making the folder. `mv *.pdf invoices` with no `invoices` folder
answered `mv: target 'invoices': No such file or directory` and moved nothing. (With a single file, it would instead
have **renamed** that file to `invoices`, which is worse, because there is no error.) Make the folders first.
:::

:::step{type=example title="Worked example: copying a folder the right way"}
A backup is a copy, and a folder needs `cp -r`. But copying folders has one surprise worth seeing once. Here the `targets` folder
is copied to `/tmp/t1`, which does not exist yet:

```bash run
cd /workspace/02-files
cp -r targets /tmp/t1
ls /tmp/t1
```

```text
special  this-week.txt  tonight.txt
```

Now the same copy a second time:

```bash run
cp -r targets /tmp/t1
ls /tmp/t1
```

```text
special  targets  this-week.txt  tonight.txt
```

1. The first time, `/tmp/t1` did not exist, so `cp` **created** it as the copy: it holds `special`, `this-week.txt`
   and `tonight.txt`.
2. The second time, `/tmp/t1` already existed, so `cp` put the copy **inside** it, as `/tmp/t1/targets`.

Same command, two different results, depending on whether the destination exists. When you make a backup, make sure
the backup folder does not exist yet, then check the result with `tree` or `ls -R`:

```bash run
tree targets
```

```text
targets
├── special
│   └── eclipse.txt
├── this-week.txt
└── tonight.txt

2 directories, 3 files
```

The practice copy has done its work, so remove it (then the example also works a second time):

```bash run
rm -r /tmp/t1
```

To compare a copy with its original, `diff -r targets COPY` prints nothing at all when they are the same.

**What `cp -r` does not keep.** The copy has the right contents, and a new date. For a backup you often want the old one as well: when
did this file really change? `cp -a` (archive) copies folders like `-r`, and keeps the dates and the permissions too. Here is one
old file of the system, copied both ways:

```bash run
cp /etc/profile /tmp/plain
cp -a /etc/profile /tmp/same
ls -l /etc/profile /tmp/plain /tmp/same
rm /tmp/plain /tmp/same
```

```text
-rw-r--r-- 1 root    root    582 Apr 22  2024 /etc/profile
-rw-r--r-- 1 learner learner 582 Dec 24 00:09 /tmp/plain
-rw-r--r-- 1 learner learner 582 Apr 22  2024 /tmp/same
```

`plain` is from today, `same` still says 2024. Both belong to you now: only the administrator may make files that belong to
somebody else. (Chapter 7 is about owners.)
:::

:::step{type=predict title="Guess first"}
:::question
You run `cp tonight.txt special/`. What happens?
:::
- [ ] The folder `special` is replaced by a copy of `tonight.txt`
- [ ] An error: a name for the copy is missing after the `/`
- [x] A copy of `tonight.txt` is put into the folder `special`
:::explain
When the destination is an existing folder, files go into it and keep their names. A trailing `/` makes your
intention clear, and gives an error if `special` is not a folder.
:::
:::

:::step{type=task task=backup_copy title="Your turn: back up the targets"}
In `/workspace/02-files`, make an exact copy of the `targets` folder, with everything inside it, called
`targets-backup`. The original `targets` must stay where it is. (Keeping the dates is good practice, and Check accepts a copy
without them.)

`tree targets-backup` should look exactly like `tree targets`. Press **Check**.

`diff -r targets targets-backup` is the strict test: we ran it on a correct copy and it printed nothing at all.

The usual slip, tried in this lab: running the copy command twice. The second time, `targets-backup` already
exists, so the copy goes inside it as `targets-backup/targets`, exactly as the worked example showed. Check spots it
and tells you which extra folder to remove.
:::

:::step{type=concept title="Links: one file, reached by another name"}
Every evening the program that moves the dishes reads tonight's plan. It always opens the same name, `today.txt`, and yet every
day it gets another plan. Nobody copies files for that: `today.txt` is a **symbolic link**, a tiny file that holds nothing but
the path of another file. When a program opens the link, Linux opens the other file for it.

Make two plans, and a link to the first one. `ln -s` takes the real file first and the name of the link last, like `cp`:

```bash run
cd /workspace/02-files
mkdir plans
echo "Monday: Crab Nebula at 21:10" > plans/monday.txt
echo "Tuesday: Jupiter at 20:30" > plans/tuesday.txt
ln -s plans/monday.txt today.txt
cat today.txt
```

```text
Monday: Crab Nebula at 21:10
```

`ls -l` shows what `today.txt` really is:

```bash run
ls -l today.txt
```

```text
lrwxrwxrwx 1 learner learner 16 Dec 24 00:09 today.txt -> plans/monday.txt
```

The first letter is `l` for link, where a plain file has `-` and a folder has `d`. Behind the arrow stands the path that the link
holds. (Its size is 16, the 16 characters of that path. The `rwxrwxrwx` of a link means nothing: the permissions of the real file
count.)

On Tuesday, one command turns the link to the new plan, and the program needs no change. `-f` (force) replaces the link that is
there:

```bash run
ln -sf plans/tuesday.txt today.txt
cat today.txt
```

```text
Tuesday: Jupiter at 20:30
```

**When the original is gone.** The link knows only a path. It does not notice what happens to the file. Delete Tuesday's plan,
read the link, and then list it:

```bash run
rm plans/tuesday.txt
cat today.txt
ls -l today.txt
```

```text
cat: today.txt: No such file or directory
lrwxrwxrwx 1 learner learner 17 Dec 24 00:09 today.txt -> plans/tuesday.txt
```

`ls` shows the file, and `cat` says that there is none. Both are right: the link is there, and its path leads nowhere. That is a
**broken link**. So when you read "No such file or directory" about a name that you can see, ask `ls -l` where it leads.

Two rules keep links healthy. A path without a `/` at the start begins in the folder **of the link**, not in the folder where you
stand; if you are not sure, give the whole path from `/`. And `rm` on a link removes only the link, never the file behind it:

```bash run
rm today.txt
rm -r plans
```

**You use links all day.** The system itself is full of them:

```bash run
ls -l /bin /usr/bin/vi
readlink -f /usr/bin/vi
```

```text
lrwxrwxrwx 1 root root  7 Apr 22  2024 /bin -> usr/bin
lrwxrwxrwx 1 root root 20 Aug 24 22:13 /usr/bin/vi -> /etc/alternatives/vi
/usr/bin/vim.tiny
```

`/bin` is only another name for `/usr/bin`. And `vi`, a text editor, leads to a second link, which leads to the real program:
`readlink -f` follows every link to the end. Websites are often put online the same way. Each version has a folder of its own, and
a link called `current` points to the one that visitors see. To go back to yesterday's version, somebody turns the link, and that
takes a millisecond. (For a link to a folder, write `ln -sfn`. Without the `n`, the new link lands inside that folder.)

**Check yourself:** `today.txt` is a link to `plans/monday.txt`. What is left after `rm today.txt`? (The plan. Only the link is
gone.)
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why does `rm downloads/*.tmp` delete three files, when `rm` was given only one argument?
:::
- [x] The shell turned `*.tmp` into three names before `rm` ran
- [ ] `rm` itself looked for all names that end in `.tmp`
- [ ] `rm` deletes every file whose name is similar to the one it gets
:::explain
Globbing is done by the shell. Every command gets the finished list of names. That is why `echo downloads/*.tmp` is a
safe way to preview what an `rm` will delete.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
You deleted `notes.txt` with `rm` by mistake. How do you get it back?
:::
- [ ] With `rm --undo notes.txt`, while the terminal is still open
- [x] Only from a copy: a backup, or version control
- [ ] From the trash folder in your home, where `rm` puts it first
:::explain
`rm` has no undo and no trash folder. That is why backups exist, and why the next habit is worth forming: `rm -i` asks before
each file.
:::
:::

:::step{type=deep-dive title="Go deeper: safer habits, and what a file really is"}
**Ask first.** `-i` (interactive) makes `cp`, `mv` and `rm` ask before they write over a file or delete it. Try it on a file that
does not matter:

```bash run
cd /workspace/02-files
touch scrap.txt
rm -i scrap.txt
```

```text
rm: remove regular empty file 'scrap.txt'?
```

The terminal waits. Type `y` or `n` and press Enter. Many people make it a habit for `rm` on servers they care about. In a script,
where nobody is there to answer, `mv -n` (no clobber) never writes over a file. We tried it on a name that existed: it said
`mv: not replacing 'b.txt'`, and left both files as they were.

**Extensions are only names.** On Linux, `.jpg` at the end of a name is a hint for people, not a rule. The `file`
command looks at what is really inside. After your tidying, the photos are in `downloads/photos`:

```bash run
file downloads/photos/sky-1.jpg /usr/share/man/man1/ls.1.gz
```

```text
downloads/photos/sky-1.jpg:  ASCII text
/usr/share/man/man1/ls.1.gz: gzip compressed data, max compression, from Unix, original size modulo 2^32 8117
```

The second name tells the truth: a `.gz` file is compressed, and this one is the manual page of `ls`. The first does not:
these practice "photos" are really small text files. A real photo would say `JPEG image data`.

**Moving is instant, copying is not.** Within one disk, `mv` only changes the name in the folder's list, so moving a
10 GB file takes a millisecond. `cp` reads and writes every byte, so it takes as long as the disk needs.

**The dangerous one.** `rm -rf` means recursive and force (never ask, ignore missing files). It is useful and
dangerous. Never run it with a variable or a pattern you have not checked first; chapter 10 shows a famous accident.
:::

:::step{type=recap}
You can now:

- make folders (`mkdir -p`) and files (`touch`), copy (`cp`, `cp -r`), move and rename (`mv`), and delete (`rm`,
  `rm -r`, `rmdir`), remembering that `rm` has no undo;
- handle names with spaces using quotes;
- use patterns (`*`, `?`, `[...]`, `{a,b}`) to work on many files at once, and preview them with `echo`;
- copy a folder without the "copy inside the copy" surprise, check it with `tree` or `diff -r`, and keep the dates with `cp -a`;
- make a symbolic link with `ln -s`, read where it leads with `ls -l`, and recognise a broken one.

Next, chapter 3: reading files that are far too long to read with your eyes.

:::photo{src="/lesson-images/linux/linux-02-notes.webp" alt="Handwritten notes about files and folders: mkdir -p, cp -r, mv, rm -r; rm has no undo!; *.pdf = every name ending .pdf; the shell expands * first; &quot;names with spaces&quot; need quotes" ai="true"}
One page of notes for this chapter.
:::
:::

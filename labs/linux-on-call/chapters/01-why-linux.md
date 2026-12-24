:::step{type=story title="A telescope that never sleeps"}
In the hills near Pune there is a small radio telescope called **Tara**: three big metal dishes that listen to the
sky. Not with light, like a camera, but with radio waves, the faint hiss that stars, gas clouds and dead stars send
across space. Every night the dishes turn towards a list of targets, and a computer records what they hear, hour after
hour, until morning.

That computer is a **server**: a machine with no screen and no mouse, sitting in a cupboard, which people control from
far away by typing commands. Like almost every server on Earth, it runs **Linux**.

Anjali, the astronomer who runs Tara, has just given you an account on it. You have never typed a command in your life?
Perfect. By the end of this course you will read its logs, find anything in its folders, fix its permissions, stop a
runaway program, write scripts that work while you sleep, and bring the whole observatory back to life on a bad night.

Tara is a small cousin of the telescope in this photo: the Giant Metrewave Radio Telescope near Narayangaon, north of
Pune, thirty dishes like this one, each 45 metres across, all listening together. Its computers run Linux too.

:::photo{src="/lesson-images/linux/gmrt-dishes.webp" alt="A huge radio telescope dish made of white metal mesh on a concrete tower, standing in dry fields under a blue sky" credit="DesiBoy101" license="CC BY 4.0" source="https://commons.wikimedia.org/wiki/File:Closeup_of_one_GMRT_antenna.jpg"}
One dish of the Giant Metrewave Radio Telescope, near Pune.
:::

:::mission
Find your way around Tara's server: read its files, find a hidden one, and walk down to tonight's observing plan.
:::
:::

:::step{type=concept title="What Linux is, and why servers love it"}
A computer needs an **operating system**: the software that starts first and shares out the processor, the memory,
the disks and the network between all the programs. On a laptop that is usually Windows or macOS. On servers it is
almost always **Linux**.

Linux has two layers you should know by name:

1. The **kernel**: the heart, which talks to the hardware. "Linux" is, strictly, the name of the kernel.
2. The **tools** around it: hundreds of small programs (`ls`, `cp`, `grep`, and many more you will meet), plus the
   **shell**, the program that reads the commands you type and runs them. The shell in this course is **bash**.

Why do servers use Linux, and not the system on your laptop?

| Reason | What it means in practice |
|---|---|
| **It costs nothing** | No licence fee per machine. A company with 1,000 servers pays nothing for the operating system, where a paid server system costs hundreds to thousands of dollars per machine. |
| **It is light** | No desktop, no animations: a server spends its memory and processor on the real work. A small Linux server runs happily in 512 MB of memory. |
| **It is controlled by text** | Every task can be typed, so it can be done from far away over a slow link, and written into a script that does it again tomorrow, by itself. |
| **It is open** | Anyone can read the code, fix it and share the fix. Problems are found and solved by thousands of people. |
| **It runs everywhere** | The same commands work on a Raspberry Pi, a cloud server and a supercomputer. |

The numbers are striking. Since November 2017, **every one** of the 500 fastest supercomputers in the world runs
Linux. Most of the cloud runs on it, and so does every Android phone. Learn its commands once, and you can work on
almost any server you will ever meet.

**Check yourself:** what is the shell? (The program that reads the commands you type, runs them and shows you the
answer. Here it is bash.)
:::

:::step{type=history title="The story of Linux"}
Linux was started by a 21-year-old student who wanted a better system for his own computer, and gave it away.

:::before{title="Before Linux"}
In **1969**, at Bell Labs in the United States, **Ken Thompson** and **Dennis Ritchie** wrote an operating system
called **Unix**. Its ideas were simple and powerful: everything is a file, small tools each do one job, and tools can be
joined together. In 1973 they rewrote it in their new language, C, so it could move to other computers. Universities
and companies loved Unix, but it belonged to AT&T, and licences became expensive. In 1983 **Richard Stallman** began
**GNU**, a free replacement for Unix's tools, but its kernel was not ready. In 1987 a professor, Andrew Tanenbaum, wrote
**MINIX**, a small Unix for teaching, which students could study but not freely change and share.
:::

These are the two who started it all: Ken Thompson (left) and Dennis Ritchie, years after they wrote Unix.

:::photo{src="/lesson-images/linux/thompson-ritchie.webp" alt="Ken Thompson, with a long beard and glasses, and Dennis Ritchie, with a grey beard, smiling side by side" credit="Unknown photographer" license="Public domain" source="https://commons.wikimedia.org/wiki/File:Ken_Thompson_and_Dennis_Ritchie--1973.jpg"}
Ken Thompson and Dennis Ritchie, the creators of Unix.
:::

On **25 August 1991**, **Linus Torvalds**, a computer science student in Helsinki, posted a message: he was making
"a (free) operating system (just a hobby, won't be big and professional like gnu)" for his PC. He released the code,
people sent improvements, and in 1992 he chose the GNU licence, which keeps the code free for everyone forever.

:::solved
**A free Unix-like system for everyone.** Linus's kernel joined GNU's tools, and together they made a complete, free
system that anyone could use, study, change and share. Thousands of people worked on it over the internet. Companies
built products on it, and today Linux runs most of the world's servers, every Android phone, cars, televisions, routers
and all of the fastest supercomputers.
:::

Linus Torvalds in 2003, at a Linux conference in Perth, Australia. He still leads the kernel today.

:::photo{src="/lesson-images/linux/linus-torvalds.webp" alt="A young Linus Torvalds, smiling broadly, in a white polo shirt under a gum tree" credit="Alex Dawson (photo), Bff (crop)" license="CC BY-SA 2.0" source="https://commons.wikimedia.org/wiki/File:Linus_Torvalds,_2002,_Australian_Linux_conference2.jpg"}
Linus Torvalds in 2003, aged 33.
:::

:::timeline
- **1969** Ken Thompson and Dennis Ritchie write Unix at Bell Labs.
- **1983** Richard Stallman starts GNU, free versions of Unix's tools.
- **1991** Linus Torvalds releases the first Linux kernel.
- **1993** Debian, one of the first big Linux distributions, begins. Ubuntu, built on it, follows in 2004.
- **2008** The first Android phone: Linux in billions of pockets.
- **2017** All 500 of the world's fastest supercomputers run Linux.
:::

A **distribution** is Linux packaged with tools and an installer: Ubuntu, Debian, Fedora, Red Hat Enterprise Linux,
Alpine. Tara's server runs **Ubuntu 24.04**. The commands you learn here work on all of them.

:::usedby{title="Used for"}
- Web and app servers
- The cloud (AWS, Google Cloud, Azure)
- Phones (Android)
- Supercomputers and telescopes
- Routers, cars and televisions
:::

:::usedby{title="Used by"}
- Google, Amazon, Meta
- Netflix and Wikipedia
- NASA (even its Ingenuity helicopter on Mars)
- Stock exchanges
- Almost every startup
:::

:::funfact
Linux's mascot is a penguin called **Tux**. Linus once said he chose a penguin after a small one at a zoo in
Australia bit him, and he felt it should be a happy, well-fed one.
:::
:::

:::step{type=try title="Your first three commands"}
Open the terminal. You will see a line like this, waiting for you:

```text
learner@linux-on-call:/workspace$
```

That is the **prompt**. It tells you who you are (`learner`), which machine you are on (`linux-on-call`), and which
folder you are in (`/workspace`). The `$` means "type here".

In this course, a command for you stands in a box with a **Run in terminal** button. The button puts the command into
the terminal but does not start it: you press **Enter** yourself, so you always see what runs. Or type the command
yourself, which is the better way to remember it. The box below it shows what the terminal answers.

Start by moving into this chapter's folder. `cd` does that; you will meet it properly in a moment:

```bash run
cd /workspace/01-why-linux
```

No answer at all? Then it worked. Most Linux tools are quiet unless they have something to say. Only the prompt has
changed: it now ends in `/workspace/01-why-linux$`.

Now your first three commands. `pwd` (print working directory) says where you are:

```bash run
pwd
```

```text
/workspace/01-why-linux
```

`ls` (list) shows what is in this folder:

```bash run
ls
```

```text
tara
```

Most commands can take a **name to work on**. Give `ls` the name of a folder, and it looks inside that folder instead:

```bash run
ls tara
```

```text
README.txt  dishes  observations
```

In the terminal, `dishes` and `observations` are blue: that marks a folder. `README.txt` is an ordinary file, and `cat`
shows what is inside a file:

```bash run
cat tara/README.txt
```

```text
Welcome to the Tara Observatory server.
Tara is a small radio telescope in the hills near Pune: three dishes that listen to the sky every night.
Each dish has a folder in dishes/, and every night's observing plan is in observations/.
```
:::

:::step{type=concept title="Paths, folders and hidden files"}
Every file on Linux lives in one big tree of folders, which starts at `/`, called the **root**. There are no drive
letters like `C:`. Here is the top of Tara's tree:

```bash run
ls /
```

```text
bin                boot  etc   lab  lib64  mnt  proc  run   sbin.usr-is-merged  sys  usr  workspace
bin.usr-is-merged  dev   home  lib  media  opt  root  sbin  srv                 tmp  var
```

(`ls` arranges names in columns to fit your window, so yours may stand in other places.)

A few you will visit in this course: `/etc` (settings), `/var/log` (logs), `/home` (each user's own folder), `/tmp`
(scratch space, emptied at restart), and `/workspace` (your work for this course).

:::diagram{name="linux-tree"}
One tree from the root, /. A path is the list of folders to walk through, joined by slashes.
:::

A **path** names a place in that tree:

| Path | Means |
|---|---|
| `/workspace/01-why-linux/tara` | **absolute**: starts with `/`, so it starts at the root. Works from anywhere. |
| `tara/dishes` | **relative**: starts from the folder you are in now. |
| `.` | this folder |
| `..` | the folder one level up |
| `~` | your home folder (`/home/learner`) |

`cd` (change directory) moves you. Here is a walk down and back up. A box may hold several commands, one per line: they
run from top to bottom. Three steps down first, then `pwd` to see where we are:

```bash run
cd /workspace/01-why-linux
cd tara
cd dishes
cd dish-1
pwd
```

```text
/workspace/01-why-linux/tara/dishes/dish-1
```

One step up:

```bash run
cd ..
pwd
```

```text
/workspace/01-why-linux/tara/dishes
```

Two steps up at once:

```bash run
cd ../..
pwd
```

```text
/workspace/01-why-linux
```

To your home folder, and with `cd -` straight back to the folder you were in before. (`cd -` prints its name, so here you need no
`pwd`.)

```bash run
cd ~
pwd
cd -
```

```text
/home/learner
/workspace/01-why-linux
```

**Hidden files.** A file whose name starts with a dot is **hidden**: plain `ls` leaves it out, to keep listings tidy.
Settings files are often hidden. `ls -a` (all) shows them:

```bash run
cd /workspace/01-why-linux
ls -a tara
```

```text
.  ..  .welcome  README.txt  dishes  observations
```

The first two names, `.` and `..`, are the two from the table above: this folder, and the one above it. Every folder has
them.

`-a` is an **option**: a small switch that changes what a command does. `ls -l` (long) is another, which shows details:

```bash run
ls -l tara
```

```text
total 12
-rw-r--r-- 1 learner learner  234 Dec 23 20:50 README.txt
drwxr-xr-x 5 learner learner 4096 Dec 23 20:50 dishes
drwxr-xr-x 3 learner learner 4096 Dec 23 20:50 observations
```

Read one line from left to right:

| Part | In the README line | Means |
|---|---|---|
| first character | `-` | the kind: `-` a plain file, `d` a folder (directory), `l` a link to another file (chapter 2) |
| the next nine | `rw-r--r--` | the permissions: who may read and change it (chapter 7) |
| a number | `1` | how many names point at this file (a detail you can ignore for now) |
| two names | `learner learner` | the owner, and the owner's group |
| a number | `234` | the size in bytes: `README.txt` is 234 characters long |
| a date | `Dec 23 20:50` | when it last changed (yours shows when your lab started) |
| the name | `README.txt` | the file itself |

The two folders both say `4096`. That is only the size of the folder's own list of names, not of everything inside it.
(Chapter 6 adds up what is inside a folder, with `du`.) The first line, `total 12`, is the disk space used by the things
listed, in blocks of 1,024 bytes; you can ignore it.

**Check yourself:** you are in `/workspace/01-why-linux/tara/dishes`. Where does `cd ..` take you? (To
`/workspace/01-why-linux/tara`.)
:::

:::step{type=task task=hidden_file title="Your turn: the hidden welcome note"}
Anjali left a hidden welcome note somewhere in the `tara` folder, with a secret word in it.

1. Find it and read it.
2. Save just the secret word into a file called `answer-hidden.txt` in `/workspace/01-why-linux`:

```bash
echo WORD > /workspace/01-why-linux/answer-hidden.txt
```

with the real word instead of WORD. (`echo` prints what you give it, and `>` sends that into a file instead of the
screen. Chapter 4 explains `>` properly.) Press **Check**.

Your steps, in words: go into the chapter folder, list the `tara` folder with the option that shows hidden files, and
`cat` the file whose name starts with a dot. You will see a whole sentence; only its last word goes in the answer.

The usual slip, tried against the check: saving the whole sentence. Check sees that the word is in your file, but not alone,
and says that the file should hold only the word itself. (Capital or small letters do not matter here.)
:::

:::step{type=example title="Worked example: reading a dish's status"}
Here is how an operator finds out what dish 3 is doing, one step at a time:

```bash run
cd /workspace/01-why-linux
cd tara/dishes && pwd && ls
```

```text
/workspace/01-why-linux/tara/dishes
dish-1  dish-2  dish-3
```

```bash run
cat dish-3/status.txt
```

```text
Dish 3: under repair, back on Friday
```

1. `cd tara/dishes` used a relative path: from here, into `tara`, then into `dishes`. The `&&` between commands means:
   run the next one only if the one before it worked. (A `;` between two commands runs the second one in any case.)
2. `ls` showed three folders, one per dish.
3. `cat dish-3/status.txt` read the file with a path relative to where we now are, `tara/dishes`.

Relative paths always start from where you are **now**, and that catches everyone at first. You are inside `tara/dishes`.
Ask for the same file with the path that would be right one folder higher:

```bash run
cat tara/dishes/dish-3/status.txt
```

```text
cat: tara/dishes/dish-3/status.txt: No such file or directory
```

There is no `tara` folder inside `dishes`. When in doubt, `pwd` tells you where you are, or give the whole absolute
path, which works from anywhere:

```bash run
cat /workspace/01-why-linux/tara/dishes/dish-3/status.txt
```

```text
Dish 3: under repair, back on Friday
```

And when you mistype a name? Go back up to the chapter's folder and ask for `Dishes`, with a capital D:

```bash run
cd /workspace/01-why-linux
cd tara/Dishes
```

```text
bash: cd: tara/Dishes: No such file or directory
```

Names on Linux are **case sensitive**: `Dishes` and `dishes` are two different names. The `cd` that failed changed
nothing: you are still in `/workspace/01-why-linux`.

**Let the keyboard do the work.** Long paths are easy to mistype, and nobody who works in a terminal types them in full. **Tab**
completes a name. Try it: type `cat tara/di` and press Tab, and the shell writes the rest, `cat tara/dishes/`. Press Tab again, and it
stops at `cat tara/dishes/dish-`, because there are three dishes and it cannot know which one you want. Type `2`, press Tab twice, and
the whole path is there:

```text
$ cat tara/dishes/dish-2/status.txt
Dish 2: online, parked until 23:30
```

You typed 12 characters of 33, and the name is right, because Tab only completes what exists. The shell also remembers what you typed
before:

| Key | Does |
|---|---|
| **up arrow**, **down arrow** | walk through your earlier commands |
| **Ctrl+R**, then a piece of a command | searches them: with `dish-3` it finds the last command that contains it. Enter runs it, Ctrl+R again looks further back |
| **Ctrl+A**, **Ctrl+E** | jump to the start or the end of the line |
| **Ctrl+U** | deletes what you have typed before the cursor |
| **Ctrl+C** | gives up: drops the line, or stops a program that runs and runs |
| **Ctrl+L** | clears the screen |

`history` prints the list of your commands, and with a number only the last ones:

```bash run
history 3
```

```text
    4  cat tara/dishes/dish-3/status.txt
    5  cat tara/dishes/dish-1/status.txt
    6  history 3
```

(One warning, because this terminal lives in a browser: do not use Ctrl+W. In other terminals it deletes a word; here the browser
closes the whole tab.)
:::

:::step{type=predict title="Guess first"}
:::question
You are in `/workspace/01-why-linux/tara/dishes`. You type `cd ../observations`. Where are you now?
:::
- [x] `/workspace/01-why-linux/tara/observations`
- [ ] `/workspace/01-why-linux/tara/dishes/observations`
- [ ] Still in `dishes`: one path cannot go up and then down again
:::explain
`..` goes up to `tara`, then `observations` goes down into it. A path can go up and down in one go; `pwd` would confirm it.
:::
:::

:::step{type=task task=deep_file title="Your turn: tonight's first target"}
Every night's observing plan is in a file called `plan.txt`, several folders deep inside `tara/observations`, in a
folder for each year, month and day.

1. Find tonight's plan (23 November 2026) and read it.
2. Save the name of the **first** target into `answer-target.txt` in `/workspace/01-why-linux` (a name with a space
   needs quotes: `echo 'Two Words' > ...`).

Press **Check**.

Your steps, in words: `cd` down one level at a time from `tara/observations` (year, then month, then day), with `ls`
at each level to see the next folder's name; or type the whole path at once with **Tab** completing each part. Then
`cat plan.txt`. Without quotes, `echo` still prints two words with one space, but quotes make your intent clear and
keep any extra spaces exactly as typed.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Which command shows the files whose names start with a dot?
:::
- [x] `ls -a`
- [ ] `ls -h`
- [ ] `ls -l`
:::explain
`-a` means all. Plain `ls` leaves out the dot files to keep the list short; nothing on Linux is truly hidden from someone who
looks. `-l` shows more about each file, and `-h` sounds like "hidden", but it only makes the sizes of `-l` easier to read.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
What is the difference between `/workspace/01-why-linux` and `01-why-linux`?
:::
- [ ] None: Linux finds the folder either way, wherever you are
- [ ] The first is for the system, the second for your own files
- [x] The first works from anywhere, the second only from `/workspace`
:::explain
A path that starts with `/` is absolute: it begins at the root. Without the `/` it is relative: it begins in the folder you are
in, so this one leads to the right place only from `/workspace`.
:::
:::

:::step{type=deep-dive title="Go deeper: terminal, shell, kernel, and asking for help"}
**Terminal, shell, kernel.** The **terminal** is the window that shows text. The **shell** (bash) reads what you type
and runs programs. The **kernel** actually runs them on the hardware. When you type `ls`, the shell finds the program
`/usr/bin/ls`, asks the kernel to run it, and shows you what it prints.

**Built in, an alias, or a program.** Not every command is a separate program. `type` says what bash will run for a name:

```bash run
type cd ls whoami
```

```text
cd is a shell builtin
ls is aliased to `ls --color=auto'
whoami is /usr/bin/whoami
```

Three names, three kinds of answer:

- `cd` is **built in**: it is a part of bash itself. It has to be, because a separate program could not change the folder
  of the shell that started it.
- `ls` is an **alias**: a short name for a longer command. When you type `ls`, bash runs `ls --color=auto`, the ordinary
  `ls` program with one option added. That option makes the folders blue. (Chapter 12 shows where aliases are set.)
- `whoami` is a **program**, the file `/usr/bin/whoami`. It prints your user name.

Once you have used a program in this terminal, the answer changes a little: `type cat` now says
`cat is hashed (/usr/bin/cat)`. Bash remembers where it found the program, so it need not search again.

**Asking for help.** Almost every program has a manual page, and `man` opens it. The page fills the whole terminal, and
your prompt is gone until you leave. So learn the way out before you go in: **press `q`** (quit), and the prompt is back.
Inside, space shows the next page and `b` goes one page back:

```bash run
man ls
```

(Commands built into bash, like `cd`, have no page of their own; `help cd` explains them.)

Most programs also print a short summary with `--help`:

```bash run
ls --help | head -3
```

```text
Usage: ls [OPTION]... [FILE]...
List information about the FILEs (the current directory by default).
Sort entries alphabetically if none of -cftuvSUX nor --sort is specified.
```

(`| head -3` keeps only the first three lines; chapter 4 is about that `|`.) Chapter 3 shows how to read man pages
quickly.

**About this machine.** `cat /etc/os-release` names the distribution (here only its first two lines):

```bash run
head -2 /etc/os-release
```

```text
PRETTY_NAME="Ubuntu 24.04.5 LTS"
NAME="Ubuntu"
```

`uname -r` prints the kernel's version, and here comes a surprise: it is not Ubuntu 24.04's own kernel. A lab machine is
a **container**, a walled-off part of a bigger computer. The files and tools in it are Ubuntu's, but the kernel is the one
of the computer that hosts it. When this lesson was written, that was `7.0.0-48-generic`; yours may be another.
:::

:::step{type=recap}
You can now:

- explain what Linux is (a kernel plus tools) and why servers use it: free, light, controlled by text, open;
- tell its story: Unix in 1969, GNU in 1983, Linus Torvalds in 1991, and Linux everywhere today;
- read the prompt, and use `pwd`, `ls`, `ls -a`, `ls -l`, `cd` and `cat`;
- use absolute and relative paths, `.`, `..`, `~` and `cd -`, and find hidden files;
- type less: complete names with Tab, and bring back earlier commands with the up arrow and Ctrl+R.

Next, chapter 2: making, copying, moving and deleting files and folders.

:::photo{src="/lesson-images/linux/linux-01-notes.webp" alt="Handwritten notes about why Linux?: kernel + tools + the shell (bash); free, light, controlled by text; Unix 1969, Linus 1991; pwd, ls -a, cd .., cat; / is the root of one tree" ai="true"}
One page of notes for this chapter.
:::
:::

:::step{type=story title="final_v2_REAL_fixed.docx"}
You have probably seen a folder like this, or made one:

```text
trails.md
trails_old.md
trails_v2.md
trails_v2_asha_edits.md
trails_FINAL.md
trails_FINAL_really.md
```

Which one is the latest? What changed between v2 and FINAL? Who deleted the Kalsubai section, and when? If you
email a copy to a friend and both of you edit it, how do you put the two versions back together?

Every team that writes anything together runs into these questions. Programmers met them first, at enormous scale:
the Linux kernel has had tens of thousands of contributors. The tool they built to answer them is called **Git**,
and today almost every piece of software in the world is made with it.

In this course you will look after **Trails**, a small website about treks in the Sahyadri hills near Pune and
Mumbai, written by three friends: Asha, Ravi and Meera. You will save its versions, read its history, work on
branches, settle arguments between versions, undo mistakes without panic, and work together through a server, the
way real teams do.

Rajmachi, the first trail on the site, is a pair of old hill forts above Lonavala, a favourite trek for people from Pune and Mumbai. Every trail on Trails is a place like this one.

:::photo{src="/lesson-images/git/rajmachi-fort.webp" alt="The stone ruins of a hill fort on a rocky ridge above deep green valleys, with misty hills behind" credit="Rohit Nair" license="CC0" source="https://commons.wikimedia.org/wiki/File:Rajmachi_Fort_(153460031).jpeg"}
Rajmachi fort, in the Sahyadri hills.
:::

:::mission
Turn the Trails folder into a Git repository, and save its first version with your first commit.
:::
:::

:::step{type=concept title="What version control does"}
**Version control** is a system that remembers every version of a set of files, with **who** changed **what**,
**when**, and **why**. **Git** is the version control system almost everyone uses today.

Three ideas carry the whole course, so meet them now in plain words:

1. A **repository** (or **repo**) is a folder that Git is looking after. Git keeps its memory in a hidden folder
   inside it, called `.git`.
2. A **commit** is a saved version of the whole folder, like a photo of every file at one moment, with a message
   saying why. Commits are never changed; new ones are added after them.
3. The **history** is the chain of commits, each pointing at the one before it. You can look at any of them,
   compare any two, and go back to any one.

The difference from the folder of `_FINAL_really` files: there is **one** `trails.md`, always the current one, and
Git holds every earlier version behind it, labelled and in order. Nothing is lost, and nothing is confusing.

:::diagram{name="git-three-areas"}
A change starts in your working folder. git add puts it in the staging area, the list of what goes into the next commit. git commit saves that list into history.
:::

**Check yourself:** if a commit is a photo of the whole folder, what does the history look like? (A line of photos,
oldest to newest, each with a caption saying what changed and why.)
:::

:::step{type=history title="The story of Git"}
Git was written in about ten days, by the person who had written Linux, because he had suddenly lost the tool
he depended on.

:::before{title="Before Git"}
Early tools kept versions of single files (RCS, 1982). CVS (late 1980s) and then Subversion (2000) kept a whole
project on a **central server**: you had to be connected to it to see history or save a version, and if the server
broke, everybody stopped. Merging two people's work was so painful that many teams avoided branches entirely. The
Linux kernel used none of these: from 2002 it used **BitKeeper**, a commercial tool whose company let open-source
projects use it for free.
:::

In April 2005 that free licence was withdrawn. **Linus Torvalds**, Linux's creator, decided to write his own tool,
with three goals: fast, impossible to corrupt silently, and good at merging many people's work. He started on 3
April 2005, and within a few days Git was managing its own source code. In July 2005 he handed it over to **Junio
Hamano**, who has maintained it ever since.

This is Linus Torvalds in January 2003, two years before he wrote Git, at a Linux conference in Perth, Australia.

:::photo{src="/lesson-images/git/linus-torvalds.webp" alt="A young Linus Torvalds, smiling broadly, in a white polo shirt under a gum tree" credit="Alex Dawson (photo), Bff (crop)" license="CC BY-SA 2.0" source="https://commons.wikimedia.org/wiki/File:Linus_Torvalds,_2002,_Australian_Linux_conference2.jpg"}
Linus Torvalds in 2003, aged 33.
:::

:::solved
**Every copy is a full copy.** With Git, every developer has the **whole** history on their own machine. Saving,
browsing history and branching are instant and work offline; a server is just one more copy, used for sharing.
Branches and merges became cheap and everyday, and every version is identified by a fingerprint of its content, so
corruption can never go unnoticed.
:::

:::timeline
- **2005** Linus Torvalds writes Git in April; Junio Hamano takes over in July; Git 1.0 in December.
- **2008** GitHub opens: hosting Git repositories with pull requests and a friendly website.
- **2011** GitLab starts as an open-source alternative.
- **2017** Microsoft moves the whole Windows source code to Git.
:::

Git is free software, developed by a community of volunteers and companies, led by Junio Hamano.

:::usedby{title="Used for"}
- All kinds of software
- Websites and documentation
- Configuration of servers
- Data science notebooks
- Books and research papers
:::

:::usedby{title="Used by"}
- The Linux kernel
- Windows
- Android
- Almost every software team
:::

:::funfact
Why "git"? In British slang a git is an unpleasant person. Linus joked that he names all his projects after
himself, first Linux, then git. The message of Git's own first commit calls it "the information manager from hell".
:::
:::

:::step{type=try title="Make a folder a repository"}
Git is a command, and you type commands in the **terminal**, the panel next to this lesson. When it opens, one line is
waiting for you:

```text
learner@git-without-fear:/workspace$
```

This is the **prompt**. It says who you are (`learner`), which machine you are on (`git-without-fear`), and which folder
you are in (`/workspace`). You type after the `$` and press **Enter**. The `$` itself is never typed: where a lesson
shows `$ git status`, you type `git status`.

In this course, a command for you stands in a box with a **Run in terminal** button. The button writes the command into
your terminal, and you press **Enter** to start it. The box below it shows what the terminal answers. Typing the commands
yourself works just as well, and you will remember them better.

First, move into this chapter's practice folder. `cd` (change directory) takes you to the folder you name:

```bash run
cd /workspace/01-why-version-control/practice
```

`cd` prints nothing when it works. Look at your prompt instead: it now shows the new folder. `ls` lists the files in the
folder you are in:

```bash run
ls -a
```

```text
.  ..  packing-list.md
```

`-a` is an **option**, a small extra word that changes what a command does. This one means "all": without it, `ls` leaves
out **hidden** files, the ones whose name starts with a dot. (`.` is this folder itself and `..` is the folder above it.
Every folder has both.) So there is one real file here, a packing list for a trek. Is Git looking after this folder?

```bash run
git status
```

```text
fatal: not a git repository (or any parent up to mount point /)
Stopping at filesystem boundary (GIT_DISCOVERY_ACROSS_FILESYSTEM not set).
```

`git status` is the command you will type more than any other: "what is the state of things?". Here the answer is the
first line: this is **not a git repository**. (The second line only says how far up Git looked in the folders above.)
`git init` makes it one:

```bash run
git init
```

```text
Initialized empty Git repository in /workspace/01-why-version-control/practice/.git/
```

Look again at what is in the folder:

```bash run
ls -a
```

```text
.  ..  .git  packing-list.md
```

A new hidden folder, `.git`, appeared. That folder **is** the repository: Git's whole memory lives there. Your file did
not change at all. (Delete `.git`, and this is an ordinary folder again, with its history gone. You will look inside it
in chapter 12.)

Three keys make the terminal easier. **Tab** finishes a name you have begun to type. The **up arrow** brings back the
command before. **Ctrl+C** stops a command that does not end by itself.

**How the folders work.** Every chapter has its own folder in `/workspace`. In most chapters you find two folders inside
it: `practice`, where you try the commands of the lesson, and `trails`, where you do the tasks. Try anything you like in
`practice`: **Check** never looks there. (No `practice` folder? Press **Reset lab** once:
it makes the chapter's folders again.)
:::

:::step{type=task task=first_repo title="Your turn: make Trails a repository"}
Now the real one. The Trails website is in this folder:

```text
/workspace/01-why-version-control/trails
```

Go there, look at what is in it, and turn it into a Git repository, the way you did with the packing list.

You are done when:

- `ls -a` shows a `.git` next to `README.md` and `trails.md`;
- `git status` no longer says `fatal`. It says `On branch main` and `No commits yet`, and lists the two files as
  untracked.

The usual slip: **`git init` one folder too high**, in `01-why-version-control`. Inside `trails`, `git status` then looks
right, because Git finds the repository in the folder above, but `trails` is not a repository of its own. Check notices
it and tells you how to remove the extra `.git`. Your prompt always shows which folder you are in, so look at it before
you type `git init`.

Press **Check**.
:::

:::step{type=example title="Worked example: the first commit, step by step"}
Saving a version takes two commands, and the reason is worth knowing. Watch both in the practice folder:

```bash run
cd /workspace/01-why-version-control/practice
git status
```

```text
On branch main

No commits yet

Untracked files:
  (use "git add <file>..." to include in what will be committed)
        packing-list.md

nothing added to commit but untracked files present (use "git add" to track)
```

**Untracked** means that Git sees the file but has never been told to look after it. The first command, `git add`, puts
the file in the **staging area**: the list of what will go into the next commit.

```bash run
git add packing-list.md
```

It prints nothing when it works. `git status` shows what changed:

```bash run
git status
```

```text
On branch main

No commits yet

Changes to be committed:
  (use "git rm --cached <file>..." to unstage)
        new file:   packing-list.md
```

The file moved from "Untracked files" to "Changes to be committed": it is **staged**. The second command, `git commit`,
saves everything that is staged as one commit. `-m` stands for message, and the message says what this version is:

```bash run
git commit -m 'Add the packing list'
```

```text
[main (root-commit) bd68a86] Add the packing list
 1 file changed, 5 insertions(+)
 create mode 100644 packing-list.md
```

Read that answer:

1. `main` is the branch you are on (chapter 4 explains branches). `root-commit` means the very first commit.
2. `bd68a86` is the start of the commit's **hash**, its unique name. Yours is different: the hash is computed from
   everything in the commit, and that includes the exact second you made it.
3. One file, with 5 lines added.

The commit is in the history now, and `git log` shows it:

```bash run
git log
```

```text
commit bd68a86fc98b58649a054e100eff8a3c41bc94c1 (HEAD -> main)
Author: Learner <learner@trails.example>
Date:   Wed Dec 23 20:58:11 2026 +0000

    Add the packing list
```

The full hash, who made it (this machine calls you `Learner`), when, and the message. `(HEAD -> main)` marks where you
are now; chapter 4 explains it.

Why two commands? Because you often change several files, and want to save them as separate, meaningful commits. The
staging area lets you choose exactly what goes into each one (chapter 2).

**If you forget `-m`**, Git opens a text editor for the message, and the terminal looks completely different. In this
lab the editor is called nano. Type your message on the first line, then press **Ctrl+O** and **Enter** to save it, and
**Ctrl+X** to leave. An empty message stops the commit, and nothing is lost.
:::

:::step{type=predict title="Guess first"}
:::question
You edit `trails.md` and run `git commit -m 'Fix a typo'` without `git add`. What happens?
:::
- [ ] The change is committed, because Git sees that the file is different
- [ ] Git asks whether to stage the file, then commits it
- [x] Nothing is committed, because the change was never staged
:::explain
A commit saves what is **staged**. A change that is not staged stays only in your folder, and Git answers `no changes
added to commit`. `git status` would have told you before.
:::
:::

:::step{type=task task=first_commit title="Your turn: the first commit"}
Save the first version of Trails. In `/workspace/01-why-version-control/trails`, make **one commit** that holds **both**
files, `README.md` and `trails.md`, with a message that says what they are.

Remember the two commands: first you choose, then you save. `git add` takes several file names, one after the other.
Look at `git status` between the two commands: both files should stand under "Changes to be committed".

You are done when `git log` shows your commit. Mine looks like this; your hash, date and message are your own:

```text
commit c71a805a5b71d5e769267e6d1f471cf109b570ce (HEAD -> main)
Author: Learner <learner@trails.example>
Date:   Wed Dec 23 20:58:15 2026 +0000

    Add the README and the first two trails
```

(If the terminal ever stops at a line with `:` or `(END)`, press the letter `q`. Chapter 2 explains what that is.)

The usual slip: **adding only one file.** Check says `The last commit does not have README.md` (or `trails.md`). Add the
other file and commit again. A second commit is fine: every commit holds the whole folder, and Check looks at the
latest one.

Press **Check**.
:::

:::step{type=try title="Git on your own computer"}
This machine came with Git installed and with your name set. On your own computer you do both once, before your first
commit there. Try the parts that can be tried here now, and come back to this step on the day you need it.

**First: is Git there already?** You ask every computer in the same way:

```bash run
cd /workspace/01-why-version-control/practice
git --version
```

```text
git version 2.98.0
```

If your own computer says that it does not know the command, install Git:

| Your computer | Type this in its terminal |
|---|---|
| Windows | `winget install --id Git.Git -e --source winget`, or use the installer from git-scm.com. Both also bring **Git Bash**, a terminal in which the commands of this course work the way they do here |
| macOS | `xcode-select --install` (Apple's own Git), or `brew install git` if you use Homebrew |
| Ubuntu, Debian | `sudo apt-get install git` |
| Fedora | `sudo dnf install git` |

**Then: tell Git who you are.** Every commit records a name and an email address, so Git needs yours. If it does not know
them, it refuses to commit, or it makes a guess from the name of your computer. You can see that here.
`GIT_CONFIG_GLOBAL=/dev/null` in front of a command hides your settings from Git, for that one command:

```bash run
GIT_CONFIG_GLOBAL=/dev/null git commit --allow-empty -m 'Who am I?'
```

```text
Author identity unknown

*** Please tell me who you are.

Run

  git config --global user.email "you@example.com"
  git config --global user.name "Your Name"

to set your account's default identity.
Omit --global to set the identity only in this repository.

fatal: unable to auto-detect email address (got 'learner@git-without-fear.(none)')
```

(`--allow-empty` makes a commit even if nothing is staged. So you can try this without changing a file.) No commit was
made, and Git's answer already holds the cure. On your own computer, type these five lines once, with your own name and
address:

```bash
git config --global user.name "Your Name"
git config --global user.email "you@example.com"
git config --global init.defaultBranch main
git config --global core.editor nano
git config --global pull.rebase false
```

1. `user.name` and `user.email` go into every commit you make. A site such as GitHub uses the address to link your commits
   to your account.
2. `init.defaultBranch main` gives the first branch of every new repository the name `main`, as in this course. Without
   it, Git 2.98 still says `master`. (Git 3.0 will use `main` by itself.)
3. `core.editor nano` is the editor that opens when you forget `-m`. Without it, Git usually opens one called vi, which is
   hard to leave if you have never met it. (On Windows, the installer asks you which editor you want. For VS Code, the
   value is `"code --wait"`.)
4. `pull.rebase false` says what `git pull` does when you and a colleague both have new commits. Chapter 9 explains it.

**Where do these settings live?** This lab has set the first four for you. Ask Git for all its settings, and for the
place of each one:

```bash run
git config list --show-scope
```

```text
global  user.name=Learner
global  user.email=learner@trails.example
global  init.defaultbranch=main
global  core.editor=nano
local   core.repositoryformatversion=0
local   core.filemode=true
local   core.bare=false
local   core.logallrefupdates=true
```

`global` settings are yours, for **all** your repositories on this computer. They are kept in the file `.gitconfig` in
your home folder. `local` settings belong to **this one** repository, and are kept in its `.git/config`; `git init` wrote
these four. (There is a third level, `system`, for everyone who uses the computer.)

If the same setting stands in two places, **the closest one wins**: local before global, global before system. That is
useful. Imagine that this one repository is for your job, and its commits should carry your work address:

```bash run
git config set user.email learner@work.example
git config get user.email
```

```text
learner@work.example
```

Without `--global`, the setting went into this repository only. In every other repository you are still
`learner@trails.example`. Take the local setting away, and the global one counts here again, too:

```bash run
git config unset user.email
git config get user.email
```

```text
learner@trails.example
```

**Two ways to write it.** `git config set`, `get` and `list` are the newer form, for Git 2.46 (July 2024) and later. The
five lines for your own computer use the older form, without `set`, because it works in every version.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Where does Git keep all the history of a repository?
:::
- [x] In the hidden `.git` folder inside it
- [ ] On a server that Git connects to
- [ ] At the end of each file, out of sight
:::explain
Everything is in `.git`. A server, when you use one, is just another full copy (chapter 9).
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
What does `git add` do?
:::
- [ ] It saves a new version in the history
- [x] It puts changes in the staging area, for the next commit
- [ ] It makes a new file and tells Git about it
:::explain
`add` chooses, `commit` saves. Nothing is in the history until you commit.
:::
:::

:::step{type=deep-dive title="Go deeper: what a commit really holds"}
**A commit holds the whole folder, not only the changes.** It looks as if Git stores changes, because it likes to show
them. Inside, each commit points at a complete picture of all the files Git looks after. Git stores each version of a
file only once, by its content, so a file that did not change costs nothing in the next commit. Chapter 12 shows the real
objects.

**`git init` and `git clone`.** `init` makes a new, empty repository. `clone` copies one that exists, history and all,
usually from a server (chapter 9).
:::

:::step{type=recap}
You can now:

- explain what version control is: every version, with who, what, when and why;
- tell the story of Git: BitKeeper, Linus Torvalds in 2005, Junio Hamano, and every copy a full copy;
- move around in the terminal with `cd` and `ls -a`, and read the prompt;
- turn a folder into a repository with `git init`, and read `git status`;
- make a commit in two steps, `git add` then `git commit -m`, and look at it with `git log`;
- set up Git on your own computer: install it, tell it your name and address, and say for one repository or for all.

Next, chapter 2: commits in depth, and choosing exactly what goes into each one.

:::photo{src="/lesson-images/git/git-01-notes.webp" alt="Handwritten notes about why Git?: every version: who, what, when, why; Linus Torvalds, April 2005; every copy is a full copy; git init makes a repository; git add, then git commit -m" ai="true"}
One page of notes for this chapter.
:::
:::

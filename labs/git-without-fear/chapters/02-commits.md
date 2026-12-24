:::step{type=story title="One commit, one idea"}
Imagine opening Trails' history a year from now to find out when the safety rules changed. You find one commit
called "updates", which changed nine files: the rules, three trails, the README, a typo, and someone's private
notes. Which line was the rules change? Why was it made? Can you undo just that, without undoing the rest?

You can't, easily. Good history is made of **small commits that each do one thing**, with a message that says
what and why. Then history reads like a diary, `git revert` can undo exactly one idea (chapter 7), and a reviewer can
understand each step.

This chapter teaches the daily routine that makes that possible: look at what changed, choose what goes into the
next commit, and commit it with a message worth reading.

:::mission
Commit the new safety rules on their own, then commit one changed file while leaving another out.
:::
:::

:::step{type=concept title="Three places a change can be"}
At any moment, a change in your repository is in one of three places:

| Place | What it is | How a change gets there |
|---|---|---|
| **Working folder** | the files as they are on disk now | you edit, create or delete a file |
| **Staging area** (also called the index) | what will go into the next commit | `git add file` |
| **History** | the commits | `git commit` |

`git status` shows all three at once. Open this chapter's practice repository and run it:

```bash run
cd /workspace/02-commits/practice
git status
```

```text
On branch main
Changes not staged for commit:
  (use "git add <file>..." to update what will be committed)
  (use "git restore <file>..." to discard changes in working directory)
        modified:   README.md
        modified:   trails.md

Untracked files:
  (use "git add <file>..." to include in what will be committed)
        contact.md

no changes added to commit (use "git add" and/or "git commit -a")
```

Two files that Git knows are **modified**, and one file it has never been told about is **untracked**. Nothing is
staged, so a commit now would save nothing. Notice that `git status` even tells you the command for each next step
(`<file>` stands for a file name). It is a helpful command: read it often.

:::diagram{name="git-three-areas"}
git add moves a change from the working folder to the staging area; git commit moves everything staged into history.
:::

As in chapter 1, `practice` is for trying things and `trails` is for the tasks.
:::

:::step{type=try title="See exactly what changed"}
`git status` says **which** files changed. `git diff` says **how**, line by line:

```bash run
cd /workspace/02-commits/practice
git diff
```

```text
diff --git a/README.md b/README.md
index 5bb3a47..5573109 100644
--- a/README.md
+++ b/README.md
@@ -1,3 +1,3 @@
 # Trails

-Treks in the Sahyadri hills near Pune and Mumbai, written by people who walked them.
+Treks in the Sahyadri hills near Pune and Mumbai, written by three friends who walked them.
diff --git a/trails.md b/trails.md
index 1adbb97..c115f46 100644
--- a/trails.md
+++ b/trails.md
@@ -1,7 +1,7 @@
 # Trails

 ## Rajmachi
-- Distance: 15 km
+- Distance: about 15 km
 - Difficulty: easy
 - Best season: June to September

@@ -9,3 +9,6 @@
 - Distance: 6 km
 - Difficulty: hard
 - Best season: October to February
+
+## Tikona
+- Distance: ask Meera
```

**Your terminal probably stopped after the first lines, with a `:` at the bottom.** That is not an error. The output is
longer than your terminal, so Git shows it in a **pager**: a small program, called `less`, that shows long text one
screen at a time. A `:` on the last line means "there is more below", and `(END)` means "this is the end". While the
pager is open, every key you press goes to the pager:

| Key | What it does |
|---|---|
| **Space** | one screen forward |
| **b** | one screen back |
| **arrow down**, **arrow up** | one line forward or back |
| **q** | quit: back to your prompt |

Read to the end with **Space**, then press **q**. Remember that `q`: you cannot type a new command until the pager is
closed. Suppose you type `git status` into it by mistake. To the pager, each letter is a command of its own, and the
last line soon says `log file support is not available  (press RETURN)`. No harm is done. Press **Enter** (RETURN is its
older name), then **q**. If your prompt is still not back, press **Enter** and **q** once more.

You will meet this at work every day. Git opens the pager for `diff`, `log`, `show`, `blame` and others, but only when
the output does not fit on your screen. To print everything at once instead, write `--no-pager` right after `git`:

```bash run
git --no-pager diff
```

Now the diff itself. How to read it:

- `--- a/README.md` is the version Git has, `+++ b/README.md` is the version in your folder.
- A line that starts with `-` was taken out, and a line that starts with `+` was put in. A changed line shows up as
  both: the old text, then the new text. A line that starts with a space did not change; it is there so you can see the
  place.
- `@@ -9,3 +9,6 @@` says where: the 3 lines from line 9 became 6 lines. Each part that starts with `@@` is called a
  **hunk**.

So `README.md` has one reworded line. `trails.md` has two changes: Rajmachi's distance became "about 15 km", and a new
trail, Tikona, was begun and is not finished.

`git diff` with no options shows what is **not staged** yet, in the files that Git knows. The new file, `contact.md`, is
not in it: Git has never been told about that file. Once you stage something, `git diff --staged` shows what the next
commit will contain, new files too. Look at both before every commit, and you will never commit a surprise.
:::

:::step{type=example title="Worked example: two changes, two commits"}
The practice repository has two finished pieces of work: a new contact page, and the reworded README. They have nothing
to do with each other, so each gets its own commit. First the contact page. Stage it by its name:

```bash run
cd /workspace/02-commits/practice
git add contact.md
git status
```

```text
On branch main
Changes to be committed:
  (use "git restore --staged <file>..." to unstage)
        new file:   contact.md

Changes not staged for commit:
  (use "git add <file>..." to update what will be committed)
  (use "git restore <file>..." to discard changes in working directory)
        modified:   README.md
        modified:   trails.md
```

Only `contact.md` is under "Changes to be committed". The other two stay where they are. Now look at exactly what the
commit will hold:

```bash run
git diff --staged
```

```text
diff --git a/contact.md b/contact.md
new file mode 100644
index 0000000..3320cb8
--- /dev/null
+++ b/contact.md
@@ -0,0 +1 @@
+Write to us: hello@trails.example
```

One new file with one line. (`/dev/null` stands for "nothing": there was no such file before.) That is what we want, so
commit it:

```bash run
git commit -m 'Add a contact page'
```

```text
[main 0f78da8] Add a contact page
 1 file changed, 1 insertion(+)
 create mode 100644 contact.md
```

One file, as planned. Then the README, on its own:

```bash run
git add README.md
git commit -m 'Say who writes Trails'
```

```text
[main b79aaed] Say who writes Trails
 1 file changed, 1 insertion(+), 1 deletion(-)
```

Now read the history. `--oneline` shows one line per commit, newest first:

```bash run
git log --oneline
```

```text
b79aaed (HEAD -> main) Say who writes Trails
0f78da8 Add a contact page
0819462 Add Rajmachi and Kalsubai
cab50c3 Add the README and a notes file
```

It reads like a list of ideas, which is the whole point.

Your two new hashes are different from mine, because they include the moment you commit. The two older ones, `0819462` and
`cab50c3`, are the same for everyone: the lab made those commits with fixed names and dates.

The unfinished Tikona in `trails.md` stayed out of both commits, although it was in the folder all the time. That is what
the staging area is for.

**Messages that help.** Write the message as a short instruction, saying what the commit does: "Add a contact page", "Fix
Kalsubai's season", "Remove the old map". If it needs a reason, add it: "Fix Kalsubai's season: the forest department
changed it". Avoid "update", "changes" and "stuff".

**An apostrophe in the message.** The quotes tell the terminal where the message begins and where it ends. In single
quotes, the apostrophe of `Kalsubai's` would end the message too early. So a message with an apostrophe goes into
**double quotes**: `git commit -m "Fix Kalsubai's season"`. If you forget that, the terminal answers with a line that has
only a `>`:

```text
$ git commit -m 'Fix Kalsubai's season'
>
```

It is still waiting for the closing quote, and whatever you type now becomes a part of the message. Press **Ctrl+C**.
Your prompt is back, nothing was committed, and you can type the command again.
:::

:::step{type=predict title="Guess first"}
:::question
`git status` shows `rules.md` as **untracked** and `trails.md` as **modified**. You run `git commit -a -m '...'` (the
`-a` option stages changed files for you). Which files are committed?
:::
- [ ] Both, because `-a` means "all files in the folder"
- [x] Only `trails.md`, because Git does not track `rules.md` yet
- [ ] Only `rules.md`, because a new file is always the bigger change
:::explain
`-a` is a shortcut for "stage every **modified file that Git already tracks**". A brand new file is untracked, so it is
left out. Many people have been surprised by a missing new file this way. `git add` with a name is always clear.
:::
:::

:::step{type=task task=commit_hours title="Your turn: commit the safety rules"}
Now the Trails repository. It has three changes waiting, and they do not belong together:

```bash run
cd /workspace/02-commits/trails
git status
```

Asha wrote three safety rules in a new file, `rules.md`. Commit **only that file**, with a message that mentions the
rules. Leave the other two files alone for now.

Look at `git status` before you commit: `rules.md` should be the only file under "Changes to be committed". Afterwards,
`git log --oneline` shows three commits, with yours on top of `0819462`.

The usual slips:

- **A message that says nothing**, like `Add a new file`. Check says that the message should mention the rules. You can
  give the last commit a better message with `git commit --amend -m 'A better message'`. (The deep dive below explains
  `--amend`.)
- **`git add .`**, which stages everything in the folder. All three files then go into one commit. To begin again, run
  `bash /lab/setup/02.sh` and then `cd /workspace/02-commits/trails`: that makes this chapter's repositories new, and
  leaves the other chapters alone.

Press **Check**.
:::

:::step{type=concept title="Staging part of your work, and unstaging"}
What if you stage a file by mistake? Try it in the practice repository. `trails.md` holds the unfinished Tikona, so it is
not ready. Stage it anyway:

```bash run
cd /workspace/02-commits/practice
git add trails.md
git status
```

```text
On branch main
Changes to be committed:
  (use "git restore --staged <file>..." to unstage)
        modified:   trails.md
```

(Did you start the chapter again on the way? Then `README.md` and `contact.md` stand below this. Leave them alone here.)

A commit now would save the unfinished trail. `git status` shows the way back, in the line in brackets. Take the file out
of the staging area:

```bash run
git restore --staged trails.md
git status --short
```

```text
 M trails.md
```

`git restore --staged` **unstages** a file: it is "modified, not staged" again, and your edit is still in the file.
Nothing was lost.

`git status --short` is the compact view, one line per file, with two columns for letters. The **first** column is for
what is staged, the **second** for what is not staged:

| You see | It means |
|---|---|
| `M  trails.md` | modified, and staged |
| ` M trails.md` | modified, not staged |
| `MM trails.md` | one change is staged, and the file was changed again after that |
| `A  contact.md` | a new file, staged |
| `?? contact.md` | untracked: Git does not know it yet |

Avoid `git add .` (the dot means "everything in this folder") until you have looked at `git status`. It is the most common
way that private notes, passwords and junk end up in history.
:::

:::step{type=task task=stage_part title="Your turn: commit the trail, not the notes"}
Two changed files are left in the Trails repository. Look at them first:

```bash run
cd /workspace/02-commits/trails
git diff
```

(Press `q` if the pager opens.) `trails.md` has a finished new trail, **Harishchandragad**. `notes.txt` has one private
line, a reminder to ask Ravi something. That line belongs in no commit.

Commit the new trail, with a message about it. **Do not** commit `notes.txt`: its line must stay in your folder, changed
but not committed.

You are done when:

- `git show --stat` (the last commit, with its list of files) names only `trails.md`, with 5 new lines;
- `git status --short` still shows ` M notes.txt`.

The usual slip: **`git commit -a`.** It stages every changed file that Git tracks, and `notes.txt` is one of them. Check
then says `notes.txt was committed too`. Start the chapter again (`bash /lab/setup/02.sh`, then
`cd /workspace/02-commits/trails`), do the rules once more, and stage by name.

Press **Check**.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
You staged `notes.txt` by mistake. Which command takes it out of the staging area and keeps your edit?
:::
- [ ] `git rm notes.txt`
- [ ] `git restore notes.txt`, because the edit was never committed
- [x] `git restore --staged notes.txt`
:::explain
`--staged` means "unstage". Plain `git restore notes.txt` throws away an edit that is not staged (chapter 6), and `git rm`
is for deleting a file.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Which is the most useful commit message?
:::
- [x] `Add Harishchandragad`
- [ ] `Changes to trails.md`
- [ ] `update`
:::explain
A good message says what the commit does, so the history reads as a list of ideas. The file name is already in the
commit; the message should add meaning.
:::
:::

:::step{type=deep-dive title="Go deeper: part of a file, renaming, and a better message"}
**Stage part of a file.** In the practice repository, `trails.md` has two changes: "about 15 km" is finished, Tikona is
not. `git add -p` (p for "patch") goes through a file hunk by hunk and asks about each one:

```bash run
cd /workspace/02-commits/practice
git add -p trails.md
```

```text
diff --git a/trails.md b/trails.md
index 1adbb97..c115f46 100644
--- a/trails.md
+++ b/trails.md
@@ -1,7 +1,7 @@
 # Trails

 ## Rajmachi
-- Distance: 15 km
+- Distance: about 15 km
 - Difficulty: easy
 - Best season: June to September

(1/2) Stage this hunk [y,n,q,a,d,k,K,j,J,g,/,e,p,P,?]?
```

Git waits for one letter and **Enter**. This hunk is finished, so type `y` (yes). The second hunk comes up:

```text
@@ -9,3 +9,6 @@
 - Distance: 6 km
 - Difficulty: hard
 - Best season: October to February
+
+## Tikona
+- Distance: ask Meera
(2/2) Stage this hunk [y,n,q,a,d,K,J,g,/,e,p,P,?]?
```

Tikona is not ready: type `n` (no). You are back at the prompt. (Of the other letters, two are enough to begin with: `q`
stops here, and `?` explains them all.) What is the state now?

```bash run
git status --short
```

```text
MM trails.md
```

Two letters: one part of the file is staged, and one part is not. `git diff --staged` shows only the "about 15 km" change,
and `git diff` shows only Tikona. Commit the finished part. The message has an apostrophe, so it stands in double quotes:

```bash run
git commit -m "Say that Rajmachi's distance is not exact"
git status --short
```

```text
[main 795f8b2] Say that Rajmachi's distance is not exact
 1 file changed, 1 insertion(+), 1 deletion(-)
 M trails.md
```

Tikona is still in your folder, waiting to be finished.

**Rename a file.** `trails.md` has a name in the plural, so `contact.md` should be `contacts.md`, too. `git mv` (move)
renames the file in your folder and stages the new name in one go:

```bash run
git mv contact.md contacts.md
git status --short
```

```text
R  contact.md -> contacts.md
 M trails.md
```

`R` means renamed, and it is staged:

```bash run
git commit -m 'Rename the contact page'
```

```text
[main a87c796] Rename the contact page
 1 file changed, 0 insertions(+), 0 deletions(-)
 rename contact.md => contacts.md (100%)
```

Git does not store the word "rename" anywhere. It sees that one file is gone, that another one is new, and that their text
is the same (100%). So nothing is lost if you rename a file with the ordinary command `mv`, or in your editor: stage the
old name and the new one, and Git shows the same `R`.

**Delete a file.** `git rm` (remove) deletes a file from your folder and stages the deletion:

```bash run
git rm contacts.md
git status --short
```

```text
rm 'contacts.md'
D  contacts.md
 M trails.md
```

The next commit would no longer have this file. Its text would stay in the history, in the commits before, so you could
always get it back. Here we want to keep the page. Take the deletion back, in the staging area and in the folder (chapter
6 explains the two options):

```bash run
git restore --staged --worktree contacts.md
git status --short
```

```text
 M trails.md
```

**Fix the last message.** `git commit --amend -m 'A better message'` replaces the last commit with one that has a new
message. Anything staged goes in, too. Do this only before you share the commit: chapter 6 explains why.

**Longer messages.** `git commit` without `-m` opens an editor (nano in this lab). The first line is the summary, about
50 characters at most. Then comes an empty line, then as much explanation as the change deserves. Save with **Ctrl+O** and
**Enter**, leave with **Ctrl+X**. Many tools show only the first line, so make it count.

**Empty folders.** Git tracks files, not folders, so an empty folder never appears in a commit. Teams put a small file,
often called `.gitkeep`, in a folder they want to keep.
:::

:::step{type=recap}
You can now:

- tell the working folder, the staging area and the history apart, and read `git status` and its short form;
- see exactly what changed with `git diff`, and what you are about to commit with `git diff --staged`;
- use the pager: Space to go on, `q` to leave, `git --no-pager` to do without it;
- make one commit per idea by staging files by name, and unstage with `git restore --staged`;
- write a commit message that says what the commit does, also one with an apostrophe in it;
- if you went deeper: stage one part of a file with `git add -p`, and rename or delete a file with `git mv` and `git rm`.

Next, chapter 3: reading history, to find out who changed what, and when.

:::photo{src="/lesson-images/git/git-02-notes.webp" alt="Handwritten notes about commits: working folder, staging, history; git status: read it often; git diff, git diff --staged; one commit = one idea; git add file, not git add ." ai="true"}
One page of notes for this chapter.
:::
:::

:::step{type=story title="Work on something new without breaking the site"}
Meera wants to add a page about monsoon treks. It will take her a week: some days the page will be half written,
with broken sentences and missing links. Meanwhile Asha keeps fixing typos on the live site, and Ravi adds trails.

If Meera works directly on the version everyone uses, the site shows her half-written page all week. If she works
in a private copy of the folder, putting her work back together with everyone else's at the end is painful.

Git's answer is the **branch**: a separate line of work inside the same repository. Meera's page grows on its own
branch, invisible to everyone else, while the main line carries on. When the page is ready, one command brings it
in. Branches are the heart of how every software team works, and in Git they cost almost nothing.

In 1837 Charles Darwin drew this little tree in his notebook, under the words "I think": one line splitting into branches that each go their own way. A Git history drawn with --graph looks surprisingly like it.

:::photo{src="/lesson-images/git/darwin-tree.webp" alt="A small ink sketch of a branching tree with lettered branch tips, and the words I think written above it" credit="Charles Darwin" license="Public domain" source="https://commons.wikimedia.org/wiki/File:Darwins_first_tree.jpg"}
Darwin's first tree sketch, 1837.
:::

:::mission
Build the monsoon page on its own branch, then merge it into main.
:::
:::

:::step{type=concept title="A branch is just a name for a commit"}
Here is the surprising truth that makes branches easy: **a branch is only a label pointing at a commit**. It does not
copy any files. `main` itself is nothing more than such a label. Look at the branches of this chapter's practice
repository:

```bash run
cd /workspace/04-branches/practice
git branch
```

```text
* main
  meera/tips
```

`git branch` lists the branches, and the `*` marks the one you are on. There are two: `main`, and one that belongs to
Meera (you will meet it later in this chapter). Making a new branch and moving onto it is one command:

```bash run
git switch -c feature/lohagad
```

```text
Switched to a new branch 'feature/lohagad'
```

`git switch` moves you to a branch; `-c` creates it first. (Older tutorials use `git checkout -b`, which does the same
thing.) The name `feature/...` is just a habit that many teams follow; the slash has no special meaning.

When you commit on a branch, **that branch's label moves forward** to the new commit. The other branches stay where they
were. One more name to know: **HEAD** means "where I am now". It normally points at the branch you are on. That is what
`(HEAD -> main)` told you in the last three chapters.

:::diagram{name="git-branch-pointer"}
A branch is a label on a commit; committing moves the label of the branch you are on, and HEAD follows you.
:::

**Check yourself:** you make a branch and then make no commits on it. How many copies of your files exist? (Still one.
The new branch is just a second label on the same commit.)
:::

:::step{type=example title="Worked example: a branch, a commit, a merge"}
Here is the whole life of a small branch. You are in the practice repository, on `feature/lohagad` from the step before.
Add a new trail to the end of `trails.md`, and commit it:

```bash run
cd /workspace/04-branches/practice
printf '\n## Lohagad\n- Distance: 8 km\n' >> trails.md
git commit -am 'Add Lohagad'
```

```text
[feature/lohagad 5c127ce] Add Lohagad
 1 file changed, 3 insertions(+)
```

(`printf` prints a text, and each `\n` in it starts a new line. `>>` adds what is printed to the **end** of a file; a
single `>` would replace the whole file. Typing the lines in the editor and saving does the same. `-am` stages the
changed file and commits it, as in chapter 3.)

Git's answer names the branch: `feature/lohagad`. Now look at the history. `--graph` draws lines between the commits:

```bash run
git log --oneline --graph
```

```text
* 5c127ce (HEAD -> feature/lohagad) Add Lohagad
* ad08525 (main) Add Rajmachi and Kalsubai
* 46beb8c Add the README
```

You are on the branch, which points at your new commit. `main` still points one commit behind. (The two older hashes are
the same for everyone. Yours for "Add Lohagad" is different, because it includes the moment you commit.)

Now go back to main, and look for Lohagad in the file. `grep -c` counts the lines that contain a word:

```bash run
git switch main
grep -c Lohagad trails.md
```

```text
Switched to branch 'main'
0
```

Zero. On main, the file is exactly as main left it: switching branches rewrites the files in your folder to match the
branch. Your work is not lost, it is on the other branch. To bring it in, **merge** it into the branch you are on:

```bash run
git merge feature/lohagad
```

```text
Updating ad08525..5c127ce
Fast-forward
 trails.md | 3 +++
 1 file changed, 3 insertions(+)
```

```bash run
git log --oneline --graph
```

```text
* 5c127ce (HEAD -> main, feature/lohagad) Add Lohagad
* ad08525 Add Rajmachi and Kalsubai
* 46beb8c Add the README
```

**Fast-forward** means that main had not moved since the branch started, so Git simply slid the `main` label forward to
the branch's commit. No new commit was needed. Both labels now point at the same one.

The rule to remember: **you merge another branch INTO the branch you are on.** Always switch to the receiving branch
first.

**Git and your editor.** Git changes files on disk, behind the editor's back. If `trails.md` was open when you switched,
wait a few seconds: the editor here notices, and its tab shows the new text. Had you typed something that was not saved
yet, it asks which of the two texts to keep. Read that question: saving an old text would write it over Git's work.
:::

:::step{type=predict title="Guess first"}
:::question
You are on `feature/monsoon` and run `git merge main`. What happens?
:::
- [ ] main receives the monsoon work, because you named main
- [ ] Git refuses, because you can only merge into main
- [x] feature/monsoon receives whatever is new on main
:::explain
A merge always changes the branch you are **on**; main does not move. Merging main into your own branch is a common way to
catch up with the others. To publish your work, you switch to main and merge your branch into it.
:::
:::

:::step{type=task task=combo_branch title="Your turn: a branch for the monsoon page"}
Now Meera's monsoon page, in the Trails repository:

```bash run
cd /workspace/04-branches/trails
```

1. Make a branch called `feature/monsoon`, and move onto it.
2. On the branch, create a file `monsoon.md` with exactly this line:

```text
Monsoon treks: carry a raincoat and check the forecast
```

3. Commit the new file **on the branch**.

(You can make the file in the editor, or with `echo '...' > monsoon.md`. It is a new file, so `git commit -am` does not
see it: chapter 2 told you why.)

You are done when `git branch` shows the star at `feature/monsoon`, and `git log --oneline --graph --all` shows your
commit one step above `main`. (`--all` shows every branch, not only the one you are on.)

The usual slip: **`git branch feature/monsoon` instead of `git switch -c`.** `git branch NAME` makes the label but leaves
you on main, so your commit lands on main. Check notices and says so. To begin again, run `bash /lab/setup/04.sh`, then
`cd /workspace/04-branches/trails`.

Press **Check**.
:::

:::step{type=concept title="When both sides moved: a merge commit"}
A fast-forward only works when the receiving branch has not moved. Usually it has. In the practice repository, Meera
wrote a tips page on her branch `meera/tips`, while main received your Lohagad commit. Look at both with `--all`:

```bash run
cd /workspace/04-branches/practice
git log --oneline --graph --all
```

```text
* 5c127ce (HEAD -> main, feature/lohagad) Add Lohagad
| * 3678808 (meera/tips) Add a tips page
|/
* ad08525 Add Rajmachi and Kalsubai
* 46beb8c Add the README
```

Two lines of work start from the same commit, `ad08525`: the history has **forked**. No label can simply slide forward now.
Git makes a **merge commit** instead: a commit with **two parents**, which joins both lines. Merge Meera's branch into
main:

```bash run
git merge --no-edit meera/tips
```

```text
Merge made by the 'ort' strategy.
 tips.md | 4 ++++
 1 file changed, 4 insertions(+)
 create mode 100644 tips.md
```

```bash run
git log --oneline --graph --all
```

```text
*   3983e1f (HEAD -> main) Merge branch 'meera/tips'
|\
| * 3678808 (meera/tips) Add a tips page
* | 5c127ce (feature/lohagad) Add Lohagad
|/
* ad08525 Add Rajmachi and Kalsubai
* 46beb8c Add the README
```

The new commit on top joins both lines. Git combined the two sides by itself, because they changed different files.
("ort" is the name of Git's merge method.) `--no-edit` accepts the message that Git suggests. Without it, Git opens the
editor so you can write your own; in nano, **Ctrl+X** accepts the text as it stands.

You will want this picture often, and the command is long. Git can learn a short name for it, an **alias**:

```bash run
git config set --global alias.graph 'log --oneline --graph --all'
git graph
```

`git graph` prints the same picture. The word `graph` is my choice; take any word that is not a Git command already. The
alias is one more line in your `.gitconfig`, next to your name (chapter 1), so on your own computer you set it once. The
lessons go on writing the long command, because it works everywhere.

A merged branch has done its job, and you can delete its label. Its commits stay in the history:

```bash run
git branch -d meera/tips
```

```text
Deleted branch meera/tips (was 3678808).
```

`-d` protects you: if the branch has a commit that the branch you are on does not have, Git refuses with `error: the branch
'...' is not fully merged`.

:::diagram{name="git-merge"}
A fast-forward slides the label; when both sides moved, a merge commit with two parents joins them.
:::
:::

:::step{type=task task=merge_combo title="Your turn: merge the monsoon page"}
The monsoon page is ready. In `/workspace/04-branches/trails`, bring it into `main`.

Before you type, answer one question: which branch must you be on? Your prompt does not tell you, but `git status` and
`git branch` do.

You are done when `ls` on main shows `monsoon.md`, and `git log --oneline --graph --all` shows `main` at the monsoon
commit. Read what Git answered to your merge: was it a fast-forward, and why?

The usual slip: **`git merge main` while you are still on the feature branch.** Git answers `Already up to date.`, because
the branch already has everything that main has, and main does not change. Check says `main does not have the
feature/monsoon commits yet`. Nothing is broken; go to the receiving branch first.

Press **Check**.
:::

:::step{type=try title="Names for any commit, and standing on one"}
So far you have named a commit by a branch or by its hash. There is a third way, and it saves a lot of copying: start from
a name you know, and count back.

| Name | Which commit it is |
|---|---|
| `HEAD` | the one you are on |
| `HEAD~1` | the one before it, its **parent** |
| `HEAD~2` | two before it |
| `HEAD^2` | the **second parent** of a merge commit: the side that was merged in |

`~` walks back along your own line. `^2` steps over to the other line, so it only works on a merge commit. You can put
these endings on any name or hash: `main~1`, or `ad08525~1`.

The last commit in your practice repository is the merge of Meera's tips, so you can see all four. `git show` takes several
names at once, and `--no-patch` leaves the changes out:

```bash run
cd /workspace/04-branches/practice
git show --no-patch --oneline HEAD HEAD~1 HEAD~2 HEAD^2
```

```text
3983e1f (HEAD -> main) Merge branch 'meera/tips'
5c127ce (feature/lohagad) Add Lohagad
ad08525 Add Rajmachi and Kalsubai
3678808 Add a tips page
```

Find each of them in the picture that `git graph` drew. The names work in every command that wants a commit. For example, what
has changed in the last two commits?

```bash run
git diff --stat HEAD~2 HEAD
```

```text
 tips.md   | 4 ++++
 trails.md | 3 +++
 2 files changed, 7 insertions(+)
```

**Standing on a commit.** You can also bring an old commit into your folder and look around in it:

```bash run
git switch --detach HEAD~2
git status
ls
```

```text
HEAD is now at ad08525 Add Rajmachi and Kalsubai
HEAD detached at ad08525
nothing to commit, working tree clean
README.md  trails.md
```

There is no `tips.md`: the folder is as it was before both merges. "**Detached HEAD**" sounds like an accident, but it only
describes where you are. Normally HEAD points at a branch, and the branch points at a commit. Now HEAD points straight at a
commit, and no branch is involved. (You were in this state in chapter 3, too: `git bisect` puts you on one commit after the
other.)

To look around and to test, this is fine. One thing needs care: a commit that you make here is on no branch. Make one, and
go back to main:

```bash run
printf '\n## Tung\n- Distance: 5 km\n' >> trails.md
git commit -am 'Add Tung'
git switch main
```

```text
[detached HEAD 6ce93f3] Add Tung
 1 file changed, 3 insertions(+)
Warning: you are leaving 1 commit behind, not connected to
any of your branches:

  6ce93f3 Add Tung

If you want to keep it by creating a new branch, this may be a good time
to do so with:

 git branch <new-branch-name> 6ce93f3

Switched to branch 'main'
```

Read the warning: no branch leads to your new commit, so no `git log` will show it any more, and one day Git will delete
it. The cure stands in the warning, too: give the commit a branch. Copy the hash from **your** warning in place of
`6ce93f3`:

```bash
git branch feature/tung 6ce93f3
```

Now `git log --oneline --graph --all` shows the commit again, on a branch of its own. If you know before you commit that
you want to keep the work, make the branch first: `git switch -c feature/tung` works from a detached HEAD, too.

(Many tutorials write `git checkout ad08525`. It does the same as `git switch --detach`, and it prints a long note about
the "detached HEAD state". That note is advice, not an error.)
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
What does a branch contain?
:::
- [ ] A copy of every file, made when the branch was created
- [x] Only the hash of one commit
- [ ] The list of changes that were made since main
:::explain
The files come from that one commit, because a commit is a complete picture of the folder (chapter 1). Nothing is copied,
so making a branch is instant, even in a huge repository. You can see the hash yourself: `git rev-parse main` prints 40
characters and nothing else.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
When does `git merge` make a fast-forward instead of a merge commit?
:::
- [x] When the branch you are on has no new commits since the other one started
- [ ] When the two branches changed different files
- [ ] When the branch you are on is called main
:::explain
If nothing new happened on the receiving branch, there is nothing to join: Git just moves its label forward. When both
sides have new commits, it needs a merge commit.
:::
:::

:::step{type=deep-dive title="Go deeper: the small files behind a branch, and good habits"}
**Labels and HEAD are small files.** Look at them in the practice repository (`cat` prints a file):

```bash run
cd /workspace/04-branches/practice
cat .git/HEAD
cat .git/refs/heads/main
```

```text
ref: refs/heads/main
3983e1fec0c1335f4059b2367905a7605cbd1834
```

HEAD points at a branch, and the branch points at a commit. When you commit, Git moves the branch that HEAD points at.

Do not worry if you look for such a file in another repository, and it is not there. When Git tidies a repository, it
moves many labels together into one file, `.git/packed-refs`. And Git 3.0 will keep the labels of a new repository in a
format called reftable. A branch is still a name for one commit, and `git rev-parse main` prints that commit's hash in
every case.

**Habits that keep teams calm.** Keep branches short-lived (days, not months), so merges stay small. Name them for what
they do (`feature/monsoon`, `fix/kalsubai-season`). Merge main into a long branch now and then, so the final merge holds
no surprises. Many teams never commit straight to main at all: every change arrives through a reviewed branch
(chapter 10).
:::

:::step{type=recap}
You can now:

- explain that a branch is a label on a commit, and HEAD is where you are;
- make a branch and move onto it with `git switch -c`, and move between branches with `git switch`;
- merge a branch into the one you are on, and tell a fast-forward from a merge commit;
- read `git log --oneline --graph --all`, give it a short name with an alias, and delete a merged branch with
  `git branch -d`;
- name a commit by counting back (`HEAD~1`, `HEAD^2`), stand on an old commit, and keep a commit that you made there.

Next, chapter 5: what happens when two branches change the same line.

:::photo{src="/lesson-images/git/git-04-notes.webp" alt="Handwritten notes about branches: a branch = a label on a commit; git switch -c feature/x; merge INTO the branch you are on; fast-forward or merge commit; git branch -d when merged" ai="true"}
One page of notes for this chapter.
:::
:::

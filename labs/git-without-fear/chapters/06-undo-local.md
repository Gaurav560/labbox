:::step{type=story title="Two accidents before lunch"}
Welcome to Part 2: undo without fear. This is the part that turns nervous Git users into calm ones.

Asha has had a bad morning. First, she committed the README change together with `secrets.env`, a file holding the
maps service's API key. (An API key is a secret code: whoever has it can use the service in your name.) It is only on
her laptop so far, but if she pushes, the key will be in the history forever, visible to anyone with a copy. Second,
while editing, she accidentally deleted most of `trails.md`, and she has also made a good edit to `notes.md` that she
wants to keep.

Both mistakes are completely fixable, because neither has left her machine. The rule of this chapter: **while a
mistake is only on your machine, you may change history; once others have it, you add a new commit instead**
(chapter 7). Today you learn the first half: restoring files, unstaging, and rewriting your last commit.

:::mission
Take the secret out of the last commit without losing the README change, and throw away the accidental deletion
while keeping the good edit.
:::
:::

:::step{type=try title="Look at the damage first"}
Before undoing anything, look. Calm diagnosis is half of every rescue. Here is Asha's repository; looking changes
nothing:

```bash run
cd /workspace/06-undo-local/trails
git log --oneline
```

```text
d21492f (HEAD -> main) Add the maps settings
c38489a Add the README, trails and notes
```

What is in the last commit? `git show` without a hash shows the newest one, and `--stat` lists only the files:

```bash run
git show --stat
```

```text
commit d21492fac0b4ff3f5f92b7b9ed3ae97b595efd04 (HEAD -> main)
Author: Asha <asha@trails.example>
Date:   Fri Nov 13 10:00:00 2026 +0530

    Add the maps settings

 README.md   | 2 ++
 secrets.env | 1 +
 2 files changed, 3 insertions(+)
```

Two things: a good README change, and the secrets file. Now the working folder:

```bash run
git status --short
git diff --stat
```

```text
 M notes.md
 M trails.md
 notes.md  | 1 +
 trails.md | 7 -------
 2 files changed, 1 insertion(+), 7 deletions(-)
```

`trails.md` lost seven lines (the accident), and `notes.md` gained one (the good edit). Neither is staged or committed.
To see exactly which lines were lost, run `git diff trails.md` (and `q` if the pager opens). Now you know precisely what to
fix, and what to protect.
:::

:::step{type=concept title="Undo tools for work that is only yours"}
Each place a change can be (chapter 2) has its own undo:

| The change is | To undo it | Command |
|---|---|---|
| in the working folder only | throw the edit away, back to the last commit | `git restore FILE` |
| staged | unstage it, keep the edit | `git restore --staged FILE` |
| in the last commit | replace the last commit with a better one | `git commit --amend` |
| in the last few commits | take the commits back, keep their changes | `git reset --soft HEAD~1` |

`HEAD~1` means "the commit before the one I am on", and `HEAD~2` means two before (chapter 4).

One command on that list deserves a warning label: **`git restore FILE` throws your edits away. They were never
committed, so Git cannot bring them back.** Use it on exactly the files you mean, by name, and look with `git diff`
first. Never run it on a whole folder in a hurry.

`git commit --amend` does not edit a commit, because commits never change. It makes a **new** commit that takes the place
of the last one: everything the last commit had, plus whatever is staged now, with a new message if you give one. The old
commit is dropped from the branch. That is safe only if nobody else has the old commit yet.

:::diagram{name="git-undo-map"}
Each undo command works on one place: the working folder, the staging area, or the last commit.
:::

**Check yourself:** which command throws away an uncommitted edit to `trails.md` for good? (`git restore trails.md`.)
:::

:::step{type=example title="Worked example: amend, then reset"}
Make a small accident of your own in the practice repository, and repair it. Three files are waiting there: a new tip in
`tips.md`, a page with photo credits, and a private list of phone numbers.

```bash run
cd /workspace/06-undo-local/practice
git status --short
```

```text
 M tips.md
?? phone-numbers.txt
?? photo-credits.md
```

You are in a hurry, so you stage everything with `git add .`, and you mistype the message:

```bash run
git add .
git commit -m 'Add a tip abuot torches'
```

```text
[main b73da69] Add a tip abuot torches
 3 files changed, 5 insertions(+)
 create mode 100644 phone-numbers.txt
 create mode 100644 photo-credits.md
```

Two mistakes in one commit: "abuot", and the friends' phone numbers. Nobody else has this commit, so you may replace it.
First take the private file out of Git, but keep it on your disk. `git rm --cached` does exactly that ("cached" is an old
word for "staged"):

```bash run
git rm --cached phone-numbers.txt
git status --short
```

```text
rm 'phone-numbers.txt'
D  phone-numbers.txt
?? phone-numbers.txt
```

Two lines for one file. `D ` in the first column: the next commit will no longer have it. `??`: the file itself is still in
the folder, and Git does not know it any more. To make sure that the next `git add .` does not bring it back, write its
name into a file called `.gitignore`. Git leaves out every file that is named there (chapter 13 has the details):

```bash run
echo phone-numbers.txt > .gitignore
git add .gitignore
```

Now replace the last commit, with a correct message:

```bash run
git commit --amend -m 'Add a tip about torches, and photo credits'
git show --stat
```

```text
[main 04284b8] Add a tip about torches, and photo credits
 Date: Wed Dec 23 21:08:13 2026 +0000
 3 files changed, 3 insertions(+)
 create mode 100644 .gitignore
 create mode 100644 photo-credits.md
commit 04284b861cbe2e3ac9096251f8d3d6f6f38276f9 (HEAD -> main)
Author: Learner <learner@trails.example>
Date:   Wed Dec 23 21:08:13 2026 +0000

    Add a tip about torches, and photo credits

 .gitignore       | 1 +
 photo-credits.md | 1 +
 tips.md          | 1 +
 3 files changed, 3 insertions(+)
```

One commit, the right message, and no phone numbers in it. `git log --oneline` shows that `b73da69` is gone and `04284b8`
stands in its place: a new hash, because it is a new commit.

**Going further back.** Now take that commit back altogether, but keep its changes:

```bash run
git reset --soft HEAD~1
git status --short
```

```text
A  .gitignore
A  photo-credits.md
M  tips.md
```

The branch moved back one commit. The changes are still there, **staged**, ready to be committed in another way. Unstage
the tip, and then throw it away:

```bash run
git restore --staged tips.md
git restore tips.md
git status --short
```

```text
A  .gitignore
A  photo-credits.md
```

After the first command the new tip was "modified, not staged". After the second it was gone for good, from the file as
well. That is the difference one word makes: `--staged` keeps your edit, and without it the edit is thrown away.
:::

:::step{type=predict title="Guess first"}
:::question
Asha's last commit added `secrets.env`. She runs `git rm secrets.env` and makes a **new** commit, "Remove secrets". Is the
key safe now?
:::
- [x] No: the commit before it still has the file
- [ ] Yes: the file is gone from the folder and from the branch
- [ ] Yes: with a file, Git also deletes its older versions
:::explain
Every commit is a complete picture of the folder. Deleting a file in a later commit leaves it in the earlier one, for
everyone who gets that history. While the commit is not pushed, replace it with `--amend` instead. (A key that was ever
pushed must be treated as stolen: change the key itself.)
:::
:::

:::step{type=task task=undo_secret title="Your turn: take the secret out of the last commit"}
Back to Asha's repository, `/workspace/06-undo-local/trails`. Repair the last commit, so that:

- no commit on `main` ever had `secrets.env` in it;
- the README change of that commit is still there;
- the file `secrets.env` is still on disk, because the website needs it;
- a committed `.gitignore` keeps it from being added again.

You are done when `git show --stat` lists `.gitignore` and `README.md` and nothing else, `git log --oneline` still shows
two commits, and `ls` still shows `secrets.env`. Keeping the commit's message is fine: `--no-edit` instead of `-m '...'`
does that. (Git's answer will say `Author: Asha`. An amended commit keeps its first author.)

Leave `notes.md` and `trails.md` alone for now: they belong to the next task.

The usual slips:

- **`git rm` without `--cached`** deletes the file from your disk, too. Check says `secrets.env is gone from your folder`.
- **A new commit "Remove secrets"** instead of an amended one. Check shows both commits: the old one still holds the file.
- **Forgetting to stage `.gitignore`** before you amend. Then it is only in your folder. Stage it and amend again.
- **`git add .` before you amend.** The dot stages everything, so the half-deleted `trails.md` goes into the commit, too.
  Check notices, and gives you the two commands that take it out again.

To begin the chapter again, run `bash /lab/setup/06.sh`, then `cd /workspace/06-undo-local/trails`.

Press **Check**.
:::

:::step{type=task task=discard_changes title="Your turn: throw away the accident, keep the good edit"}
In the same repository, `trails.md` was half deleted by accident. Put it back exactly as it is in the last commit,
**without** touching `notes.md`, whose edit is good.

You are done when `git status --short` shows only ` M notes.md`, and `trails.md` has both trails again. If the file is
open in the editor, its tab shows the restored text after a few seconds.

The usual slip, and the one this chapter warns about: **`git restore .`** (the dot is "everything here"). It brings back
`trails.md`, and it also throws away the good line in `notes.md`, for good. That edit was never committed, so not even Git
can return it. Check notices. The way out is to begin the chapter again (`bash /lab/setup/06.sh`).

Press **Check**.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
What does `git reset --soft HEAD~1` do?
:::
- [ ] It deletes the last commit and its changes
- [x] It takes back the last commit and keeps its changes staged
- [ ] It unstages every file and keeps all commits
:::explain
`--soft` only moves the branch. `--mixed`, the default, also unstages. `--hard` also throws away the changes in your files,
so it is the one to be careful with.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
When is it safe to use `git commit --amend`?
:::
- [ ] Always, because it only changes the message
- [ ] Whenever the working folder is clean
- [x] When nobody else has the last commit yet
:::explain
Amending replaces a commit with a new one. If others already have the old one, their history and yours now disagree.
Shared mistakes are undone with `git revert` (chapter 7).
:::
:::

:::step{type=deep-dive title="Go deeper: reset in full, and the safety net"}
**The three resets.** `git reset --soft X` moves the branch to commit X and keeps everything staged. `--mixed` (what you
get if you name none) moves it and unstages, and leaves your files as they are. `--hard` moves it and makes your files
match X, **throwing away** uncommitted work. Only `--hard` can lose work that was never committed.

**The safety net for commits.** Commits that you took back with `reset` or replaced with `--amend` are not deleted at
once. `git reflog` lists every commit HEAD has been on, so you can get them back for about a month (chapter 7 does exactly
that). Uncommitted edits have no such net, which is why committing often is itself a safety habit.

So is Asha's key really gone? From her branch, yes, and a push sends only what a branch leads to. On her own disk, the old
commit stays in `.git` until Git tidies up.

**Leaked secrets in real life.** Was a key ever pushed to a shared server, even for a minute? Then treat it as stolen, and
do the important thing first: **revoke it**. That means: make the old key useless, and create a new one. A dead key in an
old commit harms nobody, so after that you usually need not rewrite the history at all. (This is GitHub's own advice, too.)

Some things cannot be revoked: the phone numbers of your friends, for example. Then the file must go out of **every**
commit, and `--amend` reaches only the last one. The tool for a whole history is `git filter-repo`, a separate program that
this lab does not have. On your own computer you install it first (on a Mac with `brew install git-filter-repo`; the page
newren/git-filter-repo on GitHub lists the other ways; you need version 2.47 or later). Then you use it in a fresh clone:

```bash
git clone https://github.com/YOUR-NAME/YOUR-REPOSITORY
cd YOUR-REPOSITORY
git filter-repo --sensitive-data-removal --invert-paths --path phone-numbers.txt
git push --force --mirror origin
```

`--path` names the file, and `--invert-paths` means "keep everything except this". From the first commit with the file on,
every commit gets a new hash. So the push must be forced, and everyone else must delete their copy and clone again.
Otherwise the file comes back with somebody's next push. You see why the best cure is prevention: a `.gitignore` for
secret files from day one (chapter 13).
:::

:::step{type=recap}
You can now:

- diagnose before you act, with `git log`, `git show --stat`, `git status` and `git diff`;
- throw away an uncommitted edit with `git restore file`, and unstage with `git restore --staged`;
- replace the last unpushed commit with `git commit --amend`, and step back commits with `git reset --soft`;
- remove a file from Git but keep it on disk with `git rm --cached`, and keep it out with `.gitignore`.

Next, chapter 7: undoing mistakes that others already have, and finding "lost" commits.

:::photo{src="/lesson-images/git/git-06-notes.webp" alt="Handwritten notes about undoing local work: git restore file: edit gone; git restore --staged: unstage; git commit --amend; git reset --soft HEAD~1; only if not pushed!" ai="true"}
One page of notes for this chapter.
:::
:::

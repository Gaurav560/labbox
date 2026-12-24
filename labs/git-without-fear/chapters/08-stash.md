:::step{type=story title="Drop everything, but don't lose it"}
Meera is halfway through the Lohagad section on her branch: two lines written, the rest still in her head. Then a
message from Asha: "The README on the live site spells it Sahyadry! Can you fix it right now?"

The fix belongs on main and takes one minute. But Meera's half-written work is sitting uncommitted in `trails.md`.
She does not want to commit broken work ("wip, do not look"), and she must not lose it. And if she just switches to
main, something sneaky happens, which you will see in a moment.

Git has a pocket for exactly this moment: the **stash**. You put your unfinished changes in it, your folder becomes
clean, you do the urgent thing, come back, and take them out again. In the second half of the chapter you tidy up, with
`git clean`: the command that deletes untracked files, and that needs care.

:::mission
Ship the urgent spelling fix on main without losing your unfinished work, then clear out the junk files and keep the
one that matters.
:::
:::

:::step{type=try title="What happens if you just switch"}
The practice repository of this chapter is in the same state as Meera's: you are on a branch, `feature/gear`, with half a
tip written.

```bash run
cd /workspace/08-stash/practice
git status
```

```text
On branch feature/gear
Changes not staged for commit:
  (use "git add <file>..." to update what will be committed)
  (use "git restore <file>..." to discard changes in working directory)
        modified:   tips.md

Untracked files:
  (use "git add <file>..." to include in what will be committed)
        export/
        old-map.tmp
        plans.md

no changes added to commit (use "git add" and/or "git commit -a")
```

Now switch to main, and look again:

```bash run
git switch main
git status --short
```

```text
M       tips.md
Switched to branch 'main'
 M tips.md
?? export/
?? old-map.tmp
?? plans.md
```

Git switched, and **carried the uncommitted change along** to main. It even says so: `M tips.md`. Uncommitted work belongs
to your folder, not to a branch. If you now made an urgent fix here and ran `git commit -a`, the half-written tip would go
into main with it.

Sometimes Git refuses to switch instead, with `Your local changes to the following files would be overwritten by checkout`.
That happens when the two branches have different versions of the file you changed. Either way, it is not what you want. Go
back to your branch before you try the right way:

```bash run
git switch feature/gear
```
:::

:::step{type=concept title="git stash: a pocket for unfinished work"}
`git stash` takes your uncommitted changes (to tracked files, staged or not), saves them in a special place, and makes those
files match the last commit again. `git stash pop` puts the changes back and removes them from the stash.

Put the half tip away:

```bash run
cd /workspace/08-stash/practice
git stash
git status --short
git stash list
```

```text
Saved working directory and index state WIP on feature/gear: 85fde51 Start a gear page
?? export/
?? old-map.tmp
?? plans.md
stash@{0}: WIP on feature/gear: 85fde51 Start a gear page
```

1. `git stash` answers with one line. "WIP" means work in progress, and "index" is Git's own name for the staging area.
2. `tips.md` is no longer on the list of changes: the file is as it was in the last commit. You can switch to any branch
   now, and nothing travels with you.
3. `git stash list` shows one entry, `stash@{0}`, with the branch and the commit it came from.

Later, back on your branch, take the work out again:

```bash run
git stash pop
```

```text
On branch feature/gear
Changes not staged for commit:
  (use "git add <file>..." to update what will be committed)
  (use "git restore <file>..." to discard changes in working directory)
        modified:   tips.md

Untracked files:
  (use "git add <file>..." to include in what will be committed)
        export/
        old-map.tmp
        plans.md

no changes added to commit (use "git add" and/or "git commit -a")
Dropped refs/stash@{0} (c3efd5f7b21b44f3371c8d3793a88129a7473db8)
```

The change is back in `tips.md`, exactly as it was. The last line says that the stash entry is gone, because you have its
content again. (One small thing: a change that was already **staged** when you stashed it comes back unstaged. If that
matters to you, `git stash pop --index` brings it back staged.)

The stash is a stack: several stashes pile up as `stash@{0}`, `stash@{1}` and so on, newest first. `git stash list` shows
them all, and `git stash show -p` shows the lines inside the newest one.

:::diagram{name="git-stash"}
stash moves your changes into a pocket and cleans the folder; pop puts them back.
:::

A plain `git stash` does **not** take untracked files. You saw it: the three `??` lines stayed. That is often fine, because
untracked files belong to no branch and disturb nobody. If you want them in the stash too, add `-u` ("untracked").
:::

:::step{type=predict title="Guess first"}
:::question
You stash, switch to main, commit a fix, switch back, and forget to pop. Where is your unfinished work?
:::
- [x] Still in the stash, waiting for `git stash pop`
- [ ] Lost, because you switched branches in between
- [ ] In the fix: it was committed on main together with it
:::explain
The stash keeps it until you pop it or drop it, on whatever branch you are. A forgotten stash is a common surprise, so make
`git stash list` part of your routine when you come back to a branch.
:::
:::

:::step{type=task task=stash_work title="Your turn: the urgent fix"}
Now Meera's repository:

```bash run
cd /workspace/08-stash/trails
git status --short --branch
```

```text
## feature/lohagad
 M trails.md
?? draft.tmp
?? ideas.md
?? preview/
```

(`--branch` adds the first line: the branch you are on.) The Lohagad section is half written, and the live site needs its fix
now. On `main`, the word `Sahyadry` in `README.md` must become `Sahyadri`, in a commit of its own. Nothing about Lohagad may
be in it. Then go on with the Lohagad section where you left it.

(Back on `feature/lohagad`, the README says `Sahyadry` again. Your fix is not lost: it is on main, and the branch gets it
as soon as you merge main into it, as in chapter 4. For this task you can leave that for later.)

You are done when:

- `git log --oneline -1 main` shows your fix;
- you are on `feature/lohagad` again, and `git diff` shows the two Lohagad lines;
- `git stash list` prints nothing.

The usual slips:

- **Skipping the stash.** The Lohagad lines travel to main with you, and `git commit -am` takes them too. Check says `The
  half-written Lohagad section ended up on main`.
- **Correcting the README on the wrong branch.** Run `git status` before you commit: its first line must say `On branch main`.

To begin the chapter again, run `bash /lab/setup/08.sh`, then `cd /workspace/08-stash/trails`.

Press **Check**.
:::

:::step{type=concept title="git clean: deleting untracked files, carefully"}
Untracked files pile up: previews, temporary files, experiments. `git clean` deletes them. It is one of the few Git commands
that destroy work **with no way back**: these files were never committed, so neither the reflog nor anything else remembers
them. That is why it refuses to run unless you say `-f` (force). And it has a dry run, `-n`, that only **shows** what it would
delete.

The practice repository has some leftovers: an old export of the site, and a temporary map. Do the dry run, first without and
then with `-d` ("directories", which means folders):

```bash run
cd /workspace/08-stash/practice
git clean -n
```

```text
Would remove old-map.tmp
Would remove plans.md
```

```bash run
git clean -n -d
```

```text
Would remove export/
Would remove old-map.tmp
Would remove plans.md
```

Without `-d`, Git leaves untracked folders alone. And look at the last line: `plans.md` is on the list. It is a real page with
your plans, which you have not committed yet. To Git it is just another untracked file. A careless `git clean -f -d` would
delete it along with the junk.

So name what you want to delete:

```bash run
git clean -f -d export old-map.tmp
git status --short
```

```text
Removing export/
Removing old-map.tmp
 M tips.md
?? plans.md
```

The junk is gone, and `plans.md` is still there. If the list is long, `git clean -i -d` (interactive) is handy. It shows the
list and a small menu. Choose `4: ask each`, and Git asks you about one file after the other. (Not `1: clean`: that deletes
the whole list at once.)

The habit: **always run `git clean -n -d` first, and read the list.**
:::

:::step{type=task task=clean_untracked title="Your turn: remove the junk, keep the idea"}
In Meera's repository, `/workspace/08-stash/trails`, delete the untracked junk: the folder `preview` and the file `draft.tmp`.
**Keep** `ideas.md`: it holds her ideas for new pages, and it is not committed yet.

Look before you delete.

You are done when `ls` shows `README.md`, `ideas.md` and `trails.md`, and nothing else.

The usual slip: **forcing the clean without naming anything.** Then all three untracked things go, and Meera's ideas are gone
for good. Check says `ideas.md was deleted too`. The only way out is to begin the chapter again (`bash /lab/setup/08.sh`), and
that takes your fix from the task before with it.

Press **Check**.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Which of these can `git reflog` help you recover?
:::
- [ ] A new file that `git clean -f` deleted
- [ ] An edit that you threw away with `git restore`
- [x] A commit that `git reset --hard` took away
:::explain
The reflog remembers commits. Untracked files and uncommitted edits were never in a commit, so once they are deleted, they
are gone. That is why `clean` and `restore` deserve care, and why committing often is a safety habit.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
You changed a tracked file **and** made a new file. Both should go into the stash. What do you run?
:::
- [ ] `git stash`
- [x] `git stash -u`
- [ ] `git stash list`
:::explain
Plain `git stash` leaves untracked files in the folder. `-u` ("include untracked") takes them too.
:::
:::

:::step{type=deep-dive title="Go deeper: named stashes, and a better way to multitask"}
**Name your stashes.** `git stash push -m "half of Lohagad"` gives the entry a message, which helps when there are several.
`git stash apply stash@{1}` puts one back without dropping it; `git stash drop stash@{1}` deletes one.

**A stash can conflict.** If the branch changed the same lines while your work was in the stash, `pop` stops with a conflict,
as a merge does (chapter 5). The top part, `<<<<<<< Updated upstream`, is what the branch has now; the bottom part, above
`>>>>>>> Stashed changes`, is your work. Git says `The stash entry is kept in case you need it again.` So resolve the file,
`git add` it, and then drop the entry yourself with `git stash drop`.

**Worktrees: two branches in two folders.** Suppose the urgent work on main takes the whole afternoon. Then you do not want
to put your own work away at all. `git worktree add` checks a second branch out into a second folder, and both folders
share one repository. Try it from the practice folder:

```bash run
cd /workspace/08-stash/practice
git worktree add ../practice-main main
git worktree list
```

```text
Preparing worktree (checking out 'main')
HEAD is now at 2c7692a Add the README and tips
/workspace/08-stash/practice      85fde51 [feature/gear]
/workspace/08-stash/practice-main 2c7692a [main]
```

Two folders, each on a branch of its own. Do the urgent work in the new one:

```bash run
cd ../practice-main
echo '- Carry water.' >> tips.md
git commit -am 'Say to carry water'
```

```text
[main a6e4c7f] Say to carry water
 1 file changed, 1 insertion(+)
```

And go back to your own folder:

```bash run
cd ../practice
git status --short
git log --oneline -1 main
```

```text
 M tips.md
?? plans.md
a6e4c7f (main) Say to carry water
```

Your half tip was never touched, and the commit on main is there as well, because it is the same repository. The one rule:
a branch can be checked out in only one folder at a time. (`git switch main` would answer here that main `is already used by
worktree at '/workspace/08-stash/practice-main'`.) When you are finished, take the second folder away. The branch and its
commits stay:

```bash run
git worktree remove ../practice-main
git worktree list
```

```text
/workspace/08-stash/practice 85fde51 [feature/gear]
```

**Or just commit.** Many experienced engineers simply commit unfinished work as "wip" on their own branch, and tidy it into
proper commits before they share it (chapter 11 shows how). A commit is safer than a stash: it has its place in the history
of your branch, so you cannot forget it, and the reflog remembers it.
:::

:::step{type=recap}
You can now:

- explain why switching branches carries uncommitted changes with you;
- put unfinished work aside with `git stash`, see it with `git stash list`, and bring it back with `git stash pop`;
- preview with `git clean -n -d`, and delete only the untracked files you mean;
- tell what the reflog can and cannot recover;
- if you went deeper: have two branches open in two folders with `git worktree`.

That completes Part 2. Next, Part 3 starts with chapter 9: working with a server, push and pull.

:::photo{src="/lesson-images/git/git-08-notes.webp" alt="Handwritten notes about stash and clean: git stash: put work aside; git stash pop: bring it back; git stash -u for new files; git clean -n first!; clean cannot be undone" ai="true"}
One page of notes for this chapter.
:::
:::

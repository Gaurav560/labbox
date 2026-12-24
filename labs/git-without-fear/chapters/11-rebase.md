:::step{type=story title="wip, wip again, done"}
Meera finished the Sinhagad trail on her branch. Her commits tell the story of her afternoon: "wip", "wip again",
"done Sinhagad". Meanwhile two commits landed on main. If she merges now, main's history gains three meaningless
messages and a merge commit, for what is really one small idea: "Add Sinhagad".

Many teams want history that reads like a clean list of ideas, not a diary of someone's afternoon. Git's tool for
that is **rebase**: it takes your commits and **replays** them on top of another commit, so your branch starts from
the latest main, and it can combine or reword commits on the way.

Rebase is powerful, and it comes with one rule you must never break, because it **rewrites** commits. This chapter
teaches both: how to make history clean, and when you must not.

:::mission
Move Meera's branch onto the latest main, and turn her three commits into one clear commit.
:::
:::

:::step{type=concept title="Rebase: replay your commits somewhere else"}
Here is Meera's repository. Her branch started from the first commit, and main has moved on twice since:

```bash run
cd /workspace/11-rebase/trails
git log --oneline --graph --all
```

```text
* 181b8a1 (main) Say where the Sahyadri are
* 5afa288 Add trekking tips
| * 42a80bb (HEAD -> feature/sinhagad) done Sinhagad
| * d9bacb6 wip again
| * 166e142 wip
|/
* dd0d29b Add the README and two trails
```

There are two ways to bring these lines together:

- **Merge** (chapter 4) keeps both lines exactly as they happened, and joins them with a merge commit.
- **Rebase** takes the branch's commits, sets them aside, moves the branch to the tip of main, and **replays** each commit on
  top, one by one, as **new** commits. The result looks as if Meera had started her work after main's two commits. History
  becomes one straight line.

The commits after a rebase have the same changes, messages and authors, but **new hashes**: they have new parents, so they are
different commits. The old ones are left behind (and remembered by the reflog, chapter 7).

:::diagram{name="git-rebase"}
Rebase replays the branch's commits, as new commits, on top of the latest main: one straight line.
:::

That leads to **the golden rule of rebase: never rebase commits that others already have.** On your own unpushed branch, rebase
freely. On shared commits, it causes the same trouble as any rewrite of shared history (chapter 7).

**Check yourself:** after a rebase, are the replayed commits the same commits as before? (No: same changes, new hashes, because
their parent changed.)
:::

:::step{type=example title="Worked example: rebase, then squash"}
The practice repository has a smaller branch of Meera's, `feature/torna`, with two commits. You are on that branch already. Name
two branches after `--graph`, and Git draws just these two:

```bash run
cd /workspace/11-rebase/practice
git log --oneline --graph main feature/torna
```

```text
* 181b8a1 (main) Say where the Sahyadri are
* 5afa288 Add trekking tips
| * c2a2922 (HEAD -> feature/torna) fix
| * f300144 Add Torna heading
|/
* dd0d29b Add the README and two trails
```

You always run a rebase on the branch that should **move**, and you name the place where it should go:

```bash run
git rebase main
git log --oneline --graph main feature/torna
```

```text
Successfully rebased and updated refs/heads/feature/torna.
* 78c965b (HEAD -> feature/torna) fix
* a35ab16 Add Torna heading
* 181b8a1 (main) Say where the Sahyadri are
* 5afa288 Add trekking tips
* dd0d29b Add the README and two trails
```

One straight line. The two commits now sit on top of main, with new hashes: `f300144` became `a35ab16`. (Your two will be other
ones, because a replayed commit also stores the moment of the rebase.)

Now the messages. "fix" means nothing to a reader, and the two commits are one idea. **Squashing** combines commits into one. The
simplest way: move the branch back to main with `reset --soft` (chapter 6), which keeps all the changes staged, and commit them once:

```bash run
git reset --soft main
git status --short
git commit --author='Meera <meera@trails.example>' -m 'Add Torna'
git log --oneline --graph main feature/torna
```

```text
M  trails.md
[feature/torna 76fbc25] Add Torna
 Author: Meera <meera@trails.example>
 1 file changed, 4 insertions(+)
* 76fbc25 (HEAD -> feature/torna) Add Torna
* 181b8a1 (main) Say where the Sahyadri are
* 5afa288 Add trekking tips
* dd0d29b Add the README and two trails
```

1. The only staged change is `trails.md`: exactly what the two commits did together.
2. A new commit gets the name of the person who makes it. Without `--author`, this one would say `Learner`, and Meera's name would
   disappear from her own work. For your own commits you do not need it.
3. One commit, one idea, one clear message, on top of the latest main. If you merge it into main now, that is a fast-forward, and
   no merge commit is needed.

The order matters here: first the rebase, then `reset --soft main`. The next pages show what happens the other way round.
:::

:::step{type=predict title="Guess first"}
:::question
You pushed your branch last week. Today you rebased it. What happens when you run a plain `git push` now?
:::
- [ ] The server takes the new commits and forgets the old ones
- [x] The server refuses, because the branches have diverged
- [ ] The server merges the old commits and the new ones
:::explain
Rebased commits are new commits. The server's branch still has the old ones, which your branch no longer contains. If the branch is
yours alone, you may replace it with `git push --force-with-lease`. On a shared branch, do not rebase.
:::
:::

:::step{type=task task=rebase_branch title="Your turn: Sinhagad on top of the latest main"}
Back to Meera's Sinhagad branch:

```bash run
cd /workspace/11-rebase/trails
git status
```

`feature/sinhagad` still starts from the old main. Put it on top of the latest `main`. Keep her three commits as they are for now;
the next task combines them.

You are done when `git log --oneline --graph --all` draws one straight line: `done Sinhagad`, `wip again` and `wip` at the top, with
new hashes, and under them `181b8a1 (main)`.

The usual slips:

- **Merging main into the branch instead.** That works too, but it leaves a merge commit in the branch, and the graph is not one line.
  Do the rebase now: it replays the three commits and leaves the merge out.
- **Running the rebase while you are on main.** Then main moves, not the branch. Check tells you how to put main back.

To begin the chapter again, run `bash /lab/setup/11.sh`, then `cd /workspace/11-rebase/trails`.

Press **Check**.
:::

:::step{type=concept title="Interactive rebase: edit history like a list"}
There is a second way to squash, and it can do much more. `git rebase -i main` (interactive) does not replay at once. First it opens
a **todo list** of your commits in the editor, and you say what to do with each.

Try it on another branch of the practice repository, `feature/tikona`. It has three commits for one idea:

```bash run
cd /workspace/11-rebase/practice
git switch feature/tikona
git log --oneline main..feature/tikona
```

```text
Switched to branch 'feature/tikona'
6063f99 (HEAD -> feature/tikona) more tikona
105095c oops, 4.5
228858b Add Tikona
```

```bash run
git rebase -i main
```

The editor nano opens with this list (these are the first lines):

```text
pick 228858b # Add Tikona
pick 105095c # oops, 4.5
pick 6063f99 # more tikona

# Rebase 181b8a1..6063f99 onto 181b8a1 (3 commands)
#
# Commands:
# p, pick <commit> = use commit
# r, reword <commit> = use commit, but edit the commit message
# e, edit <commit> = use commit, but stop for amending
# s, squash <commit> = use commit, but meld into previous commit
# f, fixup [-C | -c] <commit> = like "squash" but keep only the previous
#                    commit's log message, unless -C is used, in which case
#                    keep only this commit's message; -c is same as -C but
#                    opens the editor
```

Each line is a commit, **oldest first**. You change the word at the start of a line:

- `pick` keeps the commit as it is.
- `reword` keeps it, but lets you change its message.
- `squash` melds it into the commit above it, and lets you write one message for both.
- `fixup` melds it into the commit above it, and keeps only the message of the one above.
- If you delete a line, that commit is dropped.

Here the first message is fine, and the other two are noise. So change `pick` to `fixup` on the second and the third line: go there with
the arrow keys, delete the word, type the new one. The list should begin like this:

```text
pick 228858b # Add Tikona
fixup 105095c # oops, 4.5
fixup 6063f99 # more tikona
```

Save with **Ctrl+O** and **Enter**, and leave with **Ctrl+X**. Git replays the list, and ends with `Successfully rebased and updated
refs/heads/feature/tikona.` Now `git log --format='%h %an: %s' main..feature/tikona` shows one commit:

```text
f071a0d Meera: Add Tikona
```

Two things are better than with `reset --soft`. The author is still Meera. And the branch did not have to sit on main before: this
rebase moved it there and squashed it in one go.

With `squash` instead of `fixup`, nano opens a second time, with all the old messages in one text. Delete the lines you do not want, and
write the message you want as the first line. That is the way to go when none of the old messages is good.

If you get lost on the way, `git rebase --abort` puts everything back as it was before.
:::

:::step{type=task task=squash_commits title="Your turn: three wip commits become one"}
In `/workspace/11-rebase/trails`, turn Meera's three commits on `feature/sinhagad` into **one** commit. `wip`, `wip again` and `done
Sinhagad` say nothing to a reader, so give it a clear message of your own that says what it adds.

You have seen two ways. Choose one. (It is Meera's work: which way keeps her name without extra typing?)

You are done when `git log --oneline main..feature/sinhagad` shows exactly one commit, and `tail -n 5 trails.md` still shows the whole
Sinhagad section: distance, difficulty and best season.

The usual slips:

- **Saving the combined message as it is.** Then the commit is called `wip`, because that is the first line. `git commit --amend` opens
  the message again.
- **`reset --soft main` before the rebase**, and this one is dangerous. The branch then still starts from the old main, so the staging
  area holds the branch's old files. `git status --short` shows it:

```text
M  README.md
D  tips.md
M  trails.md
```

  The one commit would quietly delete main's tips page and undo its README change. Check spots it (`feature/sinhagad undoes work from
  main`). Begin the chapter again (`bash /lab/setup/11.sh`), and this time rebase first, then squash.

Press **Check**.
:::

:::step{type=example title="Worked example: a conflict in a rebase, and a safe forced push"}
When you rebase a branch at work, two things can happen that look worse than they are: a commit can conflict, and afterwards
the server can refuse your push. See both once, from start to finish.

The folder `conflict` has a small repository with a branch of Meera's, `fix/readme`. Nobody else works on it, and it is on the
server already, for a review. Meanwhile main has changed **the same sentence**. Play Meera:

```bash run
cd /workspace/11-rebase/conflict
git log --oneline --graph --all
```

```text
* 181b8a1 (origin/main, main) Say where the Sahyadri are
* 5afa288 Add trekking tips
| * 2b3fe69 (HEAD -> fix/readme, origin/fix/readme) Say who writes Trails
|/
* dd0d29b Add the README and two trails
```

Bring the branch onto the latest main:

```bash run
git rebase main
```

```text
Auto-merging README.md
CONFLICT (content): Merge conflict in README.md
error: could not apply 2b3fe69... Say who writes Trails
hint: Resolve all conflicts manually, mark them as resolved with
hint: "git add/rm <conflicted_files>", then run "git rebase --continue".
hint: You can instead skip this commit: run "git rebase --skip".
hint: To abort and get back to the state before "git rebase", run "git rebase --abort".
hint: Disable this message with "git config set --global advice.mergeConflict false"
Could not apply 2b3fe69... # Say who writes Trails
```

The rebase is **paused**, as a merge is (chapter 5). A rebase replays commit after commit, so it stops at the one that does not
fit, and the message names it. Look at the file:

```bash run
cat README.md
```

```text
# Trails

<<<<<<< HEAD
Treks in the Sahyadri hills of Maharashtra near Pune and Mumbai, written by people who walked them.
=======
Treks in the Sahyadri hills near Pune and Mumbai, written by three friends.
>>>>>>> 2b3fe69 (Say who writes Trails)
```

Here is the trap: **the sides are swapped.** In a merge on your branch, the top part (`HEAD`) is your work. In a rebase, the top part is
**main**, and the bottom part is **your commit**. The reason: Git first goes to main, and then puts your commits on top, one by one. So
`HEAD` is main, and what comes in is yours. If you keep "the top one, that is mine", you throw your own work away.

Both changes are good here, so write a sentence that has both. Edit the file, or use this command, which replaces everything from the
first marker to the last. Then stage the file, and go on:

```bash run
sed -i '/^<<<<<<</,/^>>>>>>>/c Treks in the Sahyadri hills of Maharashtra near Pune and Mumbai, written by three friends.' README.md
git add README.md
git rebase --continue
```

`git rebase --continue` opens nano with the commit's message: keep it, and leave with **Ctrl+X**. (There is no `git commit` here:
the rebase makes the commit.) The last line is `Successfully rebased and updated refs/heads/fix/readme.` If the next commit
conflicts, too, it stops again, and you do the same again. Two other ways out: `git rebase --skip` leaves this commit out, and
`git rebase --abort` puts the branch back as it was.

**Now the server.** It still has the old version of the branch. Ask:

```bash run
git status
git push
```

```text
On branch fix/readme
Your branch and 'origin/fix/readme' have diverged,
and have 3 and 1 different commits each, respectively.
  (use "git pull" if you want to integrate the remote branch with yours)

nothing to commit, working tree clean
To ../server/conflict.git
 ! [rejected]        fix/readme -> fix/readme (non-fast-forward)
error: failed to push some refs to '../server/conflict.git'
hint: Updates were rejected because the tip of your current branch is behind
hint: its remote counterpart. If you want to integrate the remote changes,
hint: use 'git pull' before pushing again.
hint: See the 'Note about fast-forwards' in 'git push --help' for details.
```

"3 and 1": your branch has three commits that the server's copy has not (the two from main, and Meera's commit in its new
form). The server has one that you do not have any more, her commit in its old form.

Git suggests a pull, as in chapter 9. **After a rebase, that is the wrong advice.** A pull would merge the old form of the commit with the
new one, and both would stay in the history. You have rewritten your own branch on purpose, and the server should take the
new form in place of the old one. That is a forced push, and there is a careful kind of it:

```bash run
git push --force-with-lease
git status
```

```text
To ../server/conflict.git
 + 2b3fe69...f91cee4 fix/readme -> fix/readme (forced update)
On branch fix/readme
Your branch is up to date with 'origin/fix/readme'.

nothing to commit, working tree clean
```

The `+` and `forced update` say that the server's branch was **replaced**. Before it does that, `--force-with-lease` looks: is the
server's branch still where you saw it last? If somebody has pushed to it in the meantime, the push is refused, and nobody's
work is lost. The plain `--force` does not look. It throws away whatever is there. So the rules are short:

1. Force only a branch that is yours alone, never main.
2. Use `--force-with-lease`, not `--force`.
:::

:::step{type=try title="Take one commit from another branch: cherry-pick"}
Meera has one more branch in the practice repository, `feature/maps`. Look at what is on it, from main:

```bash run
cd /workspace/11-rebase/practice
git switch main
git log --oneline main..feature/maps
```

```text
Switched to branch 'main'
bb9dc5e (feature/maps) Correct Rajmachi's season
a91c7d5 Start a page for maps
```

The page for maps is far from finished. But the commit after it corrects a mistake that readers see on the website **now**:
Rajmachi is good until October, not only until September. A merge would bring both commits. You want only the second one, and
`git cherry-pick` does that: it takes one commit, and makes it again on the branch you are on.

```bash run
git cherry-pick bb9dc5e
git log --oneline --graph main feature/maps
```

```text
[main 48e9946] Correct Rajmachi's season
 Author: Meera <meera@trails.example>
 Date: Thu Nov 19 10:10:00 2026 +0530
 1 file changed, 1 insertion(+), 1 deletion(-)
* 48e9946 (HEAD -> main) Correct Rajmachi's season
* 181b8a1 Say where the Sahyadri are
* 5afa288 Add trekking tips
| * bb9dc5e (feature/maps) Correct Rajmachi's season
| * a91c7d5 Start a page for maps
|/
* dd0d29b Add the README and two trails
```

1. The new commit has the same change, the same message and the same author. Its hash is a new one, because its parent is
   another one. You know this from the rebase: a cherry-pick is a rebase of one single commit.
2. Her branch has not changed. The original, `bb9dc5e`, is still on it.
3. The unfinished page stayed out. Look:

```bash run
ls
```

```text
README.md  tips.md  trails.md
```

If the change does not fit on your branch, the cherry-pick stops with a conflict. You resolve it as in chapter 5, `git add` the
file, and run `git cherry-pick --continue`. And `git cherry-pick --abort` takes you back to before.

**When is it the right tool?** When one change is needed in two places. The classic case: you repair a mistake on main, and
version 1.2, which customers are using, needs the same repair on its own branch. Then add `-x`: it writes the line `(cherry
picked from commit ...)` under the message, so that a reader finds the original. (Do that only if the original is on a branch
that others have. Otherwise its hash tells them nothing.) If you want **all** the work of a branch, merge it.

**Check yourself:** next week the page is finished, and you merge `feature/maps` into main. Will the line about the season
conflict? (No: both sides have the same text there, so there is nothing to decide.)
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Which branch is safe to rebase?
:::
- [x] A feature branch that only you have
- [ ] `main`, after you have pushed it
- [ ] A branch that two teammates are working on
:::explain
The golden rule: rebase only commits that are yours alone. Shared history gets merges and reverts.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
In the todo list of an interactive rebase, what does changing `pick` to `fixup` do?
:::
- [ ] It deletes the commit and everything that it changed
- [ ] It stops at the commit, so that you can edit its files
- [x] It melds the commit into the one above it
:::explain
`fixup` is like `squash`, without asking for a message: the message of the commit above stays. It is perfect for "fix typo" commits that
belong to the one before.
:::
:::

:::step{type=deep-dive title="Go deeper: merge or rebase, and corrections that find their place"}
**Which should a team use?** Merging keeps the true history, with every branch and merge visible. It never rewrites anything, so it is
always safe. Rebasing gives a clean, straight history that is easier to read and to search with `git bisect`, at the cost of rewriting
your own commits. A common compromise: rebase your own branch onto main while you work (and squash wip commits), then merge it into main
through a pull request.

**Autosquash.** Commit a small correction with `git commit --fixup=HASH`, where HASH is the commit it belongs to. Later, `git rebase
--autosquash main` melds each correction into its commit by itself. Reviewers love it.

**Pull with a rebase.** Now you know what `git pull --rebase` did in chapter 9: it replayed your unpushed commit on top of what it had
just fetched. That keeps the golden rule, because your own commit was not on the server yet. And it avoids the commits called "Merge
branch 'main' of ...".

**A rebase that went wrong.** The branch as it was before the rebase is still in the reflog (chapter 7). `git reflog
feature/sinhagad` lists where that branch has been. While you are on the branch, `git reset --hard feature/sinhagad@{1}` puts it back
to where it was one move ago.
:::

:::step{type=recap}
You can now:

- explain rebase: your commits replayed as new commits on top of another branch;
- follow the golden rule: never rebase commits that others already have;
- rebase a branch onto main, and squash several commits into one with `reset --soft` or `rebase -i`;
- read an interactive rebase todo list: pick, reword, squash, fixup, drop;
- resolve a conflict in a rebase, where the top part is main and the bottom part is your commit;
- push your own rebased branch with `git push --force-with-lease`, and say why not with `--force`;
- take one commit from another branch with `git cherry-pick`.

Next, chapter 12: what is really inside `.git`.

:::photo{src="/lesson-images/git/git-11-notes.webp" alt="Handwritten notes about rebase: replay commits on the new main; new commits, new hashes; never rebase shared commits!; git rebase -i: squash, reword; git reset --soft main + commit" ai="true"}
One page of notes for this chapter.
:::
:::

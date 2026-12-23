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

:::step{type=deep-dive title="Go deeper: merge or rebase, and conflicts during a rebase"}
**Which should a team use?** Merging keeps the true history, with every branch and merge visible. It never rewrites anything, so it is
always safe. Rebasing gives a clean, straight history that is easier to read and to search with `git bisect`, at the cost of rewriting
your own commits. A common compromise: rebase your own branch onto main while you work (and squash wip commits), then merge it into main
through a pull request.

**Conflicts while rebasing.** Each replayed commit can conflict, like a small merge. But there is a trap. See it once: the folder
`conflict` has a repository where main and the branch `fix/readme` changed the same sentence.

```bash run
cd /workspace/11-rebase/conflict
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
first marker to the last:

```bash run
sed -i '/^<<<<<<</,/^>>>>>>>/c Treks in the Sahyadri hills of Maharashtra near Pune and Mumbai, written by three friends.' README.md
git add README.md
git rebase --continue
```

`git rebase --continue` goes on with the replay. It opens nano with the commit's message: keep it, and leave with **Ctrl+X**. The last line
is again `Successfully rebased and updated refs/heads/fix/readme.` Two other ways out, as the hints say: `git rebase --skip` leaves this
commit out, and `git rebase --abort` puts the branch back as it was.

**Autosquash.** Commit a small correction with `git commit --fixup=HASH`, where HASH is the commit it belongs to. Later, `git rebase
--autosquash main` melds each correction into its commit by itself. Reviewers love it.

**Pull with a rebase.** `git pull --rebase` replays your unpushed commits on top of what you just fetched, instead of making a merge
commit. It avoids the "Merge branch 'main' of ..." commits that you saw in chapter 9.
:::

:::step{type=recap}
You can now:

- explain rebase: your commits replayed as new commits on top of another branch;
- follow the golden rule: never rebase commits that others already have;
- rebase a branch onto main, and squash several commits into one with `reset --soft` or `rebase -i`;
- read an interactive rebase todo list: pick, reword, squash, fixup, drop;
- resolve a conflict in a rebase, where the top part is main and the bottom part is your commit.

Next, chapter 12: what is really inside `.git`.

:::photo{src="/lesson-images/git/git-11-notes.webp" alt="Handwritten notes about rebase: replay commits on the new main; new commits, new hashes; never rebase shared commits!; git rebase -i: squash, reword; git reset --soft main + commit" ai="true"}
One page of notes for this chapter.
:::
:::

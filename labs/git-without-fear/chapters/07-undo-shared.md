:::step{type=story title="A mistake everyone already has"}
Yesterday Ravi committed "Make Kalsubai easy" and pushed it to the server. Kalsubai is the highest peak in
Maharashtra, and the climb is hard; a beginner who trusts the site could get into real trouble. And by now Asha and
Meera have pulled the server's history: the bad commit is on three machines.

Chapter 6's tools rewrite history. Here they would be a disaster. Suppose Ravi amended the pushed commit, or reset it
away, and forced the server to accept that. Everyone else's history would no longer match the server's. Their next pull
would end in an error or a confusing merge, or their next push would quietly bring the bad commit back. Shared history
is like a published newspaper: you do not secretly reprint yesterday's edition; you print a **correction**.

Git's correction is `git revert`: a **new** commit that does the opposite of an old one. And this chapter has a
second gift: the **reflog**, Git's private diary, which can bring back commits you thought you had destroyed.

:::mission
Undo the pushed Kalsubai mistake with a new commit and push it, then rescue a commit that a hard reset threw away.
:::
:::

:::step{type=concept title="Rewrite or add? The one rule"}
How do you know whether a commit is shared? Compare your branch with what the server has. The practice repository of this
chapter has a server, too, and so has `trails`. (Here a server is just another folder on this machine, `server`; chapter 9
explains servers fully.)

```bash run
cd /workspace/07-undo-shared/practice
git log --oneline
```

```text
4c1184b (HEAD -> main, origin/main) Add trekking tips
bd200d6 Make Kalsubai easy
0c20db6 Add the README and two trails
```

There is a new label: `origin/main`. It marks how far the server's main has come. Every commit at or below that label is
on the server, so all three are shared. `git status` says the same in words: `Your branch is up to date with
'origin/main'.`

So the rule applies:

| The commit is | Undo it with | Because |
|---|---|---|
| only on your machine | `--amend`, `reset` (chapter 6) | nobody else has it, so rewriting harms nobody |
| pushed, shared | `git revert` | it adds a commit; everyone's history stays the same, plus the fix |

`git revert X` looks at what commit X changed, makes the **opposite** change, and commits it with the message
`Revert "..."` and a line that says which commit it undoes. History stays honest: the mistake, then its correction, both
visible, with reasons.

**Check yourself:** a commit you made ten minutes ago, not pushed, has a wrong message. Amend or revert? (Amend: it is
only yours.)
:::

:::step{type=example title="Worked example: reverting a pushed commit"}
In the practice repository, the team decides to take the tips page back out. The commit that added it is
`4c1184b Add trekking tips`, and it is already on the server. So it gets a revert:

```bash run
cd /workspace/07-undo-shared/practice
git revert --no-edit 4c1184b
```

```text
[main d9ed539] Revert "Add trekking tips"
 Date: Wed Dec 23 21:09:36 2026 +0000
 1 file changed, 1 deletion(-)
 delete mode 100644 tips.md
```

```bash run
git log --oneline
```

```text
d9ed539 (HEAD -> main) Revert "Add trekking tips"
4c1184b (origin/main) Add trekking tips
bd200d6 Make Kalsubai easy
0c20db6 Add the README and two trails
```

1. `git revert` takes the hash of the commit to undo. `--no-edit` keeps the message that Git suggests. (Without it, Git
   opens nano, where you can add the reason: save with **Ctrl+O** and **Enter**, leave with **Ctrl+X**.)
2. The old commit is still there, unchanged. A new commit on top undoes it: `tips.md`, which it added, is deleted.
3. `origin/main` stayed behind. The server does not know about your correction yet.

A revert is an ordinary new commit, so you share it the ordinary way:

```bash run
git push
```

Git first prints some lines about counting and compressing. The last two are the ones that matter:

```text
To ../server/practice.git
   4c1184b..d9ed539  main -> main
```

The first line says where it went: `../server/practice.git`, the folder that plays the server. The second says that the
server's main moved from `4c1184b` to your new commit. Everyone who pulls now gets the correction on top of what they
already have. No surprises, no tangles.
:::

:::step{type=predict title="Guess first"}
:::question
You revert a commit that changed one line in `trails.md`. Later commits changed other lines of the same file. What does
the revert undo?
:::
- [ ] The whole file goes back to how it was before that commit
- [ ] That commit and every commit that came after it
- [x] Only that commit's change; the later changes stay
:::explain
A revert undoes exactly one commit's change, as a new change on top of today's files. Everything else stays. (If a later
commit changed the very same lines, the revert can stop with a conflict, and you resolve it as in chapter 5.)
:::
:::

:::step{type=task task=revert_bad title="Your turn: undo the Kalsubai mistake"}
Now the real mistake, in the Trails repository:

```bash run
cd /workspace/07-undo-shared/trails
git status
```

Ravi's commit **"Make Kalsubai easy"** is on the server, so undo it the shared-history way: with a new commit that says
what it corrects. Keep the message that Git suggests. Then make sure that everyone gets the correction.

You are done when:

- Kalsubai is `- Difficulty: hard` again. This command shows the Kalsubai line and the 3 lines after it (`-A 3`, "3
  after"):

```bash run
grep -A 3 Kalsubai trails.md
```

- `git log --oneline` shows all the old commits, with your `Revert "Make Kalsubai easy"` on top;
- `git status` says that your branch is up to date with `origin/main`.

Do not use `reset` or `--amend` here: others already have the commit.

The usual slips:

- **Copying the hash from the example.** `4c1184b` exists in this repository, too, and it is the tips commit, which was no
  mistake. `git log --oneline` shows the hash that you need.
- **Forgetting to push.** The correction is then only on your machine, `git status` says `Your branch is ahead of
  'origin/main' by 1 commit`, and Check asks you to push it.

Press **Check**.
:::

:::step{type=concept title="The reflog: nothing is ever really lost"}
Asha had a scary moment yesterday. She committed a new trail, Visapur, then mistyped a command and ran
`git reset --hard HEAD~1`. The branch jumped back one commit. The Visapur commit vanished from `git log`, and the section
vanished from `trails.md`. Is it gone?

No. A reset only moves a branch label; the commit itself is still in the repository. Have the same accident in the
practice repository, where nothing can go wrong. Commit a new page:

```bash run
cd /workspace/07-undo-shared/practice
echo '# Draft' > draft.md
git add draft.md
git commit -m 'Add a draft page'
```

```text
[main 427f1ba] Add a draft page
 1 file changed, 1 insertion(+)
 create mode 100644 draft.md
```

And "lose" it:

```bash run
git reset --hard HEAD~1
git log --oneline
```

```text
HEAD is now at d9ed539 Revert "Add trekking tips"
d9ed539 (HEAD -> main, origin/main) Revert "Add trekking tips"
4c1184b Add trekking tips
bd200d6 Make Kalsubai easy
0c20db6 Add the README and two trails
```

No draft page anywhere. But Git keeps a diary of **every place HEAD has been**, called the **reflog** (reference log):

```bash run
git reflog
```

```text
d9ed539 (HEAD -> main, origin/main) HEAD@{0}: reset: moving to HEAD~1
427f1ba HEAD@{1}: commit: Add a draft page
d9ed539 (HEAD -> main, origin/main) HEAD@{2}: revert: Revert "Add trekking tips"
4c1184b HEAD@{3}: commit: Add trekking tips
bd200d6 HEAD@{4}: commit: Make Kalsubai easy
0c20db6 HEAD@{5}: commit (initial): Add the README and two trails
```

Read it from the top, newest first. The last thing that happened is the reset. Just before it, HEAD was on `427f1ba`, "Add
a draft page": the commit that disappeared. `HEAD@{1}` means "where HEAD was one move ago". Give that commit a branch, and
it is back:

```bash run
git branch saved HEAD@{1}
git log --oneline -1 saved
```

```text
427f1ba (saved) Add a draft page
```

`git branch NAME COMMIT` makes a branch that points at any commit you name: by its hash, or by its place in the reflog.
The "lost" commit is safe again, on its own branch, ready to merge.

The reflog is private to your repository: it is never pushed. Git keeps the entries of commits that no branch leads to for
at least 30 days (and other entries for 90). But it cannot save edits that were never committed. That is one more reason
to commit small and often.

:::diagram{name="git-reflog"}
A reset moves the branch label back; the commit is still there, and the reflog remembers where HEAD has been.
:::
:::

:::step{type=task task=rescue_commit title="Your turn: rescue Visapur"}
Asha's accident happened in the Trails repository, `/workspace/07-undo-shared/trails`. Find her lost commit
**"Add Visapur"**, and make a branch called `rescued` that points at it.

You are done when `git log --oneline -1 rescued` shows `Add Visapur`, and `git show rescued:trails.md` has the Visapur
section.

The usual slip: **using `HEAD@{1}` because the example did.** Every command that moves HEAD, such as your revert, adds a
line on top and pushes the numbers down. So read the message on each line, and use the hash of the line that says
`commit: Add Visapur`. If the branch already exists and points at the wrong commit, `git branch -f rescued HASH` moves it
(`-f` means "force": move a branch that exists).

Press **Check**.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
A bad commit was pushed an hour ago, and two teammates have pulled it. What is the safe way to undo it?
:::
- [x] `git revert` the commit, then push
- [ ] `git commit --amend`, then push with `--force`
- [ ] `git reset --hard HEAD~1`, then push
:::explain
Revert adds a correction that fits on top of everyone's history. If you rewrite shared commits, the server refuses a normal
push. And if you force it, everyone else's copy disagrees with the server.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
After `git reset --hard HEAD~1`, where can you find the commit you moved away from?
:::
- [ ] Nowhere, because `--hard` deletes the commit
- [x] In `git reflog`, the list of places where HEAD has been
- [ ] In `git status`, under "Untracked files"
:::explain
A reset moves a label. The commit stays in the repository, and the reflog records where HEAD was. Make a branch at it to
keep it.
:::
:::

:::step{type=deep-dive title="Go deeper: reverting merges, force pushes, and garbage collection"}
**Reverting a merge commit.** A merge has two parents, so Git asks which side to keep: `git revert -m 1 MERGE` undoes what
the merge brought in, and keeps parent 1 (the branch you merged into). Merging that branch again later needs care, because
Git thinks its commits are already merged.

**Force pushing.** `git push --force` makes the server accept rewritten history, and throws away commits that others may
depend on. Teams protect main against it. If you ever truly must (for example to remove a leaked secret), tell the team
first and use `git push --force-with-lease`. It refuses if the server's branch is no longer where you last saw it, for
example because someone pushed in the meantime. On a branch that is only yours, it is an everyday command: you will use it
in chapter 11.

**When "lost" commits really go.** Git tidies up now and then (`git gc`, for "garbage collection"). It deletes commits that
no branch, no tag and no reflog entry leads to. For a commit that a reset or an amend left behind, the reflog entry stays
for 30 days by default. Until then you can find it.
:::

:::step{type=recap}
You can now:

- tell shared commits from your own, with `git status` and `origin/main`;
- undo a pushed commit with `git revert`, keep history honest, and push the correction;
- find commits that resets and amends left behind with `git reflog`;
- bring a lost commit back with `git branch NAME HASH`.

Next, chapter 8: putting unfinished work aside for an urgent fix, and cleaning up junk files.

:::photo{src="/lesson-images/git/git-07-notes.webp" alt="Handwritten notes about undoing shared history: pushed? git revert, then push; never rewrite shared commits; git reflog: where HEAD has been; git branch rescued HEAD@ 1 in braces; almost nothing is lost" ai="true"}
One page of notes for this chapter.
:::
:::

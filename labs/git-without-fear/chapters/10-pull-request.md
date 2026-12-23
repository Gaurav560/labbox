:::step{type=story title="A second pair of eyes"}
Trails has grown. Readers rely on it, and one wrong distance could send someone up a hill at the wrong time of
day. So the three friends agree on a rule that almost every software team follows: **nothing goes into main without
someone else looking at it first**.

The way teams do that is the **pull request** (GitLab calls it a merge request): you push your work on its own
branch, ask a teammate to review it, fix what they spot, and only then merge it into main. On GitHub it is a web
page with the diff, comments and a big green Merge button. Underneath, it is exactly the Git you already know:
branches, push, diff, commits and a merge.

Writers have always had their work checked before it went out. These are printer's proofs of a novel by Marcel Proust, covered in his own corrections and additions before printing. A pull request is a proof for code: read, marked up, corrected, then published.

:::photo{src="/lesson-images/git/proust-proofs.webp" alt="Old printed pages pasted together and covered with dense handwritten corrections and added slips of paper" credit="Marcel Proust (scan from Wikipedia)" license="Public domain" source="https://commons.wikimedia.org/wiki/File:MS_A_la_recherche_du_temps_perdu.jpg"}
Marcel Proust's corrected proofs.
:::

In this lab you play both roles yourself, with plain Git commands, so you understand what every button on such a
page really does. You will add a new trail, Torna, through a full review cycle.

:::mission
Push a branch with the Torna trail for review, fix what the reviewer asks, and merge it into main on the server.
:::
:::

:::step{type=concept title="The pull request flow"}
Every pull request, on any platform, follows the same five steps:

1. **Branch.** Make a branch from an up-to-date main, and commit your work on it.
2. **Push the branch.** The server now has your branch. On GitHub you would click "Compare and pull request".
3. **Review.** A teammate reads the diff between main and your branch, and comments.
4. **Fix.** You commit the requested changes on the same branch and push again. The pull request updates itself, because it
   simply shows the branch.
5. **Merge.** When the work is approved, the branch is merged into main (on the website, or locally and then pushed), and the
   branch is deleted.

In step 2 the server has never heard of your branch. So the first push needs its name, and the option `-u` ("upstream"):

```text
git push -u origin NAME
```

This makes a branch with that name on the server, and links your branch to it. After that, a plain `git push` or `git pull` on
this branch knows where to go.

The review in step 3 is built on a diff, with one twist: **three dots**. `git diff main...NAME` shows what the branch changed
**since it left main**. It leaves out everything that happened on main in the meantime. That is exactly what a reviewer needs to
see.

:::diagram{name="git-pull-request"}
Branch, push, review, fix, merge: the same five steps on every platform.
:::

**Check yourself:** the reviewer asks for a change. Do you open a new pull request? (No: commit on the same branch and push. The
pull request that is already open shows the new commit.)
:::

:::step{type=example title="Worked example: a tips page, reviewed"}
Walk through the whole cycle once in the practice repository, with a page of tips. First you are the author. **Step 1:** a branch,
with a commit on it.

```bash run
cd /workspace/10-pull-request/practice
git switch -c feature/tips
printf '# Tips\n\n- Start early.\n- Carry a torch.\n' > tips.md
git add tips.md
git commit -m 'Add a tips page'
```

```text
Switched to a new branch 'feature/tips'
[feature/tips 8719a1d] Add a tips page
 1 file changed, 4 insertions(+)
 create mode 100644 tips.md
```

**Step 2:** push the branch.

```bash run
git push -u origin feature/tips
```

The last lines of the answer:

```text
To /workspace/10-pull-request/server/practice.git
 * [new branch]      feature/tips -> feature/tips
branch 'feature/tips' set up to track 'origin/feature/tips'.
```

`[new branch]`: the server has it now. The last line is what `-u` did. `git branch -vv` shows each of your branches with its
upstream in square brackets:

```bash run
git branch -vv
```

```text
* feature/tips 8719a1d [origin/feature/tips] Add a tips page
  main         a90c4c7 [origin/main] Add the README and two trails
```

**Step 3:** now you are the reviewer. Which commits are new, and what did they change?

```bash run
git log --oneline main..feature/tips
```

```text
8719a1d (HEAD -> feature/tips, origin/feature/tips) Add a tips page
```

```bash run
git diff main...feature/tips
```

```text
diff --git a/tips.md b/tips.md
new file mode 100644
index 0000000..96bed72
--- /dev/null
+++ b/tips.md
@@ -0,0 +1,4 @@
+# Tips
+
+- Start early.
+- Carry a torch.
```

(On a laptop of their own, a reviewer runs `git fetch` first, and then looks at the server's copy of the branch,
`origin/feature/tips`.) The comment: "Please add the most important tip: tell someone where you are going."

**Step 4:** you are the author again. The fix is a new commit on the same branch, and now a plain `git push` is enough:

```bash run
echo '- Tell someone where you are going.' >> tips.md
git commit -am 'Add the safety tip from the review'
git push
```

The last two lines of the answer:

```text
To /workspace/10-pull-request/server/practice.git
   8719a1d..62d4fdd  feature/tips -> feature/tips
```

**Step 5:** approved. Merge the branch into main, and push main. A pull before the merge brings in what others pushed to main
during the review (here, nothing):

```bash run
git switch main
git pull
git merge --no-ff --no-edit feature/tips
git push
```

```text
Switched to branch 'main'
Your branch is up to date with 'origin/main'.
Already up to date.
Merge made by the 'ort' strategy.
 tips.md | 5 +++++
 1 file changed, 5 insertions(+)
 create mode 100644 tips.md
```

After that come the lines of the push; the last one ends with `main -> main`. The branch has done its job. Delete it on the
server, and then here:

```bash run
git push origin --delete feature/tips
git branch -d feature/tips
git log --oneline --graph
```

```text
To /workspace/10-pull-request/server/practice.git
 - [deleted]         feature/tips
Deleted branch feature/tips (was 62d4fdd).
*   070b027 (HEAD -> main, origin/main, origin/HEAD) Merge branch 'feature/tips'
|\
| * 62d4fdd Add the safety tip from the review
| * 8719a1d Add a tips page
|/
* a90c4c7 Add the README and two trails
```

`--no-ff` ("no fast-forward") makes a merge commit even when a fast-forward is possible. GitHub's Merge button does the same. So
the history shows the feature as one group: the first commit, the fix from the review, and the merge that accepted them.
:::

:::step{type=predict title="Guess first"}
:::question
You made a new branch and committed on it. Now you run a plain `git push`, without `-u`. What happens?
:::
- [x] Git refuses, because the branch has no upstream yet
- [ ] Git adds your commits to the main branch on the server
- [ ] Git makes a branch on the server and picks a name for it
:::explain
A new branch does not know where it belongs on the server. Git says `has no upstream branch` and prints the command that helps.
`git push -u origin NAME` makes the branch there and sets the link, once. After that, a plain `git push` works.
:::
:::

:::step{type=task task=push_branch title="Your turn: push Torna for review"}
Now for the Trails website:

```bash run
cd /workspace/10-pull-request/trails
git status
```

Torna, the highest fort near Pune, is missing on the website. Put this section at the end of `trails.md`, with an empty line
before it, on a new branch called `feature/torna`:

```text
## Torna
- Distance: 7 km
- Difficulty: moderate
```

Commit it there, and push the branch for review, in such a way that later a plain `git push` works on it. `main` stays as it is.

You are done when `git branch -vv` shows `[origin/feature/torna]` next to your branch.

The usual slips:

- **A plain `git push` the first time.** Git answers `fatal: The current branch feature/torna has no upstream branch.` and prints
  the command to use instead, with `--set-upstream`, the long form of `-u`. Nothing went wrong; run that one.
- **Committing before you are on the new branch.** The first line of `git status` tells you where you are. If the commit is on
  `main`, make the branch now (it takes the commit with it) and push the branch, not main.

To begin the chapter again, run `bash /lab/setup/10.sh`, then `cd /workspace/10-pull-request/trails`.

Press **Check**.
:::

:::step{type=concept title="Being a good reviewer, and a good author"}
Before the second task, the review itself. Meera read your Torna branch with `git diff main...origin/feature/torna`, and left one
comment: **"Please add the best season, like every other trail: October to February."**

A few habits make reviews fast and friendly, on both sides:

- **Small pull requests.** A 20-line change gets a careful review in minutes. A 2,000-line change gets "looks good to me", and
  hidden bugs.
- **The author explains.** The description says what changed and why, and how to check it.
- **The reviewer asks about the work, not the person.** "This distance differs from the map, which is right?" beats "wrong".
- **Fixes are new commits on the branch**, so the reviewer can see exactly what changed since they last looked.

Merging is often the author's last step, once the review is approved. On a platform you would click Merge. Here you merge locally
and push main, which gives the same result on the server.
:::

:::step{type=task task=merge_reviewed title="Your turn: fix it, then merge"}
Finish the pull request in `/workspace/10-pull-request/trails`. Two things are left:

1. Do what the review asked. The Torna section gets one more line, `- Best season: October to February`, in a new commit on the same
   branch, and the reviewer must be able to see it on the server.
2. The review is approved. Merge the branch into `main`, and make sure that the server's `main` has it, too.

You are done when `git log --oneline origin/main` shows both of your Torna commits.

Read what Git answers to your merge. If it says `Fast-forward`, nobody changed main during the review, and the history stays one
straight line. Add `--no-ff` if you want the merge commit that a platform's Merge button makes. Check accepts both. It also accepts
that you delete the branch afterwards, as in the worked example.

The usual slips:

- **Merging without the fix.** Check looks at the server's copies, and says that Torna's best season is missing there.
- **Merging but not pushing main.** Check says `Your main has the merge, but the server's main does not: push main.`

Press **Check**.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why does a reviewer use three dots, `git diff main...feature`, and not two?
:::
- [ ] It also shows changes that are not committed yet
- [x] It leaves out what changed on main in the meantime
- [ ] It compares three versions of each file, not two
:::explain
With two dots, Git compares the newest main with the branch. Lines that others added to main in the meantime would look like lines
that the branch removes, and that confuses the review. With three dots, Git compares the branch with the point where it left main.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
The reviewer asked for a change after you pushed. What do you do?
:::
- [ ] Open a new branch and a new pull request for the change
- [ ] Amend the pushed commit, and push it again with `--force`
- [x] Commit the change on the same branch, and push it
:::explain
The pull request follows the branch, so a new commit there shows up for the reviewer at once. If you rewrite commits that are
already pushed, the reviewer can no longer see what changed since the last look.
:::
:::

:::step{type=deep-dive title="Go deeper: merge styles, protected branches and CI"}
**Three merge buttons.** Platforms usually offer three: a merge commit (as in the worked example), **squash and merge** (all the
branch's commits become one commit on main), and **rebase and merge** (the commits are replayed onto main, without a merge
commit). Teams pick one style and stick to it. Chapter 11 explains what each one costs and gives.

**Protected branches.** Teams lock main so that nobody pushes to it directly: every change needs a pull request, an approval and
passing checks. Force pushes are blocked.

**Continuous integration (CI).** When a branch is pushed, a CI service (GitHub Actions, GitLab CI) runs the project's tests
automatically. The pull request shows a green tick or a red cross before anyone merges. The Check button of this lab is a small
cousin of that idea.

**Forks.** In open-source projects you usually cannot push to the original repository. You **fork** it (make your own copy on the
server), push your branch there, and open the pull request from your fork to the original.
:::

:::step{type=recap}
You can now:

- describe the pull request flow: branch, push, review, fix, merge;
- push a new branch with `git push -u origin NAME`, and see upstreams with `git branch -vv`;
- review a branch with `git log main..branch` and `git diff main...branch`;
- add review fixes as new commits, merge the reviewed branch into main and push it;
- delete a finished branch, on the server and in your own copy.

Next, chapter 11: rebase, and when to use it instead of merge.

:::photo{src="/lesson-images/git/git-10-notes.webp" alt="Handwritten notes about a pull request: branch, push, review, fix, merge; git push -u origin branch; git diff main...branch; review fixes = new commits; small PRs, kind reviews" ai="true"}
One page of notes for this chapter.
:::
:::

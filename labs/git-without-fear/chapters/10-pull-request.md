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
- **A single `>` with `printf` or `echo`.** It replaces the whole file, and Rajmachi and Kalsubai are gone. `git diff` shows it
  before you commit, and `git restore trails.md` brings the file back.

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

:::step{type=try title="Working from a fork"}
Trails is your own project, so you may push to its server. Most projects are different: everybody may read them, and only
a few people may write to them. How do you offer a change to such a project? You make a copy of it **on the server**, under
your own name, a **fork**. You push to the fork, and from there you open the pull request.

A hiking club keeps the list of its painted trail signs in a project like that. On our server it is
`server/club/trail-signs.git`. You have seen a blue dot on a rock that is not on the list. First make the fork. On GitHub this
is the **Fork** button; here you play the server, and copy the project into the folder `you`:

```bash run
cd /workspace/10-pull-request/server
git clone --bare club/trail-signs.git you/trail-signs.git
```

```text
Cloning into bare repository 'you/trail-signs.git'...
done.
```

From now on it is work as usual. Clone **your fork** to your laptop, make a branch, and commit on it:

```bash run
cd /workspace/10-pull-request
git clone server/you/trail-signs.git fork
cd fork
git switch -c blue-dot
echo '- Blue dot: water nearby' >> signs.md
git commit -am 'Add the sign for water'
```

```text
Cloning into 'fork'...
done.
Switched to a new branch 'blue-dot'
[blue-dot 8bf7325] Add the sign for water
 1 file changed, 1 insertion(+)
```

`origin` is your fork, because you cloned it. You will need the original, too, so give it a name. The usual one is
`upstream`:

```bash run
git remote add upstream ../server/club/trail-signs.git
git remote -v
```

```text
origin  /workspace/10-pull-request/server/you/trail-signs.git (fetch)
origin  /workspace/10-pull-request/server/you/trail-signs.git (push)
upstream        ../server/club/trail-signs.git (fetch)
upstream        ../server/club/trail-signs.git (push)
```

May you push to the original? Try it. It cannot do any harm:

```bash run
git push upstream blue-dot
```

```text
remote: You may read club/trail-signs, but you may not write to it.
To ../server/club/trail-signs.git
 ! [remote rejected] blue-dot -> blue-dot (pre-receive hook declined)
error: failed to push some refs to '../server/club/trail-signs.git'
```

The club's server refuses, as it should. (GitHub says it in other words: `Permission to club/trail-signs.git denied`.) Your
fork belongs to you, so there you may push:

```bash run
git push -u origin blue-dot
```

```text
To /workspace/10-pull-request/server/you/trail-signs.git
 * [new branch]      blue-dot -> blue-dot
branch 'blue-dot' set up to track 'origin/blue-dot'.
```

On GitHub, the page of your fork now shows a button to open the pull request. Look at its two sides before you press it: the
**base** is the club's `main`, and the other side is `blue-dot` in **your** fork. After that comes the review that you know.

**Keep the fork up to date.** A fork is a copy from one moment, and it does not follow the original by itself. While you wait
for the review, the club accepts another pull request, number 7. Play the club and press its Merge button. (`-C FOLDER` runs
Git in another folder, and `branch -f` moves a label, as in chapter 7. It prints nothing.)

```bash run
git -C ../server/club/trail-signs.git branch -f main refs/pull/7/head
```

Now you are yourself again. Fetch from the original, and look at what is new there:

```bash run
git fetch upstream
git log --oneline main..upstream/main
```

```text
From ../server/club/trail-signs
 * [new branch]      main       -> upstream/main
72fe4e0 (upstream/main, upstream/HEAD) Say where to report a missing sign
```

One commit that your copy does not have. Take it into your own `main`, and then push it to your fork:

```bash run
git switch main
git merge upstream/main
git push
```

```text
Switched to branch 'main'
Your branch is up to date with 'origin/main'.
Updating 1b3df37..72fe4e0
Fast-forward
 README.md | 2 ++
 1 file changed, 2 insertions(+)
To /workspace/10-pull-request/server/you/trail-signs.git
   1b3df37..72fe4e0  main -> main
```

It is a fast-forward, because your own work is on a branch, and you never commit on the fork's `main`. Keep that habit, and
updating a fork is always this easy: **fetch from upstream, merge into main, push to origin**. (On GitHub, the page of your
fork has a button for it, **Sync fork**. Then you only pull.)
:::

:::step{type=concept title="How teams organise their branches"}
A short branch for every change, a review, a merge into main: that is the most common way to work, and the one of this
course. It is not the only one. You will meet three at work:

| Way of working | How it goes | It fits |
|---|---|---|
| **Feature branches** (also called GitHub flow) | `main` can always be published. Every change grows on a short branch of its own, and comes in through a pull request | most teams, and everything that is published often: websites, apps, services |
| **Trunk-based development** | everybody brings small changes into one branch, the trunk (`main`), at least once a day. A branch lives for some hours, only for the review and the tests. A feature that is not finished is in `main` already, but switched off | teams that publish many times a day and have good automatic tests |
| **Git flow** | two branches live for ever: `main` holds what is published, and `develop` collects the next version. Features, releases and urgent repairs each get branches of their own | software with numbered versions, when several of them are in use at the same time |

Git flow comes from a blog post that Vincent Driessen wrote in January 2010. For years, teams copied it for everything. In
2020 he put a note above his own post: a team that publishes all the time should use a much simpler way, such as GitHub flow.
So if you may choose, begin with the first row.

**A protected main.** All three ways need one thing: nobody can break the shared branch by accident. So the server guards it.
A **protected branch** takes no direct push and no forced push. A change gets in only through a pull request, after a
teammate has approved it and the tests have passed. You have seen what a refusal looks like: `remote rejected`, as at the
club's server. On GitHub you switch this on in the **Settings** of the repository, under **Branches**.

That is the rule from the beginning of this chapter: nothing goes into main without someone else looking at it first. With a
protected main, the server keeps the rule for you.

**Check yourself:** a team of four publishes its website several times a week. Which way would you suggest? (Feature
branches: short branches, a review, and a main that can always be published.)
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

:::step{type=deep-dive title="Go deeper: merge styles, and tests on every pull request"}
**Three merge buttons.** Platforms usually offer three: a merge commit (as in the worked example), **squash and merge** (all the
branch's commits become one commit on main), and **rebase and merge** (the commits are replayed onto main, without a merge
commit). Teams pick one style and stick to it. Chapter 11 explains what each one costs and gives.

**Continuous integration (CI).** A reviewer reads the change, and a machine can test it. A test is any command that succeeds
or fails. Here is a small one for Trails: every trail must have a distance. It counts the headings and the distance lines, and
compares the two numbers:

```bash run
cd /workspace/10-pull-request/practice
echo 'test "$(grep -c "^## " trails.md)" = "$(grep -c "^- Distance" trails.md)"' > check.sh
sh check.sh && echo 'passed' || echo 'failed'
```

```text
passed
```

(`&&` runs the next command if the one before succeeded, and `||` if it failed.) Now add a trail without a distance, and test
again:

```bash run
echo '## Tung' >> trails.md
sh check.sh && echo 'passed' || echo 'failed'
git restore trails.md
```

```text
failed
```

A CI service, such as GitHub Actions or GitLab CI, runs your tests on its own machines for every push and every pull request.
The page of the pull request then shows a green tick or a red cross, before anyone merges. On GitHub you ask for it with one
file in the repository. This is for a project of your own on GitHub; nothing here can run it. Commit `check.sh`, and
next to it a file `.github/workflows/checks.yml`:

```text
name: Checks
on: [push, pull_request]
jobs:
  trails:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v7
      - run: sh check.sh
```

Read it from the top: on every push and every pull request, take a fresh Ubuntu machine, get the repository, and run
`check.sh`. The results are on the **Actions** page of the repository. The Check button of this lab is a small cousin of that
idea.
:::

:::step{type=recap}
You can now:

- describe the pull request flow: branch, push, review, fix, merge;
- push a new branch with `git push -u origin NAME`, and see upstreams with `git branch -vv`;
- review a branch with `git log main..branch` and `git diff main...branch`;
- add review fixes as new commits, merge the reviewed branch into main and push it;
- delete a finished branch, on the server and in your own copy;
- offer a change to a project that is not yours: a fork, a branch, a pull request, and `upstream` to keep the fork up to date;
- say how teams organise their branches, and what a protected main does;
- if you went deeper: write a small test, and say how a CI service runs it on every pull request.

Next, chapter 11: rebase, and when to use it instead of merge.

:::photo{src="/lesson-images/git/git-10-notes.webp" alt="Handwritten notes about a pull request: branch, push, review, fix, merge; git push -u origin branch; git diff main...branch; review fixes = new commits; small PRs, kind reviews" ai="true"}
One page of notes for this chapter.
:::
:::

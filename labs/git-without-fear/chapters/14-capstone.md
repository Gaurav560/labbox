:::step{type=story title="Release day, and a mess"}
It is release day for Trails 2.0, with Meera's new maps page. Ravi was meant to prepare main, and he left a note:
"Added the trekking tips. Oops, I committed credentials.json with the maps key by accident, but I deleted it in the
next commit, so it's fine. Haven't pushed yet. Can you do the release?"

It is not fine, as you know from chapter 6: the key is still inside the first of those two commits, and pushing would
publish it forever. But because neither commit is pushed, it can still be fixed properly.

This capstone has no worked example and no step-by-step recipe. You have every tool you need from the course:
reading history (3), merging (4), undoing local work (6), the golden rule about shared history (7 and 11), remotes
(9) and tags (13). The job is to **diagnose first, plan, then act**, exactly as an engineer would on a real team.

Mountain rescue teams work this way on every call: find out exactly where things stand, make a plan, then act, never the other way round.

:::photo{src="/lesson-images/git/mountain-rescue.webp" alt="A mountain rescue team's white and orange four-wheel-drive vehicle parked beside their gazebo and kit bags" credit="Steve Houldsworth" license="CC BY-SA 2.0" source="https://commons.wikimedia.org/wiki/File:Mountain_Rescue_Team_-_geograph.org.uk_-_6198377.jpg"}
A mountain rescue team and its kit.
:::

:::mission
Remove the leaked credentials from history without touching what was pushed, then merge the maps feature and release
v2.0 to the server.
:::
:::

:::step{type=try title="Diagnose before you touch anything"}
Start, as always, by looking. The whole picture in one command:

```bash run
cd /workspace/14-capstone/trails
git log --oneline --graph --all
```

```text
* f84bd85 (HEAD -> main) Remove credentials
* a0aa73b Add trekking tips
| * 0048c8d (feature/maps) Add a maps page
|/
* 72b9698 (origin/main) Add the README and two trails
```

Four commits, and the labels tell the story. `origin/main` is what the server has; main has two commits that the server does not have;
`feature/maps` is Meera's finished work. Confirm which commits are only local, and who made them:

```bash run
git status
git log --stat --format='%h %an: %s' origin/main..main
```

```text
On branch main
Your branch is ahead of 'origin/main' by 2 commits.
  (use "git push" to publish your local commits)

nothing to commit, working tree clean
f84bd85 Ravi: Remove credentials

 credentials.json | 1 -
 1 file changed, 1 deletion(-)
a0aa73b Ravi: Add trekking tips

 credentials.json | 1 +
 tips.md          | 1 +
 2 files changed, 2 insertions(+)
```

There it is: `a0aa73b` added **both** the good `tips.md` and the bad `credentials.json`, and `f84bd85` removed the bad file again. The file
is gone from the folder. But is it gone from the history?

```bash run
git show a0aa73b:credentials.json
```

```text
{"maps_key": "not-a-real-key"}
```

No. Everyone who gets commit `a0aa73b` can read the key like this.
:::

:::step{type=concept title="Plan the rescue"}
Write a plan down before you type anything. Good engineers do this even for small jobs, because the order matters, and because every command
is easier when you know what the result should look like. Answer these questions, on paper or in your head:

1. **What may you rewrite?** Which commits does nobody else have yet? Which one must stay exactly as it is?
2. **What should main look like afterwards?** Which commits, and which files in them?
3. **Which tool takes you there?** You know two that turn several commits into one: from chapter 6, and from chapter 11.
4. **What does the release need?** What has to be merged, what marks the version, and what does a plain `git push` leave behind?
5. **How do you check each step?** Which command must print nothing once the key is gone?

Only then open "Go deeper" here, and compare your plan with mine:

:::deep-dive
1. Only `a0aa73b` and `f84bd85` may be rewritten: they are not pushed. `72b9698` is on the server, so it stays (chapter 7's rule).
2. The pushed commit, and on top of it **one** commit that adds `tips.md` and never had `credentials.json`.
3. Move main back to `origin/main` with a soft reset. The changes of both local commits stay staged, and together they are just `tips.md`,
   because one commit added the credentials and the other removed them. Then commit once. Or squash the two in an interactive rebase; that also
   keeps Ravi's name on his work.
4. Merge `feature/maps` into the clean main, put an annotated tag on the result, and push main **and** the tag.
5. `git log --oneline -- credentials.json` must print nothing. And after every step, look at the graph of all branches again.
:::

One note for real life: a key that was ever pushed must be revoked. This one never left Ravi's laptop, so a clean history is enough.
:::

:::step{type=predict title="Guess first"}
:::question
After `git reset --soft origin/main`, what is staged?
:::
- [ ] Nothing: a reset empties the staging area
- [x] Only `tips.md`
- [ ] `tips.md` and `credentials.json`
:::explain
`--soft` moves the branch and keeps the end result staged. The two commits added `credentials.json` and removed it again, so only `tips.md`
remains. `git status --short` will show `A  tips.md`.
:::
:::

:::step{type=task task=capstone_clean title="Your turn: clean the history"}
In `/workspace/14-capstone/trails`, rewrite **only the commits that are not pushed**, so that no commit on `main` ever contained
`credentials.json`. The pushed commit stays as it is, and so does the text in `tips.md`.

You are done when:

- `git log --oneline -- credentials.json` prints nothing;
- `git log --oneline origin/main..main` shows your clean commit, and nothing else;
- `cat tips.md` still prints `Start early. Carry water.`

Do not push yet.

The usual slips:

- **Going back only one commit**, to `HEAD~1`. That undoes only "Remove credentials". The commit before it, which added the key, is still on
  main, and Check shows it. Go back further, to the last commit that is pushed.
- **Pushing before cleaning.** Then the key is on the server, and in real life you would have to revoke it at once. Begin the chapter again: `bash
  /lab/setup/14.sh`, then `cd /workspace/14-capstone/trails`.

Press **Check**.
:::

:::step{type=task task=capstone_release title="Your turn: release Trails 2.0"}
Now ship it. At the end:

- Meera's maps page is part of `main`;
- the tag `v2.0` marks exactly this version, and records who released it, when, and with which message;
- the server has both: `main`, and the tag.

You are done when `git status` says that main is up to date with `origin/main`, and `git ls-remote --tags origin` lists `v2.0`. It prints two
lines for an annotated tag: `refs/tags/v2.0` is the tag object, and `refs/tags/v2.0^{}` is the commit that it marks. This second hash must be the
same as the one from `git rev-parse main`.

The usual slips:

- **Tagging before the merge.** Then `v2.0` marks a website without the maps page. Replace the tag as you did in chapter 13: delete it on the
  server (if you pushed it) and here, tag again, push again.
- **Pushing only the tag.** The server then has a tag on a commit that its own main does not have, and Check says `Push main too`.

Press **Check**. It inspects the server.
:::

:::step{type=try title="On your own: Trails 2.0.1, tonight"}
Trails 2.0, your release, has been out for some days. On Friday evening a hiker writes: Kalsubai is 6 km **up**, and then 6 km down
again. The page only says `Distance: 6 km`, and a group that trusted it came down in the dark. The correction has to be out tonight,
as version **2.0.1**.

But the days went on without you. Meera has pushed two commits to main: a good line about iron ladders, and a page that nobody should
see yet. And in your own folder, a half-written line waits in `README.md`. This plays those days. (Finish both tasks of this chapter
first.)

```bash run
cd /workspace/14-capstone && git clone -q server/trails.git meera && cd meera &&
git config user.name Meera && git config user.email meera@trails.example &&
sed -i 's/hard/hard, with iron ladders/' trails.md &&
git commit -qam 'Mention the iron ladders on Kalsubai' &&
echo '# Photos (not ready yet)' > photos.md && git add photos.md &&
git commit -qm 'Start a page for photos' && git push -q &&
cd ../trails && echo 'Draft: a page about night treks' >> README.md
```

This time there is no Check, no TODO and no recipe. You are done when these commands, in `/workspace/14-capstone/trails`, answer like
this:

| Command | What it must say |
|---|---|
| `git diff v2.0 v2.0.1` | `- Distance: 6 km` has become `- Distance: 6 km each way`. Nothing else has slipped into the new version |
| `git ls-remote --tags origin` | two lines for `v2.0` and two for `v2.0.1`: annotated tags, and both on the server |
| `git rev-parse v2.0` | the same hash as before you began. A version that is out does not move |
| `git show origin/main:trails.md` | the corrected distance is here as well, or the mistake would come back with the next version. And Meera's ladders are still here |
| `git show origin/main:photos.md` | Meera's page, as she left it |
| `git status --short --branch` | `## main...origin/main`, and below it ` M README.md`: your half-written line is still yours alone |
| `git stash list` | nothing |

One warning, and a calm one: on the way, Git will probably stop at a conflict. Nothing is broken. Each side has one good line and one
old one (chapter 5).

So begin as you did with Ravi's mess: look, write down a plan, and only then act. Chapters 5, 8, 9, 11 and 13 have what you need. Take
as long as you like, tomorrow too. (To begin again, run `bash /lab/setup/14.sh`, then `cd /workspace/14-capstone/trails`, do the two
tasks once more, and then the block above.)

One way to do it is further down, in "Go deeper: where to go from here".
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Chapter 7 said: do not rewrite history. Why was it right to rewrite these two commits?
:::
- [ ] Secrets are an exception to every rule
- [ ] On `main`, whoever makes the release may do it
- [x] They were not pushed, so nobody else had them
:::explain
The rule is about **shared** commits. Local commits are yours to tidy. If they had been pushed, the right moves would be: revoke the key at
once, and then decide with the team whether to rewrite the shared history.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
You pushed main, but your teammates cannot see `v2.0`. What did you forget?
:::
- [x] To push the tag as well
- [ ] To make the tag annotated
- [ ] To merge the tag into main
:::explain
Tags travel only when you push them. One more command, `git push origin v2.0`, and everyone can see the release.
:::
:::

:::step{type=deep-dive title="Go deeper: where to go from here"}
**One way to publish 2.0.1.** Look here after your own try. Your order may be another one. What counts is what the seven commands say.

```bash
git fetch                                  # look first: what does the server have by now?
git log --oneline --graph --all
git stash                                  # the half-written line is not for tonight
git switch -c fix/kalsubai-distance v2.0   # begin with what people see
# in the editor: Kalsubai is "6 km each way"
git commit -am 'Say that Kalsubai is 6 km each way'
git tag -a v2.0.1 -m 'Release 2.0.1: Kalsubai is 6 km each way'
git push origin v2.0.1                     # tonight's work is out

git switch main
git pull                                   # Meera's two commits
git merge fix/kalsubai-distance            # stops at the conflict
# in the editor: "6 km each way" from one side, "hard, with iron ladders" from the other
git add trails.md
git commit
git push
git branch -d fix/kalsubai-distance
git stash pop                              # and on with the half-written line
```

- **The new branch begins at the tag `v2.0`, and not at main.** So nothing from main can slip into the new version, whatever has
  happened there.
- **The stash comes first.** Uncommitted changes travel along when you switch (chapter 8), and `git commit -am` takes them all. We left
  the stash out to see it: `git diff --stat v2.0 v2.0.1` then lists `README.md` too, and your half-written line is published.
- **The tag goes out before the tidying.** It takes its commit along to the server, so no hiker has to wait for our conflict. It also
  keeps that commit safe when the branch is gone.
- **The merge brings the correction home.** Now main contains the very commit that `v2.0.1` marks, and `git tag --merged main` lists both
  versions. A `git cherry-pick` onto main is just as right. Then main has the same change in a commit of its own.
- **Main first is a good order, too:** correct it there, and cherry-pick that commit onto a branch that begins at `v2.0`. Then the
  conflict comes up in the release, and you are the one who keeps the ladders out of it.

You now know the Git that most professional engineers use every day, and the parts that frighten many of them. Some
directions for later:

**Hosting platforms.** GitHub and GitLab add pull requests, code review, issues, CI pipelines and protected branches
on top of what you learned. Everything in this course carries over unchanged.

**Workflows.** You have worked with feature branches. Chapter 10 has the two other ways you will meet, trunk-based development and Git flow,
and says what each one fits. Ask a new team on your first day which way it uses.

**If the key had been pushed.** Then you would revoke it first, and only after that think about the history. The last part of chapter 6 has the
commands that take a file out of a whole history, and what they cost.

**Big repositories.** Partial clones (`git clone --filter=blob:none`), sparse checkouts and Git LFS (for big binary
files such as videos) keep huge projects fast.

**A repository inside a repository.** Some projects contain another project at one fixed commit, a **submodule**. You notice it when a folder is
empty after a clone. `git submodule update --init` fills it.

**Signing.** `git commit -S` and `git tag -s` sign commits and tags with a key, so others can verify who really made
them.

**Your own projects.** The best way to keep this knowledge is to use it: put your next project in Git from the first
minute, commit small and often, write clear messages, and push to a remote. Your future self will thank you.
:::

:::step{type=recap}
You can now:

- diagnose a repository fully before acting: graph, status, `origin/main..main`, `log --stat`, `log -- file`;
- plan a rescue: what may be rewritten, what the result should be, which tool, which order;
- remove a leaked file from unpushed history while keeping pushed history and good work;
- release: merge a feature, tag it annotated, and push both the branch and the tag.

You have finished Git without fear: from your first commit to rescuing a messy repository and shipping a release.
Well done.

:::photo{src="/lesson-images/git/git-14-notes.webp" alt="Handwritten notes about the capstone: 1. diagnose: log --graph --all; 2. what is pushed? origin/main..main; 3. plan, then act; rewrite only local commits; merge, tag, push, release!" ai="true"}
One page of notes for this chapter.
:::
:::

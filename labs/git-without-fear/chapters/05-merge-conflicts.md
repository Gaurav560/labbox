:::step{type=story title="Two friends, one line"}
Ravi walked Rajmachi with a GPS watch and changed the distance to 16 km, on his branch. The next morning, Asha
measured the route on a map and changed the same line on main to 15.5 km. Both were trying to help. Now Ravi's
branch must be merged into main, and Git faces a question it cannot answer by itself: **which number is right?**

When two branches change **different** places, Git combines them on its own, as you saw in chapter 4. When they
change **the same lines**, Git stops and asks you. That is a **merge conflict**.

Roads have the same problem where two lanes become one. Most of the time traffic merges smoothly by itself; only when two cars aim for the same spot does someone have to decide who goes first.

:::photo{src="/lesson-images/git/merge-sign.webp" alt="A red-bordered triangular road sign showing a side road merging into a main road, beside a dual carriageway" credit="Albert Bridge" license="CC BY-SA 2.0" source="https://commons.wikimedia.org/wiki/File:%22Traffic_merging_from_left%22_sign,_Belfast_-_geograph.org.uk_-_2673443.jpg"}
A merging traffic sign in Belfast.
:::

Conflicts frighten beginners, because the terminal says "CONFLICT" and "failed". But a conflict is not an error. Git is
being careful: it shows you both versions, and it waits for a person to decide. Resolving one takes a minute once you
have seen how. This chapter makes conflicts boring, which is exactly what they should be.

:::mission
Merge Ravi's branch and keep his GPS distance, then merge Meera's branch and keep both credits.
:::
:::

:::step{type=try title="See a conflict happen"}
Before you settle the argument about Rajmachi, meet a smaller one of the same kind in the practice repository. Asha and
Ravi both corrected the months in which Kalsubai is good to climb: Asha on main, Ravi on a branch called `season`.

```bash run
cd /workspace/05-merge-conflicts/practice
git log --oneline --graph --all
```

```text
* 9521281 (HEAD -> main) Kalsubai's season starts in November
| * c834b4c (season) Kalsubai is good until March
|/
* df53390 Add the README and two trails
```

Both started from the same commit, and both changed the same line. Before any merge, make sure that your own work is
committed. Here it is: the folder is new, and `git status` has nothing to report. (You will see in a moment why this
matters.) Merge Ravi's branch into main, and read what Git says:

```bash run
git status --short
git merge season
```

```text
Auto-merging trails.md
CONFLICT (content): Merge conflict in trails.md
Automatic merge failed; fix conflicts and then commit the result.
```

And ask for the state of things:

```bash run
git status
```

```text
On branch main
You have unmerged paths.
  (fix conflicts and run "git merge --continue")
  (use "git merge --abort" to abort the merge)

Unmerged paths:
  (use "git add <file>..." to mark resolution)
        both modified:   trails.md

no changes added to commit (use "git add" and/or "git commit -a")
```

Nothing is broken. The merge is simply **paused**: everything that could be combined automatically has been, and
`trails.md` is waiting for you ("path" is Git's word for a file with its folders). `git status` even names your two ways
forward: fix the file and continue, or `git merge --abort` to go back to how things were before the merge.

Try the abort now:

```bash run
git merge --abort
git status
```

```text
On branch main
nothing to commit, working tree clean
```

As if you had never started. You could count on that, because all your own work was committed. Suppose you had changed the
README before the merge, and not committed it. Git would start the merge all the same, because the merge touches only
`trails.md`. Then your own work and the half-finished merge lie in one folder, and if you now stage everything and abort,
your change is gone, too. So the habit is: **commit your work before you merge** (or stash it, which is chapter 8). Then
`git merge --abort` is always a safe way back.

In the next step you start the merge again, and look at what Git wrote into the file.
:::

:::step{type=concept title="Reading conflict markers"}
During a conflict, Git writes **both versions** into the file, between three marker lines. Start the practice merge again
and look at the end of the file. (`tail -n 8` prints the last 8 lines.)

```bash run
cd /workspace/05-merge-conflicts/practice
git merge season
tail -n 8 trails.md
```

```text
Auto-merging trails.md
CONFLICT (content): Merge conflict in trails.md
Automatic merge failed; fix conflicts and then commit the result.
## Kalsubai
- Distance: 6 km
- Difficulty: hard
<<<<<<< HEAD
- Best season: November to February
=======
- Best season: October to March
>>>>>>> season
```

Read the block in three parts:

1. From `<<<<<<< HEAD` to `=======`: **your** version, from the branch you are on. That is main, so these are Asha's
   months.
2. From `=======` to `>>>>>>> season`: **their** version, from the branch you are merging in. These are Ravi's.
3. Everything outside the markers merged fine and needs nothing from you.

**Resolving** means editing the file until it says what it should, and removing the three marker lines. You can keep one
side, the other, both, or write something new. Git does not care which; it only needs you to decide. Then `git add` the
file (that tells Git "this one is resolved"), and commit to finish the merge.

:::diagram{name="git-conflict"}
The same thing with Rajmachi's distance, the conflict of your first task: Git pauses, writes both versions between markers, and waits for your decision.
:::

**Check yourself:** in a conflict block of a merge, which part comes from the branch you are on? (The top part, after
`<<<<<<< HEAD`.)
:::

:::step{type=example title="Worked example: one conflict, start to finish"}
Now finish the practice merge. It is still paused from the step before. (If it is not, start it: `cd` to the folder below
and run `git merge season`.) First find the markers. In a long file you do not search for them by eye, because `git diff`
has an option for it:

```bash run
cd /workspace/05-merge-conflicts/practice
git diff --check
```

```text
trails.md:11: leftover conflict marker
trails.md:13: leftover conflict marker
trails.md:15: leftover conflict marker
```

One conflict, from line 11 to line 15. Now read both versions and ask what is **true**. Asha says November to February,
Ravi says October to March. They talk, and find that each was half right: October is still too wet, so November is the
true start, and March is still fine. The answer is a **new** line that neither side had.

Open the practice folder's `trails.md` in the editor. (Was it open already? Its tab shows the markers after a
few seconds.) Replace the whole block, all five lines, so that the section reads:

```text
## Kalsubai
- Distance: 6 km
- Difficulty: hard
- Best season: November to March
```

Save the file. If you prefer the terminal, this command makes the same edit. It puts one line in the place of everything
from the first marker to the last (and does nothing if you have already done it by hand):

```bash run
sed -i '/^<<<<<<</,/^>>>>>>>/c - Best season: November to March' trails.md
```

Before you go on, look for markers once more, then tell Git that the file is resolved:

```bash run
git diff --check
git add trails.md
git status
```

```text
On branch main
All conflicts fixed but you are still merging.
  (use "git merge --continue" to conclude the merge)

Changes to be committed:
        modified:   trails.md
```

`git diff --check` printed nothing, so no marker is left. This is worth a habit. Git does not stop you from committing a
file with the markers still in it, and that is embarrassing on a live website. (If the file is staged already, ask with
`git diff --staged --check`. The same command also reports spaces at the end of a line, which have nothing to do with
conflicts.) One command is left:

```bash run
git commit --no-edit
```

```text
[main 9d41d2f] Merge branch 'season'
```

`--no-edit` keeps the message that Git has prepared. (`git merge --continue`, which `git status` suggests, does the same
but opens the message in nano first; **Ctrl+X** accepts it.)

So every conflict goes like this:

1. Read both versions, and decide what is **true**, not which side "wins".
2. Edit the file, and delete all the marker lines. `git diff --check` finds the ones you forgot.
3. `git add` the file, then commit: the merge commit is made, with both lines of work behind it.
:::

:::step{type=predict title="Guess first"}
:::question
In the middle of resolving, you feel lost and want to start the merge again from the beginning. What is safe?
:::
- [ ] Commit whatever is there, and repair it later
- [x] Run `git merge --abort`
- [ ] Delete the repository, and copy it from the server again
:::explain
`--abort` is there as long as the merge is paused. If your own work was committed before the merge, everything goes back to
how it was, and only the half-finished merge is thrown away. A half-resolved file in a commit is the one thing to avoid.
:::
:::

:::step{type=task task=resolve_conflict title="Your turn: Ravi's GPS against Asha's map"}
Now the argument from the start of the chapter. In the Trails repository, main and two branches have all moved since
they split:

```bash run
cd /workspace/05-merge-conflicts/trails
git log --oneline --graph --all
```

```text
* 635f60d (HEAD -> main) Credit the maps
* a80ceee Rajmachi is 15.5 km from the map
| * 9bb5bf0 (meera/readme) Credit the photos
|/
| * 55e4a84 (ravi/rajmachi) Rajmachi is 16 km by GPS
|/
* df53390 Add the README and two trails
```

Asha agrees: a GPS track beats a measurement on a map. Merge `ravi/rajmachi` into `main`, and resolve the conflict so
that Rajmachi's distance is Ravi's:

```text
- Distance: 16 km
```

Everything else in the file stays as it is, and no marker line is left. Then finish the merge.

You are done when `git status` says `nothing to commit, working tree clean`, and `git log --oneline --graph` shows a
merge commit on top. (VS Code shows a conflict with buttons above it, such as "Accept Incoming Change". They make the same
edit for you: "current" is the branch you are on, "incoming" is the one you merge in.) If you like to tidy up, delete the
merged branch, as in chapter 4: Check looks for Ravi's commit in main, not for the label.

The usual slips:

- **`git commit` before `git add`.** Git refuses: `error: Committing is not possible because you have unmerged files.`
  Nothing is lost. Add the file, then commit.
- **A marker left in the file.** Git accepts it, and Check names the line. Edit it out, then add and commit again: a
  second commit that repairs the file is fine.

Press **Check**.
:::

:::step{type=concept title="When both sides are right"}
Not every conflict is an argument. Often both sides **added** something at the same spot, and the right resolution keeps
both.

Meera's branch adds a line at the end of the README that credits her photos. Asha, on main, added a line at the very same
place that credits her maps. Git sees two different additions at one position. It cannot know which should come first, or
whether you want both, so it asks.

A good habit for any conflict: ask "what should this file say now?", not "whose side do I take?". For two credits, the
answer is both, one after the other.

There are also two shortcuts, for when one side should win completely in a whole file (a file made by a program, for
example). While the merge is paused, `git restore --ours FILE` puts your version of the file into your folder, and
`git restore --theirs FILE` puts the incoming one there. Then `git add` as usual. (Older tutorials write
`git checkout --ours FILE`.) Use them only when you are sure, because they drop the other side's change without asking.
Reading the markers is safer.
:::

:::step{type=task task=combine_both title="Your turn: two credits, both right"}
In `/workspace/05-merge-conflicts/trails`, on `main`, merge the last branch, `meera/readme`. This time the conflict is in
`README.md`. Resolve it so that **both** credits stay:

```text
Maps by Asha.
Photos by Meera.
```

(Their order does not matter.)

You are done when the merge is finished and `tail -n 4 README.md` shows both credits and no markers.

The usual slip: **keeping only one side** out of habit. Check says `Both credits belong in the README`. If the merge is
already committed, add the missing line by hand and commit again.

Press **Check**.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
You edited the conflicted file and deleted the markers, but `git status` still lists it under "Unmerged paths". Why?
:::
- [x] You have not run `git add` on it yet
- [ ] Git did not notice your edit, so you must start the merge again
- [ ] A marker must be left somewhere in the file
:::explain
Git does not look inside the file to see whether you are finished. Staging it is how you tell Git "this one is resolved".
Then a commit finishes the merge.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Two branches changed **different** lines of the same file, far apart. What happens when you merge them?
:::
- [ ] A conflict, because it is the same file
- [ ] Git keeps only the file of the branch you are on
- [x] Git combines both changes by itself, with no conflict
:::explain
Conflicts are about the same lines (or lines right next to each other), not about the same file. Most merges have no
conflict at all.
:::
:::

:::step{type=deep-dive title="Go deeper: fewer conflicts, conflicts without markers, and better tools"}
**Why conflicts happen less than you fear.** Git compares both sides with their common ancestor, the commit where they
split. A line that changed on only one side is taken from that side automatically. Only lines changed on **both** sides,
differently, become conflicts.

**Making them rarer.** Merge often, keep branches short, and keep commits focused. Two people reformatting the same whole
file at once is the classic recipe for a huge conflict.

**Seeing three versions.** `git config set --global merge.conflictStyle zdiff3` adds the ancestor's version to the
markers. Rajmachi's conflict then looks like this:

```text
<<<<<<< HEAD
- Distance: 15.5 km
||||||| df53390
- Distance: 15 km
=======
- Distance: 16 km
>>>>>>> ravi/rajmachi
```

The middle part, after `|||||||`, is what both sides started from: 15 km. Now you can see what each side **did**, and many
people find conflicts much easier to read this way. There are **four** marker lines to delete now, and `git diff --check`
finds the new one, too.

**A conflict without markers.** What if one side changed a file and the other side **deleted** it? There are no two texts to
show, so Git writes no markers. Try it in the practice repository. A branch called `shorter` deletes the README, while main
adds a line to it:

```bash run
cd /workspace/05-merge-conflicts/practice
git switch -c shorter
git rm README.md
git commit -m 'Remove the README'
git switch main
echo 'Written by three friends.' >> README.md
git commit -am 'Say who writes Trails'
git merge shorter
```

The last answer is the interesting one:

```text
CONFLICT (modify/delete): README.md deleted in shorter and modified in HEAD.  Version HEAD of README.md left in tree.
Automatic merge failed; fix conflicts and then commit the result.
```

"Modified in HEAD, deleted in shorter": the question is only whether the file should exist. To keep it, stage it with
`git add README.md`. To delete it, stage the deletion with `git rm README.md`. Then commit, as always. Here, keep it:

```bash run
git add README.md
git commit --no-edit
```

**A merge without a conflict can still be wrong.** Git compares lines, not meaning. Suppose Asha gives the page `tips.md` a
new name on main, and Ravi adds a link to `tips.md` on his branch. They changed different lines, so there is no conflict,
and the link leads nowhere. So look at the result after every merge, and in a project with tests, run them.

**Merge tools.** Editors such as VS Code show conflicts with buttons, or side by side, and `git mergetool` opens a separate
merge program (this lab has none installed). They change how it looks, not what you decide.
:::

:::step{type=recap}
You can now:

- explain when Git can merge by itself and when it must ask: the same lines changed on both sides;
- read conflict markers: your side, their side, and the separator, and find the last ones with `git diff --check`;
- resolve a conflict by editing, `git add`, then `git commit`;
- go back to the start with `git merge --abort`, which is safe because you commit your own work before you merge;
- choose a resolution by what is true: one side, the other, a combination, or both.

That completes Part 1. Next, Part 2 starts with chapter 6: undoing mistakes before anyone else sees them.

:::photo{src="/lesson-images/git/git-05-notes.webp" alt="Handwritten notes about merge conflicts: same line changed on both sides; <<<<<<< yours, >>>>>>> theirs; edit to the truth, delete markers; git add, then git commit; git merge --abort is safe" ai="true"}
One page of notes for this chapter.
:::
:::

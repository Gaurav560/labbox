:::step{type=story title="Rajmachi is 51 km now?"}
A reader writes in: "Your site says Rajmachi is 51 km. I nearly cancelled my trip. Is that right?" It is not:
Rajmachi is about 15 km. Somebody typed the digits the wrong way round. And while you look, you notice something
else: the useful note about drinking water at Udhewadi village is gone from the Rajmachi section.

Three friends edit this site. Asking around ("did you change Rajmachi?") wastes everyone's evening, and memories are
unreliable. But Git remembers every change, by whom, when and why. This chapter teaches you to **read history**:
list it, filter it, look inside any commit, ask who last touched a line, and find the commit where a piece of text
appeared or vanished.

Keeping a record of who held what, and when, is an old idea. In 1086 the clerks of William the Conqueror wrote the Domesday Book, a survey of the land of England and the people who held it, and historians still read it today. git log is that record for your files, kept automatically.

:::photo{src="/lesson-images/git/domesday-page.webp" alt="A page of the Domesday Book: dense columns of handwritten Latin in brown ink, with a few lines in red" credit="Domesday Book (The National Archives)" license="Public domain" source="https://commons.wikimedia.org/wiki/File:Domesday_Book,_Cambridgeshire,_page_21.png"}
A page of the Domesday Book, 1086.
:::

:::mission
Find who changed Rajmachi's distance, and which commit removed the water point.
:::
:::

:::step{type=concept title="git log: the history, your way"}
`git log` lists commits, newest first. This chapter's repository has eight:

```bash run
cd /workspace/03-history/trails
git log --oneline
```

```text
28c3b1d (HEAD -> main) Update Rajmachi's distance
0912977 Tidy up the Rajmachi section
2d961f3 Add Lohagad
6d3d634 Fix Kalsubai's season
6b3643e Add a water point to Rajmachi
9b9b8c3 Add Harishchandragad
5e82d81 Add Rajmachi and Kalsubai
fa60e0b Add the README
```

The first column is each commit's **short hash**: the first 7 characters of its full name. You can use a short hash
anywhere Git asks for a commit. (`HEAD -> main` marks the commit you are on; chapter 4 explains it.)

This chapter is about reading, and reading changes nothing. So there is no `practice` folder here: try every command
right in `trails`.

`git log` has many options. A few you will use all the time:

| You want | Command |
|---|---|
| one line per commit | `git log --oneline` |
| who and when, compactly | `git log --format='%h %an %ad %s' --date=short` |
| only one person's commits | `git log --author=Meera` |
| only commits that touched a file | `git log -- README.md` |
| the changes themselves, too | `git log -p` |
| the last 3 commits | `git log -3` |

You can put them together. For example, everything Asha did, with dates:

```bash run
git log --author=Asha --format='%h %an %ad %s' --date=short
```

```text
2d961f3 Asha 2026-11-07 Add Lohagad
5e82d81 Asha 2026-11-03 Add Rajmachi and Kalsubai
fa60e0b Asha 2026-11-03 Add the README
```

(`%h` is the short hash, `%an` the author's name, `%ad` the date, `%s` the first line of the message. The quotes keep the
whole format together as one piece.)

Long output opens the **pager** you met in chapter 2. Plain `git log` is long enough: try it, go on with **Space**, and
leave with **q**.

**Check yourself:** how would you list only Meera's commits? (`git log --oneline --author=Meera`; it shows two.)
:::

:::step{type=example title="Worked example: looking inside one commit"}
`git show` with a hash shows one commit in full: who, when, the message, and the exact change. Here is Ravi's fix of
Kalsubai's season. (If the last line of your terminal is a `:`, press **Space** for the rest and **q** to leave.)

```bash run
cd /workspace/03-history/trails
git show 6d3d634
```

```text
commit 6d3d634f227b36a02f52c82f174eeb1647d7e63f
Author: Ravi <ravi@trails.example>
Date:   Fri Nov 6 21:05:00 2026 +0530

    Fix Kalsubai's season

diff --git a/trails.md b/trails.md
index b3fdc92..a8b146d 100644
--- a/trails.md
+++ b/trails.md
@@ -9,7 +9,7 @@
 ## Kalsubai
 - Distance: 6 km
 - Difficulty: hard
-- Best season: October to February
+- Best season: October to March

 ## Harishchandragad
 - Distance: 14 km
```

1. The full hash (40 characters), the author, and the date in the author's time zone (`+0530` is India).
2. The message.
3. The diff, exactly as chapter 2 taught you to read it: one line out (`-`), one line in (`+`).

So in one command you know that Ravi changed the end of Kalsubai's season from February to March, on 6 November in the
evening.
:::

:::step{type=concept title="git blame: who touched this line last?"}
`git log` starts from commits. Often you start from a **line** instead: "this line is wrong, who wrote it?".
`git blame` answers that for every line of a file: the commit that last changed it, the author and the date. With `-L`
it shows only some lines. Here are lines 8 to 11, the Kalsubai section:

```bash run
cd /workspace/03-history/trails
git blame -L 8,11 trails.md
```

```text
5e82d81 (Asha 2026-11-03 10:00:00 +0530  8) ## Kalsubai
5e82d81 (Asha 2026-11-03 10:00:00 +0530  9) - Distance: 6 km
5e82d81 (Asha 2026-11-03 10:00:00 +0530 10) - Difficulty: hard
6d3d634 (Ravi 2026-11-06 21:05:00 +0530 11) - Best season: October to March
```

Read one line from left to right: the commit, then in brackets the author, the date and the line's number, then the line
itself. Lines 8 to 10 are as Asha wrote them. Line 11 was last changed by Ravi, in commit `6d3d634`, the season fix you
just looked at. Take any hash from `blame` to `git show`, and you see the whole story of that change.

Without `-L`, `git blame trails.md` shows every line of the file. That is longer than your terminal, so it opens the
pager. In the pager you can search, too: type `/`, a word and **Enter**, and it jumps to that word.

Despite its name, `blame` is not about blaming anyone. Most of the time it answers a friendlier question: "who knows
about this line, so I can ask them?"
:::

:::step{type=predict title="Guess first"}
:::question
`git blame` shows that line 11 was last changed in commit `6d3d634`. Does that mean line 11 was **created** in that
commit?
:::
- [x] Not necessarily: blame shows the latest change to a line
- [ ] Yes: blame shows the commit in which a line first appeared
- [ ] Yes: Git writes every line of a file again in each commit
:::explain
The line about Kalsubai's season has been there since Asha's first version. Ravi's commit changed it, so blame now shows
Ravi. To see the whole life of the line, use `git log -L 11,11:trails.md`.
:::
:::

:::step{type=task task=find_author title="Your turn: who changed Rajmachi's distance?"}
In `/workspace/03-history/trails`, the file `trails.md` has the wrong line `- Distance: 51 km`. Find out who changed that
line last.

Write just their first name in a file called `answer-author.txt`, **next to** the trails folder: in
`/workspace/03-history`, not inside the repository. This command does it, with the real name in place of NAME:

```bash
echo NAME > /workspace/03-history/answer-author.txt
```

(`echo` prints a text, and `>` sends what is printed into a file instead of to the screen. If the file exists, its old
content is replaced.)

To look at what you wrote, print the file: `cat /workspace/03-history/answer-author.txt`.

And note the hash at the start of that line, too. `git show` with that hash tells you what the person was doing, which is
what you would want to know before you write to them.

Why the full path? With `echo NAME > answer-author.txt`, typed while you are in the repository, the file lands inside
`trails`. Check finds it there too. But then `git status` shows a new file that has nothing to do with the trails.

Press **Check**.
:::

:::step{type=concept title="git log -S: when did this text come or go?"}
The water point is the harder case: the line is **gone**, so there is nothing left to blame. You need the commit in which
it disappeared.

`git log -S 'text'` (S for "string", a piece of text) lists every commit that changed **how many times** that text
appears in the files: the commit that added it, and the commit that removed it. Here is the search for another word:

```bash run
cd /workspace/03-history/trails
git log -S 'Lohagad' --oneline
```

```text
2d961f3 Add Lohagad
```

One commit: Lohagad was added once and never removed. For text that was added **and later removed**, `-S` lists both
commits, newest first, so the removal stands above the addition. Do not trust the order alone: open the commit with
`git show`, and look for your text behind a `-` (taken out) or a `+` (put in).

This is how teams answer "when did this feature disappear?" in a history of thousands of commits.
:::

:::step{type=task task=find_commit title="Your turn: which commit removed the water point?"}
The Rajmachi section used to have this line:

```text
- Water: Udhewadi village
```

Find the commit that **removed** it. Write its short hash (the first 7 characters are enough) in `answer-commit.txt`,
next to the trails folder, with the real hash in place of HASH:

```bash
echo HASH > /workspace/03-history/answer-commit.txt
```

Search for a piece of text that only that line has. You will find **two** commits: one put the line in, one took it out.
Open them, and decide which is which before you write.

The usual slip: **the commit that added the line.** Check recognises it and says so.

Press **Check**.
:::

:::step{type=example title="Worked example: find a bad commit by halves"}
`blame` and `-S` find a **text**. Often you have no text to look for. You only know that something is wrong today, and
that it was right a month ago: a page does not open, a total is wrong. There may be a thousand commits between the two,
and nobody wants to test them one by one.

`git bisect` (to bisect is to cut in two) finds the first wrong commit by halves. It gives you the commit in the middle,
and you test that one. If it is good, the mistake came later, and the older half is out. If it is bad, the newer half is
out. Then the same with the rest, until one commit is left.

Try it on a mistake that you know already, the 51 km, so you can see that the answer is right. First tell Git one bad
commit and one good one:

```bash run
cd /workspace/03-history/trails
git bisect start
git bisect bad
git bisect good 5e82d81
```

```text
status: waiting for both 'good' and 'bad' commits
status: waiting for 'good' commit(s), 'bad' commit known
Bisecting: 2 revisions left to test after this (roughly 2 steps)
[6d3d634f227b36a02f52c82f174eeb1647d7e63f] Fix Kalsubai's season
```

(`git bisect bad` without a hash means "the commit I am on is bad".) Git has now put the files of a commit halfway between
the two into your folder. Test it. Our test is one look at the distances; `grep` prints the lines of a file that contain
a word:

```bash run
grep Distance trails.md
```

```text
- Distance: 15 km
- Distance: 6 km
- Distance: 14 km
```

The first line is Rajmachi: 15 km, still right. Say so, and Git moves to the middle of what is left:

```bash run
git bisect good
grep Distance trails.md
```

```text
Bisecting: 0 revisions left to test after this (roughly 1 step)
[0912977b223a96474bca15b42573ccc80f35248a] Tidy up the Rajmachi section
- Distance: 15 km
- Distance: 6 km
- Distance: 14 km
- Distance: 8 km
```

Still 15 km, so this commit is good, too. (If it said 51 km, you would answer `git bisect bad`.)

```bash run
git bisect good
```

```text
28c3b1dc8543b7c604c9773e64f451745d97d4c8 is the first 'bad' commit
commit 28c3b1dc8543b7c604c9773e64f451745d97d4c8 (main)
Author: Ravi <ravi@trails.example>
Date:   Mon Nov 9 22:30:00 2026 +0530

    Update Rajmachi's distance

 trails.md | 2 +-
 1 file changed, 1 insertion(+), 1 deletion(-)
```

It is the commit that `blame` named, found with two tests. In a history of 1,000 commits, about 10 tests are enough,
because each test throws away half of what is left.

The last step is important. Your folder still shows an old commit, and `git status` says `You are currently bisecting`. Go
back to where you were:

```bash run
git bisect reset
```

```text
Previous HEAD position was 0912977 Tidy up the Rajmachi section
Switched to branch 'main'
```

If you ever get lost in the middle of a bisect, `git bisect reset` is also the way out.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Which command shows only the commits that touched `README.md`?
:::
- [ ] `git log README.md --oneline`
- [ ] `git log --oneline --author=README.md`
- [x] `git log --oneline -- README.md`
:::explain
Everything after `--` is a file name. Here it finds one commit, `fa60e0b Add the README`. Options must come before the
file name: `git log README.md --oneline` stops with `fatal: option '--oneline' must come before non-option arguments`.
`--author` looks at who made a commit, not at files.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
A line was deleted last month, and you want to know who deleted it. Which tool fits?
:::
- [ ] `git blame` on today's version of the file
- [x] `git log -S` with some text from that line
- [ ] `git status`, which lists the deleted lines
:::explain
Blame only shows lines that still exist. `-S` finds the commit in which the text disappeared, and its author. `git status`
knows only about changes that are not committed yet.
:::
:::

:::step{type=deep-dive title="Go deeper: comparing any two versions, and a bisect that runs by itself"}
**Compare any two commits.** `git diff 5e82d81 HEAD` shows everything that changed between them. With `--stat` you get a
summary instead:

```bash run
cd /workspace/03-history/trails
git diff --stat 5e82d81 HEAD
```

```text
 trails.md | 14 ++++++++++++--
 1 file changed, 12 insertions(+), 2 deletions(-)
```

`HEAD` always means "the commit you are on now", and `HEAD~2` means two commits before it.

**See a file as it was.** `git show 5e82d81:trails.md` prints the whole file as it was in that commit, and changes
nothing.

**Let a program do the testing.** `git bisect run` does the whole search alone, if a command can do the test for you. Git
runs the command on every commit that it tries. If the command succeeds, the commit is good; if it fails, the commit is
bad. Here the test is "there is no 51 km in trails.md". (`grep -q` searches without printing anything, `!` turns yes into
no, and `sh -c` makes one command of it all.)

```bash run
git bisect start HEAD 5e82d81
git bisect run sh -c '! grep -q "51 km" trails.md'
git bisect reset
```

It prints the same steps as before, and ends with the same commit, `28c3b1d`. A project with automatic tests puts its test
command there, and the search needs nobody.

**The history of one line.** `git log -L 4,4:trails.md` shows every commit that ever changed line 4 of `trails.md`, with
the diffs.

**Answer the reader.** You know what is wrong, who changed it, and in which commit. One thing is left: put it right.
`sed -i 's/old/new/' file` replaces a piece of text in a file, and the message names the commit that broke the line, so
that the next person who reads the history understands both:

```bash run
sed -i 's/51 km/15 km/' trails.md
git commit -am "Correct Rajmachi's distance: 28c3b1d swapped the digits"
```

(`-am` is `-a` and `-m` together: stage every changed file that Git tracks, and commit with this message. The message
stands in double quotes, because it has an apostrophe in it.)
:::

:::step{type=recap}
You can now:

- read and filter history with `git log`: one line each, by author, by file, with the changes;
- look inside any commit with `git show`, and leave the pager with `q`;
- find who last changed a line with `git blame`, and look at that commit;
- find when text appeared or disappeared with `git log -S`;
- find the commit that broke something with `git bisect`: start, bad, good, and `reset` at the end.

Next, chapter 4: branches, for working on something new without disturbing anyone.

:::photo{src="/lesson-images/git/git-03-notes.webp" alt="Handwritten notes about reading history: git log --oneline; git show HASH; git blame: who changed a line; git log -S: when text came or went; HEAD = where I am now" ai="true"}
One page of notes for this chapter.
:::
:::

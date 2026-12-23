:::step{type=story title="Things that must never be committed"}
Welcome to Part 4. Trails now has a small build step: a tool downloads its libraries into `node_modules/`, writes a
`build.log` every time it runs, and reads the maps API key from a file called `.env`. All three sit in the project
folder, untracked, one careless `git add .` away from being committed.

Each would be a different kind of trouble. `node_modules/` holds thousands of downloaded files that bloat every clone
and can be re-downloaded anytime. `build.log` changes on every build, cluttering every diff. And `.env` holds a
secret, which in a public repository can be found by bots within minutes.

Professional repositories protect themselves with a `.gitignore` file, set up on day one. And when a version is
finished and published, they mark it with a **tag**, so "the version we released on Friday" has a name forever. This
chapter is about those two habits.

:::mission
Make Git ignore dependencies, logs and secrets for good, and tag Trails' first release.
:::
:::

:::step{type=concept title=".gitignore: patterns Git pretends not to see"}
In chapter 6 you wrote one file name into a file called `.gitignore`, and Git left that file alone. The file can do more. It lists
**patterns**, one per line. Untracked files that match a pattern are left out of `git status`, and `git add .` does not stage them.
In the Trails repository, three things are waiting to be ignored:

```bash run
cd /workspace/13-good-habits/trails
git status --short
```

```text
?? .env
?? build.log
?? node_modules/
```

The patterns work like this:

| Pattern | Ignores |
|---|---|
| `build.log` | everything with exactly that name, in any folder |
| `*.log` | every name that ends in `.log`; the star stands for any characters |
| `build/` | a folder with that name, in any place, and everything inside it |
| `/todo.txt` | only the `todo.txt` at the top of the repository |
| `!keep.log` | an exception: do **not** ignore this one, even though a line above matched it |

The lines are read from top to bottom, and the last one that matches decides. So an exception must come **after** the pattern it
corrects. (And it cannot bring back a file inside an ignored folder: Git does not even look in there.)

The `.gitignore` file itself **is** committed, so the whole team, and every future clone, shares the same rules.

One important limit: **ignoring does not untrack.** A file that is already committed stays tracked, even if it matches a pattern, and
Git goes on recording its changes. To stop tracking it, take it out of Git and keep it on disk with `git rm --cached` (chapter 6), and
commit that.

**Check yourself:** you add `*.log` to `.gitignore`, but `old.log` was committed last week. Does Git ignore it? (No: it is tracked. `git
rm --cached old.log` first.)
:::

:::step{type=example title="Worked example: ignoring a build folder and temporary files"}
The practice repository has a folder that a build makes, `dist`, and two temporary files. One of the two, `keep.tmp`, holds Ravi's
measurements and must stay visible to Git:

```bash run
cd /workspace/13-good-habits/practice
git status --short
```

```text
?? dist/
?? keep.tmp
?? notes.tmp
```

Three rules do it. `printf` writes them into the file, one per line (`\n` ends a line); you can also write the file in the editor.

```bash run
printf 'dist/\n*.tmp\n!keep.tmp\n' > .gitignore
cat .gitignore
git status --short
```

```text
dist/
*.tmp
!keep.tmp
?? .gitignore
?? keep.tmp
```

1. `dist/` ignores the whole build folder.
2. `*.tmp` ignores every temporary file...
3. ...except `keep.tmp`, which the `!` brings back.

`git status` now shows only what matters: `keep.tmp`, and the new `.gitignore` itself. When you wonder **why** a file is ignored, ask:

```bash run
git check-ignore -v notes.tmp dist/site.html
```

```text
.gitignore:2:*.tmp      notes.tmp
.gitignore:1:dist/      dist/site.html
```

`-v` names the file, the line and the pattern that did it. Line 2 (`*.tmp`) ignores `notes.tmp`, and line 1 (`dist/`) ignores the page.

Finally, commit the rules, so that everybody has them:

```bash run
git add .gitignore
git commit -m 'Ignore the build folder and temporary files'
```

```text
[main 218ad55] Ignore the build folder and temporary files
 1 file changed, 3 insertions(+)
 create mode 100644 .gitignore
```
:::

:::step{type=predict title="Guess first"}
:::question
You add `.env` to `.gitignore` **after** `.env` was committed and pushed, with a real key in it. Is the key safe now?
:::
- [ ] Yes: from now on, Git ignores the file
- [ ] Yes, as soon as you also delete the file and commit that
- [x] No: Git still tracks it, and the server has the key
:::explain
Ignoring works only for untracked files, and the history keeps every version that was ever committed. A secret that was pushed must be
revoked and replaced by a new one. That is why `.gitignore` belongs in the very first commit.
:::
:::

:::step{type=task task=gitignore_files title="Your turn: ignore what must never be committed"}
In `/workspace/13-good-habits/trails`, make Git ignore:

- the folder `node_modules`, with everything in it;
- **every** file that ends in `.log`, not only today's `build.log`;
- the file `.env`.

Everyone on the team must get these rules. The three things themselves stay on disk.

You are done when `git status --short` prints nothing at all, and `git log --oneline -1` shows your commit with the rules. To see each
rule at work, ask `git check-ignore -v` about `build.log`, about `.env`, and about `node_modules/marked/index.js`.

The usual slip: **`git add .` before the rules are there.** Then all three are committed, and the rules come too late. Check says
`.env is already committed. Ignoring does not untrack`. Take them out of Git again, but not off the disk, and commit that. (For a folder,
`git rm --cached` needs `-r`, "with everything inside".)

To begin the chapter again, run `bash /lab/setup/13.sh`, then `cd /workspace/13-good-habits/trails`.

Press **Check**.
:::

:::step{type=concept title="Tags: names for releases"}
A **tag** is a name for one commit, like a branch that never moves. Teams tag the commit they release: `v1.0`,
`v1.1`, `v2.0`. Months later, "what exactly was in 1.0?" is one command away, and fixing a bug in an old release
starts from its tag.

Tags are milestones. This is the Zero Mile Stone in Nagpur, from the time when British surveyors measured India. Distances to other cities are carved into it: a fixed point that everyone could measure from. A tag like v1.0 is a fixed point in history in the same way.

:::photo{src="/lesson-images/git/zero-mile-stone.webp" alt="A tall sandstone pillar and four stone horse statues in a small garden in Nagpur, with trees behind" credit="Rajatchakks" license="CC BY-SA 4.0" source="https://commons.wikimedia.org/wiki/File:Zero_Mile_The_Geographical_Center_of_India.jpg"}
The Zero Mile Stone, Nagpur.
:::

There are two kinds:

- A **lightweight** tag is just a name pointing at a commit, like a branch file in `.git/refs/tags`.
- An **annotated** tag is a real object (chapter 12's fourth kind) with its own author, date and message. Releases
  should be annotated: they record who released what, when, and why.

Make one of each in the practice repository. `-a` stands for "annotated", and a plain `git tag` lists the tags:

```bash run
cd /workspace/13-good-habits/practice
git tag quick
git tag -a v0.1 -m 'Preview release'
git tag
```

```text
quick
v0.1
```

```bash run
git cat-file -t quick
git cat-file -t v0.1
```

```text
commit
tag
```

`quick` points straight at a commit; `v0.1` is an object of its own. `git show` prints the tag's own details first, and then the commit it
marks (press `q` if the pager waits):

```bash run
git show --stat v0.1
```

```text
tag v0.1
Tagger: Learner <learner@trails.example>
Date:   Wed Dec 23 21:26:40 2026 +0000

Preview release

commit 218ad55f34d5e29d458544c94b950634878d264f (HEAD -> main, tag: v0.1, tag: quick)
Author: Learner <learner@trails.example>
Date:   Wed Dec 23 21:26:39 2026 +0000

    Ignore the build folder and temporary files

 .gitignore | 3 +++
 1 file changed, 3 insertions(+)
```

One surprise is worth knowing now: **a plain `git push` does not push tags.** You push a tag by its name (or all of them with `git push
--tags`):

```bash run
git push
git push origin v0.1
```

The last line of the answer:

```text
 * [new tag]         v0.1 -> v0.1
```

**Repairing a tag.** Suppose the preview was not this commit. It was the one before, "Add tips". A tag marks the commit you are on, unless
you give it another one: write the commit's hash at the end. But the name is taken, here and on the server:

```bash run
git log --oneline
git tag -a v0.1 -m 'Preview release' c7418e7
```

```text
218ad55 (HEAD -> main, tag: v0.1, tag: quick, origin/main) Ignore the build folder and temporary files
c7418e7 Add tips
b9157ff Add the README
fatal: tag 'v0.1' already exists
```

So delete the wrong tag in both places, first on the server and then here. Then tag the right commit, and push the tag again:

```bash run
git push origin --delete v0.1
git tag -d v0.1
git tag -a v0.1 -m 'Preview release' c7418e7
git push origin v0.1
git log --oneline
```

The answers say `[deleted]         v0.1`, `Deleted tag 'v0.1'`, and `[new tag]         v0.1 -> v0.1`. And the history shows the tag at its
new place:

```text
218ad55 (HEAD -> main, tag: quick, origin/main) Ignore the build folder and temporary files
c7418e7 (tag: v0.1) Add tips
b9157ff Add the README
```

Do this only while nobody uses the tag yet. Whoever fetched it before keeps the old one, and does not notice. If a release is already out,
leave its tag alone and publish a new version, such as `v0.1.1`.
:::

:::step{type=task task=tag_release title="Your turn: tag the first release"}
In `/workspace/13-good-habits/trails`, the commit **"Ready for the first release"** is version 1.0 of the website. Mark exactly this commit
with a tag called `v1.0`. It is a release, so the tag must record who tagged it, when, and with which message.

You are done when `git show --stat v1.0` begins with `tag v1.0`, `Tagger: Learner` and your message, and then shows the commit "Ready for
the first release". (The `trails` folder of this chapter has no server, so there is nothing to push.)

The usual slips:

- **Tagging the wrong commit.** After the `.gitignore` task you are one commit further. Without a hash at the end, the tag marks that one,
  and Check says `v1.0 points at the wrong commit`.
- **Making a lightweight tag.** It has no tagger and no message. Check asks for an annotated one.

In both cases, `git tag -d v1.0` deletes the tag, and you tag again.

Press **Check**.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Which `.gitignore` ignores every `.log` file, but not `keep.log`?
:::
- [x] First `*.log`, then `!keep.log`
- [ ] First `!keep.log`, then `*.log`
- [ ] Only `!keep.log`
:::explain
The last line that matches decides. So the exception comes after the general pattern. The other way round, `*.log` has the last word, and
`keep.log` is ignored, too.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
You tagged `v1.0` and ran `git push`. Your teammate fetches, and does not see the tag. Why?
:::
- [ ] Tags stay on the computer where they were made
- [x] A plain `git push` does not send tags
- [ ] Your teammate has to clone the repository again
:::explain
You push a tag by its name, `git push origin v1.0`, or all of them with `git push --tags`. Once it is on the server, everyone who fetches
gets it.
:::
:::

:::step{type=deep-dive title="Go deeper: version numbers, release notes and global ignores"}
**Semantic versioning.** Many projects number their releases MAJOR.MINOR.PATCH. A patch (1.0.1) fixes bugs, a minor version (1.1.0) adds
features without breaking anything, and a major version (2.0.0) may break things that worked before. With a tag such as `v1.4.2`, anyone
can check out exactly that version.

**Release notes from history.** `git log --oneline v1.0..v1.1` lists every commit between two releases. That is the raw material for
release notes, and one more reason for clear commit messages. Hosting platforms turn tags into release pages with archives to download.

**Templates and global ignores.** GitHub keeps ready-made `.gitignore` templates for most languages. Files that only your own computer
makes (an editor's settings, `.DS_Store` on macOS) do not belong in every project's `.gitignore`. Write them into your **own** ignore file,
`~/.config/git/ignore`: Git reads it for all your repositories. (`~` is your home folder.)

**Secret scanning.** Tools such as gitleaks, and the scanners built into hosting platforms, look for keys in commits before or after they
are pushed. They are a safety net; `.gitignore` is the fence.
:::

:::step{type=recap}
You can now:

- keep dependencies, logs and secrets out of history with a committed `.gitignore`, using names, `*`, folders and `!`;
- find out why a file is ignored with `git check-ignore -v`, and remember that ignoring does not untrack;
- tag a release with an annotated tag, `git tag -a v1.0 -m ...`, on any commit;
- push tags, by name or with `--tags`, and replace a tag that marks the wrong commit.

Next, chapter 14, the capstone: rescue a messy repository and ship a release.

:::photo{src="/lesson-images/git/git-13-notes.webp" alt="Handwritten notes about good habits: .gitignore: node_modules/, *.log; ignoring does not untrack; git tag -a v1.0 -m ...; git push origin v1.0; secrets: never commit them" ai="true"}
One page of notes for this chapter.
:::
:::

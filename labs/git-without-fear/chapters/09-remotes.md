:::step{type=story title="Three laptops, one website"}
Welcome to Part 3: working with others. Until now, every repository lived on one machine. But Trails is written by
three people, on three laptops. How does Ravi's new trail reach Asha? How does Meera's fix reach the website?

The answer is a shared copy that everyone can reach: a **remote**, usually on a server such as GitHub, GitLab or a
company's own Git server. Everyone **pushes** their new commits to it and **pulls** everyone else's from it.
Remember chapter 1: every copy is a full copy. The server is not special to Git; it is simply the copy the team
agreed to share through.

Keeping full copies in more than one place is the oldest way to keep something safe. The Svalbard Global Seed Vault, dug into an Arctic mountain, keeps copies of seeds from gene banks around the world. In 2020 GitHub stored a copy of public open-source code in the Arctic World Archive, in another mountain nearby.

:::photo{src="/lesson-images/git/seed-vault.webp" alt="The narrow concrete entrance of the Svalbard Global Seed Vault sticking out of a snowy mountainside, with people in orange suits" credit="Dag Endresen" license="CC BY 3.0" source="https://commons.wikimedia.org/wiki/File:Svalbard_Global_Seed_Vault_is_well_guarded.jpg"}
The Svalbard Global Seed Vault.
:::

In this lab, a folder plays the server: `/workspace/09-remotes/server`, standing in for GitHub. The commands and their
answers are the same as with a real server, only faster, and nobody asks you to sign in.

:::mission
Bring Ravi's new commit into your copy, then push a trail of your own on top of it.
:::
:::

:::step{type=concept title="Remotes, origin, and remote-tracking branches"}
Ravi has a new laptop and needs the website on it. One command gives him a complete copy: `git clone ADDRESS FOLDER`. Play
Ravi for a moment:

```bash run
cd /workspace/09-remotes
git clone server/practice.git ravi
cd ravi
git log --oneline
```

```text
Cloning into 'ravi'...
done.
4a973c2 (HEAD -> main, origin/main, origin/HEAD) Add the README and two trails
```

(If Git says that `ravi` already exists, you have done this before: go on.) A clone is a full copy, with every file and every
commit. It also remembers where it came from, under the name **origin**. Your own copy, `practice`, was made in the same way
before you came:

```bash run
cd /workspace/09-remotes/practice
git remote -v
```

```text
origin  /workspace/09-remotes/server/practice.git (fetch)
origin  /workspace/09-remotes/server/practice.git (push)
```

On GitHub the address would look like `https://github.com/trails-team/trails.git`; here it is a folder. Now list every branch,
the remote ones too (`-a`, "all"):

```bash run
git branch -a
```

```text
* main
  remotes/origin/HEAD -> origin/main
  remotes/origin/main
```

`main` is your branch. `origin/main` is a **remote-tracking branch**: your copy's memory of where the server's main was, the
last time you talked to the server. You never commit on it, and it does not move by itself. (The line with `origin/HEAD` only
says which branch is the server's main one.)

Three commands move commits between the copies:

| Command | What it does |
|---|---|
| `git fetch` | downloads new commits from the server and updates `origin/main`; your `main` does not change |
| `git pull` | does a fetch, and then brings the new commits of `origin/main` into your branch as well |
| `git push` | uploads your new commits, and moves the server's main to your newest one |

:::diagram{name="git-push-pull"}
fetch downloads into origin/main, pull also merges into main, push uploads your commits to the server.
:::

**Check yourself:** after `git fetch`, has your `main` changed? (No: only `origin/main` moved. Your files are untouched until
you pull or merge.)
:::

:::step{type=try title="Is the server ahead of you?"}
Meera has written a page with tips and committed it on her laptop. Her copy is the folder `meera`. Play her, and push the
page:

```bash run
cd /workspace/09-remotes/meera
git push
```

Git first prints some lines about counting and compressing. The last two are the ones that matter:

```text
To /workspace/09-remotes/server/practice.git
   4a973c2..bd45496  main -> main
```

The server's main moved from `4a973c2` to Meera's commit, `bd45496`. Now go back to your own copy, and ask whether there is
anything new:

```bash run
cd /workspace/09-remotes/practice
git status
```

```text
On branch main
Your branch is up to date with 'origin/main'.

nothing to commit, working tree clean
```

"Up to date"? `git status` does not talk to the server. It compares your branch with `origin/main`, and that is an old memory.
Refresh the memory, and ask again:

```bash run
git fetch
git status
```

After some lines that begin with `remote:` (the server counts, too), you see:

```text
From /workspace/09-remotes/server/practice
   4a973c2..bd45496  main       -> origin/main
On branch main
Your branch is behind 'origin/main' by 1 commit, and can be fast-forwarded.
  (use "git pull" to update your local branch)

nothing to commit, working tree clean
```

The fetch moved `origin/main`, and now Git knows that you are one commit behind. Which commit is it? `main..origin/main` means
"what is on origin/main and not on main":

```bash run
git log --oneline main..origin/main
```

```text
bd45496 (origin/main, origin/HEAD) Add a tips page
```

Fetching is always safe: it never changes your work. So a good habit is to fetch, look, and then take the commits in:

```bash run
git pull
```

```text
Updating 4a973c2..bd45496
Fast-forward
 tips.md | 3 +++
 1 file changed, 3 insertions(+)
 create mode 100644 tips.md
```

A fast-forward (chapter 4): you had no commits of your own, so your `main` simply slid forward to Meera's commit. Her page is
in your folder now.
:::

:::step{type=task task=pull_changes title="Your turn: bring in Ravi's commit"}
Now the Trails website itself. Your copy of it is this folder:

```bash run
cd /workspace/09-remotes/trails
git status
```

It says that you are up to date. But since you cloned it, Ravi has pushed a commit. Find out what he added, without changing
your own branch yet. Then bring his commit into your `main`.

You are done when `git log --oneline -1` shows `Add Harishchandragad`, and `git status` says that your branch is up to date.

The usual slip: **stopping after the fetch.** Then the commit is in your copy, but only on `origin/main`. `git status` says
`Your branch is behind 'origin/main' by 1 commit`, and `trails.md` has no Harishchandragad yet.

Press **Check**.
:::

:::step{type=example title="Worked example: a push the server refuses"}
Pushing is how your commits reach everyone. But the server refuses a push that would **throw away** commits that it has and
you do not. This happens in every team, so make it happen here. First Meera adds a safety tip and pushes it:

```bash run
cd /workspace/09-remotes/meera
echo '- Tell someone where you are going.' >> tips.md
git commit -am 'Add a safety tip'
git push
```

At the same time you start a page for maps, in your own copy. You do not know about her commit:

```bash run
cd /workspace/09-remotes/practice
echo '# Maps' > maps.md
git add maps.md
git commit -m 'Start a page for maps'
git push
```

```text
[main 26004be] Start a page for maps
 1 file changed, 1 insertion(+)
 create mode 100644 maps.md
To /workspace/09-remotes/server/practice.git
 ! [rejected]        main -> main (fetch first)
error: failed to push some refs to '/workspace/09-remotes/server/practice.git'
hint: Updates were rejected because the remote contains work that you do not
hint: have locally. This is usually caused by another repository pushing to
hint: the same ref. If you want to integrate the remote changes, use
hint: 'git pull' before pushing again.
hint: See the 'Note about fast-forwards' in 'git push --help' for details.
```

**Rejected** is protection, not failure. If the server accepted your push, Meera's safety tip would vanish from main. The hint
says what to do: pull first.

```bash run
git pull
```

Git downloads her commit. Then it stops, with a question:

```text
hint: You have divergent branches and need to specify how to reconcile them.
hint: You can do so by running one of the following commands sometime before
hint: your next pull:
hint:
hint:   git config pull.rebase false  # merge
hint:   git config pull.rebase true   # rebase
hint:   git config pull.ff only       # fast-forward only
hint:
hint: You can replace "git config" with "git config --global" to set a default
hint: preference for all repositories. You can also pass --rebase, --no-rebase,
hint: or --ff-only on the command line to override the configured default per
hint: invocation.
fatal: Need to specify how to reconcile divergent branches.
```

"Divergent" means that both sides moved: you have a commit that the server does not have, and the server has one that you do not
have. A fast-forward is not possible any more, and Git does not choose for you. There are two ways to bring the two sides
together: a merge commit (chapter 4), or a rebase, which puts your commit on top of hers (chapter 11). In this course you merge.
`--no-rebase` says so:

```bash run
git pull --no-rebase --no-edit
git log --oneline --graph -4
```

```text
Merge made by the 'ort' strategy.
 tips.md | 1 +
 1 file changed, 1 insertion(+)
*   c87c8bc (HEAD -> main) Merge branch 'main' of /workspace/09-remotes/server/practice
|\
| * 6cfbed2 (origin/main, origin/HEAD) Add a safety tip
* | 26004be Start a page for maps
|/
* bd45496 Add a tips page
```

Your main now has everything that the server has, plus your own work. So the push is accepted:

```bash run
git push
```

```text
To /workspace/09-remotes/server/practice.git
   6cfbed2..c87c8bc  main -> main
```

1. `6cfbed2..c87c8bc` says that the server's main moved forward, from Meera's commit to your merge. Nothing was lost. (Your
   hashes are other ones.)
2. `--no-edit` accepted the message that Git suggests. Without it, nano opens: **Ctrl+O** and **Enter** save the message,
   **Ctrl+X** leaves.
3. If both of you had changed the same lines, the pull would have stopped with a conflict. You would resolve it as in
   chapter 5, and then push.

So that Git does not ask again, answer its question once, for all your repositories:

```bash run
git config set --global pull.rebase false
```

From now on a plain `git pull` makes a merge commit when it has to.
:::

:::step{type=predict title="Guess first"}
:::question
Your push is rejected with "Updates were rejected because the remote contains work that you do not have locally". What is the
right next step?
:::
- [ ] `git push --force`, so that the server takes your version
- [x] `git pull`, and then `git push` again
- [ ] Delete your copy and clone the repository again
:::explain
The server has commits that you do not have. Pull them in (and resolve a conflict, if there is one). Then your push adds to them
instead of replacing them. Force would throw your teammate's work off the server's main.
:::
:::

:::step{type=task task=push_work title="Your turn: push a trail"}
Go on in `/workspace/09-remotes/trails`. You walked to the fort of Visapur, and the website should have it. Add this section to
the end of `trails.md`, with an empty line before it:

```text
## Visapur
- Distance: 9 km
- Difficulty: moderate
```

Commit it on `main` with a clear message, and share it with the team.

You are done when `git log --oneline -1 origin/main` shows your commit, and `git status` says `Your branch is up to date with
'origin/main'`.

The usual slips:

- **Committing but not pushing.** Check says `Visapur is committed but not pushed yet`. The clue is in `git status`: `Your
  branch is ahead of 'origin/main' by 1 commit`.
- **Adding Visapur before you have Ravi's commit.** The push is refused, as in the worked example, and the pull stops with a
  conflict in `trails.md`. Ravi's trail and yours were both added at the same place, the end of the file:

```text
<<<<<<< HEAD
## Visapur
- Distance: 9 km
- Difficulty: moderate
=======
## Harishchandragad
- Distance: 14 km
- Difficulty: hard
>>>>>>> 312f52accc7049c5a7b2d769267c122f158468a6
```

  Both trails are right, so keep both, as in chapter 5. Delete the three marker lines, put an empty line between the two
  sections, stage the file, commit, and push.

To begin the chapter again, run `bash /lab/setup/09.sh`, then `cd /workspace/09-remotes/trails`.

Press **Check**. It looks at the server's copy.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
What is `origin/main`?
:::
- [ ] The server's main, exactly as it is right now
- [ ] A branch where you commit before you push
- [x] Your copy's memory of the server's main
:::explain
It moves only when you talk to the server: with a fetch, a pull or a push. `git fetch` refreshes it without touching your own
branches.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
What is the difference between `git fetch` and `git pull`?
:::
- [x] `fetch` only downloads; `pull` also updates your branch
- [ ] `fetch` uploads your commits; `pull` downloads the others'
- [ ] `fetch` takes a single file; `pull` takes the whole branch
:::explain
A pull is a fetch, followed by a fast-forward or a merge into your branch. Fetch first when you want to look before anything
changes.
:::
:::

:::step{type=deep-dive title="Go deeper: upstreams, pull with rebase, and real servers"}
**Upstream branches.** When you clone, your `main` is linked to `origin/main`, its **upstream**. That is why a plain `git pull`
and `git push` know where to go. A new branch has no upstream until you push it with `-u` (chapter 10).

**Pull with a rebase.** Instead of making a merge commit, `git pull --rebase` replays your own commits on top of the server's, and
the history stays a straight line (chapter 11 explains rebase). Many teams set it as their default: `pull.rebase true`. Others
choose `pull.ff only`: then a pull never does more than a fast-forward, and stops when both sides moved.

**Real servers.** On GitHub or GitLab you clone with an HTTPS address and sign in, or with SSH and a key that you add to your
account (`ssh-keygen` makes one; you upload the public half). Everything else in this chapter is the same.

**Several remotes.** A repository can have more than one remote. `git remote add upstream URL` is common when you contribute to
someone else's project from your own copy on the server, a **fork**.
:::

:::step{type=recap}
You can now:

- explain remotes, `origin`, and remote-tracking branches like `origin/main`;
- see whether the server is ahead with `git fetch`, `git status` and `git log main..origin/main`;
- bring others' work in with `git pull`, and share yours with `git push`;
- handle a rejected push the right way: pull, resolve if you must, push;
- tell Git once how a pull should bring two sides together, with `pull.rebase`.

Next, chapter 10: a pull request, end to end.

:::photo{src="/lesson-images/git/git-09-notes.webp" alt="Handwritten notes about remotes: origin = where you cloned from; fetch: download only; pull = fetch + merge; push: upload your commits; rejected? pull, then push" ai="true"}
One page of notes for this chapter.
:::
:::

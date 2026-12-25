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
In this chapter one machine plays several. Here is who is who in `/workspace/09-remotes`:

| Folder | What it plays |
|---|---|
| `server` | the server, with one shared repository for each project: `practice.git` and `trails.git` |
| `practice` | **your** laptop, for trying things |
| `meera` | Meera's laptop, with the same project as `practice`. Now and then you play her for a few commands |
| `trails` | **your** copy of the Trails website, for the tasks |

Look at the folder at the end of your prompt when you are not sure whom you are playing.

Now Ravi has a new laptop, too, and needs the project on it. One command gives him a complete copy: `git clone ADDRESS
FOLDER`. Play Ravi for this one look:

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
before you came. `git remote` lists the names it remembers, and `-v` ("verbose", which means "say more") shows their
addresses, too:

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

Follow two commits through both copies: `bd45`, which Meera makes on her laptop, and `9866`, which you make on yours. The
names in brackets are the labels, and they stand behind the commit they point at. You will do all of this yourself in the
next steps.

:::trace{title="Meera's commit comes in, yours goes out"}
| command | on the server | in your copy | note |
|---|---|---|---|
| (the start) | 4a97 [main] | 4a97 [main, origin/main] | You have just cloned, so both copies are the same. |
| Meera: git push | 4a97, bd45 [main] | 4a97 [main, origin/main] | The server has a new commit. Your copy cannot know that yet, so its origin/main is out of date. |
| you: git fetch | 4a97, bd45 [main] | 4a97 [main], bd45 [origin/main] | Her commit is in your copy now, and origin/main has moved to it. Your main and your files are as before. |
| you: git pull | 4a97, bd45 [main] | 4a97, bd45 [main, origin/main] | Your main has moved, too. Her page is in your folder. |
| you: git commit | 4a97, bd45 [main] | 4a97, bd45 [origin/main], 9866 [main] | A new commit of yours. Only your main moves, and the server knows nothing about it. |
| you: git push | 4a97, bd45, 9866 [main] | 4a97, bd45, 9866 [main, origin/main] | Your commit is on the server. Both copies are the same again. |
:::

So `fetch` moves only `origin/main`, `pull` moves your `main` as well, and `push` moves the server's `main`.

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
[main 98664df] Start a page for maps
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

Your commit is safe, and so is hers: nothing was merged and nothing was changed. The next step answers the question.

(Did nano open instead, with a message that begins with `Merge branch`? Then you have done this chapter before, and your
settings have the answer already. Leave nano with **Ctrl+X**. The merge is made, and the next step explains it.)
:::

:::step{type=example title="Both sides moved: three answers to git pull"}
"Divergent" means that both sides moved: you have a commit that the server does not have, and the server has one that you do not
have. A fast-forward is not possible any more, and Git does not choose for you. You can give it one of three answers:

| Your answer | What the pull does then | For this one pull | As a setting, for every pull |
|---|---|---|---|
| **merge** | it joins both sides with a merge commit (chapter 4) | `git pull --no-rebase` | `pull.rebase false` |
| **rebase** | it puts your own commits on top of the server's, so the history stays one straight line (chapter 11) | `git pull --rebase` | `pull.rebase true` |
| **stop** | it does a fast-forward or nothing: you look first, and then you decide | `git pull --ff-only` | `pull.ff only` |

No answer loses anybody's work. They differ in how the history looks afterwards. Try all three, the careful one first:

```bash run
cd /workspace/09-remotes/practice
git pull --ff-only
```

```text
hint: Diverging branches can't be fast-forwarded, you need to either:
hint:
hint:   git merge --no-ff
hint:
hint: or:
hint:
hint:   git rebase
hint:
hint: Disable this message with "git config set --global advice.diverging false"
fatal: Not possible to fast-forward, aborting.
```

"Aborting" means that it stopped before it changed anything. Now the answer that this course uses, a merge:

```bash run
git pull --no-rebase --no-edit
git log --oneline --graph -4
```

```text
Merge made by the 'ort' strategy.
 tips.md | 1 +
 1 file changed, 1 insertion(+)
*   b0c31e2 (HEAD -> main) Merge branch 'main' of /workspace/09-remotes/server/practice
|\
| * 64087de (origin/main, origin/HEAD) Add a safety tip
* | 98664df Start a page for maps
|/
* bd45496 Add a tips page
```

Your main now has everything that the server has, plus your own work. So the push is accepted:

```bash run
git push
```

```text
To /workspace/09-remotes/server/practice.git
   64087de..b0c31e2  main -> main
```

1. `64087de..b0c31e2` says that the server's main moved forward, from Meera's commit to your merge. Nothing was lost. (Your
   hashes are other ones.)
2. `--no-edit` accepted the message that Git suggests. Without it, nano opens: **Ctrl+O** and **Enter** save the message,
   **Ctrl+X** leaves.
3. If both of you had changed the same lines, the pull would have stopped with a conflict. You would resolve it as in
   chapter 5, and then push.

**The same once more, with a rebase.** Meera takes your merge in, and adds another tip:

```bash run
cd /workspace/09-remotes/meera
git pull
echo '- Turn back in time.' >> tips.md
git commit -am 'Add a tip about time'
git push
```

At the same time you write a line about the way to Rajmachi. This time you pull with `--rebase`:

```bash run
cd /workspace/09-remotes/practice
echo 'Rajmachi: from Lonavala' >> maps.md
git commit -am 'Say how to reach Rajmachi'
git pull --rebase
git log --oneline --graph -3
```

Without the lines about counting, the answers are:

```text
[main 9fbde06] Say how to reach Rajmachi
 1 file changed, 1 insertion(+)
From /workspace/09-remotes/server/practice
   b0c31e2..75cbad0  main       -> origin/main
Successfully rebased and updated refs/heads/main.
* 1d04ae9 (HEAD -> main) Say how to reach Rajmachi
* 75cbad0 (origin/main, origin/HEAD) Add a tip about time
*   b0c31e2 Merge branch 'main' of /workspace/09-remotes/server/practice
|\
```

There is no merge commit this time: your commit stands on top of hers, in one straight line. Look at its hash, though. It was
`9fbde06`, and now it is `1d04ae9`. Git took your commit off, and made it again in the new place. Chapter 11 shows how that
works, and when you must not do it. Share it:

```bash run
git push
```

```text
To /workspace/09-remotes/server/practice.git
   75cbad0..1d04ae9  main -> main
```

Which answer is right? The one that your team has agreed on. So that Git does not ask again, answer once for all your
repositories. In this course you merge:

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
- **A single `>`.** `>>` adds to the end of a file, and `>` replaces all of it. Then Visapur is the only trail that is left, and the push
  sends that to everybody. `git diff` before the commit shows it: only lines with a `+` in front should be there.
- **Pushing but not committing.** Git answers `Everything up-to-date`, although you have written the section: a push sends
  commits, and your lines are not in one yet. Commit `trails.md`, then push.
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

:::step{type=try title="Put your own project on a server"}
So far the project was on the server first, and you cloned it. With a project of your own it is the other way round: it
lives on your computer, and you want a copy on GitHub, on GitLab, or on a server at work. Four steps lead there:

1. Your project is a repository with at least one commit.
2. On the server, you make a new repository, completely **empty**.
3. You tell your repository the address of that new one.
4. You push. The first time, you add `-u`.

Do it here once, with a packing list for the next trek. First the project itself:

```bash run
mkdir -p /workspace/09-remotes/packing-list
cd /workspace/09-remotes/packing-list
git init
echo '- Torch' > list.md
git add list.md
git commit -m 'Start the packing list'
```

```text
Initialized empty Git repository in /workspace/09-remotes/packing-list/.git/
[main (root-commit) 1fb0be3] Start the packing list
 1 file changed, 1 insertion(+)
 create mode 100644 list.md
```

Now the empty repository on the server. On GitHub this is a button, **New repository**. Here you play the server yourself:

```bash run
git init --bare ../server/packing-list.git
```

```text
Initialized empty Git repository in /workspace/09-remotes/server/packing-list.git/
```

(`--bare` makes a repository without a working folder, because nobody edits files on a server. `practice.git` and
`trails.git` are bare, too.) Your own repository knows nothing about it yet. `git remote add NAME ADDRESS` tells it, and
the usual name is `origin`:

```bash run
git remote add origin ../server/packing-list.git
git remote -v
```

```text
origin  ../server/packing-list.git (fetch)
origin  ../server/packing-list.git (push)
```

Now push. `-u` also links your `main` with the server's `main`, its **upstream**, so that a plain `git push` and `git pull`
know where to go from now on. A clone has this link from the beginning; here you make it yourself:

```bash run
git push -u origin main
git status
```

```text
To ../server/packing-list.git
 * [new branch]      main -> main
branch 'main' set up to track 'origin/main'.
On branch main
Your branch is up to date with 'origin/main'.

nothing to commit, working tree clean
```

`git status` compares your branch with `origin/main` now, so the link works. From here on, everything is as you know it.

**On your own computer, with GitHub.** This part is for the day you need it: the lab machine has no internet. The four
steps are the same, and three things are different.

**The empty repository.** Sign in at github.com, open the **+** menu at the top right, and choose **New repository**. Give
it a name, and tick nothing else: no README, no `.gitignore`, no license. Each of them would be a commit that you do not
have, and your first push would be refused.

**The address.** GitHub shows it on the page of the new repository:

```bash
git remote add origin https://github.com/YOUR-NAME/packing-list.git
git push -u origin main
```

**Signing in.** At the first push, GitHub wants to know who you are. It has not accepted your account password there since
August 2021, even though the question still says "Password". Choose one of these ways:

| Way | What you do |
|---|---|
| **Git Credential Manager** | It comes with Git for Windows; on a Mac, install it with `brew install --cask git-credential-manager`. A browser window opens, you sign in there once, and it remembers you |
| **A token** | On github.com, open Settings, Developer settings, Personal access tokens, and make a token for this repository that may read and write its contents. Paste it where Git asks for the password |
| **An SSH key** | `ssh-keygen -t ecdsa -b 384 -C "you@example.com"` makes two files that belong together. Copy the text of the one that ends in `.pub` into Settings, SSH and GPG keys. Use the address `git@github.com:YOUR-NAME/packing-list.git`. To test the key: `ssh -T git@github.com` answers `Hi YOUR-NAME! You've successfully authenticated` |

A token is a password, so never write it into a file of the repository (chapter 6). And of the two key files, only the one
that ends in `.pub` ever leaves your computer.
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

:::step{type=deep-dive title="Go deeper: which branch goes where, and more than one remote"}
**Which branch goes where.** Every branch can have an upstream, the branch on the server that `git pull` and `git push` use.
`git branch -vv` (twice "verbose") shows it in square brackets:

```bash run
cd /workspace/09-remotes/packing-list
git branch -vv
```

```text
* main 1fb0be3 [origin/main] Start the packing list
```

A new branch has no upstream until you push it with `-u`. If you forget, Git stops with `The current branch ... has no
upstream branch` and prints the command that sets it. On your own computer you can also say once that Git should do this by
itself: `git config --global push.autoSetupRemote true`.

**A wrong address.** Did you make a mistake in `git remote add`? A second try answers `error: remote origin already exists.`
Change the address that is there: `git remote set-url origin NEW-ADDRESS`.

**Several remotes.** A repository can have more than one remote, each with its own name. You need that when you contribute to
someone else's project from your own copy on the server, a **fork**. Then `origin` is your fork, and `upstream` is the
original. You will try it in chapter 10.

**When a fetch forgets nothing.** Remote-tracking branches stay in your copy even after somebody has deleted the branch on
the server. `git fetch --prune` fetches as usual and removes those old memories.
:::

:::step{type=recap}
You can now:

- explain remotes, `origin`, and remote-tracking branches like `origin/main`;
- see whether the server is ahead with `git fetch`, `git status` and `git log main..origin/main`;
- bring others' work in with `git pull`, and share yours with `git push`;
- handle a rejected push the right way: pull, resolve if you must, push;
- give one of three answers when both sides have moved: merge, rebase or stop, once or for always;
- put a project of your own on a server: an empty repository there, `git remote add origin`, `git push -u origin main`, and
  a token or a key to sign in.

Next, chapter 10: a pull request, end to end.

:::photo{src="/lesson-images/git/git-09-notes.webp" alt="Handwritten notes about remotes: origin = where you cloned from; fetch: download only; pull = fetch + merge; push: upload your commits; rejected? pull, then push" ai="true"}
One page of notes for this chapter.
:::
:::

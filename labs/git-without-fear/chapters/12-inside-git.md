:::step{type=story title="How can Git be so sure?"}
You have used Git for eleven chapters, and it has done some remarkable things. It knew instantly that a file was
unchanged across a hundred commits. It found a "lost" commit weeks later. It guaranteed that the history on your
laptop and on the server are the same, down to the last character. How?

There is no magic, and the explanation is beautiful. Inside the `.git` folder, everything is made of just **three
kinds of object**, each named by a fingerprint of its own content. Once you see them, Git stops being a list of
commands to memorise and becomes a small, simple machine you understand.

This chapter opens `.git` and looks at real objects with Git's own low-level commands. Nothing here can break
anything: these commands only read.

:::mission
Find the tree of the last commit, and the blob that holds `trails.md`, by following the objects yourself.
:::
:::

:::step{type=concept title="Three kinds of object, named by their content"}
Everything Git stores is an **object**, and there are three kinds that matter:

| Object | Holds | Like |
|---|---|---|
| **blob** | the content of one file, nothing else (not even its name) | the text on a page |
| **tree** | a list of names, each pointing at a blob (a file) or another tree (a folder) | a folder's table of contents |
| **commit** | one tree (the whole folder at that moment), the parent commit(s), the author, the date and the message | the photo, with its caption |

And every object's name is its **hash**: a 40-character fingerprint computed from its content with an algorithm
called SHA-1. The same content always gives the same hash; change one character, and the hash is completely
different. That one idea explains a great deal:

- **Unchanged files cost nothing.** A file that did not change has the same content, so the same blob; a new commit
  just points at the existing blob again.
- **Corruption cannot hide.** If a single bit of an object changed on disk, its content would no longer match its
  name, and Git would notice.
- **A commit's hash covers its whole history.** A commit contains its tree's hash and its parent's hash. The parent
  contains the hash of its own parent, and so on. Change anything anywhere in the past, and every hash after it changes.
  Structures like this, where a hash is made from other hashes, are called **Merkle trees**, after the computer
  scientist Ralph Merkle.

A hash works like a fingerprint: tiny compared with the thing it identifies, different for every one, and easy to check at any time.

:::photo{src="/lesson-images/git/fingerprint-card.webp" alt="A fingerprint record card with rows of black inked fingerprints, lying on a laptop keyboard" credit="cogdogblog" license="CC BY 2.0" source="https://commons.wikimedia.org/wiki/File:2013-365-17_Printed_(8390841733).jpg"}
A fingerprint card.
:::

:::diagram{name="git-objects"}
A commit points at a tree and its parent; a tree points at blobs and other trees; every name is a hash of the content.
:::

**Check yourself:** two different files in your project have exactly the same content. How many blobs does Git
store? (One: same content, same hash, same blob.)
:::

:::step{type=example title="Worked example: from a commit down to a file"}
The practice repository of this chapter is tiny: one commit, with the file `tips.md` and the folder `maps`. Git has a low-level
command that shows objects, `git cat-file`. With `-t` it prints an object's type, and with `-p` it prints the object itself.

Start at the commit. `git rev-parse` turns a name such as `HEAD` into the hash it stands for:

```bash run
cd /workspace/12-inside-git/practice
git rev-parse HEAD
git cat-file -t HEAD
```

```text
ce0c422b514c12ad807dd92077d0cea4a57d591f
commit
```

```bash run
git cat-file -p HEAD
```

```text
tree 51c68afdce2b091b741f5482c335072df6cbc1ff
author Asha <asha@trails.example> 1795141800 +0530
committer Asha <asha@trails.example> 1795141800 +0530

Add tips and a map
```

That is the **entire** commit: the hash of a tree, the author and the committer (with the time in seconds since 1970, and the
time zone), and the message. This is the first commit, so it has no `parent` line. Later commits have one, and merges have two.

Follow the tree. `HEAD^{tree}` means "the tree of the commit HEAD". (Put it in quotes, so that the shell does not touch the special
characters.)

```bash run
git cat-file -p 'HEAD^{tree}'
```

```text
040000 tree 6fa72b7134b9fa40cd7daa8b87cb48426acfa274    maps
100644 blob 6f8a202ee7bdc27279aee35b1621e59a7bc2097c    tips.md
```

The tree lists the folder. `maps` is another **tree** (a subfolder), and `tips.md` is a **blob** (a file). The numbers in front say
what kind of entry it is: `040000` is a folder, `100644` an ordinary file. You could also copy a hash from this list and give it to
`git cat-file -p`; that is how you go down step by step.

Now the blob. `HEAD:tips.md` means "the file tips.md in the commit HEAD":

```bash run
git rev-parse HEAD:tips.md
git cat-file -p HEAD:tips.md
```

```text
6f8a202ee7bdc27279aee35b1621e59a7bc2097c
Start early.
```

The same hash as in the tree, and behind it nothing but the file's content.

Commit, tree, blob: three objects, three hashes, and you have walked from a commit to a file's content by hand.
:::

:::step{type=predict title="Guess first"}
:::question
A blob holds a file's content. Where is the file's **name** stored?
:::
- [ ] In the first line of the blob
- [ ] In the commit, together with the message
- [x] In the tree that points at the blob
:::explain
Names live in trees. That is why a file that is only renamed keeps the same blob: just the tree changes.
:::
:::

:::step{type=task task=tree_hash title="Your turn: the tree of the last commit"}
Now follow the objects of the Trails website yourself:

```bash run
cd /workspace/12-inside-git/trails
git log --oneline
```

Find the hash of the **tree** that the last commit points at. Write it (at least its first 7 characters) into the file
`answer-tree.txt`, **next to** the `trails` folder:

```text
echo HASH > /workspace/12-inside-git/answer-tree.txt
```

You are done when `cat /workspace/12-inside-git/answer-tree.txt` prints your hash, and `git cat-file -t` with this hash answers
`tree`.

This repository has two commits, so the last one has a `parent` line, too. The usual slips:

- **The commit's own hash**, from `git log`: Check says `That is the commit's hash`.
- **The parent's hash**: that is the commit before, and not a tree.

Press **Check**.
:::

:::step{type=try title="Compute a hash yourself"}
The best proof that the name **is** the content: compute a blob's hash without Git. Git takes the word `blob`, a space, the length of
the content in bytes, a zero byte, and then the content, and hashes all that together.

First ask Git which name a file would get as a blob:

```bash run
cd /workspace/12-inside-git/practice
git hash-object tips.md
```

```text
6f8a202ee7bdc27279aee35b1621e59a7bc2097c
```

Now the same with `sha1sum`, a standard Linux tool that knows nothing about Git. The `|` sign is a **pipe**: it hands the output of the
command on its left to the command on its right.

```bash run
printf 'blob 13\0Start early.\n' | sha1sum
```

```text
6f8a202ee7bdc27279aee35b1621e59a7bc2097c  -
```

Exactly the same 40 characters, from `blob 13`, the zero byte (`\0`), and the 13 bytes of `Start early.` with its line end (`\n`).
Anyone, anywhere, with the same content gets the same name. And if you change one single character, here the full stop into an
exclamation mark, nothing of the old name is left:

```bash run
echo 'Start early!' | git hash-object --stdin
```

```text
f565f899d74de43ed3c5ec0d0740fec5b21aef26
```

(`--stdin` tells Git to read what comes through the pipe, and not a file.)

Here are all the objects of this tiny repository, as files on disk. `find FOLDER -type f` lists every file under a folder, and `sort`
puts the lines in order:

```bash run
find .git/objects -type f | sort
```

```text
.git/objects/51/c68afdce2b091b741f5482c335072df6cbc1ff
.git/objects/6f/8a202ee7bdc27279aee35b1621e59a7bc2097c
.git/objects/6f/a72b7134b9fa40cd7daa8b87cb48426acfa274
.git/objects/ce/0c422b514c12ad807dd92077d0cea4a57d591f
.git/objects/fd/71e81c210844875882bf7cb18e5cfc461f31f6
```

Five objects: the commit (`ce0c...`), two trees (`51c6...` for the main folder and `6fa7...` for `maps`), and two blobs (`6f8a...` for
`tips.md` and `fd71...` for the map). Each is stored under its hash, split into a folder name of two characters and the rest.

And a branch? It is just a small file with the hash of a commit in it:

```bash run
cat .git/refs/heads/main
```

```text
ce0c422b514c12ad807dd92077d0cea4a57d591f
```

Now you know everything a branch is.
:::

:::step{type=task task=blob_hash title="Your turn: the blob of trails.md"}
Go one step further down in `/workspace/12-inside-git/trails`. Which **blob** holds `trails.md` in the last commit? Follow the tree that
you found, and write the blob's hash into `answer-blob.txt`, next to `answer-tree.txt`.

You are done when this prints the start of the trails file, with your hash in place of `HASH` (`head -n 3` shows only the first 3
lines):

```text
git cat-file -p HASH | head -n 3
```

The usual slips:

- **The hash of the wrong line.** The tree lists `README.md`, too. Then the test above prints the README.
- **Writing the expression instead of its result**, for example `echo 'HEAD^{tree}' > ...`. The file must hold the hash itself. Check
  says `Write just the hash`.

Press **Check**.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
You change an old commit. Why do all the commits after it get new hashes, too?
:::
- [ ] Git gives every commit a new random number
- [x] Each commit contains its parent's hash
- [ ] The files in those commits have changed as well
:::explain
A new parent hash means new content, and new content means a new name, all the way up. This chain is why nobody can change history
unnoticed. It is also why amend and rebase always make new commits.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
You rename `tips.md` to `advice.md`, change nothing in it, and commit. Which new objects does Git make?
:::
- [x] A new tree and a new commit
- [ ] A new blob, a new tree and a new commit
- [ ] Only a new commit, which notes the new name
:::explain
The content did not change, so the blob, which is named by its content, is used again. The name changed, so the tree is new, and so is
the commit that points at it.
:::
:::

:::step{type=deep-dive title="Go deeper: packs, SHA-256, and the index"}
**Packfiles.** Storing every version of every file whole would waste space. Now and then, and when you push or fetch, Git compresses
objects into **packfiles**, and stores similar objects as small differences from each other. `git count-objects -v` shows how many are
loose files and how many are packed. The objects are still blobs, trees and commits; only their storage is clever.

**SHA-1 and SHA-256.** In 2017, researchers at CWI Amsterdam and Google showed a practical way to make two different files with the same
SHA-1 hash, an attack they called SHAttered. Git has a protection against it, and it can also make repositories with the newer SHA-256
hashes (`git init --object-format=sha256`). From Git 3.0 on, SHA-256 will be the standard for new repositories, and their hashes have 64
characters instead of 40. Repositories that exist keep the hashes they have.

**The index.** The staging area from chapter 2 is a real file, `.git/index`: a list of paths, each with the hash of the blob it will have
in the next commit. `git ls-files --stage` prints it. `git add` writes blobs and updates the index; `git commit` turns the index into
trees and a commit.

**Tags as objects.** An annotated tag (chapter 13) is a fourth kind of object: a name, the person who made the tag, a message, and a
pointer to a commit.
:::

:::step{type=recap}
You can now:

- explain Git's three objects: blobs (content), trees (names and folders), commits (a tree, parents and a message);
- explain why naming objects by their hash makes Git fast, compact and tamper-evident;
- walk from a commit to a file with `git cat-file -t` and `-p`, `HEAD^{tree}` and `HEAD:path`;
- compute a blob's hash with `git hash-object`, and see that a branch is a file holding one hash.

That completes Part 3. Next, Part 4: good habits, then the capstone.

:::photo{src="/lesson-images/git/git-12-notes.webp" alt="Handwritten notes about inside .git: blob = content; tree = names and folders; commit = tree + parent + message; name = hash of the content; git cat-file -p HEAD" ai="true"}
One page of notes for this chapter.
:::
:::

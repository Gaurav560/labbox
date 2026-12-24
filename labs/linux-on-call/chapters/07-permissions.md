:::step{type=story title="Permission denied"}
Anjali wrote a tiny script to greet new operators, `hello.sh`, and asked you to try it. You type `./hello.sh`, and the
server answers with two words every Linux user meets in their first week: **Permission denied**.

While you are there, you notice something worse. The **deploy key**, the private key that opens the archive server where
every night of sky data is stored, can be read by **every user on the machine**. Students log in to this server during
workshops. Any one of them could copy the key.

Linux was built from the start for many people sharing one computer, so every file carries a small set of rules: **who**
may **read** it, **write** it, and **run** it. Today you learn to read those rules and change them.

A bank's locker room works the same way: every box has an owner, and only the right key opens it. The bank's staff can
reach every room, but not the inside of your box.

:::photo{src="/lesson-images/linux/safe-deposit-boxes.webp" alt="A bank vault lined from floor to ceiling with numbered metal safe deposit boxes" credit="Asanagi" license="CC0" source="https://commons.wikimedia.org/wiki/File:Safe_deposit_boxes_in_Japan_2024-12-19.jpg"}
Safe deposit boxes: each one has its owner and its own key.
:::

:::mission
Make hello.sh a program you can run, and lock the deploy key so only you can read it.
:::
:::

:::step{type=concept title="Users, groups, and root"}
Every person (and every service) on Linux is a **user**, with a number, the **uid**. Users belong to **groups**, so
that a team can share files. `id` shows who you are:

```bash run
cd /workspace/07-permissions
id
```

```text
uid=1000(learner) gid=1000(learner) groups=1000(learner)
```

The list of users lives in `/etc/passwd` (it holds no passwords any more; the name stayed from the 1970s). Here is your
own line in it:

```bash run
grep learner /etc/passwd
```

```text
learner:x:1000:1000:Ubuntu:/home/learner:/bin/bash
```

Name, `x` (the password is elsewhere), uid, group id, a description, the home folder, and the shell.

One user is special: **root**, uid 0, the administrator. Root may read, change and delete **anything**, and the rules you
are about to learn do not stop it. On real servers people do not log in as root; they use `sudo` ("do as the super
user") for the few commands that need it, so every powerful action is deliberate and logged. In this lab you are a normal
user, and the system shows you what that means:

```bash run
touch /etc/test.txt
```

```text
touch: cannot touch '/etc/test.txt': Permission denied
```

```bash run
ls /root
```

```text
ls: cannot open directory '/root': Permission denied
```

That is the system protecting itself: a normal user cannot change system settings, or look into another user's home.
(There is no `sudo` on this lab machine, so nothing here can be done as root.)
:::

:::step{type=concept title="Reading rwx"}
`ls -l` shows the rules at the start of every line:

```bash run
cd /workspace/07-permissions
ls -l
```

```text
total 8
-rw-r--r-- 1 learner learner   78 Dec 23 20:57 hello.sh
drwxr-xr-x 2 learner learner 4096 Dec 23 20:57 keys
```

Read `-rw-r--r--` as one character, then three groups of three:

```text
-    rw-     r--     r--
type owner   group   others
```

| Letter | On a file | On a folder |
|---|---|---|
| `r` read | see what is inside | list the names in it |
| `w` write | change it | create, rename or delete files in it |
| `x` execute | run it as a program | enter it (`cd`) and reach the files in it |
| `-` | that permission is missing | |

The two names after the number are the **owner** (`learner`) and the **group** (`learner`). So `hello.sh`: the owner
may read and write it, everyone else may only read it. **Nobody** may run it: there is no `x`. That is the whole reason
for "Permission denied".

:::diagram{name="linux-permissions"}
Three groups of three: owner, group, others. Each permission is a number: r is 4, w is 2, x is 1.
:::

**Numbers.** Each group adds up to one digit: `r` = 4, `w` = 2, `x` = 1. So `rw-` is 6, `r-x` is 5, `rwx` is 7, `---`
is 0. Three digits describe the whole file:

| Mode | Letters | Typical use |
|---|---|---|
| `644` | `rw-r--r--` | ordinary files: you change, others read |
| `755` | `rwxr-xr-x` | programs and folders: you change, everyone runs or enters |
| `600` | `rw-------` | private files: keys, passwords |
| `700` | `rwx------` | private folders and scripts |

`stat` prints both forms:

```bash run
stat -c "%A %a %n" hello.sh keys keys/deploy-key.pem
```

```text
-rw-r--r-- 644 hello.sh
drwxr-xr-x 755 keys
-rw-r--r-- 644 keys/deploy-key.pem
```

**Check yourself:** what does `640` mean? (Owner reads and writes, the group reads, others nothing: `rw-r-----`.)
:::

:::step{type=example title="Worked example: chmod, by letters and by numbers"}
`chmod` (change mode) changes the rules. You can give it **letters**: who (`u` owner, `g` group, `o` others, `a` all),
then `+` add, `-` remove or `=` set exactly, then which permissions. Or you can give it the **number**. Here are both, on
a copy of the script in `/tmp`.

**`chmod u+x`: the owner may now run it.**

```bash run
cd /workspace/07-permissions
cp hello.sh /tmp/h.sh
chmod u+x /tmp/h.sh
ls -l /tmp/h.sh
```

```text
-rwxr--r-- 1 learner learner 78 Dec 23 21:04 /tmp/h.sh
```

**`chmod go-r`: group and others lose read.**

```bash run
chmod go-r /tmp/h.sh
ls -l /tmp/h.sh
```

```text
-rwx------ 1 learner learner 78 Dec 23 21:04 /tmp/h.sh
```

**`chmod 755`: all nine at once, the normal mode for a program.**

```bash run
chmod 755 /tmp/h.sh
ls -l /tmp/h.sh
```

```text
-rwxr-xr-x 1 learner learner 78 Dec 23 21:04 /tmp/h.sh
```

**`chmod 777`: everyone may do everything, including change it.**

```bash run
chmod 777 /tmp/h.sh
ls -l /tmp/h.sh
```

```text
-rwxrwxrwx 1 learner learner 78 Dec 23 21:04 /tmp/h.sh
```

With `777`, anyone on the machine could put their own commands inside your script, and the next person to run it runs
them. Seeing `777` on a server is a warning sign. When something does not work, `chmod 777` is the "fix" that creates a
security hole: find the one permission that is missing instead.

**Why `./hello.sh`?** To run a program, the shell searches a list of system folders (chapter 12). Your current folder is
not on that list, on purpose, so `./` says "the one right here":

```bash run
./hello.sh
```

```text
bash: ./hello.sh: Permission denied
```

And `bash hello.sh` works even without `x`, because then the program being run is `bash`, which simply reads the file:

```bash run
bash hello.sh
```

```text
Hello from the Tara Observatory server, learner!
```
:::

:::step{type=task task=make_executable title="Your turn: make hello.sh a program"}
In `/workspace/07-permissions`, make `hello.sh` executable, so that `./hello.sh` runs it. Everyone else may run it
too, but only you may change it.

`./hello.sh` should greet you by name. Press **Check**.

Your steps, in words: one `chmod` with the number for "you read, write and run; everyone else reads and runs", from
the table above.

The usual slips, each one tried against the check:

- `chmod 777 hello.sh`. It runs, and Check refuses it, because everyone may now change the script: the security hole the
  worked example warned about.
- `chmod u+x hello.sh`. Now you can run it, and nobody else can: `u` is only the owner.
:::

:::step{type=predict title="Guess first"}
:::question
A folder has mode `600` (`rw-------`): you can read it, but not enter it. What happens with `ls` and `cat` inside it?
:::
- [ ] Both work, because the folder and its files belong to you
- [x] `ls` shows the names, but `cat` cannot open a file inside
- [ ] `cat` works with the whole path, but `ls` shows no names
:::explain
On a folder, `r` lets you read its list of names, and `x` lets you reach the files in it. Without `x`, you see the
names but cannot open anything. Folders almost always need `x` together with `r`.
:::
:::

:::step{type=try title="See it for yourself"}
```bash run
mkdir -p /tmp/locked
echo hi > /tmp/locked/f
chmod 600 /tmp/locked
ls /tmp/locked
```

```text
ls: cannot access '/tmp/locked/f': Permission denied
f
```

`ls` did list the name `f`. The complaint above it is about the colours: to choose a colour for a name, `ls` asks the
system about the file itself, and for that it needs the missing `x`. Reading the file fails completely:

```bash run
cat /tmp/locked/f
```

```text
cat: /tmp/locked/f: Permission denied
```

With `chmod 700`, the folder is fully yours again:

```bash run
chmod 700 /tmp/locked
cat /tmp/locked/f
```

```text
hi
```
:::

:::step{type=task task=private_key title="Your turn: lock the deploy key"}
The key is `keys/deploy-key.pem` in `/workspace/07-permissions`. Go to that folder, one level above `keys`:

1. Make `keys/deploy-key.pem` readable and writable by **you only**: nothing at all for the group or others.
2. Make the folder `keys` yours only too: you may list it, enter it and change it; nobody else may do anything.

`ls -l keys` and `ls -ld keys` should show exactly that. Press **Check**.

Your steps, in words: one `chmod` with the private-file number on the key, and one with the private-folder number on
the folder. (`ls -ld` shows the folder itself instead of what is in it.)

The usual slip, tried in this lab: giving the folder the key's number, `chmod 600 keys`. It went exactly as you have just
seen: `ls keys` complained and still listed the two names, and `cat keys/deploy-key.pem` failed with `Permission denied`,
even for you. Check tells you that the folder needs `x` as well.
:::

:::step{type=concept title="Several people on one server: accounts, groups and sudo"}
So far the rules knew you and "the others". Next month two students come to work on Tara's server. Both must save their captures in one
folder, and a guest may not even look into it. That is what accounts and groups are for.

**Who is there already?** Every line of `/etc/passwd` is a user:

```bash run
wc -l /etc/passwd
grep -v nologin /etc/passwd
```

```text
19 /etc/passwd
root:x:0:0:root:/root:/bin/bash
sync:x:4:65534:sync:/bin:/bin/sync
learner:x:1000:1000:Ubuntu:/home/learner:/bin/bash
```

Nineteen users, and only one of them, `learner`, is a person at a keyboard. Sixteen have `nologin` in the place of a shell, so nobody
can sign in as them. They are for **services**. A web server runs as `www-data`, for example: whoever breaks into it has the rights
of `www-data`, and not those of root.

**And the groups?** They stand in `/etc/group`: name, `x`, number, members.

```bash run
grep -E '^(sudo|learner)' /etc/group
```

```text
sudo:x:27:
learner:x:1000:
```

On Ubuntu, the members of the group `sudo` may use `sudo`. Here it has none. (Your own group looks empty too, because you belong to it
through your line in `/etc/passwd`.) Try to add somebody:

```bash run
useradd ravi
```

```text
useradd: Permission denied.
useradd: cannot lock /etc/passwd; try again later.
```

A new user changes the system for everybody, so it needs root. **The rest is for a server of your own.** We ran it on a practice
server, signed in as a member of the group `sudo`. (From here to the end of the course, a box with the word `other-machine` at its top
was run somewhere else, not in this lab machine. Read it, and try it on a machine of your own.)

**1. An account.** `adduser` asks for a password and a name, and makes the home folder:

```other-machine
$ sudo adduser ravi
...
$ id ravi
uid=1001(ravi) gid=1001(ravi) groups=1001(ravi),100(users)
```

**2. A group for the work**, and Ravi in it:

```other-machine
$ sudo groupadd astronomers
$ sudo usermod -aG astronomers ravi
$ id ravi
uid=1001(ravi) gid=1001(ravi) groups=1001(ravi),100(users),1002(astronomers)
```

`-aG` means "add to this group". Never forget the `a`: `-G` alone **replaces** the whole list, and it is easy to throw yourself out of
the group `sudo` that way. A new group counts from the next time the user signs in.

**3. The folder that they share:**

```other-machine
$ sudo mkdir /srv/captures
$ sudo chgrp astronomers /srv/captures
$ sudo chmod 2770 /srv/captures
$ ls -ld /srv/captures
drwxrws--- 2 root astronomers 4096 Dec 24 00:41 /srv/captures
```

`chgrp` gives the folder to the group. (`chown ravi:astronomers` changes owner and group in one go. Only root may set a new owner.
Otherwise anybody could give files away, or take yours.) `770` you know: the owner and the group do everything, the others nothing. The
`2` in front is new. It is the **setgid** bit, the `s` in the listing, and it means: whatever is made in here belongs to the
**folder's** group. Ravi saves a file, and look at its group:

```other-machine
$ ls -l /srv/captures
-rw-rw-r-- 1 ravi astronomers 0 Dec 24 00:43 night-1.csv
```

Without the `2` it would belong to Ravi's private group `ravi`, and the other student could not change it. And everybody else, even the
administrator without `sudo`:

```other-machine
$ ls /srv/captures
ls: cannot open directory '/srv/captures': Permission denied
```

**4. Who may use `sudo`?** Ravi tries to look into root's home, with his own password:

```other-machine
$ sudo ls /root
[sudo] password for ravi:
ravi is not in the sudoers file.
```

The attempt is in the log, `/var/log/auth.log`:

```text
2026-12-24T00:43:09.503730+00:00 tara sudo:     ravi : user NOT in sudoers ; TTY=pts/5 ; PWD=/home/ravi ; USER=root ; COMMAND=/usr/bin/ls /root
```

`sudo usermod -aG sudo ravi` would give him **all** of root's rights. He seldom needs that. If he must restart one service at night, a
rule in the folder `/etc/sudoers.d` can allow exactly this one command:

```text
ravi ALL=(root) /usr/bin/systemctl restart tara
```

Read it as: Ravi may, on all machines that have this file, as root, run this command and no other. Always write such a file with
`sudo visudo -f /etc/sudoers.d/ravi`. `visudo` opens an editor and checks the rule before it saves. (We put a broken rule in by hand:
`sudo` skipped it and complained at every call. Versions before 1.9.3 did not work at all any more.) `sudo -l` shows you what you may
do with `sudo`.

**Check yourself:** why is `chmod 777 /srv/captures` a bad way to let two students share a folder? (It lets everybody in: guests, and
every service on the machine. The group lets in exactly the two.)
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
A script has mode `644`. What does `./script.sh` say?
:::
- [x] Permission denied: `rw-r--r--` has no `x` anywhere
- [ ] It runs, because the 6 for the owner includes the `x`
- [ ] It runs for you, the owner, but for nobody else
:::explain
6 is 4 + 2, read and write. Execute is 1, so the owner would need 7 (`744` or `755`).
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
A web app cannot write to its upload folder. A colleague suggests `chmod -R 777 /srv/app`. What is the better fix?
:::
- [x] Let the app's own user write, and only in the upload folder
- [ ] Run the app as root, so that nothing can stop it again
- [ ] Make root the owner of the whole folder `/srv/app`
:::explain
`777` lets every user change every file of the app, and as root every bug in the app becomes a disaster. If root owns the folder,
the app can write there even less. Grant the one missing permission, to the one user that needs it, on the one folder.
:::
:::

:::step{type=deep-dive title="Go deeper: chown, umask, and the files the system protects"}
**Changing the owner.** `chown user:group file` changes who owns a file, and a normal user may not use it, not even on their own
files:

```bash run
cd /workspace/07-permissions
chown root hello.sh
```

```text
chown: changing ownership of 'hello.sh': Operation not permitted
```

**Default permissions.** Nobody runs `chmod` on every new file. The **umask**, a mask of permissions to leave out, decides
what new files start with:

```bash run
umask
```

```text
0022
```

`022` leaves out write for group and others, so here new files start as `644` and new folders as `755`:

```bash run
touch /tmp/new.txt
mkdir -p /tmp/newdir
ls -ld /tmp/new.txt /tmp/newdir
```

```text
-rw-r--r-- 1 learner learner    0 Dec 23 21:04 /tmp/new.txt
drwxr-xr-x 2 learner learner 4096 Dec 23 21:04 /tmp/newdir
```

On your own Ubuntu server you will probably see `0002`, and new files as `664`. There each user has a group of their own,
so an ordinary login leaves write on for the group. (A lab terminal does not go through that login.) A server holding
private data might use `077`, so new files start private.

**Passwords really are protected.** The real password hashes (scrambled passwords that cannot be turned back) live in
`/etc/shadow`, readable only by root and its group:

```bash run
ls -l /etc/shadow /etc/passwd
```

```text
-rw-r--r-- 1 root root   890 Nov 18 15:53 /etc/passwd
-rw-r----- 1 root shadow 503 Nov 18 15:53 /etc/shadow
```

```bash run
cat /etc/shadow
```

```text
cat: /etc/shadow: Permission denied
```

**A program with somebody else's rights.** You may change your own password, and yet only root may write into `/etc/shadow`. The
answer is in the permissions of the program that does it:

```bash run
ls -l /usr/bin/passwd
```

```text
-rwsr-xr-x 1 root root 64152 May 30  2024 /usr/bin/passwd
```

The `s` where the owner's `x` should be is the **setuid** bit. Whoever starts this program, it runs with the rights of its **owner**,
root. That is powerful: a mistake in such a program makes every user root. So there are few of them, and administrators know the list
(`-4000` finds the files with that bit):

```bash run
find / -xdev -type f -perm -4000 2> /dev/null
```

```text
/usr/bin/newgrp
/usr/bin/chsh
/usr/bin/passwd
/usr/bin/gpasswd
/usr/bin/su
/usr/bin/chfn
/usr/bin/mount
/usr/bin/umount
```

A new name in this list, or one in `/tmp`, is a reason to look closer.

**The sticky bit.** `/tmp` has mode `drwxrwxrwt`: everyone may create files there, but the `t` at the end means you may
only delete **your own**. As numbers, the three special bits stand in front of the other three digits: 4 is setuid, 2 is setgid,
1 is sticky, so `/tmp` is `1777`.

**One person more: ACLs.** Owner, group and others are three. Sometimes you need a fourth: one guest who may read one file. An access
control list adds the guest (on a server of your own, with the package `acl`). Here the user `learner`, who is not in the group, gets
`r`:

```other-machine
$ sudo setfacl -m u:learner:r /srv/captures/report.txt
$ sudo ls -l /srv/captures/report.txt
-rw-r-----+ 1 ravi astronomers 13 Dec 24 00:43 /srv/captures/report.txt
$ sudo getfacl /srv/captures/report.txt
user::rw-
user:learner:r--
group::r--
mask::r--
other::---
```

Remember the `+` at the end of the nine letters. It says that the letters are not the whole story, and `getfacl` shows the rest. To
open the file, the guest needs an `x` on the folder as well, as you saw with `/tmp/locked`:
`sudo setfacl -m u:learner:x /srv/captures`.

**Why ssh cares.** `ssh`, the program with which you sign in to other servers (chapter 13), refuses to use a private key that others
can read, with an error like "UNPROTECTED PRIVATE KEY FILE!". Many leaked keys started as one careless `644`.
:::

:::step{type=recap}
You can now:

- explain users, groups, uids and root, and why people use `sudo` instead of logging in as root;
- set up a shared folder on a server of your own: `adduser`, `groupadd`, `usermod -aG`, `chgrp`, and mode `2770`;
- read `rwxr-xr-x` and its number `755`, on files and on folders;
- change permissions with `chmod` by letters (`u+x`, `go-r`) and by numbers (`644`, `755`, `600`, `700`);
- avoid `777`, and know why `./script.sh` needs `x` while `bash script.sh` does not.

Next, chapter 8: processes, the programs running right now, and how to stop one politely.

:::photo{src="/lesson-images/linux/linux-07-notes.webp" alt="Handwritten notes about permissions: rwx for owner, group, others; r=4 w=2 x=1; 755 programs, 644 files; 600 keys, 700 private folders; never chmod 777" ai="true"}
One page of notes for this chapter.
:::
:::

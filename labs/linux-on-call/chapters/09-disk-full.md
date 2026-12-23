:::step{type=story title="No space left on device"}
Three in the morning, and the alert is short: **disk 100% full**. The dishes keep listening, but the program that saves
their recordings cannot write a single byte. Every minute of sky that is not saved is lost for good: the Crab Nebula
rises again tomorrow, but nobody can record this night a second time.

Someone switched on **debug logging** last week, to chase a bug, and forgot to switch it off. Debug logs write a line
for every tiny step, and one log file has quietly grown until it filled the disk. And while you are in there, Anjali
adds: "The deploy scripts stopped running after the last copy, and I think the secrets file is open to everyone again."

When a disk fills up, Linux programs all fail in the same way, with the same words. You can see them without filling a
real disk: `/dev/full` is a special file that always answers "full":

```bash run
echo "capture 1" > /dev/full
```

```text
bash: echo: write error: No space left on device
```

The first hard disk ever sold, IBM's 350 in 1956, was the size of two refrigerators and held 3.75 megabytes. The debug
log in this chapter would have filled a sixth of it. Disks have grown a million times bigger since; logs grew with them.

:::photo{src="/lesson-images/linux/ibm-350.webp" alt="The disk mechanism of the IBM 350: a tall stack of metal platters inside its frame, in a museum case" credit="ArnoldReinhold" license="CC BY-SA 3.0" source="https://commons.wikimedia.org/wiki/File:IBM_350_RAMAC_disk_mechanism.agr.jpg"}
Inside the IBM 350, the first hard disk, 1956: a stack of fifty metal platters.
:::

:::mission
Get the disk space back without stopping the program that holds the log, then fix the server's permissions for good.
:::
:::

:::step{type=concept title="Finding what fills the disk"}
Two commands answer the two questions of every full disk.

**How full is each disk?** `df` (disk free), with `-h` for human sizes:

```bash run
df -h /workspace
```

```text
Filesystem      Size  Used Avail Use% Mounted on
/dev/nvme0n1p2  915G  349G  520G  41% /workspace
```

That is the disk of the computer that hosts this lab, so your numbers (and even the name in the first column, the
disk's device) depend on where your lab runs. `Size` is the whole disk, `Used` and `Avail` what is taken and free, and
`Use%` the one to watch. On a real server, `df -h` alone lists every disk; you look for the one near `100%`.

**What is using it?** `du` (disk usage), going down one level at a time, biggest last with `sort -h` (which understands
`K`, `M` and `G`):

```bash run
cd /workspace/09-disk-full
du -sh server/* | sort -h
```

```text
12K	server/bin
12K	server/config
644K	server/var
```

`var` is the heavy one. Its logs are a few folders down, so look at them directly:

```bash run
du -sh server/var/log/app/*
```

```text
8.0K	server/var/log/app/access.log
4.0K	server/var/log/app/app.log
620K	server/var/log/app/debug.log
```

Three steps from "the disk is full" to "it is `debug.log`". On a real server it is the same walk from `/`, just longer:
`du -sh /* | sort -h`, then into the biggest, and again. The tool `ncdu` does the walk interactively.

What is in it?

```bash run
head -2 server/var/log/app/debug.log
```

```text
2026-11-19T00:00:00 DEBUG cache probe key=frame:16631 hit=yes took=6us
2026-11-19T00:00:01 DEBUG cache probe key=frame:76229 hit=no took=9us
```

A line for every cache lookup, every second, all night: that is debug logging. (`ls -l` puts it at 633,630 bytes; the
two other logs together are under 9,000.)
:::

:::step{type=concept title="The trap: deleting a file that is still open" file="09-disk-full/tiny_app.sh" line="1-8"}
The obvious fix is `rm debug.log`. On a running server it is the wrong one, and the reason is worth understanding.

A file's **name** and its **data** are separate. The name is just an entry in a folder pointing at the data. When a
program opens a file, it holds on to the data directly. `rm` removes the **name**; the kernel frees the data only when
**no name and no open program** points at it any more.

See it happen. `tiny_app.sh`, open in the editor, is a very small app: it opens its log once, keeps it open, and adds a line
every second, as real apps do. Give it a log that is already big, 48 MB:

```bash run
cd /workspace/09-disk-full
head -c 50000000 /dev/zero > /tmp/big.log
./tiny_app.sh /tmp/big.log &
sleep 1
du -h /tmp/big.log
```

```text
[1] 43
48M	/tmp/big.log
```

(`head -c 50000000 /dev/zero` makes 50 million empty bytes.) Now delete the log, and look for it:

```bash run
rm /tmp/big.log
ls /tmp/big.log
```

```text
ls: cannot access '/tmp/big.log': No such file or directory
```

The name is gone. Is the space back? `lsof` lists open files, and with `+L1` only those that have no name left:

```bash run
lsof +L1
```

```text
COMMAND   PID    USER   FD   TYPE DEVICE SIZE/OFF NLINK     NODE NAME
tiny_app.  43 learner    1w   REG  0,464 50000052     0 21495884 /tmp/big.log (deleted)
sleep      49 learner    1w   REG  0,464 50000052     0 21495884 /tmp/big.log (deleted)
```

It is not back. The data is still there, all 50,000,052 bytes, marked `(deleted)`, held by the app with PID 43 (and by
`sleep`, the helper it starts to wait a second). It even grows: the app keeps writing into a file nobody can see. Only when
the program ends does the space come back:

```bash run
pkill -x tiny_app.sh
sleep 1
lsof +L1
```

Nothing without a name is open any more, so `lsof` prints nothing.

:::diagram{name="linux-open-file"}
rm removes the name. The data stays on disk while a program still holds the file open.
:::

**The right fix keeps the same file and empties it: `truncate -s 0 file`** (set its size to zero). The space is free at
once, and the program never notices. Three seconds of log, then the cut, then two seconds more:

```bash run
rm -f /tmp/t.log
./tiny_app.sh /tmp/t.log &
sleep 3
ls -l /tmp/t.log
truncate -s 0 /tmp/t.log
ls -l /tmp/t.log
sleep 2
cat /tmp/t.log
pkill -x tiny_app.sh
```

```text
[1] 61
-rw-r--r-- 1 learner learner 78 Dec 23 21:12 /tmp/t.log
-rw-r--r-- 1 learner learner 0 Dec 23 21:12 /tmp/t.log
21:12:10 DEBUG still here
21:12:11 DEBUG still here
```

78 bytes, then 0, and the app carries on in the same file, from the top. (`> file`, a redirection with no command, empties
a file the same way.)

One detail to know. This works so well because the app opened its log for **adding** (`>>` in its code), so every line
goes to the end of the file, wherever that is now. Nearly every program opens its log that way. One that opened it with a
plain `>` remembers its old position instead. We tried it: after the cut, its next line landed 78 bytes into the empty
file, behind 78 zero bytes. If a log jumps back to its old size right after you emptied it, that is why, and the program
needs a restart.

**Check yourself:** after `rm` on an open 10 GB log, `df` still says the disk is full. What frees the space? (Ending
or restarting the program that holds it open; or, better next time, emptying the file instead of deleting it.)
:::

:::step{type=predict title="Guess first"}
:::question
`debug.log` is still open in the running app, and you stand in its folder. Which command frees its space **and** lets the app go on
writing into it?
:::
- [x] `truncate -s 0 debug.log`
- [ ] `rm debug.log && touch debug.log`
- [ ] `mv debug.log /tmp/debug.log`
:::explain
`rm` removes only the name; the new file from `touch` is another file, and the app goes on writing into the old one. `mv` only gives
the same data another name. (To a different disk, `mv` copies the file and then deletes the old name, which frees nothing
either.) `truncate` empties the file itself.
:::
:::

:::step{type=task task=free_disk title="Your turn: free the disk"}
In `/workspace/09-disk-full/server/var/log/app`, one log is far bigger than the others. **Empty it** (zero bytes)
**without deleting it**, and leave the other logs exactly as they are.

(No app is running in this practice folder, so here even a wrong command would seem to work. On Tara's real server the app
is up and holds the log open. Do it the way that is right there.)

`ls -l server/var/log/app` should show `debug.log` at 0 bytes. Press **Check**.

The usual slip, tried against the check: `rm` on the log. Check answers that it is gone, that the real app would still have
it open (so the space would not come back until a restart), and tells you how to put an empty one back with `touch`.
:::

:::step{type=example title="Worked example: from symptom to root cause"}
Emptying the log buys time. A good engineer also stops it happening again tomorrow. The root cause is in the settings:

```bash run
cd /workspace/09-disk-full
cat server/config/app.env
```

```text
LOG_LEVEL=debug
PORT=8080
```

`LOG_LEVEL=debug` is the switch someone forgot. Setting it back to `info` (and restarting the app) ends the flood.

Then the long-term fix: **log rotation**. A tool called `logrotate` runs every night and, for each log, renames it
(`app.log` becomes `app.log.1`), compresses old ones (`app.log.2.gz`), deletes the oldest, and tells the program to start
a new file. Its rule for a log looks like this:

```text
/var/log/tara/*.log {
    daily
    rotate 14
    compress
    missingok
    copytruncate
}
```

Daily, keep 14, compress the old ones. `copytruncate` copies the log and then empties it in place, exactly what you
just did by hand, for programs that cannot be told to reopen their file.

**What it costs.** Disk space itself is cheap: cloud disks cost around 8 US cents per GB a month, so even 60 GB of
debug logs costs a few dollars. The real cost is the outage when the disk fills: lost data, failed orders, a lost night
of observations. That is why teams alert at 80 percent full, long before 100.
:::

:::step{type=concept title="The other half: permissions after a careless copy"}
Now Anjali's second problem. Files copied carelessly (an archive unpacked by hand, a sync from another machine) often
lose their permissions:

```bash run
cd /workspace/09-disk-full
ls -l server/bin server/config
```

```text
server/bin:
total 8
-rw-r--r-- 1 learner learner 136 Dec 23 20:03 deploy.sh
-rw-r--r-- 1 learner learner 121 Dec 23 20:03 rotate-logs.sh

server/config:
total 8
-rw-r--r-- 1 learner learner  26 Dec 23 20:03 app.env
-rw-r--r-- 1 learner learner 105 Dec 23 20:03 secrets.env
```

Two problems from chapter 7: the scripts in `bin` have no `x`, so they cannot run, and `secrets.env` can be read by
everyone. This happens after every careless copy, so the fix belongs in a **script** that anyone can run on any server
folder, with the folder given as `"$1"`.

A script like that needs two things at once: a folder name that comes from a variable, and a `*` pattern after it. Quotes
decide whether that works. Try it with the logs. Put a folder's name in a variable, and keep the quotes around the
variable **only**:

```bash run
dir=server
ls "$dir"/var/log/app/*.log
```

```text
server/var/log/app/access.log  server/var/log/app/app.log  server/var/log/app/debug.log
```

Now with the pattern inside the quotes too:

```bash run
dir=server
ls "$dir/var/log/app/*.log"
```

```text
ls: cannot access 'server/var/log/app/*.log': No such file or directory
```

Inside quotes, a `*` is only a star, and there is no file with that name. So: quotes around the variable, because a folder
may be called `tara server`, with a space; no quotes around the pattern, because the shell must expand it.
:::

:::step{type=task task=fix_perms title="Your turn: fix_perms.sh" file="09-disk-full/fix_perms.sh" line="5"}
Finish `fix_perms.sh` in `/workspace/09-disk-full`. It gets a server folder as `"$1"`, and afterwards:

1. every `.sh` file in the folder's `bin` is **executable**, and still only its owner may change it;
2. the folder's `config/secrets.env` can be **read and written by its owner, and nobody else** can do anything with it.

Run it on the practice server, and look:

```bash run
bash fix_perms.sh server
ls -l server/bin server/config
```

The scripts should show an `x`, and `secrets.env` should show `-rw-------`.

The check runs your script on fresh server folders of its own. Their `bin` holds one more script, which you have not seen,
and one of the folders is called `tara server`, with a space in its name. Press **Check**.

The usual slips, each one tried against the check:

- Naming the two scripts you can see, `deploy.sh` and `rotate-logs.sh`. The check's copy also has a `backup.sh`, which
  stays without `x`, and Check says it is a script you had not seen.
- `chmod 777`. The scripts run, and everyone on the server may now rewrite them, the hole of chapter 7.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
`df -h` says the disk is 100% full, but `du -sh /` adds up to much less. What is the likely reason?
:::
- [ ] du leaves out every file larger than 1 GB
- [x] A running program still holds big files that were deleted
- [ ] df also counts the memory of the running programs
:::explain
df asks the disk how much is used; du adds up the files it can find by name. The difference is very often deleted but
still open files. `lsof +L1` lists them, and restarting the program that holds them frees the space.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
What stops tomorrow's disk from filling up the same way?
:::
- [x] Debug logging off, and logrotate for every log
- [ ] A cron job that deletes `debug.log` with `rm` every night
- [ ] A disk of twice the size, so that the log has room
:::explain
`rm` on a log that the app holds open frees nothing, as you saw, and a bigger disk only delays the same outage. Fix the cause (the
log level), and let rotation keep every log to a known size.
:::
:::

:::step{type=deep-dive title="Go deeper: inodes, journald, and space reserved for root"}
**Inodes.** The data of a file is described by an **inode** (index node), and a folder entry is a name pointing at an
inode. An ext4 disk, the usual kind on Ubuntu, has a fixed number of inodes, so it can also be "full" with millions of
tiny files while bytes are still free. `df -i` shows inodes:

```bash run
df -i /workspace
```

```text
Filesystem       Inodes   IUsed    IFree IUse% Mounted on
/dev/nvme0n1p2 60981248 3595741 57385507    6% /workspace
```

**Hard links.** Two names can point at the same inode (`ln file other`). The data is freed only when the last name and
the last open program let go, which is the same rule that made the deleted log stay.

**Space for root.** Ext4 disks keep about 5 percent for root by default, so the system and its administrator can still
work when users have filled the disk. You can see it in the `df` line at the start of this chapter: 915 GB in all, 349
used and 520 available leave 46 GB over, and that is the reserve. So a normal user gets "No space left on device" when
`Avail` reaches 0, although `Used` is still smaller than `Size`.

**systemd's journal.** Services managed by systemd log to the journal (`journalctl`, chapter 14), which has a size limit
of its own (`SystemMaxUse` in `/etc/systemd/journald.conf`), so it rotates itself.
:::

:::step{type=recap}
You can now:

- find what fills a disk: `df -h` for each disk, then `du -sh * | sort -h` down the tree;
- explain why deleting an open file does not free its space, and find such files with `lsof +L1`;
- empty a live log safely with `truncate -s 0` (or `> file`);
- fix the cause (the log level) and prevent it with logrotate, and fix permissions with a reusable script.

Next, chapter 10: shell scripts that check their inputs and stop when something fails.

:::photo{src="/lesson-images/linux/linux-09-notes.webp" alt="Handwritten notes about disk full: df -h, then du -sh * | sort -h; rm on an open file frees nothing; truncate -s 0 file; lsof +L1 finds deleted files; fix the cause: log level, logrotate" ai="true"}
One page of notes for this chapter.
:::
:::

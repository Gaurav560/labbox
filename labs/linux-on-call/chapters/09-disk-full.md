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
`sudo du -sh /* 2> /dev/null | sort -h`, then into the biggest, and again. (It needs `sudo`, because many folders there are closed to a
normal user. Chapter 7 mentioned that command, and there is no `sudo` on this lab machine.) A tool called `ncdu` does the walk
interactively. It is not installed here either; chapter 12 shows how to get such a tool onto a server of your own.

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
`sleep`, the helper it starts to wait a second). The 0 under `NLINK` counts the names that the file still has: none. It even grows:
the app keeps writing into a file nobody can see. (You see your own programs only. On a server, type `sudo lsof +L1`, to see
everybody's.) Only when the program ends does the space come back:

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

`ls -l /workspace/09-disk-full/server/var/log/app` should show `debug.log` at 0 bytes. Press **Check**.

The usual slips, each one tried against the check:

- `rm` on the log. Check answers that it is gone, that the real app would still have it open (so the space would not come back
  until a restart), and tells you how to put an empty one back with `touch`.
- A copy beside it first, `debug.log.old`, to be safe. The copy takes the same space on the same disk, so nothing was won.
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

You could change that word in an editor. With `sed` it is one command, and you can put it into a script or send it to ten servers.
`s/old/new/` means substitute, on every line that contains `old`. By itself, `sed` only **prints** the result, so the first try is
safe:

```bash run
sed 's/LOG_LEVEL=debug/LOG_LEVEL=info/' server/config/app.env
cat server/config/app.env
```

```text
LOG_LEVEL=info
PORT=8080
LOG_LEVEL=debug
PORT=8080
```

The first two lines are what `sed` would make of the file; the last two show that the file is still the old one. The result is what we
want, so now with `-i` (in place), which writes it into the file:

```bash run
sed -i 's/LOG_LEVEL=debug/LOG_LEVEL=info/' server/config/app.env
cat server/config/app.env
```

```text
LOG_LEVEL=info
PORT=8080
```

(`-i` writes a new file and gives it the old name. For settings that is fine. For a log that a program holds open, it would be the
trap of this chapter again.)

Then the long-term fix: **log rotation**. A tool called `logrotate` runs every night. For each log it puts yesterday's lines aside
under a numbered name, compresses the older ones, deletes the oldest, and lets the program go on with an empty log. Its rule for a
log looks like this:

```text
/var/log/tara/*.log {
    daily
    rotate 14
    compress
    delaycompress
    missingok
    copytruncate
}
```

Daily, keep 14, compress the old ones, but leave the newest of them readable (`delaycompress`). `copytruncate` copies the log and then
empties it in place, exactly what you just did by hand, for programs that cannot be told to reopen their file. `logrotate` is not
installed in this lab machine. On a practice server with this rule we let it rotate three times, and the folder looked like this:

```text
-rw-r--r-- 1 root root  0 Dec 24 00:25 app.log
-rw-r--r-- 1 root root 39 Dec 24 00:25 app.log.1
-rw-r--r-- 1 root root 59 Dec 24 00:25 app.log.2.gz
-rw-r--r-- 1 root root 59 Dec 24 00:25 app.log.3.gz
```

On Ubuntu Server it comes with the system. Your rule goes into a file in `/etc/logrotate.d/`, and `sudo logrotate -f` with the path of
that file tries it at once.

**What it costs.** Disk space itself is cheap: cloud disks cost around 8 US cents per GB a month, so even 60 GB of
debug logs costs a few dollars. The real cost is the outage when the disk fills: lost data, failed orders, a lost night
of observations. That is why teams alert at 80 percent full, long before 100.
:::

:::step{type=concept title="When the disk is simply too small: adding one"}
Sometimes no log is to blame. The observatory records more every year, and one day the server needs a second disk. A new disk is an
empty device, and nobody can save a file on it yet. Three things are missing: a **file system**, a **place in the folder tree**, and
a note that the server reads at its next start.

**Which disks are there?** `lsblk` lists them ("block devices" is the kernel's word for disks and their parts):

```bash run
lsblk -e 7 -o NAME,SIZE,TYPE
```

```text
NAME          SIZE TYPE
nvme0n1     931.5G disk
├─nvme0n1p1     1G part
└─nvme0n1p2 930.5G part
```

That is the disk of the computer that hosts this lab, so yours may look different. (`-e 7` leaves out the loop devices, which are only
files that behave like disks, and `-o` picks the columns.) This disk is cut into two **partitions**: a small one, from which the
computer starts, and a big one for everything else.

**The file system** is the order on a disk: which data belongs to which name, who owns it, what is still free. `mkfs` (make file
system) writes an empty one, and **erases whatever was there**. So nobody tries it on a real disk first. Practise on an ordinary file
of 20 MB that we treat as a disk. `file`, which looks into a file, finds nothing but zero bytes in it:

```bash run
truncate -s 20M /tmp/disk.img
file /tmp/disk.img
```

```text
/tmp/disk.img: data
```

Now give it the file system that Ubuntu normally uses, `ext4` (`-q` keeps it quiet):

```bash run
mkfs.ext4 -q /tmp/disk.img
file /tmp/disk.img
rm /tmp/disk.img
```

```text
/tmp/disk.img: Linux rev 1.0 ext4 filesystem data, UUID=288efa2d-3ee5-4f26-997f-6a1074dcbd99 (extents) (64bit) (large files) (huge files)
```

It could hold files now, and it has a number of its own, its **UUID**.

**From here on it needs root**, so it is for a server of your own. Everything below was run on a practice server, which had just got
a new disk of 2 GB:

```other-machine
$ lsblk
NAME    MAJ:MIN RM  SIZE RO TYPE MOUNTPOINTS
sda       8:0    0   12G  0 disk
├─sda1    8:1    0   11G  0 part /
├─sda14   8:14   0    4M  0 part
├─sda15   8:15   0  106M  0 part /boot/efi
└─sda16 259:0    0  913M  0 part /boot
sdb       8:16   0    2G  0 disk
```

`sdb` has no partitions and nothing under `MOUNTPOINTS`: that is the new one. (We left out two small devices that only our practice
server has.) It is for the recordings alone, so it can stay in one piece; "Go deeper" shows how to cut a disk. Look twice before you
type its name, because the next command erases it:

```other-machine
$ sudo mkfs.ext4 /dev/sdb
$ sudo mkdir /srv/nights
$ sudo mount /dev/sdb /srv/nights
$ df -h /srv/nights
Filesystem      Size  Used Avail Use% Mounted on
/dev/sdb        2.0G   24K  1.8G   1% /srv/nights
```

`mount` hangs the disk into the tree, at an empty folder. Linux has no letters for disks as Windows has: whatever you save below
`/srv/nights` from now on lies on the new disk, and no program has to know.

**The note for the next start.** A mount is forgotten when the server restarts. The list of what to mount then is `/etc/fstab`, one line
for each disk. Ask for the UUID with `sudo blkid /dev/sdb`, and write the line with that, because the name `sdb` can change when
another disk is added:

```text
UUID=f6a1be71-d5a6-46c3-99c7-6ff902abaa10 /srv/nights ext4 defaults,nofail 0 2
```

From left to right: which disk, which folder, which file system, the options, a field for an old backup tool (0), and the turn in
which the disk is checked at the start (1 for the main disk, 2 for the others). The word `nofail` can save your night: without it, a
server whose extra disk is missing does not finish starting.

**Test the line while you are still signed in**, not at the next restart:

```other-machine
$ sudo systemctl daemon-reload
$ sudo umount /srv/nights
$ sudo mount -a
$ df -h /srv/nights
Filesystem      Size  Used Avail Use% Mounted on
/dev/sdb        2.0G   24K  1.8G   1% /srv/nights
```

`mount -a` mounts everything that stands in `/etc/fstab`, just as the start does. A mistake in the line shows up now. ("Go deeper"
has the rest of the family: disks that grow while they are in use, and swap.)

**Check yourself:** you mounted a new disk by hand, and after a restart the recordings are gone. Where are they? (On the disk, and
safe. It is not mounted, because its line in `/etc/fstab` is missing. What you see is the empty folder below.)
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
-rw-r--r-- 1 learner learner 136 Dec 24 01:14 deploy.sh
-rw-r--r-- 1 learner learner 121 Dec 24 01:14 rotate-logs.sh

server/config:
total 8
-rw-r--r-- 1 learner learner  25 Dec 24 01:14 app.env
-rw-r--r-- 1 learner learner 105 Dec 24 01:14 secrets.env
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
cd /workspace/09-disk-full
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

**Hard links.** Two names can point at the same inode. `ln` without `-s` gives a file a second name, and `ls -li` shows the number of
the inode in front:

```bash run
echo "capture 7" > /tmp/a.txt
ln /tmp/a.txt /tmp/b.txt
ls -li /tmp/a.txt /tmp/b.txt
```

```text
22813743 -rw-r--r-- 2 learner learner 10 Dec 24 00:27 /tmp/a.txt
22813743 -rw-r--r-- 2 learner learner 10 Dec 24 00:27 /tmp/b.txt
```

One inode, and the `2` after the permissions counts its names. Delete one name, and the other still has the data:

```bash run
rm /tmp/a.txt
ls -li /tmp/b.txt
cat /tmp/b.txt
rm /tmp/b.txt
```

```text
22813743 -rw-r--r-- 1 learner learner 10 Dec 24 00:27 /tmp/b.txt
capture 7
```

The data is freed only when the last name and the last open program let go, which is the same rule that made the deleted log stay.
A symbolic link (chapter 2) is different: it holds only a path, and it breaks when the file behind it goes.

**Space for root.** Ext4 disks keep about 5 percent for root by default, so the system and its administrator can still
work when users have filled the disk. You can see it in the `df` line at the start of this chapter: 915 GB in all, 349
used and 520 available leave 46 GB over, and that is the reserve. So a normal user gets "No space left on device" when
`Avail` reaches 0, although `Used` is still smaller than `Size`. Make a small practice disk again, and `tune2fs -l` prints its
numbers, counted in blocks of 4 KB:

```bash run
truncate -s 20M /tmp/small.img
mkfs.ext4 -q /tmp/small.img
tune2fs -l /tmp/small.img | grep -E "Inode count|Block count|Reserved block count"
rm /tmp/small.img
```

```text
Inode count:              5120
Block count:              5120
Reserved block count:     256
```

256 of 5,120 blocks are 5 percent. And with 5,120 inodes, this small disk could never hold more than 5,120 files.

**Cutting a disk into partitions.** A disk with one job can stay in one piece. A system disk needs separate parts: the computer starts
from one, and works from another. `fdisk` cuts them. It is not on this lab machine, but on your own computer you can practise on an
ordinary file, without any danger. It waits for single letters: `g` begins a new, empty table, `n` adds a partition (Enter accepts what
it suggests, and `+500M` is a size), `p` prints the plan, `w` writes it and leaves, and `q` leaves without writing anything. After `g`
and two times `n`, the plan for a practice file of 2 GB looked like this:

```other-machine
$ truncate -s 2G disk.img
$ fdisk disk.img
Command (m for help): p
Device       Start     End Sectors  Size Type
disk.img1     2048 1026047 1024000  500M Linux filesystem
disk.img2  1026048 4192255 3166208  1.5G Linux filesystem
```

(We left out the questions, and the first lines of the plan.) On a real disk it is `sudo fdisk /dev/sdb`, and afterwards each part gets
its own file system: `/dev/sdb1`, `/dev/sdb2`.

**Disks that grow: LVM.** A plain disk or partition is as big as it is. With the Logical Volume Manager you put disks into a pool (a
volume group) and take **logical volumes** out of it, which behave like partitions but can grow while they are in use. On the practice
server, a new disk of 3 GB, `/dev/sdc`, became a pool called `sky`, with a volume of 1 GB:

```other-machine
$ sudo pvcreate /dev/sdc
$ sudo vgcreate sky /dev/sdc
$ sudo lvcreate -L 1G -n recordings sky
$ sudo mkfs.ext4 -q /dev/sky/recordings
$ sudo mkdir /srv/recordings
$ sudo mount /dev/sky/recordings /srv/recordings
$ df -h /srv/recordings
Filesystem                  Size  Used Avail Use% Mounted on
/dev/mapper/sky-recordings  974M   24K  907M   1% /srv/recordings
```

When it gets too small, one command makes it bigger, and nobody has to stop working (`-r` lets the file system grow along):

```other-machine
$ sudo lvextend -r -L +1G /dev/sky/recordings
$ df -h /srv/recordings
Filesystem                  Size  Used Avail Use% Mounted on
/dev/mapper/sky-recordings  2.0G   24K  1.9G   1% /srv/recordings
```

And when the pool is empty, `sudo vgextend sky` with the name of another disk fills it up.

**Swap** is a piece of disk that the kernel uses as slow, extra memory. When the memory gets short, it moves there what nobody has
used for a while. A file can do the job, with `chmod 600`, because it may hold secrets out of any program's memory:

```other-machine
$ sudo fallocate -l 1G /swapfile
$ sudo chmod 600 /swapfile
$ sudo mkswap /swapfile
$ sudo swapon /swapfile
$ swapon --show
NAME      TYPE  SIZE USED PRIO
/swapfile file 1024M   0B   -2
```

It needs its line in `/etc/fstab` too: `/swapfile none swap sw 0 0`. Swap helps a server over a short peak. A server that swaps all day
is slow, because a disk is much slower than memory, and it needs more memory.

**systemd's journal.** Services managed by systemd log to the journal (`journalctl`, chapter 14), which has a size limit
of its own (`SystemMaxUse` in `/etc/systemd/journald.conf`), so it rotates itself.
:::

:::step{type=recap}
You can now:

- find what fills a disk: `df -h` for each disk, then `du -sh * | sort -h` down the tree;
- explain why deleting an open file does not free its space, and find such files with `lsof +L1`;
- empty a live log safely with `truncate -s 0` (or `> file`);
- fix the cause (the log level), with `sed`, printing first and writing with `-i` second, and prevent it with logrotate;
- give a new disk a file system, mount it, and write its line in `/etc/fstab`, tested with `mount -a` before the next restart;
- fix permissions after a careless copy with a reusable script.

Next, chapter 10: shell scripts that check their inputs and stop when something fails.

:::photo{src="/lesson-images/linux/linux-09-notes.webp" alt="Handwritten notes about disk full: df -h, then du -sh * | sort -h; rm on an open file frees nothing; truncate -s 0 file; lsof +L1 finds deleted files; fix the cause: log level, logrotate" ai="true"}
One page of notes for this chapter.
:::
:::

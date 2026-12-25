:::step{type=story title="It should run without you"}
So far, every program on Tara's server ran because you started it. That cannot last. The status app must start by
itself when the server boots, come back by itself if it crashes at 3 a.m., and keep its logs somewhere you can read
them later. The nightly backup must run at 02:30 whether anyone is awake or not. A weekly report must go out every
Monday morning.

Linux has two tools for this, on almost every server you will ever touch. **systemd** starts and looks after
long-running programs, called **services**. **cron** runs commands on a **schedule**. You describe what you want in a
small text file, and they do it, every day, for years.

Railways run on the same idea: a timetable, written once, and trains that leave at the minute it says, every day,
whoever is on duty.

:::photo{src="/lesson-images/linux/station-clock.webp" alt="The clock tower of Mysore Junction railway station, with its round clock above the station's name" credit="Christopher J. Fynn" license="CC BY-SA 4.0" source="https://commons.wikimedia.org/wiki/File:Mysore_Junction_railway_station_clocktower.jpg"}
The clock tower of Mysore Junction railway station.
:::

:::mission
Write the systemd unit that runs the observatory's app as a service, and the crontab with its three scheduled jobs.
:::
:::

:::step{type=concept title="Services and systemd"}
When a Linux server boots, the kernel starts one program first, with PID 1, and that program starts everything else.
On almost every modern distribution, PID 1 is **systemd**. It starts services in the right order, restarts them when
they crash, collects their output in a journal, and stops them cleanly (TERM, a pause, then KILL, from chapter 8).

You control it with `systemctl`:

| Command | Does |
|---|---|
| `systemctl status tara` | is it running? since when? its last log lines |
| `systemctl start tara` / `stop` / `restart` | start, stop or restart it now |
| `systemctl enable tara` | start it at every boot (`disable` undoes it; `enable --now` also starts it at once) |
| `systemctl daemon-reload` | read changed unit files again |
| `systemctl --failed` | which services have failed? |
| `journalctl -u tara` | its logs (`-f` to follow, `--since "1 hour ago"`) |

**One honest word before you try them.** This lab's machine is a **container**, a lightweight box inside a bigger server, and
containers usually run without systemd. Look at its process number 1, and then ask for the services:

```bash run
ps -o pid,comm -p 1
systemctl status
```

```text
    PID COMMAND
      1 docker-init
System has not been booted with systemd as init system (PID 1). Can't operate.
Failed to connect to bus: Host is down
```

PID 1 is a tiny program here that only looks after the others, so nobody answers `systemctl`. Remember this message: you will meet
it again in containers, and it does not mean that something is broken.

So in this chapter you **read** what a real server says, and you **write** the files exactly as on a real server. Then they are put
to work right here: systemd's own checker reads your service file, and a small program runs a timetable while you watch.

On a real Ubuntu 26.04 computer, `systemctl status cron --no-pager -n 0` says this about a healthy service (`-n 0` leaves out
its last log lines):

```text
● cron.service - Regular background program processing daemon
     Loaded: loaded (/usr/lib/systemd/system/cron.service; enabled; preset: enabled)
     Active: active (running) since Mon 2026-12-21 19:47:29 IST; 2 days ago
 Invocation: ec608e4680c84a6f864055af85c3148b
       Docs: man:cron(8)
   Main PID: 2048 (cron)
      Tasks: 1 (limit: 37507)
     Memory: 568K (peak: 4.8M)
        CPU: 381ms
     CGroup: /system.slice/cron.service
             └─2048 /usr/sbin/cron -f -P
```

Read three lines of it: `Loaded` says `enabled`, so it starts at every boot. `Active` says `active (running)`, and since when.
`Main PID` is its process. The others are details: how much memory and processor time it used, and `Invocation`, a number for
this one run of the service (a server with an older systemd, like Ubuntu 24.04, does not show that line).

**What happens at a boot.** After a strange night, one question comes before all others: did the machine restart? `uptime -s`
prints when it last started:

```bash run
uptime -s
```

```text
2026-12-21 14:17:24
```

(Here that is the computer around your lab machine, so you see another date.) A restart that nobody expected explains a lot at
once: programs that are gone, a disk that is not mounted, a service that somebody started by hand and never enabled.

From the power button to PID 1, others have their turn first:

1. The **firmware** (UEFI, on older machines BIOS) is a program inside the computer itself. It wakes the hardware and looks for a
   disk to start from.
2. The **boot loader** on that disk, on Ubuntu **GRUB**, loads the kernel from `/boot`. Its menu also offers an older kernel, if a
   new one makes trouble.
3. The **kernel** starts, with the help of the **initrd**, a small packed file system with the drivers it needs to find the real
   disk.
4. The kernel starts `/sbin/init` as PID 1. On a server with Ubuntu 24.04, that is only another name for systemd, a symbolic link
   (chapter 2): `/sbin/init -> ../lib/systemd/systemd`. systemd then starts every service that is enabled.

(In this lab's machine, `/boot` is an empty folder. A container has no kernel of its own: it uses the one of the computer around it.)

When a machine does not come back at all, "Go deeper" at the end of this chapter shows the ways in.

**Check yourself:** since the restart last night one service is missing, and everything else runs. Where do you look? (`systemctl status`
with its name. The line `Loaded` says whether it is `enabled`, and the line `Active` says whether it was started and failed.)
:::

:::step{type=example title="Worked example: reading a real unit file"}
A service is described by a **unit file**, a small text file with sections in square brackets and `Key=value` lines.
This is the real unit of the cron service on the Ubuntu 26.04 computer from above, `/usr/lib/systemd/system/cron.service`:

```text
[Unit]
Description=Regular background program processing daemon
Documentation=man:cron(8)
After=remote-fs.target nss-user-lookup.target

[Service]
EnvironmentFile=-/etc/default/cron
ExecStart=/usr/sbin/cron -f -P $EXTRA_OPTS
IgnoreSIGPIPE=false
KillMode=process
Restart=on-failure
SyslogFacility=cron

[Install]
WantedBy=multi-user.target
```

1. **[Unit]**: what it is (`Description`), and what must start before it (`After`).
2. **[Service]**: how to run it. `ExecStart` is the command. Write it with **full paths**: systemd does not know your PATH. (It
   looks up a bare program name in a few standard folders only.) `Restart=on-failure` brings the service back if it crashes.
3. **[Install]**: when to start it if it is enabled. `multi-user.target` is the normal running state of a server,
   reached at the end of every boot.

The other keys are fine tuning for this one service, and you can leave them alone. Capital letters matter: `ExecStart` is a
key, `Execstart` is not. A line that begins with `#` is a comment.

Three keys this one does not need but an app does, all in `[Service]`:

- `User=`: which user it runs as. Never root for an app.
- `WorkingDirectory=`: the folder it starts in.
- `Environment=NAME=value`: sets an environment variable (chapter 12) for it.

Your own units go in `/etc/systemd/system/`.
:::

:::step{type=example title="From a start script to a unit" file="14-services/wind.service" line="2"}
Before systemd, a small start script often kept a program running, and you still meet such scripts on real servers. The
observatory has one for its wind monitor. `wind.sh` writes the wind speed at the dishes every two seconds (a stand-in for the
real sensor: the numbers are made up), and `start-wind.sh` starts it:

```bash run
cd /workspace/14-services
tail -n 4 start-wind.sh
```

```text
cd /workspace/14-services
export STATION=dish-1
nohup /usr/bin/bash wind.sh >> wind.log 2>&1 &
echo $! > wind.pid
```

You know every part of it: `export` from chapter 12, and `nohup`, `&` and `$!` from chapter 8. Start it once, and read its log
after a few seconds:

```bash run
bash start-wind.sh
sleep 5
tail -n 2 wind.log
```

```text
dish-1: wind 25 km/h
dish-1: wind 15 km/h
```

It works, until something happens to it. Here `kill` plays the crash at 3 a.m. The last line tidies up:

```bash run
kill $(cat wind.pid)
sleep 5
pgrep -af wind.sh
tail -n 2 wind.log
rm wind.log wind.pid
```

```text
dish-1: wind 25 km/h
dish-1: wind 15 km/h
```

`pgrep` found nothing, and the log stands still. Nobody starts the monitor again, and after a reboot nobody would either.

**The same job as a unit.** `wind.service`, open in the editor, describes the same program for the real server, where its folder
is `/srv/wind`. This prints it without its comment line:

```bash run
grep -v "^#" wind.service
```

```text
[Unit]
Description=Wind speed at the dishes

[Service]
User=wind
WorkingDirectory=/srv/wind
Environment=STATION=dish-1
ExecStart=/usr/bin/bash /srv/wind/wind.sh
Restart=on-failure

[Install]
WantedBy=multi-user.target
```

Read the two side by side:

| In the start script | In the unit |
|---|---|
| `cd ...` | `WorkingDirectory=/srv/wind` |
| `export STATION=dish-1` | `Environment=STATION=dish-1` |
| `/usr/bin/bash wind.sh` | `ExecStart=/usr/bin/bash /srv/wind/wind.sh`, with the whole path |
| `nohup` and `&` | not needed: systemd starts the program, so there is no terminal that could close |
| `>> wind.log 2>&1` | not needed: both streams go into the journal |
| `echo $! > wind.pid` | not needed: systemd knows the PID |
| nothing | `User=wind`: an account of its own, with few rights |
| nothing | `Restart=on-failure`: back again after a crash |
| nothing | `WantedBy=multi-user.target`: started at every boot, once it is enabled |

`ExecStart` looks like a line for the shell, but no shell reads it. `>>`, `|` and `&` mean nothing there. A command that needs them
goes into a script, and `ExecStart` starts the script.

**Let systemd read it.** `systemd-analyze verify` reads a unit file the way systemd does, and says what is wrong with it. It needs no
running systemd. So you can use it here, and later on any Linux computer, before a file goes to the real server:

```bash run
systemd-analyze verify wind.service && echo "fine"
```

```text
fine
```

Now give it a copy with one small letter in it, `Execstart`:

```bash run
sed 's/^ExecStart/Execstart/' wind.service > /tmp/slip.service
systemd-analyze verify /tmp/slip.service
```

```text
/tmp/slip.service:9: Unknown key name 'Execstart' in section 'Service', ignoring.
slip.service: Service has no ExecStart=, ExecStop=, or SuccessAction=. Refusing.
Unit slip.service has a bad unit file setting.
```

It names the file, the line and the word. It also looks whether the program at the start of `ExecStart` exists. But it cannot know what
you **meant**: a wrong folder, a wrong port, or a script that is not there gets no complaint.

**On a real server.** From here on it needs a running systemd and `sudo`, so it is for a server of your own. Everything below was run
on a practice server with Ubuntu 24.04, named `tara`:

```other-machine
$ sudo adduser --system --group --home /srv/wind wind
$ sudo cp wind.sh /srv/wind/
$ sudo cp wind.service /etc/systemd/system/
$ sudo systemctl daemon-reload
$ sudo systemctl enable --now wind
Created symlink /etc/systemd/system/multi-user.target.wants/wind.service → /etc/systemd/system/wind.service.
$ systemctl status wind --no-pager
● wind.service - Wind speed at the dishes
     Loaded: loaded (/etc/systemd/system/wind.service; enabled; preset: enabled)
     Active: active (running) since Thu 2026-12-24 00:02:10 UTC; 5s ago
   Main PID: 2461 (bash)
      Tasks: 2 (limit: 1107)
     Memory: 620.0K (peak: 948.0K)
        CPU: 11ms
     CGroup: /system.slice/wind.service
             ├─2461 /usr/bin/bash /srv/wind/wind.sh
             └─2464 sleep 2

Dec 24 00:02:10 tara systemd[1]: Started wind.service - Wind speed at the dishes.
Dec 24 00:02:10 tara bash[2461]: dish-1: wind 23 km/h
Dec 24 00:02:12 tara bash[2461]: dish-1: wind 14 km/h
Dec 24 00:02:14 tara bash[2461]: dish-1: wind 20 km/h
```

`adduser --system` makes an account that only this service uses, and that nobody can sign in with (we left out its messages).
`enable --now` shows what "enabled" really is: a symbolic link (chapter 2), in the folder of all that `multi-user.target` wants.
And below the facts, `status` shows the last lines that the program wrote.

Now the same crash, with the signal that no program can refuse, and the journal three seconds later (the last six of its twelve
lines):

```other-machine
$ sudo systemctl kill --signal=KILL wind
$ journalctl -u wind -n 12 --no-pager
Dec 24 00:02:15 tara systemd[1]: wind.service: Main process exited, code=killed, status=9/KILL
Dec 24 00:02:15 tara systemd[1]: wind.service: Failed with result 'signal'.
Dec 24 00:02:16 tara systemd[1]: wind.service: Scheduled restart job, restart counter is at 1.
Dec 24 00:02:16 tara systemd[1]: Started wind.service - Wind speed at the dishes.
Dec 24 00:02:16 tara bash[2470]: dish-1: wind 12 km/h
Dec 24 00:02:18 tara bash[2470]: dish-1: wind 30 km/h
```

Gone at 00:02:15, back at 00:02:16 with a new PID, and nobody had to wake up.

**When a service does not start.** Here the path in `ExecStart` had a typing mistake, `wnd.sh`. `restart` says nothing about it,
and even its exit code is 0. So look at `status` after every start, and at the journal for the reason. (The lines that say the
same again are left out.)

```other-machine
$ sudo systemctl restart wind; echo "exit $?"
exit 0
$ systemctl status wind --no-pager
× wind.service - Wind speed at the dishes
     Active: failed (Result: exit-code) since Thu 2026-12-24 00:04:49 UTC; 3s ago
    Process: 2836 ExecStart=/usr/bin/bash /srv/wind/wnd.sh (code=exited, status=127)
$ journalctl -u wind -n 14 --no-pager
Dec 24 00:04:48 tara bash[2836]: /usr/bin/bash: /srv/wind/wnd.sh: No such file or directory
Dec 24 00:04:49 tara systemd[1]: wind.service: Scheduled restart job, restart counter is at 4.
Dec 24 00:04:49 tara systemd[1]: wind.service: Start request repeated too quickly.
```

systemd tried again and again, without a pause. After five starts within ten seconds it gives up: that is the last line. Repair the
unit file, run `sudo systemctl daemon-reload`, wait ten seconds, `restart`, and look at `status` again.
:::

:::step{type=task task=unit_file title="Your turn: tara.service" file="14-services/tara.service" line="2"}
Write `tara.service` in `/workspace/14-services`, for the observatory's app on the real server:

| Section | Setting |
|---|---|
| [Unit] | a description of your choice; start after `network.target` |
| [Service] | run as the user `tara`, in the folder `/srv/tara` |
| [Service] | the environment variable `APP_ENV` set to `production` |
| [Service] | the command `/usr/bin/python3 /srv/tara/server.py 8080` |
| [Service] | restart it when it fails |
| [Install] | wanted by `multi-user.target` |

Three sections and eight `Key=value` lines, each on a line of its own. The names of the keys are all in the two steps before this
one: look which key says what the table asks for. The comment line at the top may stay.

Then let systemd read your file: `systemd-analyze verify tara.service`. It says nothing when it has nothing to complain about. Press
**Check**, which also knows what the table asks for.

The usual slips, each one tried against the check:

- `ExecStart=python3 server.py 8080`, the way you would type it in a terminal. That leans on two other settings being right.
  The table gives the full command, and Check asks for it.
- A key in the wrong section, like `User=` under `[Unit]`. systemd ignores it there, and the app would run as root. `verify` names
  the line, and Check says where the key belongs.
- A comment behind a value, `User=tara  # not root`. systemd takes the whole rest of the line as the user's name.
:::

:::step{type=concept title="cron: commands on a timetable"}
`cron` reads **crontabs**, tables of jobs, and runs each job when its time comes. Every line is five time fields, then the
command. This job runs every day at 06:15:

```text
# minute  hour  day-of-month  month  day-of-week  command
  15      6     *             *      *            /srv/tara/weather.sh
```

| Field | Values | Notes |
|---|---|---|
| minute | 0 to 59 | |
| hour | 0 to 23 | 24-hour clock |
| day of month | 1 to 31 | |
| month | 1 to 12 | or `jan` to `dec` |
| day of week | 0 to 7 | 0 and 7 are Sunday, 1 is Monday; or `mon` to `sun` |

In any field: `*` means every value, `1,15` a list, `1-5` a range (Monday to Friday), and `*/10` every tenth value.

:::diagram{name="linux-cron"}
Five fields, read from left to right: minute, hour, day of the month, month, day of the week. Here, only the minute and the hour are fixed.
:::

A few to read: `0 * * * *` is every hour, on the hour. `0 17 * * 1-5` is 17:00 on weekdays. `*/15 * * * *` is every 15
minutes. `0 0 1 * *` is midnight on the first of every month.

A job runs when its fields match the clock, with one surprise. If you fill in **both** day fields, one match is enough:
`30 4 1,15 * 5` runs at 04:30 on the 1st, on the 15th, **and** on every Friday. So leave one of the two as a `*`.

On a real server, `crontab -e` edits your own crontab, and `crontab -l` lists it.

**What a job sees.** A cron job starts with almost nothing of your terminal around it. It does not read your `~/.bashrc`, so a
folder you added to PATH is not there. It is run by `/bin/sh`, not bash. And it starts in your home folder. You can try that
here, without cron: `env -i` runs a command with an empty environment, except for what you name.

```bash run
cd /workspace/14-services
env -i HOME="$HOME" PATH=/usr/bin:/bin /bin/sh -c 'cd; pwd; cat crontab.txt'
```

```text
/home/learner
cat: crontab.txt: No such file or directory
```

You stood right beside `crontab.txt`, and the job did not find it, because it started at home. So in a crontab, and in the
scripts it runs, **use full paths** for every program and file.

Two more habits. A job's output, if any, is mailed to you or lost, so send it into a log:
`... >> /var/log/tara/backup.log 2>&1`. And end the last line with Enter: cron does not accept an unfinished last line.

**Check yourself:** what does `0 18 * * 5` mean? (Every Friday at 18:00.)
:::

:::step{type=predict title="Guess first"}
:::question
Which line runs a job every Sunday at 07:30?
:::
- [ ] `7 30 * * 0`
- [ ] `30 7 0 * *`
- [x] `30 7 * * 0`
:::explain
Minute first, then hour: `30 7` is 07:30. The day of the week is the last time field, and Sunday is 0. In `30 7 0 * *` the
`0` stands in the day of the month, and no month has a day 0.
:::
:::

:::step{type=try title="Watch a job run"}
The cron service runs as root, and systemd starts it, so a container has no cron. Many teams use **supercronic** there: a small
program that reads the same crontab lines and runs them as a normal user. It is in this machine.

Write a crontab with one job for every minute, and let supercronic work with it. `timeout 65` runs a command and ends it after 65
seconds, so one full minute is sure to be among them:

```bash run
cd /tmp
echo '* * * * * date >> /tmp/ticks.txt' > every-minute.txt
timeout 65 supercronic every-minute.txt
cat ticks.txt
```

```text
WARN[2026-12-25T07:16:04Z] process reaping disabled, not pid 1
INFO[2026-12-25T07:16:04Z] read crontab: every-minute.txt
INFO[2026-12-25T07:17:00Z] starting
INFO[2026-12-25T07:17:00Z] job succeeded
INFO[2026-12-25T07:17:09Z] received terminated, shutting down
INFO[2026-12-25T07:17:09Z] waiting for jobs to finish
INFO[2026-12-25T07:17:09Z] exiting
Fri Dec 25 07:17:00 UTC 2026
```

(In your terminal, the lines `starting` and `job succeeded` also name the job. The warning is no mistake: looking after ended
processes is the work of PID 1, and supercronic is not PID 1 here.)

First, nothing happens. Then the clock reaches the full minute, and the job runs: its line in `ticks.txt` ends in `:00`. cron works the
same way. It does not count from the moment you saved the file. It looks at the clock once a minute, and starts what matches. So a job
with `*/10` runs at minute 0, 10, 20 and so on, and not ten minutes after you wrote it.

With `-test`, supercronic only reads a file, and names a line that it cannot understand:

```bash run
echo '0 25 * * 1 /srv/tara/report.sh' > wrong.txt
supercronic -test wrong.txt
```

```text
WARN[2026-12-25T07:17:39Z] process reaping disabled, not pid 1
INFO[2026-12-25T07:17:39Z] read crontab: wrong.txt
FATA[2026-12-25T07:17:39Z] bad crontab line: '0 25 * * 1 /srv/tara/report.sh' (use -debug for details)
```

No day has an hour 25. Which hour you meant, it cannot know.
:::

:::step{type=task task=cron_lines title="Your turn: Tara's crontab" file="14-services/crontab.txt" line="3"}
Add three jobs to `crontab.txt` in `/workspace/14-services`, one line each, with full paths:

1. `/srv/tara/backup.sh` every day at **02:30**;
2. `/srv/tara/report.sh` every **Monday** at **09:00**;
3. `/srv/tara/health.sh` every **5 minutes**.

It helps to say each time in words first, field by field: "minute ..., hour ..., any day of the month, any month, ...". Then turn
the words into the five fields.

`supercronic -test crontab.txt` tells you whether every line can be read. Then press **Check**, which also knows the times.

The usual slips, each one tried against the check:

- Hour and minute swapped, `9 0 * * 1`. That is 00:09 on Mondays.
- `5 * * * *` for "every 5 minutes". That really means "at minute 5 of every hour".
- A first try that is still there above the right line. cron would run the job on both schedules.
- No Enter at the end of the last line. The three schedules are right, and cron still refuses the file. (supercronic does not mind.)
:::

:::step{type=example title="Worked example: the backup that cron runs"}
Your crontab calls `/srv/tara/backup.sh` every night. What does such a script do? Do its work by hand once, with this chapter's
folder.

**Pack.** `tar` packs a whole folder into one file, an **archive**, and lists what is inside:

```bash run
cd /workspace/14-services
tar czf /tmp/services.tar.gz -C /workspace 14-services
ls -lh /tmp/services.tar.gz
tar tzf /tmp/services.tar.gz
```

```text
-rw-r--r-- 1 learner learner 1001 Dec 24 00:59 /tmp/services.tar.gz
14-services/
14-services/wind.sh
14-services/wind.service
14-services/crontab.txt
14-services/tara.service
14-services/start-wind.sh
```

(Your size and the order of the names may be a little different.) The letters say what to do:

| Letter | Means |
|---|---|
| `c` | create an archive |
| `t` | list what is inside |
| `x` | extract: unpack it |
| `z` | with gzip compression, so the name ends in `.tar.gz` or `.tgz` |
| `f` | the name of the archive comes next |

`-C /workspace` says where to start from, so that the names inside stay short. An archive also keeps the date and the permissions
of every file, like `cp -a` in chapter 2.

**Restore.** A backup nobody has ever restored is only a hope. So test it: unpack it somewhere else, and compare.

```bash run
mkdir -p /tmp/restore
tar xzf /tmp/services.tar.gz -C /tmp/restore
diff -r /workspace/14-services /tmp/restore/14-services && echo "the same"
```

```text
the same
```

`diff -r` compares two folders, file by file, and prints every difference. It found none.

**Put it in a script.** One archive a day with the date in its name, a second copy on another machine, and nothing older than two
weeks:

```bash
#!/usr/bin/env bash
# backup.sh: last night's data, packed and copied away
set -euo pipefail
tar czf "/backup/data-$(date +%F).tar.gz" -C /srv/tara data
rsync -a /backup/ tara@vault.example.org:tara/
find /backup -name 'data-*.tar.gz' -mtime +14 -delete
```

- `date +%F` prints the date as `2026-12-24`, so the archives sort by age. If you ever write it directly in a crontab line, make it
  `\%F`: cron turns a bare `%` into a new line.
- `rsync` (chapter 13) copies what is new to another machine. A copy on the same disk dies with the disk.
- `find ... -delete` (chapter 6) comes last on purpose. In strict mode (chapter 10), a `tar` or `rsync` that fails ends the script
  there, and the old archives stay.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
A script works when you run it by hand, but fails from cron with "command not found". What is the most likely cause?
:::
- [x] A folder that you added to PATH is not in cron's PATH
- [ ] cron runs only programs, and a script is a text file
- [ ] cron runs every job as root, and root cannot use your files
:::explain
cron starts jobs with a minimal environment, and does not read your `~/.bashrc`. A full path like `/srv/tara/bin/tara-status`, or a
`PATH=...` line at the top of the crontab, fixes it.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
You changed `ExecStart` in `/etc/systemd/system/tara.service`. What do you run before restarting the service?
:::
- [ ] `systemctl enable tara`, which switches to the new file
- [x] `systemctl daemon-reload`, which reads the unit files again
- [ ] Nothing: systemd sees by itself that the file has changed
:::explain
systemd keeps unit files in memory. After editing one, `daemon-reload`, then `systemctl restart tara`. `status` warns you
when a unit changed on disk and was not reloaded.
:::
:::

:::step{type=deep-dive title="Go deeper: a machine that does not come back, timers, and how init came to be"}
**When the machine does not come back.** Go to its console: the screen, or for a cloud server the serial console on the provider's
website. Three things are worth knowing there:

- A bad line in `/etc/fstab` (chapter 9) stops the boot in **emergency mode**: a shell for root, and nothing else. Repair the line,
  then `reboot`.
- In GRUB's menu, `e` lets you add words to the kernel's line. `systemd.unit=rescue.target` starts **rescue mode**: a shell for root
  with the disks mounted, and almost no services. (A **target** is a state that systemd brings the machine to. The normal one is
  `multi-user.target`.)
- Once it runs again, `journalctl -b -1` shows the journal of the boot before this one, up to its last line.

If there is no way in at all, the disk can still be attached to another server, mounted there, and repaired.

**systemd timers** are the modern alternative to cron: a `.timer` unit next to a `.service` unit. Ubuntu itself uses
them, for example to download package lists twice a day. This is its `apt-daily.timer`:

```text
[Unit]
Description=Daily apt download activities

[Timer]
OnCalendar=*-*-* 6,18:00
RandomizedDelaySec=12h
Persistent=true

[Install]
WantedBy=timers.target
```

`Persistent=true` runs a missed job after the machine was off; `RandomizedDelaySec` spreads millions of machines over
twelve hours, so they do not all hit the download servers at once. `systemctl list-timers` shows them all.

A timer's times are written in another way than cron's. `systemd-analyze calendar` reads them, and says when the next one comes. This
is report.sh, every Monday at 09:00:

```bash run
systemd-analyze calendar "Mon *-*-* 09:00"
```

```text
  Original form: Mon *-*-* 09:00
Normalized form: Mon *-*-* 09:00:00
    Next elapse: Mon 2026-12-28 09:00:00 UTC
       From now: 3 days left
```

**Fewer rights for a service.** `User=` is the first step, and systemd has many more. `systemd-analyze security` looks at about eighty of
them, and ends with a mark between 0 (locked in) and 10 (free to do anything):

```bash run
cd /workspace/14-services
systemd-analyze security --offline=true --no-pager wind.service | tail -n 1
```

```text
→ Overall exposure level for wind.service: 9.0 UNSAFE 😨
```

Four lines more under `[Service]` cost nothing, and stop a good deal: `NoNewPrivileges=yes` (no way to more rights, not even with
`sudo`), `ProtectSystem=strict` (all disks are read-only for it), `ProtectHome=yes` (the home folders are out of sight) and
`PrivateTmp=yes` (a `/tmp` of its own). With them, the mark is 8.3. A service that writes files then also needs
`ReadWritePaths=` with their folder. Do not hunt for a 0: add a line, start the service, and see whether it still works.

**A short history of init.** Unix's first program, `init`, ran a list of shell scripts at boot, one after the other.
As servers grew, booting got slow and services had no one to restart them. **Upstart** (Ubuntu, 2006) and **systemd**
(Lennart Poettering and Kay Sievers, 2010) started services in parallel and watched over them. By 2015 most big
distributions had moved to systemd. `systemd-analyze` says how long a boot took. On the practice server:

```other-machine
$ systemd-analyze
Startup finished in 3.026s (kernel) + 22.112s (userspace) = 25.139s 
graphical.target reached after 21.729s in userspace.
```

`cron` itself dates from Unix in the 1970s; the one on Ubuntu and Debian goes back to the version that Paul Vixie first released in
1987.
:::

:::step{type=recap}
You can now:

- explain what systemd does as PID 1, and use `systemctl` (`status`, `start`, `stop`, `restart`, `enable`,
  `daemon-reload`) and `journalctl -u`;
- say what happens when a machine boots, and see with `uptime -s` when it last did;
- read and write a unit file: `[Unit]`, `[Service]` with `ExecStart`, `User`, `WorkingDirectory`, `Environment`,
  `Restart`, and `[Install]`, and say which line of an old start script it replaces;
- let systemd read a unit file before it goes to a server, with `systemd-analyze verify`;
- find out why a service did not start: `systemctl status` first, then its journal;
- read and write crontab lines, with `*`, lists, ranges and `*/N`, and say when a job runs, where it starts, and what it does not
  know: your PATH;
- pack a folder with `tar`, list it, unpack it somewhere else, and prove with `diff -r` that a backup can be restored.

Next, chapter 15, the capstone: the observatory's app is down on the night of an eclipse, and you are on call.

:::photo{src="/lesson-images/linux/linux-14-notes.webp" alt="Handwritten notes about services and cron: systemctl status / restart; journalctl -u name; ExecStart needs full paths; min hour day month weekday; */5 = every 5 minutes" ai="true"}
One page of notes for this chapter.
:::
:::

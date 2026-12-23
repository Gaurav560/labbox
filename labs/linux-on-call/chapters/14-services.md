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
| `systemctl enable tara` | start it at every boot (`disable` undoes it) |
| `systemctl daemon-reload` | read changed unit files again |
| `journalctl -u tara` | its logs (`-f` to follow, `--since "1 hour ago"`) |

**One honest word before you try them.** This lab's machine is a **container**, a lightweight box inside a bigger server, and
containers usually run without systemd. Look at its process number 1, and ask where the two tools of this chapter are:

```bash run
ps -o pid,comm -p 1
which systemctl crontab
```

```text
    PID COMMAND
      1 docker-init
```

PID 1 is a tiny program that only looks after the others, and `which` prints nothing: neither `systemctl` nor `crontab` is
installed here. So in this chapter you **read** what a real server says, you **write** the files exactly as on a real server,
and the check reads them the way systemd and cron would.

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
:::

:::step{type=example title="Worked example: reading a real unit file"}
A service is described by a **unit file**, a small text file with sections in square brackets and `Key=value` lines.
This is the real unit of the cron service on the same computer, `/usr/lib/systemd/system/cron.service`:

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

Three sections and eight `Key=value` lines, each on a line of its own. The names of the keys are all in the step before this one:
look which key says what the table asks for. The comment line at the top may stay. Press **Check**.

The usual slips, each one tried against the check:

- `ExecStart=python3 server.py 8080`, the way you would type it in a terminal. That leans on two other settings being right.
  The table gives the full command, and Check asks for it.
- A key in the wrong section, like `User=` under `[Unit]`. systemd ignores it there, and the app would run as root. Check says
  where it belongs.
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

:::step{type=task task=cron_lines title="Your turn: Tara's crontab" file="14-services/crontab.txt" line="3"}
Add three jobs to `crontab.txt` in `/workspace/14-services`, one line each, with full paths:

1. `/srv/tara/backup.sh` every day at **02:30**;
2. `/srv/tara/report.sh` every **Monday** at **09:00**;
3. `/srv/tara/health.sh` every **5 minutes**.

It helps to say each time in words first, field by field: "minute ..., hour ..., any day of the month, any month, ...". Then turn
the words into the five fields. Press **Check**.

The usual slips, each one tried against the check:

- Hour and minute swapped, `9 0 * * 1`. That is 00:09 on Mondays.
- `5 * * * *` for "every 5 minutes". That really means "at minute 5 of every hour".
- A first try that is still there above the right line. cron would run the job on both schedules.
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

:::step{type=deep-dive title="Go deeper: timers, backups with tar, and how init came to be"}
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

**What a backup job usually does.** `tar` packs a folder into one compressed file. `-C` says where to start from, so that the
names inside stay short:

```bash run
tar czf /tmp/services.tar.gz -C /workspace 14-services
ls -lh /tmp/services.tar.gz
tar tzf /tmp/services.tar.gz
```

```text
-rw-r--r-- 1 learner learner 428 Dec 23 21:39 /tmp/services.tar.gz
14-services/
14-services/crontab.txt
14-services/tara.service
```

`c` create, `z` compress, `f` the file name; `t` lists what is inside, and `x` unpacks. A real backup job adds the
date to the name (`$(date +%F)`; directly in a crontab line, a `%` must be written `\%`), copies the file to another machine,
and deletes copies older than a few weeks.

And a backup nobody has ever restored is only a hope. Test it: unpack it somewhere else, and compare.

```bash run
mkdir -p /tmp/restore
tar xzf /tmp/services.tar.gz -C /tmp/restore
diff -r /workspace/14-services /tmp/restore/14-services && echo "the same"
```

```text
the same
```

**A short history of init.** Unix's first program, `init`, ran a list of shell scripts at boot, one after the other.
As servers grew, booting got slow and services had no one to restart them. **Upstart** (Ubuntu, 2006) and **systemd**
(Lennart Poettering and Kay Sievers, 2010) started services in parallel and watched over them. By 2015 most big
distributions had moved to systemd. `cron` itself dates from Unix in the 1970s; the one on Ubuntu and Debian goes back to the
version that Paul Vixie first released in 1987.
:::

:::step{type=recap}
You can now:

- explain what systemd does as PID 1, and use `systemctl` (`status`, `start`, `stop`, `restart`, `enable`,
  `daemon-reload`) and `journalctl -u`;
- read and write a unit file: `[Unit]`, `[Service]` with `ExecStart`, `User`, `WorkingDirectory`, `Environment`,
  `Restart`, and `[Install]`;
- read and write crontab lines, with `*`, lists, ranges and `*/N`, and remember that a job starts at home, without your PATH;
- know where timers and `tar` backups fit in.

Next, chapter 15, the capstone: the observatory's app is down on the night of an eclipse, and you are on call.

:::photo{src="/lesson-images/linux/linux-14-notes.webp" alt="Handwritten notes about services and cron: systemctl status / restart; journalctl -u name; ExecStart needs full paths; min hour day month weekday; */5 = every 5 minutes" ai="true"}
One page of notes for this chapter.
:::
:::

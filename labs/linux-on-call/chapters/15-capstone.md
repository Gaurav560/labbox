:::step{type=story title="The eclipse night"}
Tonight there is a total eclipse of the Moon, and half of Maharashtra wants to watch it with Tara. Schools have
projectors ready, and a news channel has put the observatory's live status on its website. At 21:40, thirty minutes
before the eclipse begins, Anjali calls you: "The status app is down. Nothing answers. Someone redeployed it this
afternoon, from a copy on a laptop. Please, tonight of all nights."

```bash run
cd /workspace/15-capstone
curl http://localhost:8090/health
```

```text
curl: (7) Failed to connect to localhost port 8090 after 0 ms: Couldn't connect to server
```

Nothing is listening on port 8090. The app is not running at all.

This capstone has no worked example and no recipe. You have every tool you need: reading files (3), permissions (7),
processes (8), scripts (10), the environment (12), networking (13) and cron (14). The job is the one every on-call
engineer does: **look, read every error, fix one thing at a time, and check after each fix.** Then make sure it can
never stay down this long again.

:::photo{src="/lesson-images/linux/lunar-eclipse.webp" alt="The full Moon glowing red and orange during a total lunar eclipse, against a black sky" credit="Scott Taylor, U.S. Navy" license="Public domain" source="https://commons.wikimedia.org/wiki/File:US_Navy_041027-N-9500T-001_The_moon_turns_red_and_orange_during_a_total_lunar_eclipse.jpg"}
A total eclipse of the Moon: the Moon turns red.
:::

:::mission
Bring the observatory's app back on port 8090, then write a watchdog that restarts it whenever it falls over.
:::
:::

:::step{type=try title="Look before you touch"}
Start, as always, by looking. Here is everything the app needs, in one folder:

```bash run
cd /workspace/15-capstone
ls
ls -l app
```

```text
app  watchdog.sh
total 16
-rw-r--r-- 1 learner learner   70 Dec 23 20:57 app.env
-rw-r--r-- 1 learner learner 1225 Dec 23 20:57 server.py
-rw-r--r-- 1 learner learner  320 Dec 23 20:57 start.sh
---------- 1 learner learner  247 Dec 23 20:57 tonight.json
```

`start.sh` starts the app, and `app.env` holds its settings. Read both:

```bash run
cat app/start.sh
cat app/app.env
```

```text
#!/usr/bin/env bash
# start.sh: start the Tara observatory app in the background.
# Its output goes to logs/app.log and its process id to app.pid.
cd "$(dirname "$0")"
set -a; . ./app.env; set +a
nohup python3 server.py >> logs/app.log 2>&1 &
echo $! > app.pid
echo "Tara app started (PID $(cat app.pid)) on port $PORT"
# Settings for the Tara observatory app.
PORT=8090
APP_ENV=production
```

Read every line, slowly. Two of the four lines of `ls -l` should already worry you, and `start.sh` names a file in a folder
that is not in the listing. (`set -a` exports every variable that `app.env` sets, so the app sees them: chapter 12.)
:::

:::step{type=concept title="How on-call engineers work"}
A calm, repeatable method beats cleverness at 21:40:

1. **Reproduce.** Run exactly what fails: here, `./start.sh` inside `app`, the way the deploy runs it.
2. **Read the error, all of it.** The first error is usually the real one; read Python errors from the bottom line up.
3. **Fix one thing.** Then run the same command again. One change at a time, so you always know what helped.
4. **Do not trust "started".** A script can print a cheerful message while the program behind it dies a second later.
   Check for real: `ps`, `ss -ltnp`, `curl`, and the app's own log.
5. **Write down what you found**, for the people who come after you.

Where to look, layer by layer:

| Question | Command |
|---|---|
| Can I even run it? | `ls -l`, then `./start.sh` |
| Did it start, and is it still running? | `cat app.pid`, `ps -p $(cat app.pid)` |
| What did it say before it died? | `tail logs/app.log` |
| Is it listening? | `ss -ltnp` |
| Does it answer correctly? | `curl -s localhost:8090/health`, `curl -s localhost:8090/tonight` |

There are **three** separate problems. Each one hides the next.
:::

:::step{type=predict title="Guess first"}
:::question
`start.sh` prints "Tara app started (PID 1367) on port 8090", but `curl` still gets no answer. What has most likely happened?
:::
- [x] The app was started, and ended right after that
- [ ] The app runs, but on another port than the one it says
- [ ] The app runs, and needs a minute before it can answer
:::explain
`start.sh` only launches the app in the background and prints a message; it never checks that the app stayed up. The
app's own errors go to `logs/app.log`, so that is where to look next. "Started" is a promise, not a fact.
:::
:::

:::step{type=task task=capstone_fix title="Your turn: bring Tara back"}
In `/workspace/15-capstone/app`, find and fix every problem, until:

- `./start.sh` runs without errors;
- `curl -s localhost:8090/health` answers `ok`;
- `curl -s localhost:8090/tonight` shows tonight's plan, with the Crab Nebula in it.

This is the round to walk, again and again, one fix at a time:

```bash run
cd /workspace/15-capstone/app
./start.sh
sleep 1
curl -s localhost:8090/tonight | head -3
```

There is no recipe here, only the method. Read the **first** line of whatever `./start.sh` says; fix that one thing with a
tool from the chapters named in the story; walk the round again. After every run, check for real with `curl` and the app's
log, not with what `start.sh` printed.

Two rules. Do not change `server.py`: the code is fine, the server around it is not. And give only the permissions that are
needed: `chmod -R 777` would "work", and it lets everyone on the server rewrite the app (chapter 7), so Check refuses it. The
check copies your `app` folder and runs `./start.sh` itself, so the fixes must be in the files, not only in your terminal. When
something is still wrong, it tells you how far the app got. Press **Check**.

One thing we saw on our own run is worth knowing before you start: at one point `start.sh` printed an error **and**
then `Tara app started (PID 489) on port 8090`, and ended with exit code 0. A script that prints "started" whatever
happened is exactly why rule 4 exists.

If you start the app several times while you work, an old copy may still hold the port: `ss -ltnp` shows it, and
`pkill -f "python3 server.py"` stops every copy before you try again.
:::

:::step{type=concept title="Never again: a watchdog"}
Fixing it tonight is half the job. Apps crash: a bad request, a full disk, a power cut at the dish. A **watchdog** is a
small script, run every minute by cron, that asks the app how it is, and brings it back if it does not answer. On a real
server, systemd's `Restart=on-failure` (chapter 14) does this for services that crash. A watchdog can do one thing more: catch
an app that is still running but no longer answers.

That second kind of trouble, a **frozen** program, behaves in its own way, so meet one before you write the script. A small web
server stands in for the app, on port 8091. It answers, then a STOP signal (chapter 8) freezes it:

```bash run
cd /workspace/15-capstone
python3 -m http.server 8091 > /dev/null 2>&1 &
sleep 1
curl -s -o /dev/null --max-time 3 -w "%{http_code}\n" http://localhost:8091/
kill -STOP $!
curl -s -o /dev/null --max-time 3 -w "%{http_code}\n" http://localhost:8091/
echo "exit $?"
```

```text
[1] 540
200

[1]+  Stopped                 python3 -m http.server 8091 > /dev/null 2>&1
000
exit 28
```

First 200. Then the shell reports the program as `Stopped`, and there is no answer any more: curl gave up after three seconds,
exit code 28. Without `--max-time` it would still be waiting. Now stop the frozen program, politely first, and look whether it is
gone:

```bash run
pkill -f "[h]ttp.server 8091"
sleep 1
pgrep -fa "[h]ttp.server 8091"
```

```text
540 python3 -m http.server 8091
```

Still there, and it still holds port 8091. A frozen program does nothing, so it does not act on TERM either. If you started a new
copy now, it would find "Address already in use" (chapter 13), and stop. Only KILL needs no cooperation:

```bash run
pkill -KILL -f "[h]ttp.server 8091"
sleep 1
pgrep -fa "[h]ttp.server 8091" || echo "gone"
```

```text
[1]+  Killed                  python3 -m http.server 8091 > /dev/null 2>&1
gone
```

So this is what a good watchdog does, with pieces from earlier chapters:

| Piece | From |
|---|---|
| ask `/health`, with a time limit, and do **nothing** when all is well | chapter 13's `curl`, chapter 10's `if` |
| clear away what is left of the old copy, frozen or not | `pkill` with KILL, chapter 8 |
| start the app again | `app/start.sh` |
| give it a moment, then ask `/health` **again**: rule 4, do not trust "started" | a few tries with `sleep 1`, chapters 8 and 11 |
| only then, a line in a log, with the date and time | `date '+%Y-%m-%d %H:%M:%S'` and `>>`, chapter 4 |
| work from any folder, as cron starts it | full paths, or a `cd` to one first, chapter 14 |

On a real server, one crontab line runs it every minute:

```text
* * * * * /workspace/15-capstone/watchdog.sh
```

cron calls the script by its name here, so the script needs an `x`, exactly like `start.sh` did. (This lab machine has no cron
service, chapter 14. In the next step you play cron yourself.)
:::

:::step{type=task task=capstone_watch title="Your turn: watchdog.sh" file="15-capstone/watchdog.sh" line="7"}
Finish `watchdog.sh` in `/workspace/15-capstone`, and make it executable:

- When `http://localhost:8090/health` answers within 3 seconds with status 200, it does **nothing** at all.
- Otherwise it brings the app back with `app/start.sh`, whether the app has **stopped** or is **frozen** and still holds the
  port.
- Once `/health` answers again, it adds one line to `watchdog.log` in this folder: `YYYY-MM-DD HH:MM:SS restarted the app`. If
  the app does not come back, no such line, and no waiting for ever: in a minute cron runs the script again.

It must work when started from any folder. Now play cron. This stops the app, and then runs your script three times, five
seconds apart, from another folder and with cron's small environment (chapter 14):

```bash run
pkill -f "[p]ython3 server.py"
cd /
for i in 1 2 3; do
  env -i HOME="$HOME" PATH=/usr/bin:/bin /bin/sh -c /workspace/15-capstone/watchdog.sh
  sleep 5
done
curl -s http://localhost:8090/health
cat /workspace/15-capstone/watchdog.log
```

You are done when the app answers `ok` again and the log got **one** new line, not three. Then try it with a frozen app: the
same block, with `pkill -STOP -f` in its first line. Press **Check**, which tries all of this, and also an app that answers with
status 500 and one that cannot start.

The usual slips, each one tried against the check:

- No `cd` at the top, and no full paths. From another folder the script does not find `app/start.sh`, and Check says it did not
  bring the app back.
- Only starting the app, without clearing the old copy away. For a stopped app that is enough. For a frozen one the new copy
  finds the port taken and stops, while the log says "restarted".
- curl without a time limit. A frozen app then freezes the watchdog too.
- curl without `-f`, and no look at the status code. An app that answers 500 to everybody then counts as healthy (chapter 13).
- `>` instead of `>>`. Every restart wipes out the lines of the nights before.
- The log line outside the "it is down" branch. Then the log grows every minute, on a healthy app too.
:::

:::step{type=try title="On your own: a new version, and nobody notices"}
The eclipse is over, and Tara stayed on the air until the last minute. At breakfast, Anjali has one more wish. The plan changes
every night, so every afternoon a new version of the app arrives from the same laptop, and yesterday one took you off the air. She
wants **one command that anybody at Tara can run, even in the middle of an eclipse**. `./release.sh FOLDER` puts the new version on
the air, or leaves the old one there, and no visitor notices.

A version is the whole folder: code, plan, settings and start script. As yesterday, `start.sh` arrives without its `x`, and the
`logs` folder is missing. This plays three afternoons, and keeps a copy of your app in `safe`. (Finish this chapter's tasks first.)

```bash run
cd /workspace/15-capstone
[ -d safe ] || cp -a app safe
for version in comma port good; do
  mkdir -p new/$version
  cp safe/server.py safe/start.sh safe/app.env safe/tonight.json new/$version/
  chmod -x new/$version/start.sh
  sed -i 's/2026-11-23/2026-11-24/; s/Jupiter/Andromeda Galaxy/' new/$version/tonight.json
done
sed -i 's/"dish": 3}/"dish": 3},/' new/comma/tonight.json
sed -i 's/8090/8009/' new/port/app.env
```

This time there is no Check, no TODO and no recipe: `release.sh` is a new file, and how it works is up to you. You are done when this
is true:

| `./release.sh` with | What is in the folder | Exit code | The plan on port 8090 | Questions without an answer |
|---|---|---|---|---|
| `new/comma` | a comma too many in the plan, so the app dies at its start | 1 | the old one | none |
| `new/port` | two digits swapped in `app.env`: port 8009 | 1 | the old one, again | 100 at most |
| `nowhere`, or nothing at all | | 1 | the old one | none |
| `new/good` | the plan for 24 November, and all in order | 0 | the new one | 10 at most |

With every 1 comes the reason, on standard error. And two more things that a careful engineer looks at: exactly one copy of the app
runs afterwards, and `app/logs/app.log` still has all its lines of last night.

See for yourself. Here a visitor asks about ten times a second while your script works:

```bash
cd /workspace/15-capstone
while sleep 0.1; do
  curl -s --max-time 1 -o /dev/null -w "%{http_code}\n" localhost:8090/tonight
done > visitors.txt &
./release.sh new/good; echo "exit $?"
sleep 1
kill $!
curl -s localhost:8090/tonight | jq -r .date
sort visitors.txt | uniq -c
pgrep -fa "[s]erver.py"
```

Our own script gives this (`000` is a question without an answer):

```text
On the air: new/good
exit 0
2026-11-24
      1 000
     10 200
14809 python3 server.py
```

A wrong result tells you where to look:

| You see | Look here |
|---|---|
| dozens of `000` for `new/comma` | the old version was stopped before anybody knew whether the new one works |
| exit 0, and still the old date | somebody answers on port 8090, but who? (chapter 13) |
| two lines from `pgrep` | a copy that should be gone still runs, on another port |
| `app.log` has become shorter | the log went away together with the old version |

Take as long as you like, tomorrow too. Chapters 2, 8, 10, 12 and 13 have what you need. When all four lines are true, break a fourth
folder in a way of your own. Does your script notice? (To begin again:
`pkill -f "[s]erver.py"; rm -rf app; cp -a safe app; ./app/start.sh`.)

One way to do it is further down, in "Go deeper: where to go from here".
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why did the app fail even after `start.sh` was executable and the `logs` folder existed?
:::
- [ ] The copy from the afternoon was still there, and it held port 8090
- [ ] `python3` was started without the settings from `app.env`
- [x] Nobody, not even its owner, was allowed to read `tonight.json`
:::explain
The last line of the traceback in `logs/app.log` said `PermissionError: [Errno 13] Permission denied` on
`tonight.json`. A careless copy had stripped its permissions, down to mode `000`; `chmod 644` gives them back.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why must the watchdog do nothing at all when the app is healthy?
:::
- [x] A restart would cut off a working app, and fill the log with noise
- [ ] cron breaks off a job that has not finished when the next minute begins
- [ ] A healthy app refuses KILL, so the script would end with an error
:::explain
It runs 1,440 times a day. A restart each time would cut off everyone who is just talking to the app. And a log is only useful when
a line in it means something: the app fell over, at this time, and was brought back.
:::
:::

:::step{type=deep-dive title="Go deeper: where to go from here"}
**One way to write `release.sh`.** Look here after your own try. Yours may look different and be just as good.

```bash
#!/usr/bin/env bash
# release.sh FOLDER: puts the version in FOLDER on the air. If it is no good, the one of now stays, or comes back.
set -euo pipefail

die() { echo "release.sh: $*" >&2; exit 1; }

plan() {                    # plan PORT: what /tonight says there. It asks for up to 5 seconds.
  for _ in {1..50}; do
    curl -sf --max-time 1 "http://localhost:$1/tonight" && return
    sleep 0.1
  done
  return 1
}

change() {                  # change NEXT LAST: the folder NEXT becomes the app, and the app of now is kept as LAST
  pkill -KILL -f "[p]ython3 server.py" || true
  while pgrep -f "[p]ython3 server.py" > /dev/null; do sleep 0.05; done
  rm -rf "$2"
  mv app "$2"
  mv "$1" app
  mv "$2/logs" app/         # the log belongs to the app, not to a version
  ./app/start.sh > /dev/null
}

[ -f "${1:-}/server.py" ] || die "which version? For example: ./release.sh new/good"
version=$(readlink -f "$1")   # before the cd, so that a short path is enough
cd /workspace/15-capstone

# 1. A copy of our own, with the x that the laptop forgets, and without a log from there
rm -rf next
cp -r "$version" next
rm -rf next/logs
chmod +x next/start.sh

# 2. A rehearsal, on a port where nobody asks. The app on 8090 goes on.
python3 next/server.py 8099 > rehearsal.log 2>&1 &
rehearsal=$!
trap 'kill "$rehearsal" 2> /dev/null || true' EXIT
new=$(plan 8099) || die "$1 does not start: $(tail -n 1 rehearsal.log)"

# 3. On the air. If 8090 does not say the same as the rehearsal, back to the version from before.
change next before
[ "$(plan 8090)" = "$new" ] && { echo "On the air: $1"; exit 0; }
change before broken
plan 8090 > /dev/null || die "neither $1 nor the version from before comes up on port 8090"
die "$1 does not come up on port 8090. The version from before is on the air again."
```

- **A rehearsal comes first.** The new version runs beside the old one, on port 8099, where nobody asks. `new/comma` dies there, and no
  visitor ever sees it. (The script starts `server.py` itself, as in chapter 13. `start.sh` always takes its port from `app.env`.)
- **What counts is what the visitors get.** So the script compares the plan on port 8090 with the plan of the rehearsal. Our first
  version only asked `/health`, and stopped the app by the number in `app.pid`. Then we let `watchdog.sh` run beside it, again and
  again, through 50 releases. Once it stepped in at a bad moment, and an old copy kept the port. From then on, every second release
  said "On the air" about a plan that nobody could see. The script above got 50 of 50 right.
- **There is always a way back.** The version that worked waits in `before`, and `mv` only changes names, so the change takes a moment
  (chapter 2). `new/port` passes the rehearsal and fails on the air: that costs five seconds of silence. And when the plan itself is
  wrong, which no script can know, `./release.sh before` brings yesterday's back.
- **The log moves along,** because it belongs to the app, and not to one version of it.
- **Two other ways are just as right.** A folder for every version, and a link that points to the one on the air (chapter 2), lets you
  go back more than one step. And settings can stay on the server: the port belongs to this machine, not to a laptop (chapter 12). Then
  `new/port` cannot happen at all.

You now know the Linux that most engineers use every day, and the habits that make on-call nights short. Some
directions for later:

**A server of your own.** The best way to keep this knowledge is to use it: a cheap cloud server, or an old laptop with
Ubuntu Server, and something of your own to run on it. Begin with the parts that this lab's machine could only show you:

1. sign in with a key, copy your files over, and close every door that need not be open (chapter 13);
2. make an account for yourself that may use `sudo`, and stop signing in as root (chapter 7);
3. bring the machine up to date with `apt`, and install what you miss (chapter 12);
4. let systemd run your program, and let cron make a backup of it every night (chapter 14). Then restore one.

**Containers.** Docker and Kubernetes run apps in boxes like this lab's machine: every Linux idea in this course
(processes, signals, ports, environment variables, file permissions) works the same inside them.

**Monitoring.** Instead of a watchdog per app, teams collect numbers and logs from every server (Prometheus, Grafana,
Loki) and get an alert before users notice. The questions are still the ones you learned: is it up, is it slow, what
does the log say.

**Automation.** Tools like Ansible write down a server's whole setup (users, packages, permissions, services, cron jobs)
as files, so a new server is built in minutes and every server is the same.
:::

:::step{type=recap}
You can now:

- work an incident with a method: reproduce, read every error, fix one thing, verify for real, write it down;
- find problems layer by layer: permissions, missing folders, the app's own log, listening ports, HTTP answers;
- see that "started" is not "running", and check with `ps`, `ss -ltnp` and `curl`;
- keep an app alive with a quiet watchdog run by cron, one that also catches a frozen app and only logs what is true.

You have finished Linux on call: from your first `ls` to bringing an observatory back on the air on the night of an
eclipse. Well done.

:::photo{src="/lesson-images/linux/linux-15-notes.webp" alt="Handwritten notes about on call: 1. reproduce; 2. read every error; 3. fix one thing, check again; started is not running; a quiet watchdog" ai="true"}
One page of notes for this chapter.
:::
:::

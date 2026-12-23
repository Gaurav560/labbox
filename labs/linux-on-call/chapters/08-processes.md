:::step{type=story title="Something is eating the processor"}
At two in the morning the dishes started missing their targets: the program that steers them reacts late, as if the
server were too busy to answer. It is. A test program someone left running is spinning in a loop, doing nothing useful,
and using a whole processor core while it does.

Every running program on Linux is a **process**. This chapter teaches you to see them, find the one that misbehaves,
and stop it, **politely first**, because a program stopped in the middle of writing a file can leave that file broken.
And you will learn the other side: starting a long job in the background, so it keeps working after you log out.

Railways solved "please stop" long before computers: a signal on a post, which the driver obeys. Linux talks to
processes the same way, with **signals**: short messages like "please finish up", "stop now", "your terminal has gone".

:::photo{src="/lesson-images/linux/railway-signals.webp" alt="Semaphore railway signals on a tall post beside a single railway line running along a sea wall" credit="Alan Hughes" license="CC BY-SA 2.0" source="https://commons.wikimedia.org/wiki/File:Railway_semaphore_signals_-_geograph.org.uk_-_6994272.jpg"}
Semaphore railway signals: one message, obeyed by the driver.
:::

:::mission
Write a script that stops a runaway program properly, and start the night report in the background.
:::
:::

:::step{type=concept title="Processes, PIDs and ps"}
When you run a program, the kernel makes a **process**: the running program, with its own memory and its own number,
the **PID** (process id). The process that started it is its **parent** (PPID). Your shell is a process; every command
you type becomes a child of it.

`./hogger` is the runaway program. Start it yourself, so there is something to look at. The `&` at the end starts it **in
the background**, which means that you keep your prompt; `> /dev/null` throws away what it prints:

```bash run
cd /workspace/08-processes
./hogger > /dev/null &
```

```text
[1] 105
```

The shell answers with a job number, `[1]`, and the PID of the new process, here 105. (Yours will be another number.)

`ps` lists processes. With `-o` you choose the columns, and with `-C` you pick by name:

```bash run
ps -o pid,ppid,%cpu,%mem,etime,comm -C hogger
```

```text
    PID    PPID %CPU %MEM     ELAPSED COMMAND
    105      92 47.1  0.0       00:02 hogger
```

PID 105, started by process 92 (your shell), running for 2 seconds, and using about **half** of a processor core. Why half,
and not all of it? This lab machine is allowed half of one core, and the runaway takes **all** of what it is allowed:
nothing is left for anything else. (We ran it on a machine without that limit, and it showed 97.4.)

`pgrep` prints only the PIDs. `-x` means that the name must be exactly this one:

```bash run
pgrep -x hogger
```

```text
105
```

And `pkill` sends a signal, a short message, to every process with that name. Without more words, the message is "please
stop" (the next step is about signals):

```bash run
pkill -x hogger
```

The shell reports `[1]+  Terminated   ./hogger > /dev/null`. It says so only together with its next prompt, so press Enter
once if you do not see it. Is the program really gone?

```bash run
pgrep -x hogger || echo "no hogger left"
```

```text
no hogger left
```

(`A || B` runs B only if A failed, and `pgrep` counts finding nothing as failing.)

**The whole machine.** `ps aux` shows every process, with its user:

```bash run
ps aux
```

```text
USER         PID %CPU %MEM    VSZ   RSS TTY      STAT START   TIME COMMAND
learner        1  0.5  0.0   1108   776 pts/0    Ss   21:10   0:00 /sbin/docker-init -- sleep infinity
learner        7  0.0  0.0   3136  1860 pts/0    S+   21:10   0:00 sleep infinity
learner        8  1.0  0.0   5028  4284 pts/1    Ss   21:10   0:00 /bin/bash -l
learner       21  0.0  0.0   8296  4332 pts/1    R+   21:10   0:00 ps aux
```

A lab machine is small; a busy server shows hundreds of lines. Process 1 is the first process of the machine: it starts the
rest and collects finished children. Under it is the program that keeps this lab machine switched on. It happens to be
called `sleep`, so never type `pkill sleep` here: we did, and the machine switched itself off. (If it happens to you, start
the machine again; your files are safe.)

**A live view.** `top` is a screen that sorts the processes by CPU and refreshes every few seconds. Type `top` to see it,
and press `q` to leave. (`htop` is a friendlier version, with the same `q`.) In a script you want one round and no screen,
which is `-b -n 1`:

```bash run
./hogger > /dev/null &
sleep 1
top -b -n 1 | head -8 | tail -2
kill $!
```

```text
[1] 110
    PID USER      PR  NI    VIRT    RES    SHR S  %CPU  %MEM     TIME+ COMMAND
    110 learner   20   0    4764   3556   3288 R  50.0   0.0   0:00.64 hogger
```

The columns that matter: `S` is the state (`R` running, `S` sleeping, waiting for something), `%CPU` and `%MEM` the
share of processor and memory, and `TIME+` the processor time used so far. In the last line, `$!` is the PID of the program
you last started in the background, so `kill $!` stops exactly that one.

The runaway always floats to the top of `top`. On a real incident, that is where you look first.
:::

:::step{type=concept title="Signals: asking a process to stop"}
`kill` sends a **signal** to a process. Despite the name, most signals are requests:

| Signal | Number | Means | The process can |
|---|---|---|---|
| `TERM` | 15 | please finish and exit (what `kill` sends by default) | clean up first, or even ignore it |
| `INT` | 2 | interrupt (what **Ctrl+C** sends) | clean up first, or ignore it |
| `HUP` | 1 | hang-up: your terminal has closed | many servers reload their settings |
| `KILL` | 9 | stop now | **nothing**: the kernel ends it on the spot |
| `STOP` / `CONT` | 19 / 18 | pause / carry on (**Ctrl+Z** sends `TSTP`, a pause the program may catch) | nothing for STOP |

The order matters. **TERM first**: a well-written program closes its files, finishes the record it was writing, and
exits cleanly. **KILL only if it will not go**: KILL cannot be caught, so the program gets no chance to clean up, and
whatever it was half-way through writing stays half-written.

:::diagram{name="linux-signals"}
TERM asks; a good program cleans up and exits. Only a program that ignores TERM gets KILL a few seconds later.
:::

You can send a signal by PID (`kill 105`, `kill -KILL 105`), by name (`pkill -x hogger`, `pkill -KILL -x hogger`), or to a
background job by its number (`kill %1`).

**Check yourself:** you press Ctrl+C in front of a running command. Which signal does it get? (INT, number 2.)
:::

:::step{type=example title="Worked example: a process that will not listen" file="08-processes/wait_for.sh" line="4-14"}
`./hogger stubborn` is the same runaway, written to **ignore** TERM. Here is what an engineer sees. Start it:

```bash run
cd /workspace/08-processes
./hogger stubborn &
```

```text
[1] 115
```

Ask it politely. `pkill` sends TERM when you name no signal; here we write it out:

```bash run
pkill -TERM -x hogger
```

```text
hogger: I ignore TERM
```

The program got the message, printed that line, and carried on. `ps` still shows it, running:

```bash run
ps -o pid,stat,comm -C hogger
```

```text
    PID STAT COMMAND
    115 R    hogger
```

KILL does not ask:

```bash run
pkill -KILL -x hogger
```

This time the shell reports `[1]+  Killed   ./hogger stubborn`, and nothing is left:

```bash run
pgrep -x hogger || echo "gone"
```

```text
gone
```

That is the whole recipe every service manager follows: **TERM, wait a few seconds, then KILL what is left.** systemd
(chapter 14) waits 90 seconds by default; Docker waits 10.

**Waiting, but not for ever.** "Wait a few seconds" is easy for you and new for a script. A good script does not simply
sleep for 3 seconds: it looks again and again, goes on as soon as it can, and gives up at a limit. `wait_for.sh`, open in
the editor, does that for a file. At the end of a night the dishes write a file called `parked`, and this script waits for
it:

```bash
file="$1"
for try in 1 2 3 4 5 6; do
  if ls "$file" > /dev/null 2>&1; then
    echo "try $try: $file is there"
    exit 0
  fi
  echo "try $try: not yet"
  sleep 0.5
done
echo "gave up after 3 seconds"
exit 1
```

1. `file="$1"` saves the first argument under a name, so the rest reads clearly.
2. `for try in 1 2 3 4 5 6; do ... done` runs the lines between `do` and `done` six times. (Chapter 11 is about loops.)
3. `if COMMAND; then ... fi` asks whether a command **worked**. We only want `ls`'s answer, yes or no, so everything it
   prints goes to `/dev/null`. With a `!` in front, `if ! ls ...`, the question is turned around: did it fail?
4. `exit 0` ends the script early, with success. If it never came to that, the lines after the loop run.
5. `sleep 0.5` waits half a second, so six tries are 3 seconds.

Run it. There is no such file yet:

```bash run
bash wait_for.sh /tmp/parked
```

```text
try 1: not yet
try 2: not yet
try 3: not yet
try 4: not yet
try 5: not yet
try 6: not yet
gave up after 3 seconds
```

Make the file, and run it again. It is done at once:

```bash run
touch /tmp/parked
bash wait_for.sh /tmp/parked
rm /tmp/parked
```

```text
try 1: /tmp/parked is there
```

**One trap before you write your own.** `pkill -f` and `pgrep -f` match the **whole command line**. A script called
`stop.sh` run as `bash stop.sh hogger` has `hogger` in its own command line, so `pkill -f hogger` would stop the script
itself. `-x` matches the exact **process name**, which is `bash` for your script and `hogger` for the runaway.
:::

:::step{type=predict title="Guess first"}
:::question
A program ignores TERM. You send KILL. Can it ignore that too?
:::
- [ ] Yes, if its author wrote code that catches KILL
- [x] No: the kernel ends it, and never asks the program
- [ ] Yes, but only when it was started as root
:::explain
KILL and STOP are the two signals a process cannot catch or ignore. That is what makes KILL the last resort: it always
works, but the program gets no chance to save anything.
:::
:::

:::step{type=task task=stop_hog title="Your turn: stop.sh" file="08-processes/stop.sh" line="7"}
Finish `stop.sh` in `/workspace/08-processes`. Given a process name as `"$1"`, it:

1. sends **TERM** to every process with exactly that name;
2. gives them up to **3 seconds** to go, and does not wait longer than needed: as soon as none is left, it is done;
3. sends **KILL** to any that are still running after that.

It must never stop itself, or a process with another name. And if nothing has that name, there is nothing to do.

You have all the parts: `pkill` with a signal and `-x`, `pgrep -x` to ask whether any are left (it fails when none is),
and the shape of `wait_for.sh`, a few tries with half a second between them.

Try it on two runaways at once, a polite one and a stubborn one:

```bash run
cd /workspace/08-processes
./hogger > /dev/null &
./hogger stubborn &
sleep 0.5
bash stop.sh hogger
pgrep -x hogger || echo "all gone"
```

With a finished script, the terminal shows this (the numbers differ):

```text
[1] 21
[2] 22
hogger: I ignore TERM
[1]-  Terminated              ./hogger > /dev/null
[2]+  Killed                  ./hogger stubborn
all gone
```

The check runs your script on processes it starts itself. Press **Check**.

If runaways are left over from a try that went wrong, `pkill -KILL -x hogger` clears them away.

The usual slips, each one tried against the check:

- `pkill -f "$1"`: the script's own command line, `bash stop.sh hog123`, contains the name, so it stopped itself
  half-way. Check spots it.
- Only `pkill -KILL -x "$1"`: everything stops at once, the stubborn one included, but nobody got a polite TERM
  and a moment to clean up. Check notices that it finished instantly.
:::

:::step{type=concept title="Background jobs, and surviving a closed terminal"}
You have used `&` a few times now: the command runs in the **background**, and the shell gives you the prompt back at once.
`jobs` lists what this shell has running there:

```bash run
sleep 300 &
jobs
```

```text
[1] 130
[1]+  Running                 sleep 300 &
```

`fg` brings a job back to the front. Try it: type `fg`, and the prompt is gone, because the terminal belongs to `sleep`
now. **Ctrl+C** ends it. (**Ctrl+Z** would pause it instead, and `bg` lets a paused job carry on in the background.)

**When the terminal closes.** There is a catch. When your terminal closes, or your connection to a server drops, the shell
sends **HUP** to its jobs, and by default HUP ends a process. Your two-hour job dies with your Wi-Fi. Two ways around it:

- `nohup command > file 2>&1 &`: **no hang-up**, the command ignores HUP, and its output goes to a file because there
  will be no terminal to show it on;
- `tmux` or `screen`: a terminal that keeps running on the server, which you can leave and come back to later.

You can see what `nohup` does without closing anything. Start two jobs, one plain and one with `nohup`, and send HUP to
both yourself:

```bash run
sleep 300 &
plain=$!
nohup sleep 300 > /dev/null 2>&1 &
safe=$!
sleep 0.5
kill -HUP $plain $safe
sleep 0.5
ps -o pid,cmd -p $plain,$safe
kill $safe
```

```text
[1] 225
[2] 226
[1]-  Hangup                  sleep 300
    PID CMD
    226 sleep 300
```

After each start, the line with `$!` saved the PID of that job in a variable, `plain` and `safe`. The plain job ended with
`Hangup`; the one with `nohup` did not even notice, `ps` still shows it. The last line stops it with TERM, the signal it does
listen to.

One thing is different in this lab. When you close a terminal tab here, the platform clears away everything that was
started in it, `nohup` or not, so that no forgotten program keeps running. On a real server, the job with `nohup` stays.

**Waiting for a job.** Inside a script, `wait $pid` waits until a background job ends and gives you its exit code:

```bash run
sleep 1 &
wait $!
echo "exit $?"
```

```text
[1] 135
[1]+  Done                    sleep 1
exit 0
```

And for a job that was stopped by a signal:

```bash run
sleep 30 &
pid=$!
kill $pid
wait $pid
echo "exit $?"
```

```text
[1] 136
[1]+  Terminated              sleep 30
exit 143
```

A process ended by a signal exits with 128 plus the signal's number: 143 is 128 + 15, TERM.
:::

:::step{type=task task=run_background title="Your turn: the night report in the background" file="08-processes/start-report.sh" line="6"}
`slow-report.sh` takes a few seconds, and on a real night it would take an hour. Finish `start-report.sh` so that it:

1. starts `./slow-report.sh` in the background, protected from a hang-up;
2. sends **everything** it prints, results and problems, into `report.log`;
3. writes the report's PID into `report.pid`, so that others can find it;
4. comes back at once, while the report is still working.

Try it. The first three commands should answer at once:

```bash run
cd /workspace/08-processes
bash start-report.sh
cat report.pid
ps -o pid,cmd -p $(cat report.pid)
```

(`$(cat report.pid)` runs the command inside and puts its answer in that place; chapter 10 explains it.) A few seconds
later the report is finished:

```bash run
sleep 4
cat report.log
```

Press **Check**.

The usual slips, each one tried against the check:

- No `nohup`: the report runs, but a HUP would end it. Check looks at the running process, sees that it does not ignore
  HUP, and says so.
- `echo $$` instead of `$!`: `$$` is the PID of the script itself, which has already finished, so report.pid holds a
  process that is no longer running.
- `> report.log` alone: that is only stream 1. What the report writes to stream 2 goes somewhere else.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why send TERM before KILL?
:::
- [ ] KILL works only on a program that has already received TERM
- [ ] TERM is allowed for everyone, KILL only with `sudo`
- [x] After TERM, the program can still save its work and tidy up
:::explain
A database killed in the middle of a write may need a long recovery when it starts again, or lose the last changes.
Asking first costs a few seconds and saves hours.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
You start a long job with `./backup.sh &` and close your laptop. What happens to the job?
:::
- [ ] It goes on, because `&` took it away from the terminal
- [ ] It stops, and goes on when you open the laptop again
- [x] Most likely it ends together with its terminal
:::explain
`&` only frees the prompt. When the connection is gone, the terminal closes, and the shell passes HUP on to its jobs. To survive
that, use `nohup` (or run the job inside tmux, or as a service).
:::
:::

:::step{type=deep-dive title="Go deeper: /proc, load average, and money"}
**Every process is a folder.** The kernel shows each process as a folder in `/proc`, named by its PID: `/proc/105/cmdline`
is the command line of process 105, `/proc/105/status` its state and memory. `ps` and `top` simply read these files.
`/proc/self` is always the process that is looking, here `head` itself:

```bash run
head -3 /proc/self/status
```

```text
Name:	head
Umask:	0022
State:	R (running)
```

(`pstree` draws the tree of parents and children.)

**Load average.** `uptime` and `top` show three numbers:

```bash run
uptime
```

```text
 21:07:54 up 2 days,  6:50,  0 user,  load average: 16.48, 26.69, 27.67
```

They are the average number of processes that were running, waiting for the processor, or waiting for a disk, over the
last 1, 5 and 15 minutes. Compare them with the number of cores:

```bash run
nproc
```

```text
16
```

So this computer was just busy enough in the last minute, about 16 processes for 16 cores. A quarter of an hour earlier it
had 27, and some of them had to queue. In a container like this lab machine, both numbers describe the whole host
computer, not the half core that is yours. And because waiting for a disk counts too, a high load with an idle processor
usually means a slow disk.

**Zombies.** A process that has ended but whose parent has not yet collected its exit code shows as `Z` (zombie) in
`ps`. It uses no CPU or memory, only a line in the table; it goes when the parent collects it or ends.

**Why it matters for money.** A runaway process at 100 percent of a core is not just slow for everyone else. On a cloud
server billed by the hour, or with automatic scaling that adds servers when CPU is high, a forgotten loop can quietly
cost more than the work the server was bought for. Teams set alerts on CPU and on processes that run too long for
exactly this reason.
:::

:::step{type=recap}
You can now:

- explain processes, PIDs and parents, and look at them with `ps`, `pgrep -x`, `top` and `htop`;
- send signals with `kill`, `pkill -x` and `kill %1`, and choose between TERM, INT, HUP and KILL;
- stop a program properly: TERM, wait, then KILL what is left, without matching your own script;
- run jobs in the background with `&`, `jobs`, `fg`, `bg`, keep them alive with `nohup`, and get a PID from `$!`.

Next, chapter 9: the disk is full at night, and permissions are wrong again.

:::photo{src="/lesson-images/linux/linux-08-notes.webp" alt="Handwritten notes about processes and signals: ps, top, pgrep -x name; TERM first, KILL last; Ctrl+C = INT; cmd & runs in the background; nohup survives a closed terminal" ai="true"}
One page of notes for this chapter.
:::
:::

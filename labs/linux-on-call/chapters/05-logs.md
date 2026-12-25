:::step{type=story title="Something is failing, but what?"}
Tara has a public website: anyone can see tonight's targets, the latest sky images and the status of each dish, and
schools across Maharashtra use it in their science classes. This afternoon a teacher wrote to Anjali: "The site keeps
failing for my students. Sometimes it is just very slow."

The web server keeps an **access log**: one line for every request anyone made. Somewhere in its 400 lines from this
afternoon is the answer. The questions on-call engineers ask first are nearly always the same three: **how many requests
failed? who is sending the most requests? which requests were slowest?** You will answer each one, then turn each answer
into a small script, so that next time it takes one command.

Why "log"? Sailors measured a ship's speed by throwing a piece of wood, a log, over the side on a knotted rope, and wrote
the speed into the **log book** every hour, with everything else that happened on board. A server's log is the same
idea: a diary written as things happen.

:::photo{src="/lesson-images/linux/ship-logbook.webp" alt="Two pages of a 1786 ship's log book, with dated handwritten entries in brown ink and small drawings of a coastline" credit="A. A. Buyskes" license="Public domain" source="https://commons.wikimedia.org/wiki/File:Page_from_the_logbook_of_the_Dutch_warship_Medea_in_1786.jpg"}
The log book of the Dutch warship Medea, 1786.
:::

:::mission
Answer the three on-call questions from the access log, and save each answer as a script that works on any log.
:::
:::

:::step{type=concept title="Fields: every line has the same shape"}
Look at the first lines of the log:

```bash run
cd /workspace/05-logs
head -5 access.log
```

```text
2026-11-19T12:00:00 10.0.0.31 POST /targets 200 32ms
2026-11-19T12:00:09 10.0.0.12 POST /status 200 306ms
2026-11-19T12:00:18 10.0.0.12 POST /status 200 52ms
2026-11-19T12:00:27 10.0.0.31 GET /sky 200 290ms
2026-11-19T12:00:36 10.0.0.31 POST /images 200 122ms
```

Every line has six **fields**, separated by spaces:

```text
2026-11-19T12:00:09  10.0.0.12  POST    /status  200     306ms
$1 time              $2 IP      $3 how  $4 page  $5 status  $6 duration
```

The **IP address** says which computer asked. The **status** is the server's answer, as a number with a meaning:

| Status | Means | Whose problem? |
|---|---|---|
| 2xx (200, 201) | success | nobody's |
| 3xx (302) | "look somewhere else" (a redirect) | nobody's |
| 4xx (404 not found) | the request was wrong | usually the visitor's |
| 5xx (500, 502, 503) | the server failed | **ours**: this is what wakes on-call engineers up |

The **duration** is how long the server took. Anything over a second feels broken to a person waiting.
:::

:::step{type=try title="grep: keep the lines you care about"}
`grep` prints the lines that contain some text. You will hardly spend a day on a server without it:

```bash run
cd /workspace/05-logs
grep /images access.log | head -3
```

```text
2026-11-19T12:00:36 10.0.0.31 POST /images 200 122ms
2026-11-19T12:02:51 10.0.1.7 POST /images 200 363ms
2026-11-19T12:04:21 10.0.3.15 POST /images 200 289ms
```

With `-c` it counts them instead. All requests for `/images`:

```bash run
grep -c /images access.log
```

```text
58
```

All requests that were answered with "404 not found":

```bash run
grep -c " 404 " access.log
```

```text
13
```

The options you will use every day:

| Option | Does | Example |
|---|---|---|
| `-c` | count the matching lines | `grep -c ERROR app.log` |
| `-v` | the lines that do **not** match | `grep -v " 200 " access.log` |
| `-i` | ignore upper and lower case | `grep -i post access.log` |
| `-n` | show line numbers | `grep -n /tonight access.log` |
| `-E` | a pattern, not just text | `grep -E " 5[0-9]{2} " access.log` |

That last one is a **regular expression**: `5[0-9]{2}` means a 5 followed by exactly two digits, so any status from
500 to 599:

```bash run
grep -E " 5[0-9]{2} " access.log | head -3
```

```text
2026-11-19T12:00:45 10.0.1.7 POST /status 502 3263ms
2026-11-19T12:00:54 10.0.1.7 GET /sky 503 1090ms
2026-11-19T12:03:09 10.0.0.12 GET /sky 502 2841ms
```

A few signs are enough for most days:

| Sign | Means | For example |
|---|---|---|
| `[0-9]`, `[23]` | one character out of these | ` 50[23] ` is 502 or 503 |
| `{2}`, `{4,}`, `+` | the piece before it exactly 2 times, 4 times or more, once or more | `[0-9]{4,}` is a number with four digits or more |
| `(sky\|images)` | one word or the other | `/(sky\|images) ` |
| `^`, `$` | the start of the line, the end of the line | `^2026-11-19T12:00` is the first minute of this log |
| `.` | any one character; `\.` is a real dot | `10\.0\.1\.7` |

Read this one aloud before you run it: how many lines end with a duration of a second or longer?

```bash run
grep -cE " [0-9]{4,}ms$" access.log
```

```text
60
```

A space, four digits or more, `ms`, and then the line is over. And the pages `/sky` and `/images`, with status 502 or 503:

```bash run
grep -E "/(sky|images) 50[23] " access.log | head -2
```

```text
2026-11-19T12:00:54 10.0.1.7 GET /sky 503 1090ms
2026-11-19T12:03:09 10.0.0.12 GET /sky 502 2841ms
```

`^` is useful far away from logs, too: `grep -v "^#" file` shows a settings file without its comments, the lines that start with `#`.

Notice the spaces around `" 404 "`: without them, a duration like `1404ms` would match too. grep looks for text, not
for meaning. For meaning, there is a better tool.
:::

:::step{type=concept title="awk: a tool that understands columns"}
`awk` splits every line into fields, `$1` to `$6` here, and lets you test them and print them. Its programs go in single
quotes, in the shape `'condition {action}'`:

```bash run
cd /workspace/05-logs
awk '{print $2}' access.log | head -3
```

```text
10.0.0.31
10.0.0.12
10.0.0.12
```

There is only an action here, `{print $2}`, so it runs on every line: print the second field. The other way round, with
only a condition, awk prints the lines where the condition is true:

```bash run
awk '$5 == 404' access.log | head -2
```

```text
2026-11-19T12:09:27 10.0.2.9 GET /sky 404 69ms
2026-11-19T12:11:06 10.0.4.2 POST /targets 404 116ms
```

And with both: for the lines where the status is 404, print the page. The rest of the line is chapter 4's counting:

```bash run
awk '$5 == 404 {print $4}' access.log | sort | uniq -c
```

```text
      2 /login
      4 /sky
      1 /status
      3 /targets
      2 /targets/next
      1 /tonight
```

Conditions can compare numbers (`$5 >= 500`), and join with `&&` (and) and `||` (or). Unlike grep, `$5 >= 500` looks
at **the status field only**, so a duration can never be mistaken for a status.

:::diagram{name="linux-pipe"}
grep or awk keeps the lines, sort and uniq count them, head keeps the top: each tool one step of the pipeline.
:::

**Check yourself:** what does `awk '{print $4, $5}' access.log` print? (The page and the status of every request,
like `/targets 200`.)
:::

:::step{type=concept title="A script is just your pipeline, saved" file="05-logs/count_5xx.sh" line="1-3"}
Once a pipeline answers a question, save it as a **script**, so the next on-call person runs one command. A script is a
text file of commands. Here is `count_5xx.sh`, which is waiting for your pipeline. (It is open in the editor too; if you want to
practise for a server without one, `nano count_5xx.sh` in the terminal does the same.)

```bash run
cd /workspace/05-logs
cat count_5xx.sh
```

```text
#!/usr/bin/env bash
# count_5xx.sh LOGFILE: print how many requests failed with a 5xx status (500 to 599). Just the number.
# TODO (task count_5xx): your pipeline here. It reads the log file given as "$1".
```

1. The first line, `#!/usr/bin/env bash`, says "run me with bash".
2. Lines starting with `#` are comments, for people.
3. `"$1"` is the **first argument**: when you run `bash count_5xx.sh access.log`, `"$1"` is `access.log`. Use
   `"$1"` and never a fixed name, and the script works on tomorrow's log too.

You run a script with `bash` and its name, then its arguments: `bash count_5xx.sh access.log`. It prints nothing yet,
because it has only comments. Chapter 10 is all about scripts; this is all you need today.
:::

:::step{type=task task=count_5xx title="Your turn: how many failed?" file="05-logs/count_5xx.sh" line="3"}
Finish `count_5xx.sh`: it prints **just the number** of requests whose status is from **500 to 599**, for the log file
given as `"$1"`.

```bash run
cd /workspace/05-logs
bash count_5xx.sh access.log
```

The check runs it on three logs it has never seen, so use `"$1"`, not `access.log`. In one of them nothing failed, and there the
answer is 0. Press **Check**. On this afternoon's log the answer is 60 (21 + 20 + 19, from the worked example below).

One line under the comments is enough, and you have both pieces for it: a condition on a field, from the step about `awk` (it also
says how to join two conditions), and the tool that counts lines, from chapter 3.

The usual slips, each one tried against the check:

- `grep -c " 50"`: it finds 500, 502 and 503, but not a 510 or a 599. On today's log it happens to give the right 60,
  because today has no other 5xx statuses, so it looks finished. On one of the check's logs, which has 501s and 599s,
  it gave 58 where 70 was right. Ask about the field, not the text.
- Writing `access.log` instead of `"$1"`: the script answers 60 whatever log it is given, and Check now says so.
:::

:::step{type=example title="Worked example: the status codes, ranked"}
Before the next two scripts, here is the "sort, count, sort by count" shape from chapter 4, on the status field:

```bash run
cd /workspace/05-logs
awk '{print $5}' access.log | sort | uniq -c | sort -rn
```

```text
    282 200
     30 201
     21 500
     20 502
     19 503
     15 302
     13 404
```

In one line: 60 of 400 requests failed on the server's side (500, 502, 503), 15 percent.

The teacher wrote about two things, pages that fail and pages that are slow. Are those two problems, or one? Take only the requests of
a second or longer, and count their status codes:

```bash run
grep -E " [0-9]{4,}ms$" access.log | awk '{print $5}' | sort | uniq -c
```

```text
     21 500
     20 502
     19 503
```

These are the same 60 requests: every slow one failed, and every failed one was slow. That points to **one** fault, not two. It looks
as if the server waits for something and then gives up. One line has saved you half the search.

Which three pages are asked for most? Another field, the same shape, and `head -3` for the top three:

```bash run
awk '{print $4}' access.log | sort | uniq -c | sort -rn | head -3
```

```text
     64 /targets
     58 /tonight
     58 /images
```

Often you want the names without the counts, for example to hand them to another tool. The counts were only needed for
the sorting. Look at the lines above with awk's eyes: the count is now field 1, and the page is field 2. So one more
`awk` at the very end keeps the page alone:

```bash run
awk '{print $4}' access.log | sort | uniq -c | sort -rn | head -3 | awk '{print $2}'
```

```text
/targets
/tonight
/images
```

The first `awk` picks a field of the log. The last one picks a field of what `uniq -c` made. They look alike, but they
read different lines.
:::

:::step{type=task task=top_ips title="Your turn: who is hammering us?" file="05-logs/top_ips.sh" line="3"}
Finish `top_ips.sh`: it prints the **3 IP addresses with the most requests**, busiest first, one per line, and nothing
else (no counts). It works for any log file, given as `"$1"`.

```bash run
cd /workspace/05-logs
bash top_ips.sh access.log
```

You should see three addresses that start with `10.0.`, and nothing beside them.

Press **Check**.

The usual slip, tried against the check: stopping after `head -3`. The lines still start with their counts, like
`60 192.168.7.62`, and the task wants the addresses alone.
:::

:::step{type=predict title="Guess first"}
:::question
What does `sort -k6 access.log` sort by?
:::
- [ ] The 6th field as a number, so `101ms` comes before `1012ms`
- [x] The 6th field as text, so `1012ms` comes before `101ms`
- [ ] The first six fields of each line, joined into one text
:::explain
`-k6` picks the field, here the duration. Without `-n`, sort compares text, character by character: `1012ms` and `101ms` differ
at the fourth one, and there `2` comes before `m`. `-n` makes it compare numbers, and it reads the number at the start of
`306ms` as 306.
:::
:::

:::step{type=try title="Sorting by a field"}
See the difference `-n` makes:

```bash run
cd /workspace/05-logs
sort -k6 access.log | head -3
```

```text
2026-11-19T12:15:36 10.0.0.12 GET /targets/next 200 100ms
2026-11-19T12:10:12 10.0.1.44 POST /targets 503 1012ms
2026-11-19T12:12:00 10.0.1.7 GET /sky 404 101ms
```

```bash run
sort -k6 -n access.log | head -2
```

```text
2026-11-19T12:04:57 10.0.3.15 POST /targets 200 10ms
2026-11-19T12:40:39 10.0.0.12 POST /images 200 11ms
```

As text, the order is nonsense. As numbers, the two fastest requests come first. One more option, `-r`, turns any order
around.
:::

:::step{type=task task=slowest title="Your turn: the slowest requests" file="05-logs/slowest.sh" line="3"}
Finish `slowest.sh`: it prints the **3 slowest requests** of the log file given as `"$1"`: the whole lines, slowest
first.

```bash run
cd /workspace/05-logs
bash slowest.sh access.log
```

On this afternoon's log, all three took almost 4 seconds. Press **Check**.

The usual slip, tried against the check: `sort -k6 -r` without `-n`. It sorts the durations as text, so a `999ms`
beats a `4992ms`, and Check shows the three lines it expected next to yours.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why is `awk '$5 >= 500'` safer than `grep 5` for finding failed requests?
:::
- [ ] grep stops at the first match, awk reads the whole file
- [ ] awk is much faster, and a log can have millions of lines
- [x] awk looks at the status only, grep finds a 5 anywhere in the line
:::explain
grep searches the whole line for text, so a 5 in the time, in the address or in the duration counts too. awk understands fields,
so it can ask exactly the question you mean.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Your script says `awk '$5 >= 500' access.log | wc -l`. Tomorrow you run it on another log: `bash count_5xx.sh new.log`. What do
you get?
:::
- [ ] One number for both files together
- [x] The number for `access.log` once more
- [ ] An error, because the script takes no file name
:::explain
A fixed file name ignores the argument, and nobody warns you. `"$1"` uses whatever file the person running the script gives it.
:::
:::

:::step{type=deep-dive title="Go deeper: more awk, and where real logs live"}
**awk can do arithmetic.** `END` runs once, after the last line; `NR` is the number of lines read:

```bash run
cd /workspace/05-logs
awk '{sum += $6} END {print sum / NR " ms on average"}' access.log
```

```text
556.438 ms on average
```

(awk reads `306ms` as the number 306.) Averages hide the worst cases, though: engineers watch the slowest 1 percent
(the "p99") as closely as the average, because those are the people who give up and leave.

**Where logs live.** On a real server: `/var/log/` holds the system's logs, web servers write to `/var/log/nginx/`
or `/var/log/apache2/`, and systemd keeps service logs that you read with `journalctl` (chapter 14).

**The cost of slow answers.** Studies by large shops have found that every extra tenth of a second of waiting loses a
noticeable share of visitors. An engineer who can find the slow requests in one minute instead of one hour saves
real money on every incident.

**Bigger tools.** At scale, logs from hundreds of servers are collected in one place (Elasticsearch, Loki, Splunk) and
searched with a query language. Underneath, the questions are exactly the ones you just asked.
:::

:::step{type=recap}
You can now:

- read a web server's access log: time, IP, method, page, status, duration, and what 2xx, 3xx, 4xx and 5xx mean;
- filter lines with `grep` (`-c`, `-v`, `-i`, `-n`, and `-E` with patterns like `" 5[0-9]{2} "` or `"^#"`) and fields with `awk`
  (`'$5 >= 500'`, `{print $2}`);
- rank anything with "sort, count, sort by count, take the top", and sort by a field as a number (`sort -k6 -n -r`);
- save a pipeline as a script that reads its file from `"$1"`.

Next, chapter 6: finding any file, and any line of text, on a whole server.

:::photo{src="/lesson-images/linux/linux-05-notes.webp" alt="Handwritten notes about reading logs: 5xx = our fault; grep -c, -v, -i, -E; awk '$5 >= 500'; sort -k6 -n -r | head -3; scripts read &quot;$1&quot;" ai="true"}
One page of notes for this chapter.
:::
:::

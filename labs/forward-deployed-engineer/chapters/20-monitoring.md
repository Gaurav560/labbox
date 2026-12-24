:::step{type=story title="Live, and quiet"}
Claimdesk went live in Pune at the start of November: drafts on the adjusters' screens, an adjuster accepting or
changing each one. After a calm month, Deccan Shield rolled it out on Monday 7 December to the same kind of claim
(two-wheelers, by email, up to Rs 50,000) from all its claims offices: about 40 claims a day instead of a handful a
week.

The first days are quiet. Nobody complains. That is not the same as everything being fine.

Software that calls a model can get worse without any error message. The model provider can slow down. The emails can
change. A garage can start writing estimates differently. Nothing crashes; the drafts just quietly become less useful,
and the first person to notice is an adjuster, two weeks later, who has stopped trusting them.

Every request that Claimdesk handles writes one line to its log. For this chapter we kept only the numbers of each line, and no text
of any email. You turn that log into daily numbers, and the numbers into alerts.

The log for these two weeks is in `data/requests.jsonl`. It is a **simulation** built from real measurements. In December 2026
we made 120 real calls with gpt-6-luna and version 3 of the prompt, and noted the time and the tokens of each. Every answered
request in the log has the numbers of one of these calls, picked at random. The days, the drafts and the errors are invented,
and we added two events on purpose, so you can see what an alert looks like. You will find them.

:::mission
Turn a request log into daily numbers that matter (speed, errors, refers, cost), and raise alerts when they drift from
normal.
:::
:::

:::step{type=concept title="Which numbers to watch"}
One line of the log is one request:

```json
{"day": "2026-12-07", "ms": 1386, "in": 419, "out": 55, "error": null, "draft": "refer", "amount_found": false}
```

- `ms` is the time until the answer came, in milliseconds (1000 ms are one second). This is also called the **latency**.
- `in` and `out` are the tokens that went to the model and came back.
- `error` is `null` when all went well, otherwise the name of the error.
- `draft` is Claimdesk's draft, `pay` or `refer`. `amount_found` says whether the email held an amount.

From lines like this we count five things every day. They answer the questions that people will really ask:

| Number | The question it answers | Who asks |
|---|---|---|
| `p50_ms`, `p95_ms` | Is it fast enough? | adjusters, IT |
| `error_pct` | Is it working? | IT |
| `refer_pct` | Is it saving work? | Meera |
| `no_amount_pct` | Are the emails still what we built for? | you |
| `cost_rs` | What does it cost? | finance |

Three of these are about the system. Two (`refer_pct`, `no_amount_pct`) are about the **inputs and the business**, and
they are the ones that catch quiet problems. A system can be fast, error-free and cheap while being useless.
:::

:::step{type=try title="Look at the log, and at an empty table"}
The first part of this command counts the lines of the log and shows two of them. The second part runs your program:

```bash run
cd /workspace/20-monitoring && wc -l data/requests.jsonl && head -2 data/requests.jsonl && python monitor.py
```

```text
546 data/requests.jsonl
{"day": "2026-12-07", "ms": 1386, "in": 419, "out": 55, "error": null, "draft": "refer", "amount_found": false}
{"day": "2026-12-07", "ms": 1313, "in": 416, "out": 55, "error": null, "draft": "pay", "amount_found": true}
day           n  p50 ms  p95 ms  err %  refer %  no amt %  cost Rs
alerts:
```

546 lines, and nobody will ever read them. The table that should sum them up has only a heading, and there are no alerts. An
empty list of alerts looks like good news. Here it only means that nothing is being watched.

(Do your two lines show other times? Then your folder holds the log of November 2026, made with the older model. The times and
the costs differ a little from the ones below. Everything else is the same.)
:::

:::step{type=concept title="Percentiles, not averages" file="20-monitoring/monitor.py" line="18-21"}
Why "p95" instead of the average time?

Imagine 20 requests: 18 take 1.3 seconds, and two take 30 seconds because no answer came.

| | Value | What it tells you |
|---|---|---|
| average | about 4.2 seconds | very little: not one request took 4.2 seconds |
| p50, also called the **median** | 1.3 seconds | how long the typical request takes |
| p95 | 30 seconds | what happens to the unlucky users |

**The p95 is the time in which 95% of the requests are finished.** An adjuster who waits 30 seconds for a draft remembers it.

`percentile` (already written) uses the **nearest-rank** method. It sorts the values and takes the one at position
`p / 100 * n`, rounded up to a whole number and counted from 1:

```text
n = 20   p50: 0.50 * 20 = 10     the 10th value, 1.3 seconds
         p95: 0.95 * 20 = 19     the 19th value, 30 seconds
n = 38   p95: 0.95 * 38 = 36.1   the 37th value
```

So one slow request among 20 does not move the p95: it would be the 20th value, and the p95 is the 19th. Two slow requests do
move it. That is what we want, because one slow request can happen on any day.

The percentages of errors, refers and missing amounts are counted over **all** requests of a day, rounded to one decimal place.
The cost is worked out as in chapter 8. Lines 6 to 8 of `monitor.py` hold the prices ($0.10 for a million input tokens, $0.50
for a million output tokens) and the rate of Rs 88 to the dollar. Round only once, at the end.
:::

:::step{type=example title="Worked example: hot days, city by city"}
This is only to read; it is not in your project. A list of temperatures, and we want some numbers for each city:

```python
from collections import defaultdict

readings = [("Pune", 31), ("Nashik", 29), ("Pune", 35), ("Nashik", 33), ("Pune", 30)]

by_city = defaultdict(list)
for city, degrees in readings:
    by_city[city].append(degrees)
print(dict(by_city))             # {'Pune': [31, 35, 30], 'Nashik': [29, 33]}

for city in sorted(by_city):
    values = by_city[city]
    print(city, len(values), max(values))      # Nashik 2 33, then Pune 3 35

pune = by_city["Pune"]
hot = sum(1 for degrees in pune if degrees > 30)
print(round(hot / len(pune) * 100, 1))         # 66.7
```

- `defaultdict(list)` makes an empty list the first time a city appears, so `append` always works.
- `sorted(by_city)` gives the names in order. Dates written like `2026-12-07` sort correctly in the same way, as plain text.
- `sum(1 for ... if ...)` counts the values that pass the test. Divide by the number of **all** values for the percentage.
:::

:::step{type=task task=daily_metrics title="Your turn: daily numbers"}
Write `daily_metrics(rows)` in `monitor.py`. `rows` is the list of requests from the log, one dict each. Return a list with one
dict for every day, in date order (the rows may come in any order). Each dict has eight values:

| Key | Value |
|---|---|
| `"day"` | the date, as in the log |
| `"n"` | the number of requests on that day |
| `"p50_ms"`, `"p95_ms"` | the two percentiles of `ms` |
| `"error_pct"` | percentage of requests with an error (`error` is not `None`) |
| `"refer_pct"` | percentage of requests with the draft `"refer"` |
| `"no_amount_pct"` | percentage of requests where no amount was found |
| `"cost_rs"` | the price of the day's tokens in rupees, rounded to 2 decimal places |

The three percentages are of all requests of that day, rounded to 1 decimal place. An example with four requests on one day:

```text
ms            1000      3000              2000      1500
in, out       400, 50   0, 0              400, 50   400, 50
error         None      APITimeoutError   None      None
draft         pay       refer             refer     pay
amount_found  True      False             True      True

{"day": "2026-11-02", "n": 4, "p50_ms": 1500, "p95_ms": 3000, "error_pct": 25.0,
 "refer_pct": 50.0, "no_amount_pct": 25.0, "cost_rs": 0.02}
```

Then run it on the real log. `| head -4` keeps the first four lines of the table:

```bash run
cd /workspace/20-monitoring && python monitor.py | head -4
```

```text
day           n  p50 ms  p95 ms  err %  refer %  no amt %  cost Rs
2026-12-07   35    1483    1797    0.0     34.3      22.9     0.21
2026-12-08   39    1483    1969    5.1     30.8      20.5     0.23
2026-12-09   36    1517    1752    0.0     19.4      11.1     0.22
```

Press **Check**.
:::

:::step{type=concept title="What counts as unusual" file="20-monitoring/monitor.py" line="32-37"}
A table of 14 days is good for a weekly review. Nobody reads it every morning. An **alert** reads it for you and speaks
only when something is unusual.

"Unusual" needs a definition. Ours, deliberately simple:

- **Baseline**: what is usual. For each watched number, its average over the first 7 days (the first week in all the offices,
  with which the adjusters were happy).
- **Alert**: any later day on which the number is more than **1.5 times** its baseline.

```text
refer_pct baseline 32.3    -> alert above 48.45
a day at 47.5               -> no alert
a day at 62.2               -> alert: ("2026-12-16", "refer_pct", 32.3, 62.2)
```

The factor is a trade-off. Too low (1.1), and the normal ups and downs of every day raise alerts until people ignore them. Too
high (3), and real problems hide for days. Start with a sensible value, look at the alerts you get, change it when needed, and
write down why.

:::diagram{name="fde-alert"}
16 December, the first day after the emails changed, with the numbers from monitor.py.
:::
:::

:::step{type=example title="Worked example: a house's electricity"}
This is only to read; it is not in your project. A family writes down the electricity it uses each day. The first four days
were normal; which of the later days are unusual?

```python
used = [6, 7, 5, 6, 14, 6, 9]          # units, day 1 to day 7

usual = round(sum(used[:4]) / 4, 1)
print(usual)                           # 6.0

for day, units in enumerate(used[4:], start=5):
    if units > 1.5 * usual:
        print("day", day, "used", units, "- usual is", usual)      # only day 5
```

- `used[:4]` is the first four values, and `used[4:]` is everything after them. The days that make the baseline are not checked
  against it.
- Day 7 used 9 units, which is exactly 1.5 times 6.0. The rule says **more than**, so there is no alert.
- The message names the usual value too. A number alone ("14") tells nobody whether it is bad.
:::

:::step{type=task task=drift_alerts title="Your turn: drift alerts"}
Write `drift_alerts(days, baseline_days=7, factor=1.5)`. `days` is the list that `daily_metrics` returns. Return a list with one
tuple `(day, metric, baseline, value)` for every alert:

- Only the four numbers named in `WATCH` are watched. `metric` is the name, such as `"refer_pct"`.
- The baseline of a number is its average over the first `baseline_days` days, rounded to 1 decimal place.
- Every day after those is checked. A value of **more than** `factor` times the baseline is an alert.
- The alerts are in date order. Several alerts of one day are in the order of `WATCH`.

An example: in the first seven days `refer_pct` is 30.0 on average.

| A later day has `refer_pct` | Alert |
|---|---|
| 44.0 | none |
| 45.0 | none: exactly 1.5 times |
| 46.0 | `("2026-12-16", "refer_pct", 30.0, 46.0)` |

Try it with ten made-up days, 7 to 16 December. All are the same, except that the ninth gets 45.0 and the tenth 46.0:

```bash run
cd /workspace/20-monitoring && python -c "from monitor import drift_alerts; usual = dict(p95_ms=1000, error_pct=2.0, refer_pct=30.0, no_amount_pct=20.0); days = [dict(usual, day=f'2026-12-{n:02}') for n in range(7, 17)]; days[8]['refer_pct'] = 45.0; days[9]['refer_pct'] = 46.0; print(drift_alerts(days))"
```

```text
[('2026-12-16', 'refer_pct', 30.0, 46.0)]
```

One alert, and it names the usual value. Press **Check**.
:::

:::step{type=try title="Two weeks of Claimdesk"}
```bash run
cd /workspace/20-monitoring && python monitor.py
```

```text
day           n  p50 ms  p95 ms  err %  refer %  no amt %  cost Rs
2026-12-07   35    1483    1797    0.0     34.3      22.9     0.21
2026-12-08   39    1483    1969    5.1     30.8      20.5     0.23
2026-12-09   36    1517    1752    0.0     19.4      11.1     0.22
2026-12-10   42    1506    1969    2.4     19.0       9.5     0.25
2026-12-11   34    1459    1631    5.9     41.2      17.6     0.19
2026-12-12   34    1469    1979    5.9     38.2      29.4     0.19
2026-12-13   42    1492    1969    2.4     42.9      21.4     0.25
2026-12-14   39    1480    1979    2.6     38.5      17.9     0.23
2026-12-15   38    1572   10000    5.3     34.2      10.5     0.22
2026-12-16   45    1504    2037    0.0     62.2      51.1     0.27
2026-12-17   46    1450    1766    0.0     58.7      47.8     0.28
2026-12-18   46    1484    1969    0.0     65.2      56.5     0.28
2026-12-19   35    1495    2308    0.0     57.1      45.7     0.21
2026-12-20   35    1538    1999    0.0     68.6      54.3     0.21
alerts:
   2026-12-15 p95_ms: 10000 (usual 1866.6)
   2026-12-15 error_pct: 5.3 (usual 3.1)
   2026-12-16 refer_pct: 62.2 (usual 32.3)
   2026-12-16 no_amount_pct: 51.1 (usual 18.9)
...
```

Two different stories.

**15 December: the provider was slow.** (The provider is the company that runs the model.) In this log Claimdesk waits at most
10 seconds for an answer. Two calls got none, and eleven more took 4 to 8 seconds. The median hardly moved (1,572 ms), but the
p95 went up to **10,000 ms**. The average of that day is 3,247 ms, and it describes nobody: most requests took about 1.5
seconds, and the slow ones took far longer. Nothing was lost, because chapter 13's fallback gave the two unread emails to
adjusters, and the next day was normal. What to do: note it, look at the provider's status page, and see whether it happens
again.

**From 16 December: the emails changed.** On every day since, about half of the emails have **no amount** (it was 18.9%), and
almost twice as many claims are referred. Speed and errors are perfectly normal; the system is "healthy". Reading a few of the
emails shows why. One large garage network now sends its estimates as **PDF attachments**, and the emails only say "estimate
attached". Claimdesk reads the text of an email, so it finds no amount and correctly refers.

The second alert is the important one. There was no error and no crash. But in the first week Claimdesk drafted a payment for
68 of 100 claims, and now it does so for 38. Almost half of the benefit was quietly gone. The fix is not in your code: it is a
conversation with Meera. Ask the garage network to write the amount into the email? Or read PDF attachments, which is a new
feature with its own golden set and its own evals?

And the cost: about **Rs 0.23 a day** for around 40 claims, so about Rs 7 a month. Finance can stop worrying.
:::

:::step{type=history title="Telling a signal from noise"}
:::before{title="Before: every wobble was a reason to adjust"}
At Western Electric in the early 1920s, factories made telephone equipment by the million. Inspectors measured parts,
and every time a measurement moved, someone adjusted the machine. Often the adjustment made things worse, because the
movement had been ordinary variation, not a real change.
:::

On 16 May 1924 the physicist Walter Shewhart wrote a one-page memo with a new kind of chart. Plot each measurement over
time, draw limits computed from the process's normal variation, and act **only** when a point falls outside the limits.
Inside them is noise; leave it alone. Outside is a signal; find its cause. This was the first **control chart**, and the
start of statistical quality control.

Monitoring went further in the space programme. In NASA's Mission Control, flight controllers watched streams of
measurements from the spacecraft on their consoles, each with limits, and called out anything outside them.

:::photo{src="/lesson-images/forward-deployed-engineer/fde-mission-control.webp" alt="Two flight controllers at their consoles in NASA's Mission Control in Houston, with screens of data in front of them, a world map on the left wall and a large screen showing parachutes during the Apollo 13 splashdown." credit="NASA Johnson Space Center" license="Public domain" source="https://commons.wikimedia.org/wiki/File:View_of_Mission_Control_Center_during_Apollo_13_splashdown_(S70-35471).jpg"}
Mission Control in Houston during the Apollo 13 splashdown, 17 April 1970.
:::

Your `drift_alerts` is a simple control chart: a baseline from normal days, a limit, and attention only for what falls
outside.

:::solved
Learn what normal variation looks like, and react only to what falls outside it.
:::

:::timeline
- **16 May 1924** Shewhart's memo introduces the control chart.
- **1931** Shewhart publishes *Economic Control of Quality of Manufactured Product*.
- **1960s** Mission Control monitors spacecraft against limits, live.
- **Today** Production software is watched through dashboards and alerts on percentiles, errors and business numbers.
:::

:::funfact
W. Edwards Deming, who later taught quality methods to Japanese industry after the Second World War, learned them from
Shewhart and called him the master.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
On 15 December the median latency barely moved but p95 jumped to 10,000 ms. What does that tell you?
:::
- [ ] Every request became a little slower
- [ ] One single request was very slow
- [x] Most requests were normal, and several were very slow
:::explain
The median describes the typical request; the p95 describes the slowest ones. One slow request among 38 cannot move it,
because the p95 is the 37th value in the sorted list. A problem that hits only some requests shows in the p95 first.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
From 16 December there are no errors and the speed is normal, but almost twice as many claims are referred. What happened?
:::
- [ ] The model became worse, and so did its drafts
- [x] The emails changed, and Claimdesk is right to refer them
- [ ] The alert limit is too low, so it reports an ordinary difference between two weeks
:::explain
The amounts moved into PDF attachments, which Claimdesk does not read. Watch business numbers, not only system numbers. The
most important problems are often in the data, and the fix is a conversation with the customer.
:::
:::

:::step{type=deep-dive title="Go deeper: monitoring model systems"}
**Small numbers flicker.** With 40 requests a day, one error is 2.5 points. That is why the error baseline here is
already 3.1%: a few rate-limit errors on ordinary days. Real alerting also asks for a minimum count, or for two bad
days in a row, before waking anyone.

**Watch quality, not just health.** Sample a few live emails each week, have an adjuster write the truth, and add them
to the golden set. Run the evals (chapter 15) on them: if accuracy on new emails falls, the world has moved.

**Watch the model too.** The model behind a name can change. It happened to this lab: `ai-chat` first meant gpt-4o-mini and now
means gpt-6-luna (chapter 8), and no program here had changed. Write the model's name into the log, use a dated model version
where your provider offers one, and run the evals again when the model changes.

**Tools.** Teams send these numbers to a monitoring tool, which draws the charts and sends the alerts. Well-known ones are
Prometheus with Grafana, and Datadog. The tool matters less than choosing the right numbers.

**Who gets the alert?** An alert nobody owns is noise. Decide, with the customer, who receives each one and what they
do. That list goes in the handover (chapter 21).
:::

:::step{type=recap}
You can now:

- choose the numbers that matter for a live model system: speed, errors, refers, the shape of the inputs, cost;
- compute daily p50 and p95 with nearest-rank percentiles, and explain why the tail matters;
- raise alerts against a baseline from normal days, and tune the factor knowingly;
- tell a system problem (a slow provider) from a data problem (the emails changed) by which numbers moved.

Next, chapter 21: you will leave Deccan Shield. Hand Claimdesk over so their team can run it, change it and trust it
without you.

:::photo{src="/lesson-images/forward-deployed-engineer/fde-20-notes.webp" alt="Handwritten notes about monitoring: Watch speed, errors, refers, inputs, cost. p95 shows the unlucky users. Baseline from a normal week. Alert above 1.5 times the baseline. Slow provider: p95 hit the timeout. Emails changed: no amount, twice the refers." ai="true"}
One page of notes for this chapter.
:::
:::

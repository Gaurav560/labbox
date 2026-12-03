:::step{type=story title="Every request costs 25 paise"}
Pinpoint's partners now have a dashboard, and they sign in with a **one-time code**: type your mobile number, receive
a 6-digit code by SMS, type it in. Simple, and safe enough. There is one difference from every endpoint you have
protected so far: **each request costs Pinpoint money**. Its SMS provider charges 25 paise per message (that is
Pinpoint's contract price in this story; real prices depend on the provider and the country).

25 paise sounds like nothing. Then, one night, a script asks for codes for thousands of different numbers, a few
seconds apart. Nobody signs in. The numbers are not even Pinpoint's partners. In the morning there is a bill.

Until now limits protected **capacity**: the database, other partners. Here they protect **money**, and the attacker
does not need to be fast or to send much from one place. This chapter is about limits chosen for abuse, not just for
load.

:::mission
Allow at most 3 sign-in codes per phone number in 10 minutes, and at most 10 per visitor's network address, counted in
Redis and shared by both servers.
:::
:::

:::step{type=history title="SMS, and SMS pumping"}
The first SMS was sent on **3 December 1992**, in the United Kingdom. Neil Papworth, a 22-year-old engineer at Sema Group,
which was building Vodafone's message service, typed "Merry Christmas" on a computer, because phones had no keyboards yet, and sent it
to the phone of Richard Jarvis, a Vodafone director, at the company's Christmas party. Jarvis could not reply: his
phone could only receive messages.

:::photo{src="/lesson-images/rate-limiter/papworth.webp" alt="Head and shoulders portrait of a man with short grey hair and glasses, smiling slightly" credit="Neil Papworth" license="CC BY 2.5" source="https://commons.wikimedia.org/wiki/File%3AHeadshot_Neil-Papworth_blog_v01.jpg"}
Neil Papworth, who sent the world's first SMS on 3 December 1992.
:::

Thirty years later, SMS is how much of the world signs in, and that made it a target. In **SMS pumping** (also called
SMS toll fraud), attackers trigger huge numbers of text messages to phone numbers they control or that pay them a
share, often expensive international ones: sign-up forms, "send me a code" buttons, password resets. The company
pays for every message; the attacker earns a cut.

In February 2023, Elon Musk, Twitter's owner at the time, wrote that Twitter was "getting scammed by phone companies
for $60M/year of fake 2FA SMS messages". It was a claim without published evidence, but its effect was real: from 20
March 2023, Twitter allowed sign-in codes by SMS only for its paid subscribers.

:::solved
**Limits by what an action costs.** A rate limit on a costly action is chosen from the bill, not from the server's
capacity: a few per hour per number, and few per visitor, are plenty for real people.
:::
:::

:::step{type=try title="Codes without limits" file="09-one-time-codes/app.py" line="84-108"}
Start this chapter's copies:

```bash run
cd /workspace/09-one-time-codes && bash run.sh
```

Read lines 84 to 108 of `app.py`. `CodeRequest` accepts only an Indian mobile number: `+91`, then a digit from 6 to 9,
then 9 more digits (a **regular expression**, `pattern=...`, checks the text's shape). `send_code` makes a random
6-digit code with `secrets.randbelow` (Python's module for random numbers that cannot be guessed) and sends it with
`sms.send`. In this lab, `sms.py` does not call a real provider: it appends each message to the Redis list
`sms:outbox`, so you can count them.

Ask for one code and look at the message:

```bash run
curl -s -H "Content-Type: application/json" -d '{"phone": "+919812345678"}' http://lb:8080/otp; echo; redis-cli LRANGE sms:outbox -1 -1
```

Captured with the starter:

```text
{"sent":true}
{"to": "+919812345678", "text": "Your Pinpoint sign-in code is 262264", "at": 1796280354.3448524}
```

Now 4 more for the same number, and then 13 for 13 different numbers, counting the outbox (`LLEN`, the length of the
list) after each:

```bash run
for i in 1 2 3 4; do curl -s -o /dev/null -w "%{http_code} " -H "Content-Type: application/json" -d '{"phone": "+919812345678"}' http://lb:8080/otp; done; echo; redis-cli LLEN sms:outbox
```

```bash run
for n in $(seq 100 112); do curl -s -o /dev/null -w "%{http_code} " -H "Content-Type: application/json" -d "{\"phone\": \"+919876543$n\"}" http://lb:8080/otp; done; echo; redis-cli LLEN sms:outbox
```

```text
200 200 200 200
5
200 200 200 200 200 200 200 200 200 200 200 200 200
18
```

Eighteen paid messages in a few seconds. At 25 paise each, a script that keeps this up all night, one code a second,
asks for 28,800 codes in 8 hours: 7,200 rupees for one night, from one laptop, with no limit to stop it.
:::

:::step{type=concept title="Two limits for two attacks"}
There are two ways to abuse a code button, and each needs its own limit.

| Attack | What it looks like | Limit | Key |
|---|---|---|---|
| Bombing one person | codes to one number again and again (to annoy, or to hide a real code among many) | 3 per number in 10 minutes | `otp:phone:<number>` |
| Pumping | codes to many different numbers from one place | 10 per network address in 10 minutes | `otp:ip:<address>` |

A real person signing in needs one code, maybe two if the first is slow. Three per number and ten per address never
trouble them. Both limits are **small** and the action is **costly**, which is chapter 3's case for a **sliding log**:
exact, with no edge burst, and cheap when the limit is small.

Shared by both servers, so in Redis. Redis has the perfect structure for a log: a **sorted set**, a set whose members
each carry a number, the **score**, and are kept in score order. For a log, each request is one member and its score
is its time.
:::

:::step{type=example title="Worked example: a sliding log by hand"}
Try the three commands on a test key in the terminal, with a window of 60 seconds. `ZADD key score member` adds a
member with a score; members must be unique, so use the time itself as the member too:

```bash run
redis-cli ZADD demo:log 1000 "1000" 1020 "1020" 1050 "1050"
```

```text
3
```

`ZREMRANGEBYSCORE key min max` removes the members whose score is between `min` and `max`. At time 1065, a 60-second
window starts at 1005, so remove everything up to 1005 (`-inf` means "from the lowest score"):

```bash run
redis-cli ZREMRANGEBYSCORE demo:log -inf 1005
```

```text
1
```

`ZCARD key` counts the members left:

```bash run
redis-cli ZCARD demo:log
```

```text
2
```

Remove the old, count what is left, and add the new one if there is room: chapter 3's deque, in Redis. And because
there are several commands, run them **in one Lua script**, so two servers can never both see "2 of 3" and both add
(chapter 6). Use Redis's `TIME` for the score, so both servers share one clock. Finally `EXPIRE` the key for the
window's length, so a number that never asks again leaves nothing behind.
:::

:::step{type=task task=otp_per_phone title="Your turn: 3 codes per number"}
Write `allow_in_window()` in `limiter.py`, then use it in `send_code` for the phone number.

Step by step:

1. In `limiter.py`, below the TODO in `allow_in_window()`, keep the count in Redis under `name`. A Lua script with a
   sorted set (remove older than `window`, count, add if under `limit`, expire) is the exact choice; chapter 5's
   `INCR` with `EXPIRE` in one pipeline is a simpler fixed window that also passes. Register a script with
   `r.register_script(...)` at the top level of the file, as in chapter 6.
2. Return `True` when the request was counted, `False` when the limit was already reached.
3. In `app.py`, at the start of `send_code` (line 102), refuse with `too_many(...)` when
   `allow_in_window(f"otp:phone:{body.phone}", CODES_PER_PHONE, 600)` says no, before any code is made.
4. Run `bash run.sh`. Empty the outbox and the old counts, so the numbers below start from zero:

```bash run
for k in $(redis-cli --scan --pattern "otp:*"); do redis-cli DEL $k >/dev/null; done; redis-cli DEL sms:outbox
```

5. Ask for 5 codes for one number: the single request from the try step, then the loop of 4. Captured with the
   finished code, the loop and the outbox count:

```text
200 200 429 429
3
```

Three messages, then refusals. The log for a number, two requests in:

```text
$ redis-cli ZRANGE otp:phone:+919822222222 0 -1 WITHSCORES
1796280374.220192
1796280374.220192
1796280374.227488
1796280374.227488
600
```

(`ZRANGE ... WITHSCORES` prints each member, then its score; the last line is the key's `TTL`.)

The usual slip: refusing **after** sending. Check first; a refusal must cost nothing.

Press **Check**. It asks for 5 codes for one new number and counts the messages.
:::

:::step{type=concept title="Who is the visitor? X-Forwarded-For" file="09-one-time-codes/app.py" line="92-96"}
The second limit counts by the visitor's **network address**. `client_address()` on lines 92 to 96 returns
`request.client.host`, the address of whoever opened the connection to the app. Here is the catch:

```bash run
getent hosts lb workspace
```

Captured in this lab:

```text
172.21.0.3      lb
172.21.0.4      workspace
```

Every request reaches the app **from the load balancer**. So `request.client.host` is `172.21.0.3` for every visitor
in the world, and a limit of 10 per address would be 10 for **everyone together**: one attacker would lock every real
partner out.

A load balancer solves this by passing the real address on in a header, **`X-Forwarded-For`**. This lab's nginx is
configured with `proxy_set_header X-Forwarded-For $remote_addr`: it writes the address of whoever connected to **it**
into the header, replacing anything the visitor sent. That last part matters, because the visitor controls every
header it sends. Captured: a request that claims to come from `1.2.3.4`, counted under its real address:

```text
$ curl -s -H "X-Forwarded-For: 1.2.3.4" -H "Content-Type: application/json" -d '{"phone": "+919811111111"}' http://lb:8080/otp; echo; redis-cli --scan --pattern "otp:ip:*"
{"sent":true}
otp:ip:172.21.0.4
```

The rule: **trust `X-Forwarded-For` only as far as your own load balancer wrote it.** Many load balancers append to
the header instead of replacing it (`client, proxy1, proxy2`), and then only the last entry, the one your own load
balancer added, is trustworthy. Taking the last entry after splitting on commas is safe for both kinds.
:::

:::step{type=task task=otp_per_ip title="Your turn: 10 codes per address"}
Count codes by the visitor's real address too.

Step by step:

1. In `client_address()`, read the `X-Forwarded-For` header (`request.headers.get(...)`, which ignores upper and lower
   case), take its last comma-separated entry, and strip spaces. Fall back to `request.client.host` when the header is
   missing.
2. In `send_code`, after the phone check, refuse when `allow_in_window(f"otp:ip:{address}", CODES_PER_PLACE, 600)`
   says no.
3. Run `bash run.sh`. Clear the earlier counts first, so this run starts fresh, then ask for codes for 13 numbers:

```bash run
for k in $(redis-cli --scan --pattern "otp:*"); do redis-cli DEL $k >/dev/null; done; redis-cli DEL sms:outbox
```

```bash run
for n in $(seq 100 112); do curl -s -o /dev/null -w "%{http_code} " -H "Content-Type: application/json" -d "{\"phone\": \"+919876543$n\"}" http://lb:8080/otp; done; echo; redis-cli LLEN sms:outbox
```

Captured with the finished code:

```text
200 200 200 200 200 200 200 200 200 200 429 429 429
10
```

Ten codes for ten numbers, then refusals: each number is new, so only the address limit could say no. The keys in
Redis (`redis-cli --scan --pattern "otp:*" | sort | head -3`):

```text
otp:ip:172.21.0.4
otp:phone:+919876543100
otp:phone:+919876543101
```

`172.21.0.4` is your workspace, the real visitor, not the load balancer.

Press **Check**. It clears the `otp:ip:` counts, asks for codes for 13 new numbers, and reads which address was counted.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
An attacker sends code requests through 500 different network addresses (rented servers), each for 10 different
numbers. Which limit stops them?
:::
- [ ] The per-phone limit
- [ ] The per-address limit
- [x] Neither; they need another layer, like a daily budget for all codes together
:::explain
Each address stays at 10 and each number gets one code, so both limits allow all 5,000 messages. That is why real
systems add a global budget (chapter 7's idea) and alerts when the day's SMS count is unusual.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why must `send_code` check the limits before it makes and sends the code, not after?
:::
- [x] A refusal after sending has already paid for the message
- [ ] Python cannot raise an exception after an await
- [ ] Redis needs the limit first
:::explain
The point of these limits is the bill. Every check must come before the action that costs money, so a refused request
costs nothing but a Redis round trip.
:::
:::

:::step{type=deep-dive title="Go deeper: defending sign-in codes in production"}
Real systems layer more defences on the code button, because attackers adapt to every single limit:

- a **global budget**: at most N codes an hour for the whole service, with an alert long before it is reached;
- **per-country limits**: pumping favours expensive international destinations, so many services allow only the
  countries they serve (Pinpoint's regular expression already accepts only `+91` numbers);
- a **challenge** (a CAPTCHA, or a proof of work) before sending, when traffic looks unusual;
- **slower retries**: the second code after 30 seconds, the third after 2 minutes;
- watching the **conversion rate**: codes that are never typed in are the strongest sign of pumping.

And the address limit has a known cost: many people can share one address (a company office, a college, a mobile
network that puts thousands of phones behind one address). Ten per address in 10 minutes is generous for one person
but can trouble a large office. Real services raise it for addresses they recognise, or count by device instead.
:::

:::step{type=recap}
You can now:

- choose limits from what an action costs, and do the cost arithmetic for an attack;
- build an exact sliding log in Redis with a sorted set, `ZADD`, `ZREMRANGEBYSCORE` and `ZCARD`, in one script;
- limit by phone number and by network address, each against its own attack;
- read the visitor's real address behind a load balancer from `X-Forwarded-For`, and know when to trust it.

Next, chapter 10: what happens to all these limits when Redis stops answering.
:::

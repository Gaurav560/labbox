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
for $60M/year of fake 2FA SMS messages". (2FA is two-factor authentication: a second proof on top of the password, here a code by
SMS.) It was a claim without published evidence, but its effect was real: from 20 March 2023, Twitter allowed sign-in codes by SMS
only for its paid subscribers.

:::solved
**Limits by what an action costs.** A rate limit on a costly action is chosen from the bill, not from the server's
capacity: a few per hour per number, and few per visitor, are plenty for real people.
:::
:::

:::step{type=try title="Codes without limits" file="09-one-time-codes/app.py" line="98-122"}
Start this chapter's copies:

```bash run
cd /workspace/09-one-time-codes && bash run.sh
```

Read lines 98 to 122 of `app.py`. `CodeRequest` accepts only an Indian mobile number: `+91`, then a digit from 6 to 9,
then 9 more digits (a **regular expression**, `pattern=...`, checks the text's shape). `send_code` makes a random
6-digit code with `secrets.randbelow` (Python's module for random numbers that cannot be guessed) and sends it with
`sms.send`. In this lab, `sms.py` does not call a real provider: it appends each message to the Redis list
`sms:outbox`, so you can count them.

Ask for one code and look at the message (`--raw` prints the text exactly as it is stored):

```bash run
curl -s -H "Content-Type: application/json" -d '{"phone": "+919812345678"}' http://lb:8080/otp; echo; redis-cli --raw LRANGE sms:outbox -1 -1
```

Captured with the starter:

```text
{"sent":true}
{"to": "+919812345678", "text": "Your Pinpoint sign-in code is 493574", "at": 1798063138.2393312}
```

Now 4 more for the same number, counting the outbox (`LLEN`, the length of the list) after them:

```bash run
for i in 1 2 3 4; do curl -s -o /dev/null -w "%{http_code} " -H "Content-Type: application/json" -d '{"phone": "+919812345678"}' http://lb:8080/otp; done; echo; redis-cli LLEN sms:outbox
```

```text
200 200 200 200
(integer) 5
```

And then 13 for 13 different numbers:

```bash run
for n in $(seq 100 112); do curl -s -o /dev/null -w "%{http_code} " -H "Content-Type: application/json" -d "{\"phone\": \"+919876543$n\"}" http://lb:8080/otp; done; echo; redis-cli LLEN sms:outbox
```

```text
200 200 200 200 200 200 200 200 200 200 200 200 200
(integer) 18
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

A real person signing in needs one code, maybe two if the first is slow. Three per number and ten per address rarely
trouble them (the last step shows whom ten per address does trouble). Both limits are **small** and the action is **costly**,
which is chapter 3's case for a **sliding log**: exact, with no edge burst, and cheap when the limit is small.

Both limits are about **sending** a code. The endpoint that checks a typed-in code is not part of this lab, but it needs a limit just
as much: a 6-digit code has a million values, and a script that may try without end finds the right one. So the tries for a number are
counted too, say five in ten minutes, with the same function that you write in this chapter. NIST, the American institute for
standards, adds two rules: a new code must not start that count again, and a code is good for one sign-in, within ten minutes.

Shared by both servers, so in Redis. Redis has the perfect structure for a log: a **sorted set**, a set whose members
each carry a number, the **score**, and are kept in score order. For a log, each request is one member and its score
is its time.
:::

:::step{type=example title="Worked example: a sliding log by hand"}
Try the three commands on a test key in the terminal, with a window of 60 seconds. `ZADD key score member` adds a
member with a score. The score is the time of a request, and the member is a name for that request. Here are three requests, `a`,
`b` and `c`:

```bash run
redis-cli ZADD demo:log 1000 a 1020 b 1050 c
```

```text
(integer) 3
```

`ZREMRANGEBYSCORE key min max` removes the members whose score is between `min` and `max`. At time 1065, a 60-second
window starts at 1005, so remove everything up to 1005 (`-inf` means "from the lowest score"):

```bash run
redis-cli ZREMRANGEBYSCORE demo:log -inf 1005
```

```text
(integer) 1
```

`ZCARD key` counts the members left:

```bash run
redis-cli ZCARD demo:log
```

```text
(integer) 2
```

Remove the old, count what is left, and add the new one if there is room: chapter 3's deque, in Redis. And because
there are several commands, run them **in one Lua script**, so two servers can never both see "2 of 3" and both add
(chapter 6). Use Redis's `TIME` for the score, so both servers share one clock. Finally `EXPIRE` the key for the
window's length, so a number that never asks again leaves nothing behind.

**What should the member be?** A set keeps each member only once: `ZADD` with a member that is there already changes its score and adds
nothing. The time itself looks like a handy member, and it is a trap. Ask Redis for the time six times in one go:

```bash run
python3 -c "
import redis
ask = redis.Redis(host='redis').pipeline(transaction=False)
for _ in range(6): ask.time()
for answer in ask.execute(): print(answer)"
```

```text
(1798082839, 853445)
(1798082839, 853445)
(1798082839, 853445)
(1798082839, 853445)
(1798082839, 853445)
(1798082839, 853445)
```

Seconds and microseconds, six times the same: Redis answers commands that arrive together from one look at its clock. With the time as
its member, the second of two such requests overwrites the first, the log counts one where two went through, and one code too many goes
out. We tried it with 12 requests at the same moment, 248 times: in 23 of them, four got through instead of three.

So give every request a member of its own. A random id made in the app does it, sent to the script as one more argument:
`os.urandom(8).hex()` gives 16 random letters and digits.
:::

:::step{type=task task=otp_per_phone title="Your turn: 3 codes per number"}
There are two parts. `allow_in_window()` in `limiter.py` keeps the count (the TODO on line 94), and `send_code` in `app.py` asks it
before anything is sent (the TODO on line 118).

When you are done, all of this is true for `allow_in_window(name, limit, window)`:

- it returns `True`, and counts the request, when fewer than `limit` requests were let through under `name` in the last `window`
  seconds. Otherwise it returns `False`;
- the count lives in Redis under exactly that `name`, so both servers share it, and nothing can come between counting and
  adding;
- a refused request leaves no entry behind and does not start the wait again. Somebody who keeps pressing the button gets a code as
  soon as the oldest one is 10 minutes old;
- the key disappears by itself once its window is over. It gets that lifetime in the same step as the count, so that no crash can
  leave a key behind for ever.

And for `send_code`:

- it asks first, with the name `otp:phone:<number>`, the limit `CODES_PER_PHONE` and a window of 600 seconds;
- a refusal is a 429, made with `too_many()`, and it happens before a code is made or sent. Give it a wait of 600 seconds. That is
  the longest it can be: `allow_in_window()` answers only yes or no. The exact wait would need the time of the oldest entry, as in
  chapter 3.

The sliding log of the worked example, as one Lua script, is the exact choice. Register it at the top level of the file, like chapter
6's bucket script. A counter works too, with the edge burst of a fixed window. Then its lifetime may be set **only once**, by the
first request: chapter 5's `INCREX` with `ENX` does that.

Save both files and restart both copies:

```bash run
cd /workspace/09-one-time-codes && bash run.sh
```

Empty the outbox and delete the old counts, so that the numbers below start from zero. `DEL` takes several keys at once, and answers
with how many it deleted:

```bash run
redis-cli DEL sms:outbox $(redis-cli --scan --pattern "otp:*")
```

Then ask for 5 codes for one number, and count the messages:

```bash run
for i in 1 2 3 4 5; do curl -s -o /dev/null -w "%{http_code} " -H "Content-Type: application/json" -d '{"phone": "+919812345678"}' http://lb:8080/otp; done; echo; redis-cli LLEN sms:outbox
```

Captured with the finished code:

```text
200 200 200 429 429
(integer) 3
```

Three messages, then refusals. If you built a sliding log, look at it: two requests for a new number, then the number's log and the
seconds it has left to live:

```bash run
P=+9198$((RANDOM % 90000 + 10000))222; for i in 1 2; do curl -s -o /dev/null -H "Content-Type: application/json" -d "{\"phone\": \"$P\"}" http://lb:8080/otp; done; redis-cli ZRANGE otp:phone:$P 0 -1 WITHSCORES; redis-cli TTL otp:phone:$P
```

```text
1) "f884120171318032"
2) "1798083090.368338"
3) "8f4e840135c36de1"
4) "1798083090.374338"
(integer) 600
```

(`ZRANGE ... WITHSCORES` prints each member, then its score: the id of a request, and its time.)

The usual slip: refusing **after** sending. Check first; a refusal must cost nothing.

Press **Check**. It asks for 5 codes for one new number, counts the messages, and reads the Retry-After of a refusal. Then it looks at
the key: its lifetime, whether the refused requests left a trace, and whether the number may ask again when its 10 minutes are over,
and not after 9.
Last, it sends 12 requests for one number at the same moment: only 3 codes may go out.
:::

:::step{type=concept title="Who is the visitor? X-Forwarded-For" file="09-one-time-codes/app.py" line="106-110"}
The second limit counts by the visitor's **network address**. `client_address()` on lines 106 to 110 returns
`request.client.host`, the address of whoever opened the connection to the app. Here is the catch:

```bash run
getent hosts lb workspace
```

Captured in this lab (your two addresses are other ones):

```text
10.88.149.211   lb
10.88.149.212   workspace
```

Every request reaches the app **from the load balancer**. So `request.client.host` is `10.88.149.211` for every visitor
in the world, and a limit of 10 per address would be 10 for **everyone together**: one attacker would lock every real
partner out.

A load balancer solves this by passing the real address on in a header, **`X-Forwarded-For`**. This lab's nginx is
configured with `proxy_set_header X-Forwarded-For $remote_addr`: it writes the address of whoever connected to **it**
into the header, replacing anything the visitor sent. That last part matters, because the visitor controls every
header it sends, and could claim to come from any address.

The rule: **trust `X-Forwarded-For` only as far as your own load balancer wrote it.** Many load balancers append to
the header instead of replacing it (`client, proxy1, proxy2`), and then only the last entry, the one your own load
balancer added, is trustworthy. Taking the last entry is safe for both kinds.

Check yourself: your load balancer appends. A visitor at `203.0.113.9` sends the header `X-Forwarded-For: 1.2.3.4` itself. What
does the app receive, and which entry is true? (`1.2.3.4, 203.0.113.9`. Only the last one: the visitor wrote the first.)
:::

:::step{type=task task=otp_per_ip title="Your turn: 10 codes per address"}
Count codes by the visitor's real address too. The TODOs are on lines 108 and 116 of the starter's `app.py`.

When you are done, all of this is true:

- `client_address()` returns the entry of `X-Forwarded-For` that your own load balancer wrote, the last one, without a space
  around it. `request.headers.get(...)` reads a header, and upper and lower case do not matter there;
- when there is no such header, because somebody called a copy directly, it returns the address of the connection, as it does
  now;
- `send_code` asks about the address **before** it asks about the number: the name `otp:ip:<address>`, the limit
  `CODES_PER_PLACE`, 600 seconds. It refuses with 429 and a wait of 600, again before a code is made or sent.

Why the address first? Think of a visitor who has used up its ten, and who goes on asking, now for the number of somebody else. If the
number is asked about first, each of these requests is refused, and still each one takes one of that number's three. No SMS goes out,
and the owner of the number cannot sign in. A refused request should take nothing, least of all from somebody else. With the address first,
such a visitor never gets as far as the number.

The order cannot solve everything. A request that is refused because of the number has already used up one of the ten of its own
address. That hurts only the one who asks (one script for both logs, as in chapter 7, would avoid it). And a visitor with some of its
ten left can still ask three times for a stranger's number, and block it for ten minutes. A limit per number always has that price.

Save the file and restart both copies:

```bash run
cd /workspace/09-one-time-codes && bash run.sh
```

Clear the earlier counts, so that this run starts from zero:

```bash run
redis-cli DEL sms:outbox $(redis-cli --scan --pattern "otp:*")
```

Then ask for codes for 13 numbers:

```bash run
for n in $(seq 100 112); do curl -s -o /dev/null -w "%{http_code} " -H "Content-Type: application/json" -d "{\"phone\": \"+919876543$n\"}" http://lb:8080/otp; done; echo; redis-cli LLEN sms:outbox
```

Captured with the finished code:

```text
200 200 200 200 200 200 200 200 200 200 429 429 429
(integer) 10
```

Ten codes for ten numbers, then refusals: each number is new, so only the address limit could say no. Look at the first keys in
Redis:

```bash run
redis-cli --scan --pattern "otp:*" | sort | head -3
```

```text
otp:ip:10.88.149.212
otp:phone:+919876543100
otp:phone:+919876543101
```

`10.88.149.212` is your workspace, the real visitor, not the load balancer. Now try to cheat, with a header that claims another address:

```bash run
curl -s -w " %{http_code}\n" -H "X-Forwarded-For: 1.2.3.4" -H "Content-Type: application/json" -d '{"phone": "+919811111111"}' http://lb:8080/otp; redis-cli --scan --pattern "otp:ip:*"
```

```text
{"detail":"Too many codes asked from your network. Wait a few minutes."} 429
"otp:ip:10.88.149.212"
```

Still refused, and still counted under the real address: the load balancer has replaced the lie. And the number that the refused
request asked for? Redis has nothing under its name, so its owner still has all three codes:

```bash run
redis-cli EXISTS otp:phone:+919811111111
```

```text
(integer) 0
```

Press **Check**. It clears the `otp:ip:` counts, asks for codes for 13 new numbers, and reads which address was counted. Then it calls
one copy directly, once with two entries in the header and once without the header. Last, from the same used-up address, it asks three
times for a stranger's number, and looks whether that number can still get its code.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
An attacker sends code requests through 500 different network addresses (rented servers), each for 10 different
numbers. Which limit stops them?
:::
- [x] Neither of the two: every request stays inside both limits
- [ ] The per-phone limit, because 5,000 different numbers are asked for
- [ ] The per-address limit, because every address sends ten requests
:::explain
Each address stays at 10 and each number gets one code, so both limits allow all 5,000 messages. That is why real
systems add another layer: a budget for all codes together (chapter 7's idea), and an alert when the day's SMS count is unusual.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why must `send_code` check the limits before it makes and sends the code, not after?
:::
- [ ] An exception that is raised after `sms.send` no longer reaches the visitor
- [x] After sending, the message is already paid for
- [ ] The visitor would get the code twice, by SMS and in the answer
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
- a **challenge** before sending, when traffic looks unusual: a CAPTCHA, or a **proof of work**, a sum that costs the visitor's
  computer a second and a script with thousands of requests a lot of time;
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
- limit by phone number and by network address, each against its own attack, and ask them in an order in which a refused visitor takes
  nothing from anybody else;
- read the visitor's real address behind a load balancer from `X-Forwarded-For`, and know when to trust it.

Next, chapter 10: what happens to all these limits when Redis stops answering.
:::

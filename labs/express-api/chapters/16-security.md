:::step{type=story title="Two thousand guesses a minute"}
Chapter 15 gave Hivelog passwords. A password is only as strong as the number of guesses an attacker gets. We let a small
program send wrong passwords for `ravi@hivelog.example` to this lab's Hivelog, as fast as it could: 357 guesses in ten
seconds, about two thousand a minute, and each one got a polite 401. Nothing slowed the program down. On a bigger server
it would have been faster still.

And there are smaller things. Every response announces `X-Powered-By: Express`, telling attackers what to look up. Any
website may show Hivelog's pages inside a frame of its own. None of these is a disaster on its own. Security is built in
**layers**: each one stops some attacks, and an attacker must get through all of them.

One door, on the other hand, is shut too tightly. The cooperative's office has a website of its own,
`https://office.hivelog.example`, that should show the hives. Browsers will not let its pages read Hivelog until Hivelog
allows that site by name.

The main gate of Shaniwar Wada, the Peshwas' palace in Pune, built in 1732, carries rows of iron spikes against
war elephants, and a small door inside it, so that everyday visitors come in one at a time while the great gate stays
shut.

:::photo{src="/lesson-images/express/shaniwar-wada-gate.webp" alt="A huge wooden gate set in a stone arch, studded with rows of long iron spikes, with a small open door cut into it and people walking past" credit="Nitish kharat" license="CC BY-SA 3.0" source="https://commons.wikimedia.org/wiki/File%3AShaniwarwada%27s_main_gate_known_as_dilli_darwaza_%28delhi_gate%29.JPG"}
The Delhi Gate of Shaniwar Wada, Pune, with its spikes and its small door.
:::

:::mission
Add helmet's safety headers and a CORS rule for the office site only, then put a rate limit in front of `/login`.
:::
:::

:::step{type=concept title="Safety headers with helmet"}
Start this chapter's Hivelog in the first terminal (stop chapter 15's with **Ctrl + C** first):

```bash run
cd /workspace/16-security && npm run dev
```

In the second terminal, look at the headers of one answer:

```bash run
curl -i localhost:3000/hives/3
```

```text
HTTP/1.1 200 OK
X-Powered-By: Express
Content-Type: application/json; charset=utf-8
...
```

Browsers obey a set of **security headers**: instructions from the server about what the page may do. Writing them by
hand is easy to get wrong; the **helmet** package sets a sensible set at once. (This chapter uses three new packages,
`helmet`, `cors` and `express-rate-limit`. They are in this chapter's `package.json` and already installed in the lab.)
Both `helmet` and `cors` export one function, so one line at the top of the file loads each of them, as with Express:
`const helmet = require("helmet");`. Calling it, `helmet()`, makes a middleware, like `express.json()`, and it adds its
headers to the answers of everything that comes **after** it in `app.js`. With it, the same request gets:

```text
HTTP/1.1 200 OK
Content-Security-Policy: default-src 'self';base-uri 'self';font-src 'self' https: data:;form-action 'self';frame-ancestors 'self';img-src 'self' data:;object-src 'none';script-src 'self';script-src-attr 'none';style-src 'self' https: 'unsafe-inline';upgrade-insecure-requests
Cross-Origin-Opener-Policy: same-origin
Cross-Origin-Resource-Policy: same-origin
Origin-Agent-Cluster: ?1
Referrer-Policy: no-referrer
Strict-Transport-Security: max-age=31536000; includeSubDomains
X-Content-Type-Options: nosniff
X-DNS-Prefetch-Control: off
X-Download-Options: noopen
X-Frame-Options: SAMEORIGIN
X-Permitted-Cross-Domain-Policies: none
X-XSS-Protection: 0
Content-Type: application/json; charset=utf-8
...
```

`X-Powered-By` is gone, and these are the ones that matter most:

| Header | Tells the browser |
|---|---|
| `Content-Security-Policy` | where scripts, styles and images may come from: here, only from Hivelog itself (`'self'`); scripts written inside the page are refused |
| `Strict-Transport-Security` | use HTTPS for this site for a year, never plain HTTP |
| `X-Content-Type-Options: nosniff` | trust the Content-Type; do not guess and run a "picture" as a script |
| `X-Frame-Options: SAMEORIGIN` | no other site may show these pages inside a frame (a trick for stealing clicks) |

The **Content-Security-Policy** (CSP) is the strongest: if an attacker manages to put a `<script>` into one of
Hivelog's pages, the browser refuses to run it. It also refuses **your** inline scripts, the ones written inside the
page, so the dashboard from chapter 14 breaks. We tried it: the table stays on "Loading...", and the browser's console
says

```text
Executing inline script violates the following Content Security Policy directive 'script-src 'self''. ... The action has been blocked.
```

The way out is to keep a page and its code in two files. A page with a map, for example, holds only this line, and the
code is in `map.js` next to it:

```html
<script src="map.js"></script>
```
:::

:::step{type=concept title="CORS: which websites may call Hivelog"}
Browsers protect their users with the **same-origin policy**: JavaScript on one website may not read answers from
another website. An **origin** is the scheme, host and port: `https://office.hivelog.example` and
`https://evil.example` are different origins.

**CORS** (Cross-Origin Resource Sharing) is how a server **relaxes** that rule for chosen sites. The browser sends the
page's origin in an `Origin` header, and the server answers with `Access-Control-Allow-Origin`. The browser compares
them and, if they differ, hides the answer from the page. In Express, the `cors` package makes a middleware for it. A
weather service that lets the pages of one farm read its answers would write:

```js
app.use(cors({ origin: "https://farm.example" }));
```

Every answer then carries `Access-Control-Allow-Origin: https://farm.example`.

Two things surprise everyone about CORS:

1. **It is the browser that refuses, not the server.** When we asked the finished Hivelog with
   `Origin: https://evil.example`, it sent the full answer, `{"id":3,"apiaryId":1,"name":"MR-03",...}`, together with the
   header that names the office. A browser compares the two names and hides the answer from the page. curl, scripts and
   other servers ignore CORS completely. CORS protects **browser users** from other websites; it is not access control.
   That is chapter 15's job.
2. **The browser asks first only before some requests.** HTML forms could send a POST to any website long before there
   was CORS, so a request that a form could send still goes out at once. Before all others (a JSON body, an
   `Authorization` header, a PUT, PATCH or DELETE), the browser sends an `OPTIONS` request, a **preflight**: "may this
   website do that?" The `cors` package answers it with `204` and the website that is allowed. When that is another
   one, the real request is never sent.

We let a page on another website try three things in Chrome, and looked into Hivelog's log:

| The page on `evil.example` | Hivelog's log | |
|---|---|---|
| reads hive 3 with `fetch` | `GET /hives/3 200` | the request arrived; the browser hid the answer |
| sends a form to `/login` | `POST /login 415` | it arrived too, without a question |
| sends JSON to `/hives` with `fetch` | `OPTIONS /hives 204` | the question, and nothing after it |

After the first one, Chrome's console said this. It is the message that every web developer meets one day:

```text
Access to fetch at 'http://hivelog.example:3000/hives/3' from origin 'http://evil.example:4000' has been blocked by CORS policy: The 'Access-Control-Allow-Origin' header has a value 'https://office.hivelog.example' that is not equal to the supplied origin. Have the server send the header with a valid value.
```

So CORS does **not** keep other websites from sending something to Hivelog. Two other things make such requests
harmless: `requireJson` (chapter 6) takes only JSON, and a form cannot send JSON, which gave the 415; and Hivelog
wants a token in a header, which no browser adds by itself. An app that signs people in with a cookie needs more. The
last step before the quick checks shows why.

`cors()` with no options allows **every** origin (`Access-Control-Allow-Origin: *`), which is fine for public data and
wrong for anything signed in.
:::

:::step{type=task task=helmet_cors title="Your turn: helmet, CORS and the dashboard" file="16-security/app.js" line="17-20"}
Give Hivelog its safety headers, open it for one website, and repair the dashboard.

- **helmet's headers on every answer**, and that includes the files in `public/`. A Content-Security-Policy protects
  pages, so the dashboard needs it most.
- **CORS** for the pages of `https://office.hivelog.example`, and of no other site.
- **The dashboard's code in a file of its own**, `public/dashboard.js`, which `public/index.html` loads. The new file
  holds what stood between the two `<script>` tags, without the tags.

Save, and look at the front page (`-I` asks for the headers only):

```bash run
curl -I localhost:3000/
```

```text
HTTP/1.1 200 OK
Content-Security-Policy: default-src 'self';base-uri 'self';font-src 'self' https: data:;...
...
X-XSS-Protection: 0
Access-Control-Allow-Origin: https://office.hivelog.example
Vary: Origin
...
Content-Type: text/html; charset=utf-8
...
```

`X-Powered-By` is gone, the policy is there, and one site is allowed. Then open the Preview tab: the table fills again,
now from `dashboard.js`.

The usual slips:

- **`helmet()` below `express.static`.** The static files are sent before helmet gets its turn, so the page itself has no
  policy.
- **`cors()` with no options**: every website is allowed, and Check says `cors() with no options does that`.
- **Leaving the inline script.** The headers are right and the dashboard is broken; Check finds the inline script.

Press **Check**.
:::

:::step{type=concept title="Rate limits"}
A **rate limit** caps how many requests one client may make in a period: "5 login attempts per 15 minutes per address".
Beyond it, the server answers **429 Too Many Requests** without doing the work. That makes guessing passwords slow: a
script that could try two thousand a minute now gets five every quarter of an hour, 480 a day.

Slow, but not impossible, because the limit counts **addresses**, not people. Somebody with a thousand addresses still
has 480,000 guesses a day at Ravi's account. And the other way round: in an office, all computers share one address,
and so do many phones of one mobile network. They share the five tries too, and a few typing mistakes lock everybody
out. The deep dive adds a second limit, per account. A long password that nobody else uses remains the best
protection.

The `express-rate-limit` package counts requests per IP address in memory. Here it is on another route, the CSV export of
chapter 14, which reads the whole table every time. Ten a minute are enough for anybody:

```js
const { rateLimit } = require("express-rate-limit");

const exportLimit = rateLimit({
  windowMs: 60 * 1000,          // the period, in milliseconds: one minute
  limit: 10,                    // requests allowed per address in that period
  standardHeaders: "draft-8",   // send the standard RateLimit headers
  legacyHeaders: false,         // and not the older X-RateLimit-* ones
  message: { error: "too many downloads, try again in a minute" },
});
app.use("/harvests/export.csv", exportLimit);
```

We tried it. Ten downloads worked, and the eleventh got:

```text
HTTP/1.1 429 Too Many Requests
...
RateLimit: "10-in-1min"; r=0; t=60
RateLimit-Policy: "10-in-1min"; q=10; w=60; pk=:YmIwY2Q1MTM2YWU1:
Retry-After: 60
...

{"error":"too many downloads, try again in a minute"}
```

`q=10; w=60` is the rule: ten requests in a window of 60 seconds. `r=0` is how many are left, and `t=60` the seconds
until the window starts again. `pk` stands for the client: a short fingerprint of its address. `Retry-After` tells any
client how long to wait.

A limiter is a middleware like every other, so `app.use(path, limiter, router)` works too: Express goes from left to
right, and the router only sees the requests that the limiter lets through.

**Where does the address come from?** `req.ip`, the address of whoever connected. On a real server Hivelog sits behind a
**proxy** (a load balancer, or nginx), so every request seems to come from the proxy, and all keepers would share one
limit. Proxies pass the real address in the `X-Forwarded-For` header, and `app.set("trust proxy", 1)` tells Express to
believe it. But only turn it on **when there really is a proxy**: we tried it in this lab, where there is none, and a
script that wrote a different made-up address into `X-Forwarded-For` on each request got eight guesses through without
a single 429. Hivelog in this lab leaves it off.
:::

:::step{type=predict title="Guess first"}
:::question
With the limit in place, a keeper mistypes their password five times. On the sixth try they type it correctly. What do
they get?
:::
- [ ] 200 and a token, because the password is right
- [x] 429, because the limit counts attempts, right or wrong
- [ ] 401, because a login after five failures is not believed
:::explain
We tried it: `401 401 401 401 401 429`, and the correct password also got 429 for the rest of the 15 minutes. The sixth
attempt is refused before the password is checked. Some services count only failed attempts
(`skipSuccessfulRequests: true`); either way, the limiter runs before the route.
:::
:::

:::step{type=task task=rate_limit title="Your turn: limit the logins" file="16-security/app.js" line="32-35"}
Put a rate limit in front of the login router.

- From one address, at most **5 attempts in 15 minutes**. Write the 15 minutes as a small calculation that a reader can
  check, as the example did with its one minute.
- The sixth gets **429** and the body `{"error":"too many login attempts, try again in 15 minutes"}`, with the standard
  `RateLimit` headers.
- Only `/login` is limited. The other routes stay as they are.

Save, and try six wrong passwords. (`-o /dev/null -w "%{http_code} "` makes curl print only the status code.)

```bash run
for i in 1 2 3 4 5 6; do curl -s -o /dev/null -w "%{http_code} " -X POST localhost:3000/login -H "Content-Type: application/json" -d '{"email":"ravi@hivelog.example","password":"guess"}'; done
```

```text
401 401 401 401 401 429
```

Now the right one:

```bash run
curl -i -X POST localhost:3000/login -H "Content-Type: application/json" -d '{"email":"ravi@hivelog.example","password":"waggle-dance-7"}'
```

```text
HTTP/1.1 429 Too Many Requests
...
RateLimit: "5-in-15min"; r=0; t=900
RateLimit-Policy: "5-in-15min"; q=5; w=900; pk=:YmIwY2Q1MTM2YWU1:
Retry-After: 900
...

{"error":"too many login attempts, try again in 15 minutes"}
```

You are locked out of your own Hivelog for a quarter of an hour. The limiter counts in memory, so a restart empties it:
save `app.js`, or stop Hivelog with **Ctrl + C** and start it again. (Saving a file in `public/` is not enough: Hivelog
only reads those files when somebody asks for them, so `node --watch` does not watch them.)

The usual slips:

- **The old line `app.use("/login", loginRouter)` is still there, above the new one.** The router answers first, and
  nobody is ever limited.
- **A limiter with no path in front of it.** Every route is then limited to 5 requests in 15 minutes, and the dashboard
  stops working after a few clicks. Check makes sure `GET /hives/3` still works.
- **`15 * 60`.** That is 15 minutes in seconds, and `windowMs` counts milliseconds: the window would be over in less than
  one second.

Press **Check**.
:::

:::step{type=try title="The other way to stay signed in: a cookie" file="16-security/sessions.js" line="1-62"}
Hivelog hands out a token, and the app sends it in a header. Websites that people open in a browser often do it another
way, with a **cookie** and a **session**. `sessions.js` is a small server that signs in the same keepers like that. It is
for practice, and not a part of Hivelog. Stop Hivelog with **Ctrl + C**, and start this one in its place:

```bash run
cd /workspace/16-security && node sessions.js
```

```text
Practice server listening on http://localhost:3200
```

In the second terminal, sign in as Ravi. curl can play a browser: `-c` writes the cookies it gets into a file, `-b` sends
them back later, and `-d` without a header sends what an HTML form sends.

```bash run
curl -i -c /tmp/cookies.txt localhost:3200/login -d "email=ravi@hivelog.example" -d "password=waggle-dance-7"
```

```text
HTTP/1.1 200 OK
X-Powered-By: Express
Set-Cookie: sid=j5on1Ky8HHoshI038s00Flk9RBFBKfD13IqGKCeIaNI; Max-Age=28800; Path=/; Expires=Thu, 24 Dec 2026 09:19:10 GMT; HttpOnly; SameSite=Lax
...

{"signedIn":"Ravi Shinde"}
```

A cookie is a short text that a server gives to a browser in the header `Set-Cookie`. From then on the browser sends it
back with every request to this server, by itself. This cookie holds nothing but a long random text, the **session id**.
What belongs to it (this is Ravi) stays on the server, in the `Map` in line 10:

```bash run
curl -b /tmp/cookies.txt localhost:3200/me
```

```text
{"name":"Ravi Shinde","email":"ravi@hivelog.example"}
```

**The danger: a forged request.** That the browser adds the cookie by itself is convenient, and not only for Ravi. He
is still signed in when he opens a page on `evil.example`. The page contains this form, and a line of script that sends
it at once:

```html
<form action="https://hivelog.example/me/email" method="post">
  <input name="email" value="thief@evil.example">
</form>
```

The request comes from Ravi's own browser, with Ravi's cookie. This is **cross-site request forgery**, CSRF for short.
Play it with curl. The header `Origin` is the browser's note about which website the request comes from:

```bash run
curl -b /tmp/cookies.txt -H "Origin: https://evil.example" localhost:3200/me/email -d "email=thief@evil.example"
```

```text
{"name":"Ravi Shinde","email":"thief@evil.example"}
```

The next "forgot my password" mail goes to the thief. Browsers do help here, when the server asks them to. `SameSite=Lax`
in the cookie means: leave it out when **another website** sends a form. We tried real forms in Chrome 159:

| The cookie | The form stands on | Ravi's e-mail |
|---|---|---|
| without `SameSite` | `evil.example`, right after the login | changed |
| without `SameSite` | `evil.example`, two minutes later | not changed: Chrome now treats the cookie as `Lax`. Not every browser does |
| with `SameSite=Lax` | `evil.example` | not changed: the cookie stayed at home, 401 |
| with `SameSite=Lax` | `shop.hivelog.example` | changed: a sister address counts as the same site |

So always set `SameSite`, and let the server look as well. `ownPagesOnly` (lines 14 to 23) reads what the browser says
about the origin of a request, and refuses every change that another website sends. Switch it on: stop the practice
server with **Ctrl + C**, and start it with one word more:

```bash run
cd /workspace/16-security && node sessions.js --check-origin
```

The sessions were only in memory, so everybody is signed out now. (That is one reason why a real server keeps them in
Postgres or Redis.) Sign in again, try the same forgery, and look at Ravi's e-mail:

```bash run
curl -w "\n" -c /tmp/cookies.txt localhost:3200/login -d "email=ravi@hivelog.example" -d "password=waggle-dance-7"
curl -w "\n" -b /tmp/cookies.txt -H "Origin: https://evil.example" localhost:3200/me/email -d "email=thief@evil.example"
curl -w "\n" -b /tmp/cookies.txt localhost:3200/me
```

```text
{"signedIn":"Ravi Shinde"}
{"error":"this request comes from another website"}
{"name":"Ravi Shinde","email":"ravi@hivelog.example"}
```

(Many frameworks use a **CSRF token** for this: a random text that the server writes into its own forms and expects back.
A page on another website cannot know it.)

**Signing out.** The server forgets the session, and from that moment the cookie is worth nothing, also in the hands of
somebody who copied it:

```bash run
curl -i -b /tmp/cookies.txt -X POST localhost:3200/logout
curl -b /tmp/cookies.txt localhost:3200/me
```

```text
HTTP/1.1 204 No Content
X-Powered-By: Express
Set-Cookie: sid=; Path=/; Expires=Thu, 01 Jan 1970 00:00:00 GMT
...

{"error":"sign in first"}
```

(The empty cookie with a date long past tells the browser to throw its copy away. curl sent the old one all the same, and
it no longer helped.)

**Which one should you take?**

| | A token in a header (Hivelog) | A cookie with a session |
|---|---|---|
| Who sends it | the app, on purpose | the browser, by itself |
| A form on another website | has no token to send | sends the cookie, unless `SameSite` or the server stops it |
| A script that an attacker smuggles into your page | can read a token that the page has stored | cannot read a cookie with `HttpOnly` |
| What the server keeps | nothing | one session for each person who is signed in |
| Signing somebody out at once | hard: the token is good until its `exp` | easy: delete the session |
| Good for | phone apps, and programs that call each other | websites in a browser |

**On your own computer** two packages do this work: `npm install express-session connect-pg-simple`. The second one keeps
the sessions in Postgres. This lab has neither, but we ran these settings with them:

```js
const session = require("express-session");
const PgStore = require("connect-pg-simple")(session);

app.use(session({
  name: "sid",
  secret: process.env.SESSION_SECRET,                       // signs the cookie
  store: new PgStore({ pool, createTableIfMissing: true }), // without a store, the sessions stay in memory
  resave: false,
  saveUninitialized: false,                                 // no cookie before the login
  cookie: { httpOnly: true, sameSite: "lax", secure: process.env.NODE_ENV === "production", maxAge: 8 * 60 * 60 * 1000 },
}));
```

`secure: true` makes the browser send the cookie only over HTTPS. At the login, call `req.session.regenerate(...)` before
you store the keeper in `req.session`: every login then gets a new id, and an id that somebody knew before is useless.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Does CORS stop a script on a laptop from calling `GET /hives` with curl?
:::
- [x] No, only browsers look at CORS
- [ ] Yes, because curl sends no `Origin`, so Hivelog refuses it
- [ ] Only for requests that change data, because those need a preflight
:::explain
CORS protects people who browse other websites. curl does not read the header at all. Who may read or change data is
decided by authentication and roles, on the server.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why must `trust proxy` stay off when nothing sits in front of Hivelog?
:::
- [ ] All keepers would share one limit, the limit of the proxy
- [ ] Express would wait for an answer from a proxy that is not there
- [x] A client could claim a new address with every request, and never meet the limit
:::explain
`X-Forwarded-For` would then come straight from the client, who can write anything into it, and every request would look
like a new visitor. Trust headers only from machines you control. Behind one proxy, `trust proxy` set to 1 believes
exactly one hop.
:::
:::

:::step{type=deep-dive title="Go deeper: limits per account and across servers, and the OWASP list"}
**A limit per account.** `keyGenerator` decides what a limiter counts. This one counts wrong passwords per e-mail, from
wherever they come, and stands behind the first:

```js
const accountLimit = rateLimit({
  windowMs: 60 * 60 * 1000,
  limit: 20,
  keyGenerator: (req) => String(req.body?.email).trim().toLowerCase(),
  skipSuccessfulRequests: true,
  standardHeaders: "draft-8",
  legacyHeaders: false,
  message: { error: "too many wrong passwords for this account, try again in an hour" },
});
app.use("/login", loginLimit, accountLimit, loginRouter);
```

We sent 25 guesses for Ravi, each from another address. Twenty got a 401, and the last five a 429. But then Ravi himself,
at home and with the right password, got a 429 too. That is the price: whoever knows his e-mail can lock him out. So the
limit per account is wider than the one per address, and bigger services do something else at that point: they ask for a
second proof, such as a code from the phone.

**Shared limits.** `express-rate-limit` counts in each process's memory. Two copies of Hivelog behind a load balancer
would each allow five, and a restart forgets everything. Production limiters keep their counts in Redis (a store
package for `express-rate-limit`, or the system-design lab's rate limiter), so all copies share one count.

**Limits everywhere, not only on login.** APIs usually have a generous general limit for every route (say 300 a
minute) and strict ones for expensive or sensitive routes (login, password reset, exports).

**The OWASP Top 10.** OWASP, a non-profit, publishes the ten most critical risks for web applications. This course has
met several from the 2025 list: broken access control and authentication failures (chapter 15), injection (chapter
11), security misconfiguration (this chapter), and errors that are handled badly (chapter 9). Reading the list once a
year is a good habit.

**HTTPS.** `Strict-Transport-Security` only helps if the site is served over HTTPS. Usually the proxy in front holds
the certificate (Let's Encrypt gives them free) and Hivelog speaks plain HTTP behind it.
:::

:::step{type=recap}
You can now:

- add security headers with helmet, read the important ones, and fix a page that a Content-Security-Policy refuses;
- explain the same-origin policy and CORS, allow one origin, and say what CORS does not protect;
- rate-limit a route with `express-rate-limit`, read the 429 and its `RateLimit` headers, and say what a limit per
  address does not stop;
- keep somebody signed in with a session cookie, stop forged requests (CSRF), and choose between a session and a token;
- decide when `trust proxy` is right, and why it is dangerous without a proxy.

Next, chapter 17: testing the API with node:test and supertest.
:::

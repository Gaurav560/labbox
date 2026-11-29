:::step{type=story title="Ten thousand guesses a minute"}
Chapter 15 gave Hivelog passwords. A password is only as strong as the number of guesses an attacker gets. Right now a
script can call `POST /login` as fast as the network allows, trying common passwords against `ravi@hivelog.example`
until one works. Nothing slows it down.

And there are smaller holes. Every response announces `X-Powered-By: Express`, telling attackers what to look up. A
browser on any website in the world can call Hivelog's API with a visitor's browser. None of these is a disaster on its
own. Security is built in **layers**: each one stops some attacks, and an attacker must get through all of them.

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
Browsers obey a set of **security headers**: instructions from the server about what the page may do. Writing them by
hand is easy to get wrong; the **helmet** package sets a sensible set at once. Before and after `app.use(helmet())`,
for `GET /hives/3` (captured):

```text
HTTP/1.1 200 OK
X-Powered-By: Express
Content-Type: application/json; charset=utf-8
```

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
```

`X-Powered-By` is gone, and these are the ones that matter most:

| Header | Tells the browser |
|---|---|
| `Content-Security-Policy` | where scripts, styles and images may come from: here, only from Hivelog itself (`'self'`); scripts written inside the page are refused |
| `Strict-Transport-Security` | use HTTPS for this site for a year, never plain HTTP |
| `X-Content-Type-Options: nosniff` | trust the Content-Type; do not guess and run a "picture" as a script |
| `X-Frame-Options: SAMEORIGIN` | no other site may show these pages inside a frame (a trick for stealing clicks) |

The **Content-Security-Policy** (CSP) is the strongest: if an attacker manages to put a `<script>` into one of
Hivelog's pages, the browser refuses to run it. It also refuses **your** inline scripts, which is why the dashboard
from chapter 14 breaks: its table stays on "Loading..." and the browser's console reports that it refused to execute
an inline script. The fix is to put the code in its own file and load it with `<script src="dashboard.js">`.
:::

:::step{type=concept title="CORS: which websites may call Hivelog"}
Browsers protect their users with the **same-origin policy**: JavaScript on one website may not read answers from
another website. An **origin** is the scheme, host and port: `https://office.hivelog.example` and
`https://evil.example` are different origins.

**CORS** (Cross-Origin Resource Sharing) is how a server **relaxes** that rule for chosen sites. The browser sends the
page's origin in an `Origin` header, and the server answers with `Access-Control-Allow-Origin`. The browser compares
them and, if they differ, hides the answer from the page. With `cors({ origin: "https://office.hivelog.example" })`
(captured):

```text
$ curl -si -H "Origin: https://office.hivelog.example" localhost:3000/hives/3 | grep -i access-control
Access-Control-Allow-Origin: https://office.hivelog.example
```

Two things surprise everyone about CORS:

1. **It is the browser that refuses, not the server.** For `Origin: https://evil.example`, Hivelog sent the same
   header and the full answer:
   `{"id":3,"apiaryId":1,"name":"MR-03",...}`. curl, scripts and other servers ignore CORS completely. CORS protects
   **browser users** from other websites; it is not access control. That is chapter 15's job.
2. **For changing requests, the browser asks first.** Before a POST with an `Authorization` header, it sends an
   `OPTIONS` request (a **preflight**: "may I?"), and the `cors` package answers it with `204` and the allowed methods
   and headers.

`cors()` with no options allows **every** origin (`Access-Control-Allow-Origin: *`), which is fine for public data and
wrong for anything signed in.
:::

:::step{type=task task=helmet_cors title="Your turn: helmet, CORS and the dashboard" file="16-security/app.js" line="17-20"}
Three changes:

1. `helmet()` on every response.
2. `cors()` for `https://office.hivelog.example` only.
3. The dashboard's script moved out of `public/index.html` into `public/dashboard.js`, so the CSP lets it run.

Step by step:

1. At the top of `app.js`: `const helmet = require("helmet");` and `const cors = require("cors");` (both are in the
   lab's image).
2. Replace the TODO with `app.use(helmet());` and `app.use(cors({ origin: "https://office.hivelog.example" }));`,
   right after the logger, before everything else.
3. Open `public/index.html`. Cut the code between `<script>` and `</script>` into a new file, `public/dashboard.js`,
   and put `<script src="dashboard.js"></script>` where the script was.
4. Open the Preview tab: the table fills again. Then compare the headers with `curl -sI localhost:3000/hives/3`.

The usual slips:

- **`cors()` with no options**: every website is allowed, and Check says `cors() with no options does that`.
- **Leaving the inline script.** The headers are right and the dashboard is broken; Check finds the inline script.

Press **Check**.
:::

:::step{type=concept title="Rate limits"}
A **rate limit** caps how many requests one client may make in a period: "5 login attempts per 15 minutes per address".
Beyond it, the server answers **429 Too Many Requests** without doing the work. For logins this is decisive: a script
that could try ten thousand passwords a minute now gets five every quarter of an hour, 480 a day.

The `express-rate-limit` package counts requests per IP address in memory:

```js
const { rateLimit } = require("express-rate-limit");

const loginLimit = rateLimit({
  windowMs: 15 * 60 * 1000,          // the period: 15 minutes, in milliseconds
  limit: 5,                          // requests allowed per address in that period
  standardHeaders: "draft-8",        // send the standard RateLimit headers
  legacyHeaders: false,              // and not the older X-RateLimit-* ones
  message: { error: "too many login attempts, try again in 15 minutes" },
});
app.use("/login", loginLimit, loginRouter);
```

`app.use(path, limiter, router)`: the limiter runs first, only for `/login`.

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
- [ ] 200 and a token: the password is right
- [x] 429: the limit counts attempts, not failures, and the sixth attempt is refused before the password is checked
- [ ] 401
:::explain
We tried it: `401 401 401 401 401 429`, and the correct password also got 429 for the rest of the 15 minutes. Some
services count only failed attempts (`skipSuccessfulRequests: true`); either way, the limiter runs before the route.
:::
:::

:::step{type=task task=rate_limit title="Your turn: limit the logins" file="16-security/app.js" line="32-35"}
Put a rate limit in front of the login router: at most **5 attempts per 15 minutes** from one address, answering
**429** with `{"error":"too many login attempts, try again in 15 minutes"}` and the standard `RateLimit` headers.

Step by step:

1. At the top: `const { rateLimit } = require("express-rate-limit");`.
2. Replace the TODO with the `loginLimit` from the concept step, and mount it: `app.use("/login", loginLimit, loginRouter);`
   (delete the old line that mounted the router alone).
3. Restart, and try six wrong passwords, then the right one:

```text
$ for i in 1 2 3 4 5 6; do curl -s -o /dev/null -w "%{http_code} " -X POST localhost:3000/login -H "Content-Type: application/json" -d '{"email":"ravi@hivelog.example","password":"guess"}'; done
401 401 401 401 401 429
$ curl -i -X POST localhost:3000/login -H "Content-Type: application/json" -d '{"email":"ravi@hivelog.example","password":"waggle-dance-7"}'
HTTP/1.1 429 Too Many Requests
RateLimit: "5-in-15min"; r=0; t=900
RateLimit-Policy: "5-in-15min"; q=5; w=900; pk=:YmIwY2Q1MTM2YWU1:
Retry-After: 900
...
{"error":"too many login attempts, try again in 15 minutes"}
```

`r=0` is the requests remaining, `t=900` the seconds until the window resets, and `Retry-After: 900` tells any client
how long to wait. (`-o /dev/null -w "%{http_code} "` makes curl print only the status code.) Restarting Hivelog
empties the limiter's memory, which is handy while you test it.

The usual slip: **`app.use(loginLimit)` with no path.** Every route is then limited to 5 requests per 15 minutes, and
the dashboard stops working after five clicks. Check makes sure `GET /hives/3` still works.

Press **Check**.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Does CORS stop a script on a laptop from calling `GET /hives` with curl?
:::
- [ ] Yes, it gets an error
- [x] No: CORS is enforced by browsers, for pages on other websites; other clients ignore it
- [ ] Only for POST
:::explain
CORS protects people browsing other sites. Who may read or change data is decided by authentication and roles, on the
server.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why must `trust proxy` stay off when nothing sits in front of Hivelog?
:::
- [ ] It slows requests down
- [x] Then `X-Forwarded-For` comes straight from the client, who can write any address in it and look like a new visitor every time
- [ ] HTTPS stops working
:::explain
Trust headers only from machines you control. Behind one proxy, `trust proxy` set to 1 believes exactly one hop.
:::
:::

:::step{type=deep-dive title="Go deeper: limits across many servers, and the OWASP list"}
**Shared limits.** `express-rate-limit` counts in each process's memory. Two copies of Hivelog behind a load balancer
would each allow five, and a restart forgets everything. Production limiters keep their counts in Redis (a store
package for `express-rate-limit`, or the system-design lab's rate limiter), so all copies share one count.

**Limits everywhere, not only on login.** APIs usually have a generous general limit for every route (say 300 a
minute) and strict ones for expensive or sensitive routes (login, password reset, exports).

**The OWASP Top 10.** OWASP, a non-profit, publishes the ten most critical risks for web applications. This course
has met several: injection (chapter 11), broken authentication (15), broken access control (15), security
misconfiguration (this chapter). Reading the list once a year is a good habit.

**HTTPS.** `Strict-Transport-Security` only helps if the site is served over HTTPS. Usually the proxy in front holds
the certificate (Let's Encrypt gives them free) and Hivelog speaks plain HTTP behind it.
:::

:::step{type=recap}
You can now:

- add security headers with helmet, read the important ones, and fix a page that a Content-Security-Policy refuses;
- explain the same-origin policy and CORS, allow one origin, and say what CORS does not protect;
- rate-limit a route with `express-rate-limit` and read the 429 and its `RateLimit` headers;
- decide when `trust proxy` is right, and why it is dangerous without a proxy.

Next, chapter 17: testing the API with node:test and supertest.
:::

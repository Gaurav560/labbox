:::step{type=story title="Anyone could delete a hive"}
Welcome to Part 4: ready for the real world. Hivelog works, and a hiker with a phone could ruin it. Every route is
open: anyone who finds the address can add a hive called "test", delete BO-01, or record a hundred kilograms of honey
that never existed. Before Hivelog is put on the internet, it must know **who is calling**, and **what they may do**.

The cooperative's rules are simple. Anyone may read the records. Keepers who have signed in may add hives and record
harvests. Only an admin (Asha, the secretary) may delete a hive.

Opening this chapter gave the database a `keepers` table with three people (`psql -c 'SELECT id, name, email, role
FROM keepers'`): Asha Jadhav, the admin, and Ravi Shinde and Meera Pawar, keepers. Their passwords for this lab are
`honeycomb-42` (Asha), `waggle-dance-7` (Ravi) and `nectar-flow-3` (Meera).

:::mission
Let keepers sign in with `POST /login` and get a signed token, then protect the routes that change data: 401 for a
stranger, 403 for someone without the right role.
:::
:::

:::step{type=history title="Passwords, and how not to store them"}
:::before{title="One computer, many people"}
Early computers ran one program for one person at a time. In 1961, at MIT, the Compatible Time-Sharing System (CTSS)
let many people use one computer at once, each with private files. It needed to know who was who.
:::

**Fernando Corbató**, who led CTSS, gave every user a **password**: the first passwords on a computer. The first
password leak followed in 1962, when a student who wanted more computer time printed the whole password file. The lesson
took years to learn: a server must never keep passwords at all.

:::photo{src="/lesson-images/express/corbato.webp" alt="Fernando Corbató, an older man with glasses, grey hair and a beard, smiling, in a red sweater" credit="Jason Dorfman, MIT CSAIL photographer" license="CC BY-SA 3.0" source="https://commons.wikimedia.org/wiki/File%3AFernando_Corbato.jpg"}
Fernando Corbató, who led MIT's time-sharing system and gave computers their first passwords.
:::

:::solved
**Keep a fingerprint, not the password.** Unix (1979) stored only a scrambled form of each password, computed with a
random **salt** so that two equal passwords look different. To check a login, scramble what was typed the same way and
compare. A stolen file of fingerprints does not give back the passwords.
:::

:::timeline
- **1961** CTSS at MIT: passwords on a shared computer.
- **1962** The first password leak: the file is printed.
- **1979** Unix stores salted password hashes.
- **2009** Colin Percival publishes **scrypt**, made slow and memory-hungry on purpose to resist guessing.
- **2015** RFC 7519 defines JSON Web Tokens, signed tokens like the ones in this chapter.
:::
:::

:::step{type=concept title="Hashing a password, and checking one" file="15-auth/auth/passwords.js" line="1-24"}
Open `auth/passwords.js`; it is complete. A stored password looks like this, from the `keepers` table:

```text
scrypt$a7e3c1d9f0b24e6c8d5a1f3b7e9c2d40$0a0da2ce0d65dae0ad835e6ea6144e7befc795c42bc8a5d24a9becef3ad9b176
```

Three parts, separated by `$`: the method (`scrypt`), the **salt** (16 random bytes, in hexadecimal), and the **hash**
(32 bytes). A **hash function** turns any input into a fixed-size fingerprint, and it cannot be run backwards: from the
hash you cannot compute the password. **scrypt** is a hash built to be slow and to need memory, so that an attacker who
steals the table cannot try billions of guesses a second. (Fast hashes such as SHA-256 are the wrong tool for
passwords for exactly that reason.)

`verifyPassword(password, stored)` hashes the typed password again with the stored salt and compares the result with
the stored hash, using `crypto.timingSafeEqual`, which takes the same time however many bytes match. A normal
comparison stops at the first different byte, and the time it takes can leak how close a guess was.

Everything here comes from Node's own `node:crypto` module: no package needed. `promisify` turns `crypto.scrypt`, which
takes a callback, into a function you can `await`.
:::

:::step{type=concept title="A signed token: who you are, proven" file="15-auth/auth/tokens.js" line="1-36"}
After a successful login, the keeper should not send the password with every request. Hivelog gives them a **token**
instead: a short text that says who they are, and that only Hivelog can make. Open `auth/tokens.js`. Here is Ravi's,
in two parts separated by a dot:

```text
eyJzdWIiOjIsInJvbGUiOiJrZWVwZXIiLCJleHAiOjE3OTU5NzkwNjR9.LPOUBRrMwUU90leXQuEXabK5EouT7lm66p6cqNxPAJw
```

1. **The payload**, `eyJzdWIi...`: JSON written in **base64url** (a way of writing bytes with letters, digits, `-`
   and `_`). Decoded, it says `{"sub":2,"role":"keeper","exp":1795979064}`: keeper 2, a keeper, and the moment it
   expires (seconds since 1 January 1970; eight hours after login). It is **not secret**: anyone can read it.
2. **The signature**, `LPOUBRrM...`: an **HMAC** (a keyed hash) of the payload, made with a **secret** only the server
   knows. Change one letter of the payload, and the signature no longer matches; without the secret, nobody can
   compute the right one.

`verify(token)` recomputes the signature and compares it (timing-safe again), then checks `exp`. It gives back the
claims, or `null` for anything forged, broken or expired.

The secret comes from the environment variable `HIVELOG_SECRET`, with a development fallback. On a real server it must
be long, random and set outside the code (chapter 18).

:::diagram{name="ex-token"}
Ravi signs in once, gets a signed token, and sends it with every request; requireAuth checks the signature and the expiry, requireRole the role.
:::
:::

:::step{type=task task=login_token title="Your turn: POST /login" file="15-auth/routes/login.js" line="15-18"}
Write `POST /login` in `routes/login.js` (mounted at `/login` in `app.js`).

- A body that does not fit `LoginInput`: **400**.
- No keeper with that email, **or** the wrong password: the same **401** `{"error":"wrong email or password"}`.
- Right: **200** `{"token": sign({ sub: keeper.id, role: keeper.role })}`.

Step by step:

1. Delete the TODO and start `router.post("/", async (req, res) => { ... })`.
2. `safeParse(req.body)` with `LoginInput` (it trims the email and makes it lowercase, so `Ravi@hivelog.example`
   works).
3. `SELECT id, role, password_hash FROM keepers WHERE email = $1`, and take `rows[0]`.
4. `if (!keeper || !(await verifyPassword(password, keeper.password_hash))) { return res.status(401).json(...); }`
5. `res.json({ token: sign({ sub: keeper.id, role: keeper.role }) });`
6. Try it:

```text
$ curl -X POST localhost:3000/login -H "Content-Type: application/json" -d '{"email":"Ravi@hivelog.example","password":"waggle-dance-7"}'
{"token":"eyJzdWIiOjIsInJvbGUiOiJrZWVwZXIiLCJleHAiOjE3OTU5NzkwNjR9.LPOUBRrMwUU90leXQuEXabK5EouT7lm66p6cqNxPAJw"}
$ curl -X POST localhost:3000/login -H "Content-Type: application/json" -d '{"email":"ravi@hivelog.example","password":"wrong"}'
{"error":"wrong email or password"}
```

Your token will differ (`exp` is eight hours from the moment you log in). A login takes about 30 ms, almost all of it
scrypt: slow enough to make guessing expensive, fast enough that nobody notices.

The usual slip: **two different messages**, such as "no keeper with that email" and "wrong password". It sounds
helpful, but it tells an attacker which emails are real. Check sends both and expects the same answer.

Press **Check**.
:::

:::step{type=concept title="401 or 403?"}
Two status codes, often confused:

| Code | Means | Hivelog |
|---|---|---|
| **401 Unauthorized** | we do not know who you are: no token, a forged one, an expired one | sign in, then try again |
| **403 Forbidden** | we know exactly who you are, and you may not do this | Ravi deleting a hive |

(401's name is old and misleading: it is about **authentication**, who you are. 403 is about **authorisation**, what
you may do.) A 401 should carry the header `WWW-Authenticate: Bearer`, saying how to prove who you are.

The token travels in the `Authorization` header, after the word `Bearer` ("whoever bears this"):

```text
Authorization: Bearer eyJzdWIiOjIs...
```

Middleware is the natural place for both checks (chapter 6). A route can take middleware before its handler:

```js
router.post("/", requireAuth, async (req, res) => { ... });                       // keepers
router.delete("/:id", requireAuth, requireRole("admin"), async (req, res) => { ... }); // admins
```

`routes/hives.js` and `routes/harvests.js` already ask for them; your task is to make them work. `requireRole("admin")`
is a function that **makes** a middleware, like `express.json()`.
:::

:::step{type=predict title="Guess first"}
:::question
A `requireAuth` decodes the payload with base64url and trusts it, without checking the signature. An attacker writes
their own payload, `{"sub":2,"role":"admin","exp":9999999999}`, and puts any signature after it. What happens?
:::
- [ ] 401: the signature is wrong
- [x] They are an admin: nothing checked that Hivelog made the token
- [ ] 400: the token is malformed
:::explain
We tried it: the forged "admin" deleted a hive (204). The payload is readable by anyone and writable by anyone; only the
signature proves Hivelog made it. Always `verify`, never just decode.
:::
:::

:::step{type=task task=require_role title="Your turn: requireAuth and requireRole" file="15-auth/auth/middleware.js" line="4-17"}
Write the two middleware functions in `auth/middleware.js`.

- `requireAuth`: read `req.get("authorization")`, split it on the space, and `verify` the token when the first part
  is `Bearer`. No claims: **401** `{"error":"sign in first"}` with the header `WWW-Authenticate: Bearer`. Otherwise put
  `{ id: claims.sub, role: claims.role }` in `req.keeper` and call `next()`.
- `requireRole(role)`: give back `(req, res, next) => { ... }` that answers **403**
  `{"error":"only an <role> may do this"}` unless `req.keeper.role` is `role`.

Step by step:

1. In `requireAuth`, replace the `next()` placeholder: `const header = req.get("authorization") || "";`,
   `const [scheme, token] = header.split(" ");`,
   `const claims = scheme === "Bearer" && token ? verify(token) : null;`.
2. `if (!claims) { return res.status(401).set("WWW-Authenticate", "Bearer").json({ error: "sign in first" }); }`
3. `req.keeper = { id: claims.sub, role: claims.role }; next();`. Later middleware and routes can read `req.keeper`.
4. In `requireRole`, the returned function compares `req.keeper?.role` with `role` (the `?.` gives `undefined`
   instead of crashing if `req.keeper` is missing).
5. Try it, with Ravi's token in a shell variable:

```text
$ curl -i -X POST localhost:3000/hives -H "Content-Type: application/json" -d '{"name":"MR-04","apiaryId":1}'
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer
...
{"error":"sign in first"}
$ TOKEN=...   (paste Ravi's token)
$ curl -X POST localhost:3000/hives -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" -d '{"name":"MR-04","apiaryId":1}'
{"id":8,"apiaryId":1,"name":"MR-04","species":"Apis cerana","frames":0,"status":"new","honeyKg":0}
$ curl -i -X DELETE localhost:3000/hives/8 -H "Authorization: Bearer $TOKEN"
HTTP/1.1 403 Forbidden
...
{"error":"only an admin may do this"}
```

With Asha's token, the DELETE answers `204`. `GET` routes stay open to everyone.

The usual slip: **decoding instead of verifying**, as in the guess. Check signs a token with the wrong secret and
expects 401; it also sends an admin token that expired long ago.

Press **Check**.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why is a stolen table of scrypt hashes much less dangerous than a stolen table of passwords?
:::
- [ ] Hashes are encrypted with the server's secret
- [x] A hash cannot be turned back into the password; an attacker must guess passwords one by one, and scrypt makes every guess slow
- [ ] Hashes expire
:::explain
The salt also means two keepers with the same password have different hashes, so one guess cannot crack both. Weak
passwords can still be guessed, which is why sites ask for long ones.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Ravi's phone is stolen with his token on it. What limits the damage?
:::
- [x] The token expires (`exp`, eight hours here), and changing `HIVELOG_SECRET` makes every token stop working at once
- [ ] Nothing: tokens last for ever
- [ ] The password must be sent with every request
:::explain
Short lifetimes are the main defence for tokens. Bigger systems add refresh tokens and a list of revoked tokens; the
deep dive lists the options.
:::
:::

:::step{type=deep-dive title="Go deeper: JWT, sessions, and signing in with Google"}
**JSON Web Tokens.** Hivelog's token is a simplified **JWT** (RFC 7519): a real JWT has a third part, a header naming
the algorithm, and libraries such as `jose` create and verify them. The ideas are the same: claims, a signature, an
expiry. Always fix the algorithm on the server side; early JWT libraries accepted tokens that declared "no signature".

**Sessions.** The other common design keeps a random **session id** in a cookie and the session's data on the server
(in Postgres or Redis). It is easy to revoke (delete the session), but every request needs a lookup. Tokens need no
lookup but are hard to revoke before they expire. Web pages often use cookies; phone apps and other services, tokens.

**Signing in with Google or GitHub.** **OAuth 2.0** and **OpenID Connect** let another service prove who someone is,
so the app never handles a password at all. LabBox itself signs you in that way.

**Brute force.** Nothing stops a script from trying ten thousand passwords against `/login`. Chapter 16 adds a rate
limit.
:::

:::step{type=recap}
You can now:

- explain why servers store salted, slow password hashes (scrypt), never passwords;
- write a login route that gives the same 401 for any failure and a signed token on success;
- read and verify a signed token: claims, an HMAC signature, an expiry;
- protect routes with `requireAuth` (401) and `requireRole` (403), as route-level middleware.

Next, chapter 16: security headers, CORS and rate limits.
:::

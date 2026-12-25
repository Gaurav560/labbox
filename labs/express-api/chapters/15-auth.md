:::step{type=story title="Anyone could delete a hive"}
Welcome to Part 4: ready for the real world. Hivelog works, and a hiker with a phone could ruin it. Every route is
open: anyone who finds the address can add an apiary that does not exist, delete BO-01, or record thirty kilograms of
honey that nobody harvested.

Be that hiker for a moment. Start this chapter's Hivelog in the first terminal (stop chapter 14's with **Ctrl + C**
first):

```bash run
cd /workspace/15-auth && npm run dev
```

and send this in the second terminal:

```bash run
curl -i -X POST localhost:3000/apiaries -H "Content-Type: application/json" -d '{"name":"Hiker was here","village":"Nowhere"}'
```

```text
HTTP/1.1 201 Created
X-Powered-By: Express
Location: /apiaries/4
...

{"id":4,"name":"Hiker was here","village":"Nowhere"}
```

Nobody asked who you are. Before Hivelog is put on the internet, it must know **who is calling**, and **what they may
do**.

The rules: anyone may read the records. A keeper who has signed in may add apiaries, add and change the hives of their
own apiaries, and record harvests there. Only an admin (Asha, the secretary) may delete a hive.

The people are in the table `keepers`:

```bash run
psql -c 'SELECT id, name, email, role FROM keepers'
```

```text
 id |    name     |         email         |  role
----+-------------+-----------------------+--------
  1 | Asha Jadhav | asha@hivelog.example  | admin
  2 | Ravi Shinde | ravi@hivelog.example  | keeper
  3 | Meera Pawar | meera@hivelog.example | keeper
(3 rows)
```

Their passwords for this lab are `honeycomb-42` (Asha), `waggle-dance-7` (Ravi) and `nectar-flow-3` (Meera).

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
compare.
:::
:::

:::step{type=concept title="Hashing a password, and checking one" file="15-auth/auth/passwords.js" line="1-28"}
Open `auth/passwords.js`; it is complete. A stored password looks like this, from the `keepers` table:

```text
scrypt$a7e3c1d9f0b24e6c8d5a1f3b7e9c2d40$0a0da2ce0d65dae0ad835e6ea6144e7befc795c42bc8a5d24a9becef3ad9b176
```

Three parts, separated by `$`: the method (`scrypt`), the **salt** (16 random bytes, in hexadecimal), and the **hash**
(32 bytes). A **hash function** turns any input into a fixed-size fingerprint, and it cannot be run backwards: from the
hash you cannot compute the password. **scrypt** (Colin Percival, 2009) is slow and needs memory on purpose, so that a
thief who has the table cannot try billions of guesses a second. (With a fast hash such as SHA-256, that is possible.)

`verifyPassword(password, stored)` hashes the typed password again, with the stored salt, and compares the two hashes.
This command makes a hash and checks two guesses against it:

```bash run
cd /workspace/15-auth && node -e 'const { hashPassword, verifyPassword } = require("./auth/passwords"); hashPassword("queen-bee-1").then(async (stored) => console.log(stored, await verifyPassword("queen-bee-1", stored), await verifyPassword("queen-bee-2", stored)))'
```

```text
scrypt$77ed5c87111078f5e6ebb7425f507f57$753eb0419386678eea2a1ccc330f7c85992543e46a72f8592b10eee95c8c066e true false
```

Run it again: the salt is new, so the whole text is different.

**The clock talks too.** What should a login do with an email that no keeper has? There is no hash to compare with, so
our first version refused at once. We timed four logins with a wrong password:

```text
ravi 0.042687 s
nobody 0.006961 s
ravi 0.040985 s
nobody 0.002029 s
```

Hivelog said the same words every time, "wrong email or password". The clock said more: Ravi's email exists, and
`nobody@hivelog.example` does not. A stranger can find the real emails that way, and then guess passwords only for them.

That is what `DUMMY_HASH` in line 9 is for, the hash of a long random password that was thrown away. When no keeper has
the email, the login verifies the typed password against this hash and refuses. Both cases then cost the same slow work.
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
   expires (seconds since 1 January 1970; eight hours after login). These are the token's **claims**. They are **not
   secret**: anyone can read them.
2. **The signature**, `LPOUBRrM...`: an **HMAC** (a keyed hash) of the payload, made with a **secret** only the server
   knows. Change one letter of the payload, and the signature no longer matches; without the secret, nobody can
   compute the right one.

`verify(token)` makes the signature again, compares it, and checks `exp`. It gives back the claims, or `null` for
anything forged, broken or expired. Make a token for Meera, read it, and then read it once more with one letter added:

```bash run
cd /workspace/15-auth && node -e 'const { sign, verify } = require("./auth/tokens"); const t = sign({ sub: 3, role: "keeper" }); console.log(t); console.log(verify(t)); console.log(verify(t + "x"))'
```

```text
eyJzdWIiOjMsInJvbGUiOiJrZWVwZXIiLCJleHAiOjE3OTgwOTAyMjh9.fU-awae1K-9S1X7pL5QsRoLoR0pR0WW0yYgunsyQxlU
{ sub: 3, role: 'keeper', exp: 1798090228 }
null
```

The secret comes from the environment variable `HIVELOG_SECRET`, with a development fallback. On a real server it must
be long, random and set outside the code (chapter 18).

:::diagram{name="ex-token"}
Ravi signs in once, gets a signed token, and sends it with every request; requireAuth checks the signature and the
expiry, requireRole the role.
:::
:::

:::step{type=task task=login_token title="Your turn: POST /login" file="15-auth/routes/login.js" line="15-18"}
Write `POST /login` in `routes/login.js` (mounted at `/login` in `app.js`).

- A body that does not fit `LoginInput` (already there, above the TODO): **400**
  `{"error":"send an email and a password"}`. `LoginInput` trims the email and makes it lowercase, so
  `Ravi@hivelog.example` works as well.
- An email that no keeper has, **or** a wrong password: the same **401** `{"error":"wrong email or password"}`, after the
  same work. The password is verified in both cases, with `DUMMY_HASH` when there is no keeper.
- The right password: **200** `{"token":"..."}`, a signed token with the keeper's id as `sub`, and the role.

The columns you need from `keepers` are `id`, `role` and `password_hash`. The email comes from a stranger, so it goes
into the query as a value (chapter 11).

Save, and log in as Ravi, in the second terminal:

```bash run
curl -X POST localhost:3000/login -H "Content-Type: application/json" -d '{"email":"Ravi@hivelog.example","password":"waggle-dance-7"}'
```

```text
{"token":"eyJzdWIiOjIsInJvbGUiOiJrZWVwZXIiLCJleHAiOjE3OTgwOTAyNDR9.Pltb9JlyHoQWKV602ib6RPEfaDpLq90gJsRTpZJAfGU"}
```

Your token will differ (`exp` is eight hours from the moment you log in). Then with a wrong password:

```bash run
curl -X POST localhost:3000/login -H "Content-Type: application/json" -d '{"email":"ravi@hivelog.example","password":"wrong"}'
```

```text
{"error":"wrong email or password"}
```

And take the time, for an email that exists and one that does not:

```bash run
for who in ravi nobody ravi nobody; do curl -s -o /dev/null -w "$who %{time_total} s\n" localhost:3000/login -H "Content-Type: application/json" -d "{\"email\":\"$who@hivelog.example\",\"password\":\"wrong\"}"; done
```

```text
ravi 0.027051 s
nobody 0.028865 s
ravi 0.025833 s
nobody 0.043458 s
```

A login takes about 30 ms here, almost all of it scrypt: slow enough to make guessing expensive, fast enough that nobody
notices. From one login to the next the time moves a little, and it no longer depends on the email.

The usual slips:

- **Two different answers**, such as "no keeper with that email" and "wrong password". It sounds helpful, but it tells an
  attacker which emails are real. Check sends both and expects the same words and the same work.
- **No `await` before `verifyPassword`.** It gives back a promise, and a promise counts as true in an `if`, so every
  password would be right.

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

`req.get("authorization")` gives the text of that header, or `undefined` when the client sent none. `split(" ")` cuts a
text at its spaces: `"hi-IN en".split(" ")` gives `[ 'hi-IN', 'en' ]`.

Middleware is the natural place for both checks (chapter 6). A route can take middleware before its handler, and Express
runs them from left to right. This is how the routes of this chapter ask for them already:

```js
router.post("/", requireAuth, async (req, res) => { ... });                            // apiaries, hives and harvests
router.patch("/:id", requireAuth, (req, res) => change(HivePatch, req, res));          // hives, and PUT as well
router.delete("/:id", requireAuth, requireRole("admin"), async (req, res) => { ... }); // hives
```

`requireAuth` is a middleware. `requireRole("admin")` is a call: a function that **makes** a middleware and gives it
back, like `express.json()`. Here is another function of that kind, for a cooperative that records harvests only in
some months:

```js
function onlyInMonths(months) {
  return (req, res, next) => {
    const month = new Date().getMonth() + 1; // getMonth() counts from 0
    if (!months.includes(month)) {
      return res.status(403).json({ error: `harvests are recorded in months ${months.join(", ")}` });
    }
    next();
  };
}

router.post("/", onlyInMonths([10, 11]), async (req, res) => { ... });
```

`onlyInMonths([10, 11])` runs once, when the route is made. The inner function it gives back runs for every request,
and it still knows `months`. We tried it in December: the answer was a 403 with
`{"error":"harvests are recorded in months 10, 11"}`.
:::

:::step{type=predict title="Guess first"}
:::question
A `requireAuth` decodes the payload with base64url and trusts it, without checking the signature. An attacker writes
their own payload, `{"sub":2,"role":"admin","exp":9999999999}`, puts any signature after it, and asks to delete a hive.
What happens?
:::
- [x] The hive is deleted, as if Asha had asked
- [ ] 401, because the signature does not fit the payload
- [ ] 403, because keeper 2 is not an admin in the table `keepers`
:::explain
We tried it: the forged "admin" deleted a hive (204). Nothing checked that Hivelog made the token, and nothing looked
into the table. Anyone can read a payload and anyone can write one; only the signature proves that it came from
Hivelog. Always `verify`, never just decode.
:::
:::

:::step{type=task task=require_role title="Your turn: requireAuth and requireRole" file="15-auth/auth/middleware.js" line="4-16"}
Write the two middleware functions in `auth/middleware.js`. At the moment both let everybody through. When they work,
Hivelog answers like this:

| Request | A stranger | Ravi, a keeper | Asha, an admin |
|---|---|---|---|
| any `GET` | 200 | 200 | 200 |
| `POST /apiaries`, `/hives`, `/harvests` | **401** | 201 | 201 |
| `PUT` and `PATCH /hives/:id` | **401** | 200 | 200 |
| `DELETE /hives/:id` | **401** | **403** | 204 |

- **`requireAuth`** reads the `Authorization` header: a word, a space and the token. The word is `Bearer`, and HTTP
  allows it in small letters too. No header, another word, or a token that `verify` refuses: **401** with the body
  `{"error":"sign in first"}` and the header `WWW-Authenticate: Bearer`.
- With a good token, it puts the caller into `req.keeper`, as an object with `id` and `role`, and lets the request go on.
  Later middleware and routes read it there. (In the claims, the id is called `sub`.)
- **`requireRole(role)`** makes a middleware that runs after `requireAuth`. When the caller's role is not the one that
  was asked for: **403** with `{"error":"this needs the role admin"}`, with the name of that role. Otherwise the
  request goes on.

(Whether a hive belongs to the keeper who changes it is not checked here. That is the next step.)

Save, and be the hiker again:

```bash run
curl -i -X POST localhost:3000/apiaries -H "Content-Type: application/json" -d '{"name":"Hiker was here","village":"Nowhere"}'
```

```text
HTTP/1.1 401 Unauthorized
X-Powered-By: Express
WWW-Authenticate: Bearer
...

{"error":"sign in first"}
```

Now as Ravi. The first line logs in and keeps the token in a variable of the terminal, `TOKEN` (`cut` takes the fourth
piece between double quotes, which is the token). The other two use it (`-w "\n"` puts a new line behind the answer):

```bash run
TOKEN=$(curl -s -X POST localhost:3000/login -H "Content-Type: application/json" -d '{"email":"ravi@hivelog.example","password":"waggle-dance-7"}' | cut -d'"' -f4)
curl -w "\n" -X POST localhost:3000/hives -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" -d '{"name":"MR-04","apiaryId":1}'
curl -i -X DELETE localhost:3000/hives/8 -H "Authorization: Bearer $TOKEN"
```

```text
{"id":8,"apiaryId":1,"name":"MR-04","species":"Apis cerana","frames":0,"status":"new","honeyKg":0}
HTTP/1.1 403 Forbidden
...

{"error":"this needs the role admin"}
```

Ravi may add a hive, and he may not delete one. Asha may:

```bash run
TOKEN=$(curl -s -X POST localhost:3000/login -H "Content-Type: application/json" -d '{"email":"asha@hivelog.example","password":"honeycomb-42"}' | cut -d'"' -f4)
curl -i -X DELETE localhost:3000/hives/8 -H "Authorization: Bearer $TOKEN"
```

```text
HTTP/1.1 204 No Content
...
```

The usual slips:

- **Decoding instead of verifying**, as in the guess. Check signs a token with the wrong secret and expects 401; it also
  sends an admin token that expired long ago.
- **Forgetting `next()`.** A middleware that neither answers nor calls `next()` leaves the request hanging: curl
  waits, and the log shows nothing.

(The hiker's apiary is still in the table. `bash /lab/setup/hivelog.sh` puts the records back as they were.)

Press **Check**.
:::

:::step{type=try title="Whose hive is it?" file="15-auth/auth/ownership.js" line="1-24"}
Hivelog now knows who is calling, and which role they have. One question is still open. Meera looks after the apiary
Tapola Lakeside, and hive 6 stands there. Sign in as **Ravi**, and change her hive:

```bash run
TOKEN=$(curl -s -X POST localhost:3000/login -H "Content-Type: application/json" -d '{"email":"ravi@hivelog.example","password":"waggle-dance-7"}' | cut -d'"' -f4)
curl -X PATCH localhost:3000/hives/6 -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" -d '{"status":"queenless"}'
```

```text
{"id":6,"apiaryId":3,"name":"TL-01","species":"Apis cerana","frames":7,"status":"queenless","honeyKg":0}
```

It worked, and it should not have. Ravi is a keeper, a keeper may change hives, and nobody asked **whose** hive this is.
All it took was another number in the address. This hole is called **broken object level authorization**, and it has
stood in first place on OWASP's list of the ten most serious risks for APIs since the list began in 2019. (OWASP is a
non-profit organisation for the security of software.) It is so common because everything looks right: there is a login,
a token and a role.

The database knows the answer: every apiary has a keeper, in the column `keeper_id`. `auth/ownership.js` asks for it, and
the file is complete. `ownHive(idOf)` makes a middleware, as `requireRole` does, and `idOf` tells it where in the request
the hive's number is. For another keeper's hive it answers **403**. Load it in `routes/hives.js`, below the line that loads
`requireAuth`:

```js
const { ownHive } = require("../auth/ownership");
```

Then name it in the PATCH route, right behind `requireAuth`, because it needs `req.keeper`:

```js
router.patch("/:id", requireAuth, ownHive((req) => req.params.id), (req, res) => change(HivePatch, req, res));
```

Save, and let Ravi try again, first with Meera's hive, then with MR-02, which is his:

```bash run
TOKEN=$(curl -s -X POST localhost:3000/login -H "Content-Type: application/json" -d '{"email":"ravi@hivelog.example","password":"waggle-dance-7"}' | cut -d'"' -f4)
curl -w "\n" -X PATCH localhost:3000/hives/6 -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" -d '{"status":"strong"}'
curl -w "\n" -X PATCH localhost:3000/hives/2 -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" -d '{"status":"weak"}'
```

```text
{"error":"this belongs to another keeper's apiary"}
{"id":2,"apiaryId":1,"name":"MR-02","species":"Apis cerana","frames":6,"status":"weak","honeyKg":0}
```

A role says **what kind of thing** you may do, ownership says **to which record**. Every route that takes an id from a
client needs both answers, on the server. Hiding the button in the app is not enough: the hiker had no app, only curl.

(PUT, a new hive and a new harvest have the same hole. Go deeper closes them, and from chapter 16 on all of them are
closed.)
:::

:::step{type=try title="The standard token: JWT" file="15-auth/jwt.js" line="1-38"}
Hivelog's token has two parts. The tokens you will meet almost everywhere else have three. They are **JSON Web Tokens**,
JWT for short (RFC 7519, from 2015). The idea is the one you know: claims, a signature, an expiry. The extra part stands
in front: a **header** that names the algorithm. Because it is a standard, programs in any language can read each other's
tokens.

`jwt.js` makes such a token with nothing but `node:crypto`. It is for practice, and not a part of Hivelog. In the second
terminal:

```bash run
cd /workspace/15-auth && node jwt.js
```

```text
a real token    eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiIyIiwicm9sZSI6ImtlZXBlciJ9.vvptQAKTPCMLecjltJstwSjTSj_ssr4t7psSokVwNwM
its header      { alg: 'HS256', typ: 'JWT' }
a forged token  eyJhbGciOiJub25lIiwidHlwIjoiSldUIn0.eyJzdWIiOiIyIiwicm9sZSI6ImFkbWluIn0.
trusting says   { sub: '2', role: 'admin' }
strict says     null
```

`HS256` is the HMAC with SHA-256 that `auth/tokens.js` uses as well. Now look at the forged token. Nobody needed the
secret for it. Its header says `"alg":"none"`, which means "I am not signed", and there is nothing after the last dot.

- `trusting` (lines 17 to 21) does what the header says, and lets a stranger in as an admin. Some early JWT libraries did
  exactly that.
- `strict` (lines 25 to 29) chooses the algorithm itself, and the forged token is worth nothing.

So the server decides how a token is checked, never the token. That is one of several rules that are easy to forget, and
the reason why teams leave JWTs to a library.

**Which one, then?** Hivelog makes its tokens and checks them itself, so its small format is enough, and it has no header
that could lie. As soon as a second program has to read your tokens, use the standard and a library. (Go deeper has the
code for `jose`.)

**What no signed token can do: stop at once.** Suppose Asha gives up her post as secretary, and the table says keeper from
today. The token of this morning still says admin, and Hivelog believes it until its `exp`, for up to eight hours. Nobody
asks the database: that makes tokens fast, and this is the price. (Go deeper plays it, with three ways out.) In chapter 16
you will meet the other design, in which the server looks up who is calling at every request anyway.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why is a stolen table of scrypt hashes much less dangerous than a stolen table of passwords?
:::
- [ ] The hashes are encrypted with `HIVELOG_SECRET`, which is not in the table
- [ ] The salts are secret, so the thief cannot check a guess
- [x] Every password must still be guessed, and each guess is slow
:::explain
A hash cannot be turned back into its password. The salt is no secret, it stands in the table next to the hash; its
job is that two keepers with the same password have different hashes, so one guess cannot crack both. Weak passwords
can still be guessed, which is why sites ask for long ones.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Ravi's phone is stolen with his token on it. What limits the damage?
:::
- [ ] Hivelog sees that the request comes from another phone
- [x] The token stops working by itself when its `exp` has passed
- [ ] Ravi changes his password, and the old token fails
:::explain
That is eight hours at most here. A new password would not help: `verify` looks only at the signature and at `exp`.
Changing `HIVELOG_SECRET` makes every token stop working at once, everybody's. Short lifetimes are the main defence for
tokens. Bigger systems add refresh tokens and a list of revoked tokens.
:::
:::

:::step{type=deep-dive title="Go deeper: the other routes, jose, revoked tokens, slower hashes"}
**Ownership in the other routes.** `ownHive` looks up the keeper of the apiary in which a hive stands, `ownApiary` the
keeper of an apiary. Both let an admin pass. When there is no such hive, the request goes on too, because the route has its own
answer for that, the 404. PUT has the id in the path, like PATCH. A POST has it in its body. So these three lines of
`routes/hives.js` change:

```js
const { ownApiary, ownHive } = require("../auth/ownership");

router.post("/", requireAuth, ownApiary((req) => req.body?.apiaryId), async (req, res) => {

router.put("/:id", requireAuth, ownHive((req) => req.params.id), (req, res) => change(HiveUpdate, req, res));
```

`POST /harvests` still lets Ravi record honey for Meera's hive. Close it in `routes/harvests.js` in the same way; there the
hive's number is called `hiveId`. This request shows whether it worked:

```bash run
TOKEN=$(curl -s -X POST localhost:3000/login -H "Content-Type: application/json" -d '{"email":"ravi@hivelog.example","password":"waggle-dance-7"}' | cut -d'"' -f4)
curl -w "\n" -X POST localhost:3000/harvests -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" -d '{"hiveId":6,"date":"2026-12-01","kg":4.5}'
```

```text
{"error":"this belongs to another keeper's apiary"}
```

(Some APIs answer 404 here, so that a stranger cannot even find out which numbers exist. In Hivelog anyone may read the
hives, so there is nothing to hide, and 403 is the honest answer.)

**A JWT with a library: jose.** The usual packages are `jose` and `jsonwebtoken`. This lab has neither; in a project of your
own, `npm install jose`. With it, the two functions of `auth/tokens.js` become:

```js
const { SignJWT, jwtVerify } = require("jose");

const secret = new TextEncoder().encode(process.env.HIVELOG_SECRET);

async function sign(keeper) {
  return new SignJWT({ role: keeper.role })
    .setProtectedHeader({ alg: "HS256" })
    .setSubject(String(keeper.id))
    .setIssuer("hivelog")
    .setAudience("hivelog-app")
    .setIssuedAt()
    .setExpirationTime("8h")
    .sign(secret);
}

async function verify(token) {
  const { payload } = await jwtVerify(token, secret, { algorithms: ["HS256"], issuer: "hivelog", audience: "hivelog-app" });
  return payload; // jwtVerify throws when anything is wrong
}
```

We gave jose 6.3.1 four bad tokens, and it refused each one. `err.code` says why: `ERR_JOSE_ALG_NOT_ALLOWED`,
`ERR_JWS_SIGNATURE_VERIFICATION_FAILED`, `ERR_JWT_EXPIRED` and `ERR_JWT_CLAIM_VALIDATION_FAILED`.

| What a JWT library checks | So that |
|---|---|
| the algorithm, against a list that **you** give it | a header with `"alg":"none"` cannot switch the check off. (This is the first attack in the official advice for JWTs, RFC 8725) |
| the signature, with the right key of several, named by `kid` in the header | nobody changes the role, and a key can be replaced without signing everybody out |
| `exp`, and `nbf` ("not before"), with a few seconds to spare if you wish | two servers whose clocks differ a little still agree |
| `iss`, who made the token, and `aud`, for whom | a token made for the cooperative's honey shop does not open Hivelog |

Many also work with a pair of keys: a private one makes tokens, and a public one can only check them. Then ten
services can read a token, and one can write it.

**Ending a token at once.** Play Asha's last day as secretary with Hivelog itself:

```bash run
TOKEN=$(curl -s -X POST localhost:3000/login -H "Content-Type: application/json" -d '{"email":"asha@hivelog.example","password":"honeycomb-42"}' | cut -d'"' -f4)
psql -c "UPDATE keepers SET role = 'keeper' WHERE name = 'Asha Jadhav'"
curl -i -X DELETE localhost:3000/hives/7 -H "Authorization: Bearer $TOKEN"
```

```text
UPDATE 1
HTTP/1.1 204 No Content
...
```

The table says keeper, the token still says admin, and the hive is gone. A JWT behaves in the same way. There are three ways out:

| The way | What stays, or what it costs |
|---|---|
| **A short life.** The token lasts 15 minutes. The app also gets a **refresh token**, a long random text that the server keeps in a table, and fetches its next token with it. To sign somebody out, delete the row | the last token still works, for up to 15 minutes |
| **A version number** in `keepers` and in every token. `requireAuth` compares the two. Add one to the number, and all older tokens of this keeper are dead | one query for every request |
| **A list of revoked tokens**, which means tokens that were called back. A JWT has a claim for that, `jti`, the token's own id | one look-up for every request |

(`bash /lab/setup/hivelog.sh` puts the records back, and Asha is an admin again.)

**Comparing without a clock.** `verifyPassword` and `verify` compare with `crypto.timingSafeEqual`, which takes the same time
however many bytes match. A normal comparison stops at the first different byte, and the time it takes can leak how close a
guess was.

**How slow is slow enough?** scrypt has three settings: `N` (how much work and memory), `r` and `p`. Hivelog uses
Node's default, `N` = 16384 (2 to the power of 14). OWASP, whose guides many teams follow, asks for at least 2 to the
power of 17 today, eight times as much, and puts a newer method first: **Argon2id**, which Node has had as
`crypto.argon2` since version 24.7. Real systems also write the settings next to the salt, for example
`scrypt$16384$8$1$<salt>$<hash>`. Computers get faster, so one day you raise the numbers, and the old hashes must
still be checked with the old ones.

**Signing in with Google or GitHub.** **OAuth 2.0** and **OpenID Connect** let another service prove who someone is,
so the app never handles a password at all. LabBox itself signs you in that way.
:::

:::step{type=recap}
You can now:

- explain why servers store salted, slow password hashes (scrypt), never passwords;
- write a login route that gives the same 401 for any failure and a signed token on success;
- read and verify a signed token: claims, an HMAC signature, an expiry;
- protect routes with `requireAuth` (401) and `requireRole` (403), as route-level middleware;
- check on the server that a record belongs to the caller, for every id that a client sends;
- say what a standard JWT adds, and why a server never lets the token choose the algorithm;
- explain why a signed token goes on working until its `exp`, even when the table has changed.

Next, chapter 16: security headers, CORS and rate limits.
:::

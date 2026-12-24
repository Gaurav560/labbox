:::step{type=story title="Whose key is it, anyway?"}
Since chapter 10, staff prove they are staff with a desk key in a header. It works, but think about what it really
says. Everyone at Riverside shares one key; when a clerk leaves, the key must change for everyone; and the logs can
never say **who** deleted an item, only "someone at Riverside".

Real services give each person their own account: a username and a password, checked once, and then a **token**
that the app sends with every request. Today Lostdesk stores passwords the right way (so that even Lostdesk cannot
read them) and hands out tokens.

:::mission
Make `hash_password`, `verify_password` and `authenticate` work with real password hashes, then add `POST /token`,
which checks a username and password and gives back a signed token.
:::
:::

:::step{type=history title="Why nobody stores passwords"}
In December 2009, attackers broke into RockYou, a company that made apps for social networks, and found 32 million
passwords stored as plain text. Every one of them could be read, and tried on other sites, since many people use one
password everywhere. The list still circulates.

The lesson every service learned: store a **hash**, never the password. A hash function turns a password into a fixed
string from which the password cannot be worked back. To check a login, hash what was typed and compare the hashes.

Hashing for passwords must also be **slow**, so that an attacker who steals the hashes cannot try billions of
guesses a second. In 2015 an open contest, the Password Hashing Competition, chose **Argon2** as its winner; it is
what `pwdlib`'s `PasswordHash.recommended()` uses, and what FastAPI's security tutorial uses.
:::

:::step{type=example title="Worked example: a hash, a salt, and a deliberate delay" file="16-security/try_hash.py" line="6-20"}
Before you touch Lostdesk's passwords, look at one hash from close up. `try_hash.py` hashes the password of an imaginary
user, `blue-tram-7`, twice, and then checks three guesses:

```python
password_hash = PasswordHash.recommended()

first = password_hash.hash("blue-tram-7")
second = password_hash.hash("blue-tram-7")

print("blue-tram-7 against the first: ", password_hash.verify("blue-tram-7", first))
```

No server is needed for this. You can stop the one of an earlier chapter with **Ctrl + C**. Run the script:

```bash run
cd /workspace/16-security && python3 try_hash.py
```

```text
$argon2id$v=19$m=65536,t=3,p=4$XjzpFrD8t0eiOUKJtYwgZA$vaBZ2q73Tsb8V/cTEiHgp85dJmQqhgE5YWKPMnyxJqs
$argon2id$v=19$m=65536,t=3,p=4$Mv4VhOgdyXzxT9ASu6cOUQ$7gdPIHiRtS24QUQ+YOrEkYw2oSnHSSmzahbPT1d/c7g
Are the two texts equal? False
blue-tram-7 against the first:  True
blue-tram-7 against the second: True
blue-tram-8 against the first:  False
One check took 303 ms
```

Read one hash from the left, from one `$` to the next: the algorithm (`argon2id`), its version, and its cost (`m=65536`
means 64 MB of memory, `t=3` three passes, `p=4` four lanes). Then comes a random **salt**, and then the hash itself. Your
salts and hashes will be different, every time you run it.

- **The same password gives two different texts**, because each hash gets its own salt. So an attacker cannot build one big
  table with the hashes of all common passwords and look them all up at once.
- **`verify` takes the typed password first, and the stored hash second.** It reads the salt and the cost out of the stored
  hash, hashes the typed password in the same way, and compares.
- **One check takes a noticeable moment**, and that is on purpose. This lab's machine has only half a processor; on a whole
  one we measured 46 ms. For one login that is nothing. For an attacker who wants to try billions, it is a wall.
:::

:::step{type=concept title="Unknown users must take as long" file="16-security/main.py" line="29-48"}
`STAFF` holds the two members of staff, each with a `hashed_password`. The function `authenticate` has to say who somebody
is: it gets a username and a password, and gives back the staff member, or `None`.

There is a trap in it. A real username with a wrong password takes a while to refuse, because a hash is checked. A username
that does not exist has no hash to check, so the obvious code says no at once. We wrote it that way first, and measured
two refused logins:

```text
meera 285 ms
nobody 0 ms
```

Both answers are "no". But whoever holds a stopwatch now knows that there is a `meera`, and no `nobody`. With a list of
common names, an attacker learns who works here, without a single password.

The remedy sounds strange: do the work anyway. `main.py` has a `DUMMY_HASH`, the hash of a password that belongs to nobody.
When the username is unknown, check the typed password against that, throw the result away, and say no. FastAPI's own
tutorial does the same. Measured again:

```text
meera 287 ms
nobody 302 ms
```
:::

:::step{type=task task=hash_passwords title="Your turn: real hashes" file="16-security/main.py" line="19-48"}
At the moment Lostdesk makes RockYou's mistake: `hash_password` gives back the password itself. Repair three functions:

1. `hash_password` gives back a real hash of the password, made with `password_hash`.
2. `verify_password` says whether a typed password fits a stored hash.
3. `authenticate` gives back the staff member when the password is right, and `None` when it is wrong. For an unknown
   username it checks the password against `DUMMY_HASH` all the same, and then gives back `None`, whatever came out.

`STAFF` hashes its passwords with your `hash_password` when the file loads, so they become real hashes too.

Meera's password is `riverside-umbrella-42`, and Arjun's is `airport-keys-77`. (They stand in this lesson so that you can
try them. In a real service no one would ever see them.) Try your functions without a server:

```bash run
cd /workspace/16-security && python3 -c "
from main import authenticate, hash_password
print(hash_password('riverside-umbrella-42'))
print(authenticate('meera', 'riverside-umbrella-42'))
print(authenticate('meera', 'wrong'))
print(authenticate('nobody', 'wrong'))"
```

```text
$argon2id$v=19$m=65536,t=3,p=4$Qck4Ne5cprtIxkbHokctfQ$ki/203p2BB99EShnolqxL3O3cZFLQWFfssw+i480Oyg
{'username': 'meera', 'full_name': 'Meera Joshi', 'desk': 'Riverside', 'role': 'clerk', 'hashed_password': '$argon2id$v=19$m=65536,t=3,p=4$p28/hQHJIfHtdpU6mUMQXg$5clWmS2NLBsWVaDKMmRUpIbAgpE0OAyB9okZrgqtQEk'}
None
None
```

And hold the stopwatch yourself. The two times should be about the same:

```bash run
cd /workspace/16-security && python3 -c "
import time
from main import authenticate
for name in ('meera', 'nobody'):
    start = time.perf_counter()
    authenticate(name, 'wrong')
    print(name, round((time.perf_counter() - start) * 1000), 'ms')"
```

Then press **Check**.

The usual slip: `==` in `verify_password`, as before, but now with a hash on one side. `verify_password` then compares the
typed password with a text that starts with `$argon2id$`, and nobody can sign in any more. And
`hash_password(password) == hashed` does not help either: a new hash gets a new salt, so the two texts are never equal.
:::

:::step{type=concept title="A token is a ticket" file="16-security/main.py" line="51-53"}
Checking a password is slow, and sending it with every request would expose it every time. So Lostdesk checks it
**once** and gives back a **token**: proof that the check happened.

Railways solved the same problem in the 1840s with the Edmondson ticket: a small printed card with a serial number.
The gate does not phone the booking office to ask whether you paid; it trusts the ticket, because only the railway
could print one.

:::photo{src="/lesson-images/fastapi/edmondson-tickets.webp" alt="A dozen small card railway tickets in cream, orange and yellow, laid out in rows; each has station names printed on it and a serial number on both ends" credit="Roberto Fiadone" license="CC BY-SA 3.0" source="https://commons.wikimedia.org/wiki/File:Boletos_Edmondson_Tren_Mitre.jpg"}
Edmondson-type tickets of the Mitre railway in Argentina, each with its serial number.
:::

Lostdesk's tokens are **JWTs** (JSON Web Tokens, a standard since 2015, RFC 7519). `main.py` has a finished function that
prints such a ticket:

```python
def create_access_token(username: str) -> str:
    expires = datetime.now(UTC) + timedelta(minutes=ACCESS_TOKEN_MINUTES)
    return jwt.encode({"sub": username, "exp": expires}, SECRET_KEY, algorithm=ALGORITHM)
```

It takes a small dictionary: `sub`, the "subject", says who the token is about, and `exp` says when it expires, here in 30
minutes. `jwt.encode` turns it into one long text, and signs it with the `SECRET_KEY`, which only the server knows.
:::

:::step{type=predict title="Guess first"}
:::question
Somebody finds Meera's token. They do not have the `SECRET_KEY`. What can they read in it?
:::
- [ ] Nothing: without the key it is only random letters
- [x] Her username, and when the token expires
- [ ] Her username and her password
:::explain
The dictionary in a token is packed, not hidden: anyone can unpack it. The key stops people from **changing** a token, not
from reading it. The next step does it.
:::
:::

:::step{type=example title="Worked example: take a token apart" file="16-security/main.py" line="51-53"}
Make a token for Meera, and read it **without** the key:

```bash run
cd /workspace/16-security && python3 -c "
import jwt
from main import create_access_token
token = create_access_token('meera')
print(token)
print(jwt.get_unverified_header(token))
print(jwt.decode(token, options={'verify_signature': False}))"
```

```text
eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiJtZWVyYSIsImV4cCI6MTc5ODA2NzIxNX0.i_Y6KKajMevkBNq1WX3SYZ66SsyCZn8bnjLy5Ii5e1U
{'alg': 'HS256', 'typ': 'JWT'}
{'sub': 'meera', 'exp': 1798067215}
```

A token has three parts, with a dot between them:

| Part | What it is |
|---|---|
| `eyJhbGciOi...` | the **header**: how the token is signed |
| `eyJzdWIiOi...` | the **payload**: who it is about, and when it expires, in seconds since 1970 |
| `i_Y6KKajMe...` | the **signature**: a code worked out from the first two parts and the `SECRET_KEY` |

The first two parts are only JSON, written with other letters (the method is called base64). So never put a password or a
phone number into a token.

The third part is the lock. Change one letter of the payload, for example `meera` to `arjun`, and the signature no longer
fits. Nobody without the key can make a new one. Chapter 17 checks it on every request.
:::

:::step{type=concept title="The login form" file="16-security/try_form.py" line="9-23"}
How do the username and the password arrive? FastAPI's security tools follow **OAuth2** (RFC 6749, 2012), the standard
behind "Sign in with Google" and many others. Its simplest way, the "password flow", sends them as **form fields** called
`username` and `password`, like the form of chapter 10. FastAPI has a ready dependency that reads them.

`try_form.py` shows it on another door, one with a bell. It opens for names that it knows:

```python
@app.post("/bell")
def ring(form: Annotated[OAuth2PasswordRequestForm, Depends()]):
    """This door knows names only. It does not even look at form.password."""
    if form.username not in VISITORS:
        raise HTTPException(status_code=401, detail="We do not expect you", headers={"WWW-Authenticate": "Bearer"})
    return {"door": "open", "for": form.username}
```

- `Depends()` with empty brackets means: the type in front of it **is** the dependency. FastAPI makes an
  `OAuth2PasswordRequestForm` from the form fields, and you read `form.username` and `form.password`.
- `HTTPException` can carry headers too. A 401 should say how to sign in, and `WWW-Authenticate: Bearer` says "with a
  bearer token". "Bearer" means "whoever carries this is let in", just like a ticket.

The script rings twice, with the `TestClient` of chapter 15:

```bash run
cd /workspace/16-security && python3 try_form.py
```

```text
200 {'door': 'open', 'for': 'divya'} | WWW-Authenticate: None
401 {'detail': 'We do not expect you'} | WWW-Authenticate: Bearer
```

Lostdesk's own login puts the parts of this chapter together. Press Play:

:::diagram{name="fastapi-login-token"}
The password is checked once against its hash; a signed token with an expiry goes back, and travels with every later request.
:::

**An honest word about this flow.** The current security guide for OAuth2 (RFC 9700, January 2025) says that the password
flow **must not be used**. OAuth2 is made for letting an app of somebody else act for you, and with this flow you would type
your password into that other app. It has no place for a second factor either, like a code from your phone. Here, Lostdesk
checks its own passwords in its own login form, and no other company is in between. That is an ordinary login, and it only
borrows the shape of the flow, because FastAPI and its `/docs` page understand it. If apps of other companies should sign
in your users, or if you want a "Sign in with Google" button, use the **authorization code flow with PKCE** instead. There,
the password is typed only at the service that it belongs to. What you learn here stays the same in both: hashes, signed
tokens, and the bearer header.
:::

:::step{type=task task=login_token title="Your turn: POST /token" file="16-security/main.py" line="39-61"}
Add `POST /token`:

- It reads the login form, and asks `authenticate` who that is.
- When the login is right, it gives back a `Token`: in `access_token` a token for this user, made with
  `create_access_token`, and as `token_type` the word `bearer`.
- When the username or the password is wrong, it answers 401 with the header `WWW-Authenticate: Bearer`. The message is
  the same in both cases, so that it does not give away which of the two was wrong.

Now you need the server. If one of an earlier chapter is still running, stop it with **Ctrl + C**. Then start this
chapter's Lostdesk in the first terminal:

```bash run
cd /workspace/16-security && fastapi dev main.py --host 0.0.0.0 --port 8000 --root-path /preview/fastapi-first-api/8000
```

When your route works, try it in the second terminal. `-d` sends form fields, as in chapter 10, and `-i` shows the
headers of the answer too:

```bash run
curl -s localhost:8000/token -d "username=meera&password=riverside-umbrella-42"; echo
curl -s -i localhost:8000/token -d "username=meera&password=wrong"; echo
curl -s localhost:8000/token -d "username=nobody&password=wrong"; echo
```

```text
{"access_token":"eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiJtZWVyYSIsImV4cCI6MTc5ODA2NzIyOX0.dZeIu2I550oLxrxJNFTAQ0sFIVLGEmF7ViwW7Dfw9Uc","token_type":"bearer"}
HTTP/1.1 401 Unauthorized
date: Wed, 23 Dec 2026 22:37:08 GMT
server: uvicorn
www-authenticate: Bearer
content-length: 39
content-type: application/json

{"detail":"Wrong username or password"}
{"detail":"Wrong username or password"}
```

Then press **Check**. It signs in Meera and Arjun, opens the tokens with the `SECRET_KEY`, and tries two wrong logins.

The usual slip: a Pydantic model of your own for the username and the password. Then FastAPI expects JSON, and the form
gets 422. The login of OAuth2 is always a form.
:::

:::step{type=predict title="Quick check (1 of 3)"}
:::question
The same password is hashed twice, and the two texts are different. How can `verify` still check it?
:::
- [ ] It tries many salts, until one of them gives the same text
- [ ] It turns the hash back into the password, and compares the two
- [x] The salt stands in the stored text, and is used again
:::explain
`$argon2id$v=19$m=...$` and then the salt: everything that `verify` needs, except the password, is in the stored text. No
one can turn a hash back, not even Lostdesk.
:::
:::

:::step{type=predict title="Quick check (2 of 3)"}
:::question
Arjun is a supervisor, and Meera is not. She changes `meera` to `arjun` in the payload of her token. What does that give
her?
:::
- [x] A token whose signature does not fit any more
- [ ] A token that works, but only until it expires
- [ ] Nothing: the payload is encrypted, so she cannot find the place
:::explain
The signature is worked out from the payload and the `SECRET_KEY`. She can read and change the payload, but she cannot
make the signature for it. The server refuses the token.
:::
:::

:::step{type=predict title="Quick check (3 of 3)"}
:::question
Why does `authenticate` check a dummy hash for a username that does not exist?
:::
- [ ] To count how often somebody tries unknown names
- [x] So that both kinds of "no" take equally long
- [ ] Because `verify_password` must run at least once per request
:::explain
Without it, a quick "no" would mean "no such user". It is the same thought as in the message "Wrong username or password",
which does not say which of the two was wrong: give nothing away.
:::
:::

:::step{type=deep-dive title="Go deeper: the secret, expiry, and HTTPS"}
**The secret key.** Anyone with `SECRET_KEY` can make tokens for any user. In this chapter it sits in the code so you
can see it; a real service reads it from the environment (chapter 19) and makes it with a command like
`openssl rand -hex 32`. Changing it signs everyone out at once, which is sometimes exactly what you want.

**Expiry.** A stolen token works until its `exp`. Short lives (Lostdesk: 30 minutes) limit the damage; many services
add a longer-lived **refresh token** to get new access tokens without typing the password again.

**HTTPS, always.** Passwords and bearer tokens travel in the request. Without HTTPS, anyone on the same network could
read them. In production, the proxy in front of Lostdesk serves HTTPS.

**Guessing takes many tries.** A slow hash protects stolen hashes. It does not stop somebody from trying a thousand
passwords at `/token`. Real services also count failed logins, and make you wait after a few.
:::

:::step{type=recap title="What you can do now"}
You can now:

- Explain why services store password hashes, and what Argon2's salt and slowness are for.
- Hash and verify passwords with `pwdlib`, and keep an unknown user's login as slow as a known one's.
- Read a JWT's three parts, and explain what its signature does and does not protect.
- Write a login route, `POST /token`, that gives back a bearer token or a 401, and say when this flow is fine.

:::photo{src="/lesson-images/fastapi/fa-16-sketch.webp" alt="Sketchnote: Passwords and tokens. Store a slow, salted hash of each password, never the password. After one check, give back a signed token. Flow: username and password, verify against the hash, sign a token: sub and exp, the app keeps the token, Authorization: Bearer token. Remember: Argon2 adds a random salt to every hash; Unknown users are checked against a dummy hash too; A JWT is signed, not hidden: anyone can read it; Wrong login: 401 with WWW-Authenticate: Bearer." ai="true"}
One page of notes for this chapter.
:::

Next, chapter 17: checking that token on every request, and deciding what each person may do.
:::

:::step{type=story title="Who are you, and may you do that?"}
Meera can now sign in and get a token. But a token is worth nothing until every protected route checks it. And
checking **who** someone is answers only half the question. Meera is a clerk: she logs found items all day. Deleting
an item from the records is a supervisor's decision, Arjun's, because it cannot be undone.

Two separate questions, then, with two separate answers:

| Question | Name | When the answer is no |
|---|---|---|
| Who are you? | **authentication** | `401 Unauthorized`: sign in first |
| May you do this? | **authorisation** | `403 Forbidden`: you are known, and the answer is still no |

(HTTP's names are muddled for historical reasons: "401 Unauthorized" really means "not authenticated".)

:::mission
Make `get_current_user` check the token and find the staff member it names, and let only supervisors delete items. Then write a rule that
asks for more than a role: whose item is it?
:::
:::

:::step{type=try title="Lostdesk takes everyone for Meera" file="17-current-user/main.py" line="56-88"}
Stop the server of the last chapter (**Ctrl + C** in its terminal), and start this chapter's Lostdesk there:

```bash run
cd /workspace/17-current-user && fastapi dev main.py --host 0.0.0.0 --port 8000 --root-path /preview/fastapi-first-api/8000
```

It has your `POST /token` of chapter 16, and a new route, `GET /me`: "who am I?". In the second terminal, ask it without
any token:

```bash run
curl -s -i localhost:8000/me; echo
```

```text
HTTP/1.1 401 Unauthorized
date: Wed, 23 Dec 2026 22:44:40 GMT
server: uvicorn
www-authenticate: Bearer
content-length: 30
content-type: application/json

{"detail":"Not authenticated"}
```

A good start. Now sign in as Arjun. His token is a long text that you need again and again, so put it into a file. The small
piece of Python takes `access_token` out of the answer, and `>` writes it to `/tmp/arjun`. The command prints nothing:

```bash run
curl -s localhost:8000/token -d "username=arjun&password=airport-keys-77" | python3 -c "import json, sys; print(json.load(sys.stdin)['access_token'])" > /tmp/arjun
```

An app sends its token in a header, `Authorization: Bearer <the token>`. `$(cat /tmp/arjun)` puts the text of the file in
that place:

```bash run
curl -s localhost:8000/me -H "Authorization: Bearer $(cat /tmp/arjun)"; echo
curl -s localhost:8000/me -H "Authorization: Bearer nonsense"; echo
```

```text
{"username":"meera","full_name":"Meera Joshi","desk":"Riverside","role":"clerk"}
{"username":"meera","full_name":"Meera Joshi","desk":"Riverside","role":"clerk"}
```

Arjun signed in, and Lostdesk calls him Meera. It even calls `nonsense` Meera. Somebody looks **whether** there is a token,
but nobody reads it yet.

You can do the same with the mouse. Open `/docs` in the Preview: there is now a green **Authorize** button. Type a username
and a password there, and from then on `/docs` sends the token with every request that you try.
:::

:::step{type=concept title="From the header to the user, in two steps" file="17-current-user/main.py" line="56-66"}
Two dependencies stand between the request and the route. The first is ready-made:

```python
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="token")
```

It reads the `Authorization` header and gives back the text after `Bearer `. When there is no such header, it answers 401 by
itself: that was the `Not authenticated` above. More it does not do. (`tokenUrl="token"` only tells `/docs` where people
sign in.)

The second one is yours. `get_current_user` takes that text, and has to find out who it belongs to:

```python
def get_current_user(token: Annotated[str, Depends(oauth2_scheme)]) -> dict:
    return STAFF["meera"]


CurrentUser = Annotated[dict, Depends(get_current_user)]
```

The last line gives the whole thing a short name, as you did with `PageDep` and `DeskDep` in chapter 11. A route that says
`user: CurrentUser` gets the staff member as a dictionary, and it only runs when there is one. `GET /me` is such a route.
:::

:::step{type=example title="Worked example: what jwt.decode says about bad tokens" file="17-current-user/try_token.py" line="7-31"}
In chapter 16 you read a token without checking its signature. Now the signature counts. `jwt.decode` with the key does
three things at once: it checks the signature, it checks that `exp` has not passed, and it gives back the payload as a
dictionary. When anything is wrong, it **raises** an error instead.

`try_token.py` has a key of its own. It makes one good token and four bad ones, and decodes them all:

```python
for what, token in tokens.items():
    try:
        print(f"{what:24}", jwt.decode(token, KEY, algorithms=["HS256"]))
    except InvalidTokenError as error:
        print(f"{what:24}", f"{type(error).__name__}: {error}")
```

```bash run
cd /workspace/17-current-user && python3 try_token.py
```

```text
a good one               {'sub': 'divya', 'exp': 1798067675}
expired 5 minutes ago    ExpiredSignatureError: Signature has expired
payload changed          InvalidSignatureError: Signature verification failed
signed with another key  InvalidSignatureError: Signature verification failed
not a token at all       DecodeError: Invalid header padding
```

- **`algorithms=[...]` is a list**, and it is required. It says which ways of signing you accept, so that a forged token
  cannot choose an easier one.
- The errors have different names, but all of them are kinds of `InvalidTokenError`. So one `except InvalidTokenError`
  catches every one.

A real server does not tell the client which of the four it was. Every bad token gets the same 401. Press Play to see the
whole chain, with the check of the role that comes later in this chapter:

:::diagram{name="fastapi-auth-check"}
Three dependencies in a row: take the token, check it and find the user, check the role; only then the route.
:::
:::

:::step{type=task task=current_user title="Your turn: get_current_user" file="17-current-user/main.py" line="59-63"}
Make `get_current_user` find out who the token belongs to:

- Decode the token with Lostdesk's own key and algorithm; both stand at the top of the file.
- Give back the staff member whose username is in `sub`.
- A token that cannot be decoded gets 401, with the header `WWW-Authenticate: Bearer`.
- So does a good token that names nobody: it has no `sub` at all, or the name in it is not in `STAFF` (a colleague who has
  left may still hold one).

When it works, Arjun is Arjun again, and everything else is refused. (`x` behind the token breaks its signature.)

```bash run
curl -s localhost:8000/me -H "Authorization: Bearer $(cat /tmp/arjun)"; echo
curl -s -w "  %{http_code}\n" localhost:8000/me -H "Authorization: Bearer $(cat /tmp/arjun)x"
curl -s -w "  %{http_code}\n" localhost:8000/me -H "Authorization: Bearer nonsense"
```

```text
{"username":"arjun","full_name":"Arjun Rao","desk":"Airport","role":"supervisor"}
{"detail":"Could not check who you are"}  401
{"detail":"Could not check who you are"}  401
```

There is no `hashed_password` in the answer, because the route's return type, `StaffPublic`, leaves it out: chapter 7's
lesson. Then press **Check**. It tries Arjun's token, and five others: a forged one, an expired one, one for a user who does
not exist, one without a `sub`, and a broken one.

Two usual slips, both tried:

- `algorithms` is missing. Then `jwt.decode` refuses **every** token, and your own `except` hides the reason: even Arjun gets
  401. When a good token is refused, print the error once in the `except`, and look into the server's terminal.
- The 401 is written with `return` instead of `raise`. Then the error object is handed to the route as if it were the
  user, and the client gets 500.
:::

:::step{type=example title="Worked example: two pairs of eyes, and a log that says who" file="17-current-user/try_wallet.py" line="14-25"}
Lostdesk knows now who is asking, and that makes two things possible. A route can look at **what this person has to do with this one
thing**. And chapter 16's complaint, that nobody can say **who** did something, comes to an end.

Here is a rule that every lost property office has. When a wallet comes in, somebody counts the money, and a second person has to confirm
the sum. Nobody may confirm their own count. `try_wallet.py` takes your Lostdesk from `main.py`, and adds one route that keeps this rule.
This is the middle of it:

```python
    if wallet["counted_by"] == user["username"]:
        log.warning("%s was refused: nobody confirms their own count of wallet %s", user["username"], wallet_id)
        raise HTTPException(status_code=403, detail="Somebody else has to count this wallet again")
    wallet["confirmed_by"] = user["username"]
    log.info("%s confirmed wallet %s, %r", user["username"], wallet_id, wallet["title"])
```

- **The rule stands in the route**, because it needs the wallet as well as the user. A rule that needs only the user can be a
  dependency of its own, and guard many routes.
- **403, not 401.** We know who they are, and the answer is still no. Signing in again would not help.
- **The two `log` lines** write down what happened. The values after the text take the places of `%s` and `%r`, one by one.
  (`%r` puts quotes around a text and shows a line break as `\n`. So no title can sneak a line of its own into your log.)

Stop Lostdesk in the first terminal, and start this app there:

```bash run
cd /workspace/17-current-user && fastapi dev try_wallet.py --host 0.0.0.0 --port 8000 --root-path /preview/fastapi-first-api/8000
```

In the second terminal, both of them sign in. Meera has counted the money in wallet 1. She tries to confirm it herself, and then Arjun
does it:

```bash run
curl -s localhost:8000/token -d "username=meera&password=riverside-umbrella-42" | python3 -c "import json, sys; print(json.load(sys.stdin)['access_token'])" > /tmp/meera
curl -s localhost:8000/token -d "username=arjun&password=airport-keys-77" | python3 -c "import json, sys; print(json.load(sys.stdin)['access_token'])" > /tmp/arjun
curl -s -w "  %{http_code}\n" -X POST localhost:8000/wallets/1/confirm -H "Authorization: Bearer $(cat /tmp/meera)"
curl -s -w "  %{http_code}\n" -X POST localhost:8000/wallets/1/confirm -H "Authorization: Bearer $(cat /tmp/arjun)"
```

```text
{"detail":"Somebody else has to count this wallet again"}  403
{"id":1,"title":"brown wallet","rupees":1840,"counted_by":"meera","confirmed_by":"arjun"}  200
```

Now look into the first terminal. Between the server's own lines there are two of yours:

```text
2026-12-25 08:51:17,238 WARNING lostdesk: meera was refused: nobody confirms their own count of wallet 1
2026-12-25 08:51:17,245 INFO lostdesk: arjun confirmed wallet 1, 'brown wallet'
```

Why not simply `print`? Because every line of a log has a time and a **level**, which says how serious it is. So you can keep
the important lines and drop the rest. Two lines at the top of the file set it up:

```python
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("lostdesk")
```

| Write | For |
|---|---|
| `log.debug(...)` | details, while you look for a mistake |
| `log.info(...)` | normal life: who changed what |
| `log.warning(...)` | nothing is broken, but somebody should look: a request was refused |
| `log.error(...)` | something failed. In an `except`, `log.exception(...)` adds the whole traceback |

- **`level=logging.INFO` is the threshold.** This level and everything more serious is written. Forget `basicConfig`, and
  `log.info` shows **nothing**: Python's own threshold is `WARNING`. We took the line out, and only the refusal was left.
- **Never write passwords, tokens or keys into a log.** Logs are copied, searched and read by many people.

You can leave this app running. It is your whole Lostdesk with one route more, and it starts again when you save `main.py`.
:::

:::step{type=predict title="Guess first"}
:::question
A colleague writes a guard for `DELETE /items/{item_id}`, and puts it into the route's decorator, with `dependencies`. For a
clerk, the guard says `return HTTPException(status_code=403)`. Meera is a clerk, and she deletes item 1. What happens?
:::
- [ ] She gets 403, because the guard answers for the route
- [x] She gets 204, and the item is gone
- [ ] She gets 500, because an error is not a user
:::explain
We tried it. `return` only hands a value back, and nobody looks at the value of a guard in `dependencies`. So the route runs,
and deletes the item. Only `raise` stops a request. For a guard this is the difference between a locked door and an open one.
:::
:::

:::step{type=task task=supervisor_only title="Your turn: supervisors only" file="17-current-user/main.py" line="69-96"}
Today everybody can delete an item, even without a token. Change that in two places:

- `require_supervisor` gives back the current user when their role is `supervisor`. Everybody else gets 403.
- `DELETE /items/{item_id}` is guarded by it. The route does not need the user, so put the guard into the decorator, with
  `dependencies`, as in chapter 11.

The app of the last example can go on running, because it serves your `main.py` too. (If you stopped it, start Lostdesk with
the command from the beginning of the chapter.) Then try all three: nobody, Meera, and Arjun. The first two lines sign both of
them in again, because a token lives for only 30 minutes.

```bash run
curl -s localhost:8000/token -d "username=meera&password=riverside-umbrella-42" | python3 -c "import json, sys; print(json.load(sys.stdin)['access_token'])" > /tmp/meera
curl -s localhost:8000/token -d "username=arjun&password=airport-keys-77" | python3 -c "import json, sys; print(json.load(sys.stdin)['access_token'])" > /tmp/arjun
curl -s -w "  %{http_code}\n" -X DELETE localhost:8000/items/1
curl -s -w "  %{http_code}\n" -X DELETE localhost:8000/items/1 -H "Authorization: Bearer $(cat /tmp/meera)"
curl -s -w "  %{http_code}\n" -X DELETE localhost:8000/items/1 -H "Authorization: Bearer $(cat /tmp/arjun)"
```

```text
{"detail":"Not authenticated"}  401
{"detail":"Only a supervisor can do this"}  403
  204
```

Then press **Check**. It also gives a new member of staff the role `trainee`, and looks whether that person is refused.

The usual slip: `if user["role"] == "clerk"` and then 403. It works today, with two roles. But the day somebody adds a third
one, everyone who has it may delete. Ask for the role that **may**, not for the ones that may not.
:::

:::step{type=task task=own_desk title="Your turn: whose umbrella is it?" file="17-current-user/own_desk.py" line="10"}
Two hundred black umbrellas a month, and half of them have a careless title. The staff want to correct the titles. But last week somebody
at the Airport "corrected" an umbrella of Riverside, and its owner never got it back.

So the correction gets a rule. `PATCH /items/{item_id}` takes a new title, `{"title": "black umbrella, wooden handle"}`, and answers with
the whole item:

| Who asks | The answer | The item afterwards |
|---|---|---|
| nobody, or somebody with a bad token | 401 | as it was |
| somebody from the desk where the item lies | 200, and the item | with the new title |
| a supervisor, whatever their desk is | 200, and the item | with the new title |
| everybody else from the staff | 403 | as it was |
| anybody who may, for an item that does not exist | 404 | |

Only the title can change here, whatever else stands in the body. And the rule must still be right tomorrow, when there are new people,
new roles and new desks.

This time you choose the way. The file `own_desk.py` waits for your route. It takes your Lostdesk from `main.py`, and it has given every
item a desk: item 1 lies at Riverside, where Meera works, and item 2 at the Airport.

Stop the app in the first terminal, and start this one:

```bash run
cd /workspace/17-current-user && fastapi dev own_desk.py --host 0.0.0.0 --port 8000 --root-path /preview/fastapi-first-api/8000
```

And in the second terminal, one line for each row of the table (Meera twice, first at her own desk):

```bash run
curl -s localhost:8000/token -d "username=meera&password=riverside-umbrella-42" | python3 -c "import json, sys; print(json.load(sys.stdin)['access_token'])" > /tmp/meera
curl -s localhost:8000/token -d "username=arjun&password=airport-keys-77" | python3 -c "import json, sys; print(json.load(sys.stdin)['access_token'])" > /tmp/arjun
curl -s -w "  %{http_code}\n" -X PATCH --json '{"title": "mine"}' localhost:8000/items/1
curl -s -w "  %{http_code}\n" -X PATCH --json '{"title": "black umbrella, wooden handle"}' localhost:8000/items/1 -H "Authorization: Bearer $(cat /tmp/meera)"
curl -s -w "  %{http_code}\n" -X PATCH --json '{"title": "my new bag"}' localhost:8000/items/2 -H "Authorization: Bearer $(cat /tmp/meera)"
curl -s -w "  %{http_code}\n" -X PATCH --json '{"title": "blue school bag, torn strap"}' localhost:8000/items/2 -H "Authorization: Bearer $(cat /tmp/arjun)"
curl -s -w "  %{http_code}\n" -X PATCH --json '{"title": "a ghost"}' localhost:8000/items/999 -H "Authorization: Bearer $(cat /tmp/arjun)"
```

```text
{"detail":"Not authenticated"}  401
{"id":1,"title":"black umbrella, wooden handle","desk":"Riverside"}  200
{"detail":"This item lies at another desk"}  403
{"id":2,"title":"blue school bag, torn strap","desk":"Airport"}  200
{"detail":"No item with that id"}  404
```

(The words after `detail` are yours.) Press **Check**. It brings new people, one of them with a role that nobody has heard of yet.
:::

:::step{type=example title="Worked example: passengers sign up" file="17-current-user/try_signup.py" line="14-67"}
Meera and Arjun stand in the code, in `STAFF`. That is fine for two people in a lesson. But a third clerk would need a new
version of the program, and thousands of passengers can never be written into a dictionary. So a real service keeps its
accounts in a **table**, and people make their own: they **sign up**.

`try_signup.py` does that with things you know already: the table of chapter 12, one model for each direction as in chapter
13, and the hashes of chapter 16. Two of its models:

```python
class AccountCreate(SQLModel):
    username: str = Field(min_length=3, max_length=30)
    password: str = Field(min_length=15, max_length=128)


class Account(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    username: str = Field(unique=True)
    hashed_password: str
    role: str = "passenger"
```

And the heart of `POST /accounts`:

```python
    account = Account(username=new.username, hashed_password=password_hash.hash(new.password))
    session.add(account)
    try:
        session.commit()
    except IntegrityError:  # the database already has this username
        raise HTTPException(status_code=409, detail="That username is taken")
```

Stop the app in the first terminal, and start this one:

```bash run
cd /workspace/17-current-user && fastapi dev try_signup.py --host 0.0.0.0 --port 8000 --root-path /preview/fastapi-first-api/8000
```

Four requests in the second terminal. Kavya signs up, and she would like to be a supervisor. Somebody else wants the same
name. Rohan likes short passwords. And then Kavya signs in:

```bash run
curl -s -w "  %{http_code}\n" --json '{"username": "kavya", "password": "window-seat-platform-2", "role": "supervisor"}' localhost:8000/accounts
curl -s -w "  %{http_code}\n" --json '{"username": "kavya", "password": "somebody-else-entirely"}' localhost:8000/accounts
curl -s -w "  %{http_code}\n" --json '{"username": "rohan", "password": "umbrella"}' localhost:8000/accounts
curl -s -o /dev/null -w "%{http_code}\n" localhost:8000/token -d "username=kavya&password=window-seat-platform-2"
```

```text
{"id":1,"username":"kavya","role":"passenger"}  201
{"detail":"That username is taken"}  409
{"detail":[{"type":"string_too_short","loc":["body","password"],"msg":"String should have at least 15 characters","input":"umbrella","ctx":{"min_length":15}}]}  422
200
```

- **Nobody chooses their own role.** `AccountCreate` has no `role`, so Kavya's wish was ignored. With one single class for the
  body and the table, anybody could sign up as a supervisor.
- **The database decides who has a name.** `unique=True` allows each username only once. The route does not look first and
  save then, because two people could send the same name in the same moment, and both would find it free. It saves, and
  catches the `IntegrityError` of the one who came second.
- **Long passwords, and no riddles.** NIST, the American standards body, asks for at least 15 characters where a password is
  the only protection, and forbids rules like "one capital letter and one digit" (SP 800-63B-4, from 2025).
- **A 422 repeats what was sent.** Here that is Rohan's password. It goes only to him, but keep such answers out of your log.
:::

:::step{type=predict title="Quick check (1 of 3)"}
:::question
A token expired an hour ago. Which status should a request with it get?
:::
- [x] 401: it no longer proves who is asking
- [ ] 403: the user is known, but the time is over
- [ ] 404: the token cannot be found any more
:::explain
An expired token proves nothing, so the first question, "who are you?", has no answer. 401 also tells the client what to
do: sign in again.
:::
:::

:::step{type=predict title="Quick check (2 of 3)"}
:::question
`require_supervisor` takes `user: CurrentUser` and never touches a token. Who checks the token before it runs?
:::
- [ ] Nobody: each route has to call `get_current_user` first
- [x] `get_current_user`: FastAPI runs it first, because `CurrentUser` asks for it
- [ ] `oauth2_scheme`: it reads the header, checks the signature and looks up the user in `STAFF`
:::explain
A dependency can have dependencies. For one request FastAPI runs `oauth2_scheme`, then `get_current_user`, then
`require_supervisor`. The check of the token is written once, and used everywhere.
:::
:::

:::step{type=predict title="Quick check (3 of 3)"}
:::question
Arjun leaves the company and is removed from `STAFF`. His token is good for another 20 minutes. What does `GET /me` give
him?
:::
- [ ] His details, because the signature fits and the time is not over
- [ ] 403, because he has no role any more
- [x] 401, because the token names nobody
:::explain
That is why `get_current_user` looks the user up after it has decoded the token. A good signature alone is not enough.
:::
:::

:::step{type=deep-dive title="Go deeper: accounts in a table, a debugger, forgotten passwords, and signing out"}
**When the accounts stand in a table.** The rest of chapter 16 stays as it is. `authenticate` only asks the table, where it used to ask the dictionary:

```python
    account = session.exec(select(Account).where(Account.username == username)).first()  # before: STAFF.get(username)
```

Look into the table. The password is not there, only its hash (yours differs, because of the salt):

```bash run
python3 -c "import sqlite3; print(*sqlite3.connect('/workspace/17-current-user/accounts.db').execute('SELECT * FROM account'), sep='\n')"
```

```text
(1, 'kavya', '$argon2id$v=19$m=65536,t=3,p=4$IZcTIgnoKhbWpmBj7+bmIQ$+aSZGkPfshlHcAF7VyM9TuEHjdmMsJ98yBOLqKMJQbs', 'passenger')
```

(Run the four requests again, and the first one gets 409 as well. The account is in the file now, and it stays there.)

**Stop in the middle of a request.** When a log is not enough, write `breakpoint()` on a line of its own in a route, save, and
send a request. The server stops there, and its terminal becomes a **debugger**. We put one into `confirm_count`, right below
`wallet = WALLETS[wallet_id]`, and Meera sent her request. What we typed stands after `(Pdb)`: `p` prints a value, `n` runs the next line, `c` carries on:

```text
> /workspace/17-current-user/try_wallet.py(21)confirm_count()
-> if wallet["counted_by"] == user["username"]:
(Pdb) p wallet
{'id': 1, 'title': 'brown wallet', 'rupees': 1840, 'counted_by': 'meera', 'confirmed_by': None}
(Pdb) p user['username']
'meera'
(Pdb) c
```

While it stands there, the client waits for its answer. So take the line out again before anybody else uses the app.

**Forgotten passwords.** The server cannot look a password up: it has only the hash. So it sends a link by e-mail, with a
token in it that lives for a few minutes and is good for one thing only, like
`{"sub": "kavya", "purpose": "reset", "exp": ...}`. Whoever opens the link can read Kavya's mail, and may choose a new
password. To confirm a new address, a service sends the same kind of link.

**Scopes.** OAuth2 lets a token carry a list of permissions, its **scopes**, like `items:write`. FastAPI's "OAuth2
scopes" page shows `Security(...)` dependencies that demand a scope per route; useful when other companies' apps act
on your users' behalf.

**Signing out with JWTs.** The server keeps no list of tokens, so it cannot simply forget one. Ways out: keep tokens
short-lived; keep a small "denylist" of revoked token ids (a `jti` claim) until they expire; or change the secret to
sign everyone out.

**Disabled accounts.** Add a `disabled` field and refuse those users in `get_current_user`, so suspending someone
takes effect on their very next request.
:::

:::step{type=recap title="What you can do now"}
You can now:

- Read a bearer token with `OAuth2PasswordBearer`, and use the **Authorize** button in `/docs`.
- Write `get_current_user`: decode with `jwt.decode`, catch `InvalidTokenError`, look the user up, or answer 401.
- Tell authentication (401) from authorisation (403), and write a role check as a dependency.
- Write a rule that also asks whose thing it is, and leaves the thing alone when the answer is no.
- Chain dependencies: the scheme, the current user, the role, then the route.
- Write who did what into a log, with a level, and without any secrets.
- Let people sign up: accounts in a table, a hash for the password, a role that nobody can choose, and 409 for a taken name.

:::photo{src="/lesson-images/fastapi/fa-17-sketch.webp" alt="Sketchnote: Protecting routes. Authentication asks who you are; authorisation asks what you may do. Dependencies check both before the route. Flow: take the token from the header, decode: signature and expiry, find the user, check the role, the route runs. Remember: 401: we do not know who you are; 403: we know you, and the answer is no; Catch InvalidTokenError for every bad token; Look the user up after decoding." ai="true"}
One page of notes for this chapter.
:::

Next, chapter 18: `async`, `await`, and work that carries on after the answer has gone.
:::

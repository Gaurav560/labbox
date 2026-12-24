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
Make `get_current_user` check the token and find the staff member it names, then let only supervisors delete items.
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

:::step{type=example title="Worked example: only your own desk"}
Knowing the user makes finer rules possible. This one is not in your project: a clerk may change only the items that were
logged at their own desk.

```python
@app.patch("/items/{item_id}")
def update_item(item_id: int, changes: ItemUpdate, user: CurrentUser):
    item = find(item_id)
    if user["role"] != "supervisor" and item["desk"] != user["desk"]:
        raise HTTPException(status_code=403, detail="That item belongs to another desk")
    ...
```

1. `user: CurrentUser` runs the whole token check. Inside the route, `user` is a known member of staff.
2. The rule needs the item as well as the user, so it stands in the route. A rule that needs only the user can be a
   dependency of its own, and guard many routes.
3. 403, not 401: we know who they are, and the answer is still no. Signing in again would not help.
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

Sign in as Meera too, and then try all three: nobody, Meera, and Arjun.

```bash run
curl -s localhost:8000/token -d "username=meera&password=riverside-umbrella-42" | python3 -c "import json, sys; print(json.load(sys.stdin)['access_token'])" > /tmp/meera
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

:::step{type=deep-dive title="Go deeper: scopes, and signing out"}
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
- Chain dependencies: the scheme, the current user, the role, then the route.

:::photo{src="/lesson-images/fastapi/fa-17-sketch.webp" alt="Sketchnote: Protecting routes. Authentication asks who you are; authorisation asks what you may do. Dependencies check both before the route. Flow: take the token from the header, decode: signature and expiry, find the user, check the role, the route runs. Remember: 401: we do not know who you are; 403: we know you, and the answer is no; Catch InvalidTokenError for every bad token; Look the user up after decoding." ai="true"}
One page of notes for this chapter.
:::

Next, chapter 18: `async`, `await`, and work that carries on after the answer has gone.
:::

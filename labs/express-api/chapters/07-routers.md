:::step{type=story title="One file is getting crowded"}
Open `app.js` from chapter 6 and scroll. Two middleware functions, the home page, the health check, the apiary route,
four hive routes, all in one file of about 77 lines. Hivelog will soon add inspections, harvests, keepers and
reports. At this rate `app.js` reaches a thousand lines. Every change then means scrolling past everything else, and
two people who work on two features keep colliding in the same file.

Real projects split their code by **resource**: one file for everything about hives, one for apiaries, one for
inspections. Express's tool for that is the **router**: a small, separate set of routes that you mount at a path.

:::mission
Move the hive routes into their own router file, mount it in `app.js`, and add `GET /apiaries/:id/hives` to the
apiary router.
:::
:::

:::step{type=concept title="A router is a mini app" file="07-routers/routes/apiaries.js" line="1-23"}
Open `07-routers/routes/apiaries.js`. The apiary routes have already moved out of `app.js` into it:

```js
const express = require("express");
const { apiaries, hives } = require("../data");

const router = express.Router();

router.get("/", (req, res) => {
  res.json(apiaries);
});

router.get("/:id", (req, res) => { /* one apiary, or 404 */ });

module.exports = router;
```

Line by line:

1. `require("../data")`: the file lives in the `routes/` folder, so `..` goes up one level to find `data.js`.
2. `express.Router()` makes a **router**: an object with the same `get`, `post`, `delete` and `use` methods as `app`,
   but it does not listen on a port and does nothing until it is mounted.
3. The paths have **no `/apiaries` in front**: `"/"` and `"/:id"`. The router does not know where it will live.
4. `module.exports = router;` hands it to whoever requires the file.

In `app.js` (line 22) one line mounts it:

```js
app.use("/apiaries", apiariesRouter);
```

See it work. Start this chapter's Hivelog in the first terminal (stop chapter 6's with **Ctrl + C** first):

```bash run
cd /workspace/07-routers && npm run dev
```

and ask for apiary 2 in the second terminal:

```bash run
curl localhost:3000/apiaries/2
```

```text
{"id":2,"name":"Bhilar Orchard","village":"Bhilar"}
```

`app.use` with a path sends every request whose path **starts with** `/apiaries` into the router, with that prefix
taken off. `GET /apiaries/2` reaches the router as `GET /2` and matches `router.get("/:id")`. Inside a router,
`req.baseUrl` holds the part that was taken off (`/apiaries`), and `req.originalUrl` still holds the whole path, which
is why the logger's lines did not change:

```text
GET /apiaries/2 200 4.9ms
```

The two middleware functions moved too, into `middleware/logger.js` and `middleware/requireJson.js`, each exporting
one function. The rule of the folders:

| Folder or file | Holds |
|---|---|
| `app.js` | building the app: middleware in order, then mounting routers |
| `server.js` | starting it on a port |
| `routes/` | one router per resource |
| `middleware/` | middleware functions shared by many routes |
| `data.js` | the data (until chapter 11) |

**Check yourself:** the hives router is mounted with `app.use("/hives", hivesRouter)`. Which path does a route need
inside the router to answer `DELETE /hives/3`? (`router.delete("/:id", ...)`.)
:::

:::step{type=predict title="Guess first"}
:::question
Inside the hives router you write `router.get("/hives/:id", ...)`, and the router is mounted at `/hives`. Which URL
does that route answer?
:::
- [ ] `/hives/3`, because Express drops the repeated part
- [x] `/hives/hives/3`
- [ ] Both, because a router tries its paths with and without the mount path
:::explain
The mount path and the route path add up. The router sees paths with `/hives` already removed, so its own `/hives/:id`
needs a second `/hives`. We tried it:
`GET /hives/3` got Express's `Cannot GET /hives/3` page, and `GET /hives/hives/3` found hive 3.
:::
:::

:::step{type=task task=hives_router title="Your turn: routes/hives.js" file="07-routers/routes/hives.js" line="7-9"}
Move the four hive routes out of `app.js` (lines 26 to 61) into `routes/hives.js`, in place of its three TODO lines, as
routes of the router. **Cut** them, do not copy them: `app.js` keeps none.

What is inside the functions stays exactly as it is. Two things change in every route on the way: whose route it is, and
its path. Look at `routes/apiaries.js` for how both look in a router. The file already requires `apiaries` and `hives`
from `../data` at the top, which the routes need.

When you save, Hivelog has **no** hive routes for a while: `curl localhost:3000/hives` gets Express's own
`Cannot GET /hives` page. That is right at this point. The routes live in a router now, and nobody has mounted it; the
next task does.

You can see your router work all the same. The practice file `try-router.js` mounts it at `/somewhere`, in a small app of
its own, and asks it five questions. Run it in the second terminal:

```bash run
cd /workspace/07-routers && node try-router.js
```

```text
GET /somewhere 200 [{"id":1,"apiaryId":1,"name":"MR-01","species":"Apis cerana","frames":
GET /somewhere/3 200 {"id":3,"apiaryId":1,"name":"MR-03","species":"Apis mellifera","frames
POST /somewhere 201 {"id":8,"apiaryId":1,"name":"MR-04","species":"Apis cerana","frames":0
DELETE /somewhere/8 204
GET /somewhere/8 404 {"error":"hive not found"}
```

Each line is a method, a path, the status and the start of the answer. Before your change all five said
`404 <!DOCTYPE html>`, the first line of Express's own page. A router does not ask where it stands: the same routes that
answer at `/somewhere` here will answer at `/hives` after the next task. You can check this task on its own, and Check does
the same as the practice file, with a test app of its own.

The usual slip: **keeping `/hives` in the paths.** The route then answers at `/somewhere/hives`, all five lines still say
404, and Check says `Inside a router, write the paths without /hives`.

Press **Check**.
:::

:::step{type=concept title="Nested resources"}
Some questions are about a resource **inside** another one: "the hives of apiary 1". The path says so:

```text
GET /apiaries/1/hives
```

Read it from the left: the apiaries, apiary 1, its hives. This route belongs with the apiary routes, because it starts
from one apiary and must answer 404 when that apiary does not exist (no apiary 9 means no hives of apiary 9, which is
different from "apiary 9 has no hives").

It is not the same as `GET /hives?apiaryId=1` from chapter 5: that one is the list of all hives, filtered, and gives
`[]` for an apiary that does not exist. Many APIs offer both: the nested path for "this apiary's page", the filter for
searches across all hives.

In a router, the parameter then stands in the middle of the path. If keepers' notes belonged to hives, the notes of one
hive would be a route of the **hives** router, `router.get("/:id/notes", ...)`, for the address `/hives/3/notes`. Such a
route answers two questions, in this order:

1. Does the parent exist? If not, 404, and stop.
2. Which children belong to it? There may be none, and then the answer is `[]` with a 200.
:::

:::step{type=task task=mount_router title="Your turn: mount the router, and nest a route" file="07-routers/app.js" line="22-25"}
Two changes:

1. In `app.js`, mount the router of `routes/hives.js` at `/hives`, so Hivelog answers every hive route as before. It
   takes two lines, one at the top of the file and one in place of the TODO (lines 24 and 25), and the apiaries router
   shows you both.
2. In `routes/apiaries.js`, in place of the TODO (lines 20 and 21), add `GET /apiaries/:id/hives`: the hives of that
   apiary, or **404** with `{"error":"apiary not found"}` when there is no such apiary. Everything it needs is in the file
   already, and `some` and `filter` are old friends from chapters 4 and 5.

Save both files, and try:

```bash run
curl localhost:3000/apiaries/1/hives
```

```text
[{"id":1,"apiaryId":1,"name":"MR-01","species":"Apis cerana","frames":8,"status":"strong"},{"id":2,"apiaryId":1,"name":"MR-02","species":"Apis cerana","frames":6,"status":"strong"},{"id":3,"apiaryId":1,"name":"MR-03","species":"Apis mellifera","frames":9,"status":"weak"}]
```

```bash run
curl localhost:3000/apiaries/9/hives
```

```text
{"error":"apiary not found"}
```

```bash run
curl localhost:3000/hives/3
```

```text
{"id":3,"apiaryId":1,"name":"MR-03","species":"Apis mellifera","frames":9,"status":"weak"}
```

The log in the first terminal shows the full paths:

```text
GET /apiaries/1/hives 200 8.3ms
GET /apiaries/9/hives 404 4.0ms
GET /hives/3 200 2.6ms
```

The usual slips:

- **Leaving the old routes in `app.js`** as well. Hivelog still works (the first matching route wins), but there are
  now two copies to keep in step, and Check says `app.js still has its own /hives routes`.
- **Forgetting the `require` line**: Node stops at start-up with `ReferenceError: hivesRouter is not defined`, and curl
  says `Failed to connect`. The first terminal shows the error and waits for you to save a repaired file.

Press **Check**.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why does the router file write its paths without `/hives`?
:::
- [ ] Because a route in a router may have only one segment
- [ ] Because the data file already says which records it holds
- [x] Because `app.js` decides where the router is mounted
:::explain
A router does not know where it lives. Its routes answer at `/hives` and at `/v2/hives` alike, so moving the whole API to
`/v2` later is a change in `app.js`. One line of ours still names the old address: the `Location` of a new hive.
Written as `${req.baseUrl}/${hive.id}`, it moves along.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
`app.use("/apiaries", apiariesRouter)` and a request `GET /apiaries/2/hives`. What does the router see as the path?
:::
- [x] `/2/hives`, with `req.baseUrl` set to `/apiaries`
- [ ] `/apiaries/2/hives`, the whole path as the client sent it
- [ ] `/hives`, because the 2 has already moved to `req.params`
:::explain
The mount path is taken off on the way in and kept in `req.baseUrl`. `req.originalUrl` keeps the whole path for
logging.
:::
:::

:::step{type=deep-dive title="Go deeper: router middleware, parameters across routers, and ES modules"}
**Middleware for one router.** `router.use(fn)` runs `fn` for all routes of that router, and for no other. Chapter 15
needs something finer, a sign-in check only on the routes that change data. There the check stands on each of those
routes, `router.post("/", requireAuth, ...)`, while the reading routes stay open.

**Parameters from the mount path.** If the hives router were mounted at `/apiaries/:apiaryId/hives`, its routes would
not see `:apiaryId` by default. `express.Router({ mergeParams: true })` passes the parent's parameters down.

**Files by feature.** Some teams group by feature instead of by kind (`hives/routes.js`, `hives/data.js`,
`hives/tests.js` in one folder). Both work; what matters is that one change lives in one place.

**ES modules.** With `"type": "module"` in `package.json`, the same router file would `import express from "express"`
and `export default router`. Express works the same either way.
:::

:::step{type=recap}
You can now:

- make a router with `express.Router()`, add routes to it, and export it from its own file;
- mount a router with `app.use(path, router)`, and write its routes without the mount path;
- design nested resource paths such as `/apiaries/:id/hives`, and tell them from query filters;
- split a project into `app.js`, `server.js`, `routes/` and `middleware/`.

Next, chapter 8: validating input, so Hivelog never trusts what a client sends.
:::

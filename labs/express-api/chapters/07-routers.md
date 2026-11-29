:::step{type=story title="One file is getting crowded"}
Open `app.js` from chapter 6 and scroll. Two middleware functions, the home page, the health check, two apiary
routes, four hive routes, all in one file of 77 lines. Hivelog will soon add inspections, harvests, keepers and
reports. At this rate `app.js` reaches a thousand lines, and every change means scrolling past everything else, and
two keepers' features edited by two people collide in the same file.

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

In `app.js` (line 22 of the starter) one line mounts it:

```js
app.use("/apiaries", apiariesRouter);
```

`app.use` with a path sends every request whose path **starts with** `/apiaries` into the router, with that prefix
taken off. `GET /apiaries/2` reaches the router as `GET /2` and matches `router.get("/:id")`. Inside a router,
`req.baseUrl` holds the part that was taken off (`/apiaries`), and `req.originalUrl` still holds the whole path, which
is why the logger's lines did not change:

```text
GET /apiaries/2 200 4.3ms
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
- [ ] `/hives/3`
- [x] `/hives/hives/3`: the mount path and the route path add up
- [ ] Both
:::explain
The router sees paths with `/hives` already removed, so its own `/hives/:id` needs a second `/hives`. We tried it:
`GET /hives/3` got Express's `Cannot GET /hives/3` page, and `GET /hives/hives/3` found hive 3.
:::
:::

:::step{type=task task=hives_router title="Your turn: routes/hives.js" file="07-routers/routes/hives.js" line="7-9"}
Move the four hive routes out of `app.js` into `routes/hives.js`, as routes of the router.

Step by step:

1. In `app.js`, select the four hive routes (from `app.get("/hives", ...)` on line 26 to the end of
   `app.delete("/hives/:id", ...)`) and **cut** them.
2. In `routes/hives.js`, delete the TODO lines (7 to 9) and paste them there.
3. Change `app.` to `router.` in all four.
4. Remove `/hives` from their paths: `"/hives"` becomes `"/"`, and `"/hives/:id"` becomes `"/:id"`.
5. The file already requires `apiaries` and `hives` from `../data` at the top, which the routes need.

Check this task on its own: Check mounts your router at a different path in a test app and calls it there, so it
proves the router works wherever it is mounted.

The usual slip: **keeping `/hives` in the paths.** Check mounts the router at `/somewhere` and says
`Inside a router, write the paths without /hives`.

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
:::

:::step{type=task task=mount_router title="Your turn: mount the router, and nest a route" file="07-routers/app.js" line="22-25"}
Two changes:

1. In `app.js`, mount the hives router at `/hives`, so Hivelog answers every hive route as before. `app.js` must keep
   no hive routes of its own.
2. In `routes/apiaries.js`, add `GET /apiaries/:id/hives`: the hives of that apiary, or **404** with
   `{"error":"apiary not found"}`.

Step by step:

1. In `app.js`, below the `apiariesRouter` line at the top, add `const hivesRouter = require("./routes/hives");`.
2. Replace the TODO lines (24 and 25) with `app.use("/hives", hivesRouter);`.
3. In `routes/apiaries.js`, replace the TODO (lines 20 and 21) with `router.get("/:id/hives", (req, res) => { ... });`:
   turn `req.params.id` into a number, answer 404 when `apiaries.some(...)` finds no apiary with it, and otherwise
   `res.json(hives.filter((h) => h.apiaryId === id));`.
4. Restart (or let `npm run dev` restart) and try:

```text
$ curl localhost:3000/apiaries/1/hives
[{"id":1,"apiaryId":1,"name":"MR-01",...},{"id":2,"apiaryId":1,"name":"MR-02",...},{"id":3,"apiaryId":1,"name":"MR-03",...}]
$ curl localhost:3000/apiaries/9/hives
{"error":"apiary not found"}
$ curl localhost:3000/hives/3
{"id":3,"apiaryId":1,"name":"MR-03","species":"Apis mellifera","frames":9,"status":"weak"}
```

(Shortened with "...".) The log shows the full paths:

```text
GET /apiaries/1/hives 200 1.1ms
GET /apiaries/9/hives 404 0.9ms
GET /hives/3 200 0.6ms
```

The usual slips:

- **Leaving the old routes in `app.js`** as well. Hivelog still works (the first matching route wins), but there are
  now two copies to keep in step, and Check says `app.js still has its own /hives routes`.
- **Forgetting the `require` line**: Node stops at start-up with `ReferenceError: hivesRouter is not defined`.

Press **Check**.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why does the router file write its paths without `/hives`?
:::
- [ ] Routers cannot handle long paths
- [x] The mount path is added in `app.js`, so the router can be mounted anywhere (`/hives`, `/v2/hives`) without changes
- [ ] To save typing
:::explain
A router does not know or care where it lives. Moving the whole API to `/v2` later is one change in `app.js`.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
`app.use("/apiaries", apiariesRouter)` and a request `GET /apiaries/2/hives`. What does the router see as the path?
:::
- [ ] `/apiaries/2/hives`
- [x] `/2/hives`, with `req.baseUrl` set to `/apiaries`
- [ ] `/hives`
:::explain
The mount path is taken off on the way in and kept in `req.baseUrl`. `req.originalUrl` keeps the whole path for
logging.
:::
:::

:::step{type=deep-dive title="Go deeper: router middleware, parameters across routers, and ES modules"}
**Middleware for one router.** `router.use(fn)` runs `fn` only for that router's routes. Chapter 15 protects the
changing routes of a router with a sign-in check this way, while the reading routes stay open.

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

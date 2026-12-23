:::step{type=story title="Who looked at hive MR-03 last week?"}
High in the hills above Mahabaleshwar, in the Satara district of Maharashtra, almost every family in the village of
Manghar keeps bees. On 16 May 2022 the state's Khadi and Village Industries Board named it India's first "honey
village". Every week a beekeeper opens each hive, lifts out the wooden frames the bees build their comb on, and writes
down what they saw: how many frames are full of bees, whether the queen is there, whether the colony is strong or weak.

Those notes usually live in paper notebooks. Then the questions start: "Which hives at the ridge were weak last
month?" "How much honey did the cooperative take this season?" "Is anyone checking the hive that lost its queen?"
Nobody can answer them without collecting every notebook.

Hives have always been numbered and looked after one by one. These log hives in Himachal Pradesh are hollow tree
trunks set into the wall of a house, each with its own small entrance hole and a number painted on it in orange.

:::photo{src="/lesson-images/express/log-hives.webp" alt="Three hollow log beehives set into the mud wall of a house under wooden beams, each with a small entrance hole, two tied with red straps and one marked with an orange number" credit="Rajani Gairshail" license="CC BY-SA 4.0" source="https://commons.wikimedia.org/wiki/File%3ABeekeeping_in_Himachal_Pradesh%2C2.jpg"}
Traditional log hives in a house wall in Himachal Pradesh, one marked with a painted number.
:::

In this course you build the program that replaces the notebooks: **Hivelog**, the hive records API of a beekeepers'
cooperative near Mahabaleshwar. By the last chapter it keeps every apiary, hive, inspection and harvest in a Postgres
database, lets keepers sign in, checks every input, refuses floods of requests, has its own tests and shuts down
cleanly. Today it answers its very first questions.

:::mission
Start Hivelog, then add two routes: one that says whether Hivelog is alive, and one that lists every apiary.
:::
:::

:::step{type=concept title="What an API is"}
When you ask a bank for your balance, you do not walk into the vault and count the money. You ask at the counter, in
a set way, and get an answer in a set way. An **API** (Application Programming Interface) is that counter, for
programs.

A program sends a **request** to an address, like `http://localhost:3000/apiaries`, and gets back a **response** it
can read without guessing. For web APIs the response is almost always **JSON** (JavaScript Object Notation), the text
format you met in JavaScript from zero: objects in curly braces, arrays in square brackets, keys in double quotes.

```json
{"id": 1, "name": "Manghar Ridge", "village": "Manghar"}
```

Five words carry this whole course. Learn them now:

| Word | Means | In Hivelog |
|---|---|---|
| **server** | the program that waits for requests and answers them | Hivelog, listening on port 3000 |
| **client** | whoever sends the request | the Preview tab, `curl` in the terminal, a keeper's phone app |
| **route** (or endpoint) | one address the API answers, with one method | `GET /apiaries` |
| **request** | what the client sends: a method (like GET), a path, sometimes data | `GET /health` |
| **response** | what the server sends back: a status code, headers and a body | `200`, then `{"status":"ok","hives":7}` |

A **port** is a numbered door on a machine: one machine can run many servers, each listening at its own port. Hivelog
uses 3000, a common choice for Node programs while you work on them.

**Check yourself:** when a keeper's phone asks Hivelog for the list of apiaries, which one is the client? (The phone.
Hivelog is the server.)
:::

:::step{type=history title="The story of Node and Express"}
:::before{title="JavaScript stuck in the browser"}
For its first fourteen years, from 1995, JavaScript ran almost only inside web browsers. Servers were written in
other languages, such as PHP, Java, Ruby or Python, and a web developer had to know two languages: one for the page,
one for the server. Most servers also handled each visitor with a waiting thread, which used a lot of memory when
thousands of people were connected at once.
:::

In **2009** Ryan Dahl took Chrome's fast JavaScript engine, V8, out of the browser and built **Node.js** around it: a
program that runs JavaScript on a server, and that waits for many network connections at once without a thread for
each. He showed it at the JSConf EU conference in Berlin that November.

Ryan Dahl, who created Node.js, the program that runs every line of Hivelog.

:::photo{src="/lesson-images/express/ryan-dahl.webp" alt="Ryan Dahl, a young man with glasses and a beard in a dark T-shirt, speaking at a lectern" credit="David Calhoun (cropped)" license="CC BY 2.0" source="https://commons.wikimedia.org/wiki/File%3ARyan_Dahl.jpg"}
Ryan Dahl at YUIConf, 2010.
:::

Node alone can answer requests (you will do it by hand in chapter 2), but every program had to read paths, choose
code for each address and set headers itself. **TJ Holowaychuk**, a developer in Canada, wrote **Express** to do
that part: a small framework, inspired by Ruby's Sinatra, where one line connects a path to a function. Its own
changelog dates **Express 1.0.0** to 16 November 2010.

:::solved
**One line per route.** `app.get("/apiaries", ...)` replaced pages of request handling, and Express became the
default way to build a web server in Node. Many later frameworks either build on it or copy its style.
:::

Express changed hands as it grew: the company StrongLoop took it over in 2014, IBM bought StrongLoop in 2015, and in
2016 Express moved to the Node.js Foundation, now part of the **OpenJS Foundation**, where volunteers maintain it.
Express 4 (April 2014) then stayed the current version for ten years, until **Express 5.0.0** arrived on
10 September 2024. This course uses **Express 5.3.0**, published on 9 October 2026.

:::timeline
- **2009** Ryan Dahl presents Node.js at JSConf EU in Berlin.
- **2010** Express 1.0.0 (16 November), by TJ Holowaychuk.
- **2014** Express 4.0 (April); StrongLoop takes over Express.
- **2016** Express joins the Node.js Foundation (today the OpenJS Foundation).
- **2024** Express 5.0.0 (10 September), after ten years of Express 4.
- **2026** Express 5.3.0 (9 October), the version in this lab.
:::

:::usedby{title="Used for"}
- Web APIs for phone apps and websites
- Back ends of small businesses and startups
- Internal tools and dashboards
- The server part of full JavaScript stacks
:::

:::funfact
npm counts every download. In the week from 22 to 28 November 2026, Express was downloaded 194,683,576 times: about
320 times a second, day and night. Much of that is automatic (build servers installing it again and again), but it
shows how much of the web runs on it.
:::
:::

:::step{type=try title="Start Hivelog" file="01-welcome/server.js" line="1-9"}
Open `01-welcome/server.js`, then start Hivelog. The button **▶ Run in terminal** types the command into the terminal
for you, and you press **Enter**:

```bash run
cd /workspace/01-welcome && node server.js
```

```text
Hivelog listening on http://localhost:3000
```

`cd` goes to this chapter's folder (every chapter has its own), and `&&` runs the second command when the first one
worked. The terminal now stays busy: the server is waiting for requests, and it keeps waiting until you stop it with
**Ctrl + C**. Open the **Preview** tab, next to the terminal. It sends `GET /` to Hivelog and shows the answer:

```text
Hivelog is running. Try /health and /apiaries
```

Now read `server.js` line by line:

- `const app = require("./app");` loads `app.js` from the same folder and takes what it exports: the Express app.
- `const PORT = process.env.PORT || 3000;` reads the **environment variable** `PORT` if one is set (chapter 18), and
  otherwise uses 3000. `||` means "or, if that is empty".
- `app.listen(PORT, (error) => { ... })` opens the port and starts waiting. The function runs once, when listening
  has started or has failed.
- `if (error) throw error;` stops the program with the error if listening failed. Express 5 hands the error to this
  function instead of crashing by itself, so without this line a failed start would print "listening" and then quietly
  exit. (You will see the error in a moment.)

Why two files? `app.js` builds the app; `server.js` starts it. Keeping them apart means the checks, and your own
tests in chapter 17, can load the app without starting the server on port 3000.
:::

:::step{type=concept title="A route is a method, a path and a function" file="01-welcome/app.js" line="1-16"}
Here is `app.js`, which builds Hivelog:

```js
const express = require("express");
const { apiaries, hives } = require("./data");

const app = express();

app.get("/", (req, res) => {
  res.send("Hivelog is running. Try /health and /apiaries");
});

module.exports = app;
```

Line by line:

1. `require("express")` loads the Express library (already installed in this lab; chapter 3 explains packages).
   It gives back a function.
2. `require("./data")` loads `data.js`, the apiaries and hives Hivelog knows about for now. `{ apiaries, hives }`
   takes those two names out of what `data.js` exports.
3. `const app = express();` calls that function and makes one **app**: the object you add routes to.
4. `app.get("/", handler)` adds a **route**: when a request arrives with the method **GET** at the path **/**, call
   the **handler** function. GET is the method for reading; chapter 2 meets the others.
5. The handler receives two objects: `req`, the request (everything the client sent), and `res`, the response
   (everything you will send back). `res.send(text)` sends text and ends the response.
6. `module.exports = app;` lets `server.js` (and the checks) use this app.

For JSON, use `res.json(value)`: it turns any object or array into JSON text and sets the response's
**Content-Type** header to `application/json`, so the client knows how to read it. Here is a route that Hivelog does not
have, as an example. It says who Hivelog works for:

```js
app.get("/about", (req, res) => {
  res.json({ name: "Hivelog", keepers: 40 });
});
```

We added it for a moment and asked for `/about`. The object arrived as text, with its keys in double quotes:

```text
{"name":"Hivelog","keepers":40}
```

Here is the bee behind most of Hivelog's records: *Apis cerana*, the Indian hive bee, the species kept in most of the
cooperative's boxes (the others hold *Apis mellifera*, the European honey bee, brought to India in the 1960s).

:::photo{src="/lesson-images/express/apis-cerana.webp" alt="A small brown and yellow striped honey bee standing on a white flower with a yellow centre, against a blurred red background" credit="Devilal" license="CC0" source="https://commons.wikimedia.org/wiki/File%3AIndian_honey_bee_%28Apis_cerana_indica%29_IMG_9353.jpg"}
An Indian honey bee (*Apis cerana indica*) in Kerala.
:::

Open `data.js` to see the records: three **apiaries** (places where a keeper keeps several hives: Manghar Ridge,
Bhilar Orchard and Tapola Lakeside) and seven **hives**, each with an `id`, the `apiaryId` of the apiary it stands
in, a `name` painted on the box, its `species`, how many `frames` of comb are covered in bees, and a `status`. The status
is the keeper's own judgement at the last visit, not a sum: MR-03 has nine frames of bees and is still `weak`.
:::

:::step{type=predict title="Guess first"}
:::question
Hivelog has no route for `/health` yet. What does `GET /health` answer?
:::
- [ ] Nothing at all: no function answers, so the client waits until it gives up
- [ ] Status 500 with a short HTML page saying that the server has crashed
- [x] Status 404 with a short HTML page saying `Cannot GET /health`
:::explain
When no route matches, Express answers by itself with **404 Not Found** and a small HTML page. The server keeps
running. The next step shows the real answer.
:::
:::

:::step{type=try title="Look at a whole response with curl"}
The Preview tab shows only the body of a response. To see everything, use **curl**, a command-line client. Leave Hivelog
running in the first terminal, open a **second terminal** (the **+** button next to the terminal's tab), and ask for the
missing route there. `-i` means "include the status line and the headers":

```bash run
curl -i localhost:3000/health
```

```text
HTTP/1.1 404 Not Found
X-Powered-By: Express
Content-Security-Policy: default-src 'none'
X-Content-Type-Options: nosniff
Content-Type: text/html; charset=utf-8
Content-Length: 145
Date: Wed, 23 Dec 2026 20:33:17 GMT
Connection: keep-alive
Keep-Alive: timeout=5

<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Error</title>
</head>
<body>
<pre>Cannot GET /health</pre>
</body>
</html>
```

Read it top to bottom:

1. **The status line**: `HTTP/1.1 404 Not Found`. The **status code** 404 is the short answer: "there is nothing
   at this address".
2. **The headers**, one per line: facts about the response. `Content-Type: text/html` says the body is an HTML page;
   `Content-Length: 145` is its size in bytes; `X-Powered-By: Express` announces the framework (chapter 16 removes
   it, because it helps attackers).
3. **An empty line**, then **the body**: the HTML page with `Cannot GET /health`.

The date line will show your own time. Everything else will match.

This is how you work through the whole course: Hivelog runs in the first terminal, and your questions to it go in the
second.
:::

:::step{type=task task=first_run title="Your turn: GET /health" file="01-welcome/app.js" line="11-12"}
Monitoring tools and load balancers ask every server "are you alive?" many times a minute. Give Hivelog its answer:
a route for `GET /health` that responds with JSON.

```json
{"status":"ok","hives":7}
```

What the answer must hold:

- `status` is always the text `ok`;
- `hives` is how many hives Hivelog knows. Count the `hives` array with its `length` instead of typing 7: the number has
  to stay right on the day a hive is added.

Write the route in `app.js`, below the `/` route, in place of the two TODO lines. It has the same shape as the `/about`
example in the step **A route is a method, a path and a function**.

Node does not notice changed files by itself. When you have saved the file, go to the first terminal, stop Hivelog with
**Ctrl + C** and start it again:

```bash run
cd /workspace/01-welcome && node server.js
```

Then ask, in the second terminal:

```bash run
curl -i localhost:3000/health
```

```text
HTTP/1.1 200 OK
X-Powered-By: Express
Content-Type: application/json; charset=utf-8
Content-Length: 25
...
{"status":"ok","hives":7}
```

The usual slips:

- **Forgetting to restart.** The old program is still running, so you still get 404. Restart after every change (the
  deep dive below shows how to make Node restart by itself).
- **`hives: hives`** sends the whole array instead of a count, and Check says `hives should be the number of hives`.
- **Starting a second Hivelog** in another terminal while the first is still running. The port is taken, and the
  second one stops with the error your `if (error) throw error;` line reports:

```text
Error: listen EADDRINUSE: address already in use :::3000
```

`EADDRINUSE` means "address in use". The odd `:::3000` is the address and the port together: `::` is the short way to
write "every address of this machine", and `:3000` is the port. Stop the other Hivelog with Ctrl + C in its terminal.

Press **Check**.
:::

:::step{type=task task=hello_route title="Your turn: GET /apiaries" file="01-welcome/app.js" line="14"}
The keepers' phone app needs the list of apiaries to show on its first screen. Add a route for `GET /apiaries` that
responds with the whole `apiaries` array, as JSON.

It is one more `GET` route like the two you have, in place of the TODO line. This time you do not build an object:
`apiaries` is already loaded at the top of `app.js`, and `res.json` takes an array as it is.

Restart Hivelog in the first terminal (Ctrl + C, then the up arrow brings the start command back), and ask in the second:

```bash run
curl localhost:3000/apiaries
```

```text
[{"id":1,"name":"Manghar Ridge","village":"Manghar"},{"id":2,"name":"Bhilar Orchard","village":"Bhilar"},{"id":3,"name":"Tapola Lakeside","village":"Tapola"}]
```

That is one line of JSON text: an array of three objects. The Preview tab shows the same if you add `/apiaries` to
its address. `res.json` turned the JavaScript array into that text for you (with `JSON.stringify`, which you met in
JavaScript from zero).

The usual slip: **a different path**, such as `/apiary`. The path in the route is the address clients must ask for, and
Check says `GET /apiaries should answer 200, but it answered 404`. Two differences do not matter: Express ignores capital
letters and one slash at the end, so `/Apiaries` and `/apiaries/` reach the same route. (An app can ask for exact
matches with the settings `case sensitive routing` and `strict routing`.)

Press **Check**.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
What is the difference between `res.send("hello")` and `res.json({ greeting: "hello" })`?
:::
- [x] `res.json` sends JSON text marked `application/json`; `res.send` sends this text marked as HTML
- [ ] `res.json` sends the object itself, not text; `res.send` turns every value into text before it sends it
- [ ] `res.send` finishes the response; after `res.json` you still have to call `res.end()` yourself
:::explain
Both send text, and both finish the response. The difference is the Content-Type header, which tells the client how to
read the body. A phone app expects `application/json` from an API, so APIs answer with `res.json`.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why does Hivelog have both `app.js` and `server.js`?
:::
- [ ] Express looks for the routes in a file named `app.js` and for the port in `server.js`
- [x] Tests can load the app from `app.js` without starting the server on port 3000
- [ ] `app.js` is for your own machine, and `server.js` is what runs in production
:::explain
Building the app and starting it are separate jobs, and the file names are only a habit: Express asks for neither. The
checks of this chapter load `app.js` directly and send requests to it, and never run `server.js`.
:::
:::

:::step{type=deep-dive title="Go deeper: restarting by itself, and what a framework adds"}
**Restart on save.** `node --watch server.js` (stable since Node 22) restarts Hivelog every time you save
a file it uses. When a typing mistake stops the program, it prints the error, then `Failed running 'server.js'. Waiting
for file changes before restarting...`, and tries again as soon as you save your fix. (After a program that ends without
an error, the line begins with `Completed running`.) From chapter 3 on you use it all the time.

**What Express adds to Node.** Node's own `node:http` module (chapter 2) hands you every request and leaves the rest
to you: reading the path, choosing the code, setting headers, turning objects into JSON. Express adds routing
(`app.get` and friends), helpers on `req` and `res` (`res.json`, `res.status`), **middleware** (code that runs for
every request, chapter 6) and error handling (chapter 9). It stays small on purpose: no database layer, no folder
rules. You choose the rest, and this course shows good choices.

**Why the 404 page has extra headers.** `Content-Security-Policy: default-src 'none'` and
`X-Content-Type-Options: nosniff` tell a browser not to run anything inside the error page. Express adds them to its
own error pages for safety; chapter 16 adds safety headers to every response.
:::

:::step{type=recap}
You can now:

- explain what an API is, with the words server, client, route, request, response and port;
- tell the story of Node.js (Ryan Dahl, 2009) and Express (TJ Holowaychuk, 2010, Express 5 in 2024);
- start an Express app with `node server.js`, stop it with Ctrl + C, and read a whole response with `curl -i`;
- add a route with `app.get(path, (req, res) => ...)`, and answer with `res.send` or `res.json`.

Next, chapter 2: how the web works underneath, with a server written by hand in plain Node.
:::

:::step{type=story title="What does a request look like, really?"}
In chapter 1, one line of Express answered `GET /health`. It felt like magic: you never saw what travelled between
curl and Hivelog. Magic is fine until something goes wrong. When a keeper's phone app says "error 405" or "the server
did not answer", you need to know what a request and a response really are, letter by letter.

So this chapter puts Express aside for an hour. You will write a small Hivelog with nothing but Node's own `http`
module, and do by hand everything Express does for you: read the method and the path, choose the code, write the
status code and the headers, turn the data into JSON text, and end the response. After this, nothing Express does
will be mysterious.

:::mission
Answer `GET /hives` by hand with Node's `http` module, and give every other request an honest status code: 405 for a
wrong method, 404 for a wrong path.
:::
:::

:::step{type=concept title="HTTP: a conversation in plain text"}
The web's language is **HTTP** (HyperText Transfer Protocol). A **protocol** is an agreed set of rules for a
conversation, like the order of words in a telegram. HTTP's conversation is always the same: the client sends one
**request**, the server sends back one **response**. Both are plain text with the same three parts:

| Part | In a request | In a response |
|---|---|---|
| **First line** | the method, the path and the version: `GET /hives HTTP/1.1` | the version, the status code and its phrase: `HTTP/1.1 200 OK` |
| **Headers** | one fact per line: `Host: localhost:3000`, `Accept: */*` | one fact per line: `Content-Type: application/json` |
| **Body** (after an empty line) | data sent to the server, for example a new hive (often empty) | the answer itself: JSON, HTML, a picture |

The **method** says what the client wants to do with the path. Five methods do almost all the work:

| Method | Means | In Hivelog |
|---|---|---|
| `GET` | read, change nothing | `GET /hives`: the list of hives |
| `POST` | create something new | `POST /hives`: add a hive (chapter 4) |
| `PUT` | replace something whole | `PUT /hives/3`: replace hive 3 (chapter 10) |
| `PATCH` | change part of something | `PATCH /hives/3`: change only its status |
| `DELETE` | remove something | `DELETE /hives/3` (chapter 5) |

The **status code** is the response's short answer, a three-digit number. The first digit tells you the kind:

| Starts with | Kind | Common ones |
|---|---|---|
| **2** | success | `200 OK`, `201 Created`, `204 No Content` |
| **3** | look elsewhere | `304 Not Modified` (chapter 19) |
| **4** | the client made a mistake | `400 Bad Request`, `401 Unauthorized`, `404 Not Found`, `405 Method Not Allowed` |
| **5** | the server failed | `500 Internal Server Error`, `503 Service Unavailable` |

The split between 4 and 5 matters: a 4xx says "change your request", a 5xx says "it is our fault, try later".

**Check yourself:** a keeper's app asks for `/hivez` by mistake. Is the right answer a 4xx or a 5xx? (A 4xx, 404:
the request was wrong, not the server.)
:::

:::step{type=history title="Who wrote the rules?"}
:::before{title="Documents that could not link"}
In 1989 the physicists at CERN, the European laboratory for particle physics near Geneva, kept their documents on many
different computers, each with its own programs and formats. Finding a colleague's paper meant knowing which machine
held it and how to log in there.
:::

**Tim Berners-Lee**, a British scientist at CERN, proposed a "web" of linked documents in March 1989. By the end of
1990 he had written the first web browser, the first web server, and the first version of HTTP. It ran on a NeXT
computer in his office.

The first web server in the world: Tim Berners-Lee's NeXT computer at CERN. The handwritten label on the box warns
"This machine is a server. DO NOT POWER IT DOWN!!", because turning it off would have switched off the whole web.

:::photo{src="/lesson-images/express/first-web-server.webp" alt="A black NeXT computer cube with a monitor and keyboard in a museum case, a handwritten red label on the cube, an open book beside it" credit="User:Coolcaesar at en.wikipedia" license="CC BY-SA 3.0" source="https://commons.wikimedia.org/wiki/File%3AFirst_Web_Server.jpg"}
The NeXT workstation used as the first web server, on display at CERN in 2005.
:::

The first HTTP (later called **HTTP/0.9**, 1991) had one method, GET, and no headers or status codes at all. As the
web grew, the rules were written down in public documents called RFCs ("Request for Comments"):

:::timeline
- **1991** HTTP/0.9: only GET, the answer is the page and nothing else.
- **1996** HTTP/1.0 (RFC 1945): headers, status codes, POST.
- **1997** HTTP/1.1 (RFC 2068, revised as RFC 2616 in 1999): the `Host` header, connections kept open for many requests.
- **2015** HTTP/2: the same methods and codes, sent in a faster binary form.
- **2022** RFC 9110 writes down HTTP's meaning once for every version; HTTP/3 (RFC 9114) runs over QUIC.
:::

:::solved
**One shared language.** Any client can talk to any server, in any programming language, because both follow the
same public rules. A status code 404 means the same thing to curl, to Chrome and to a keeper's phone.
:::

HTTP/2 and HTTP/3 changed how the bytes travel, not what they mean: methods, paths, headers, status codes and bodies
are the same in all of them. Everything you learn here holds for all three.
:::

:::step{type=try title="Watch the conversation with curl -v" file="02-how-the-web-works/raw-server.js" line="1-27"}
Start the hand-written Hivelog:

```bash run
cd /workspace/02-how-the-web-works && node raw-server.js
```

```text
Hand-written Hivelog on http://localhost:3000
```

In a second terminal, ask for `/` with `-v` ("verbose"), which shows both sides of the conversation. Lines starting
with `>` are what curl **sent**; lines starting with `<` are what the server **answered**; lines with `*` are curl
talking to you:

```text
$ curl -v localhost:3000/
* Host localhost:3000 was resolved.
* IPv6: ::1
* IPv4: 127.0.0.1
*   Trying [::1]:3000...
* Connected to localhost (::1) port 3000
> GET / HTTP/1.1
> Host: localhost:3000
> User-Agent: curl/8.5.0
> Accept: */*
>
< HTTP/1.1 200 OK
< Content-Type: text/plain; charset=utf-8
< Date: Sun, 29 Nov 2026 09:23:36 GMT
< Connection: keep-alive
< Keep-Alive: timeout=5
< Transfer-Encoding: chunked
<
{ [36 bytes data]
* Connection #0 to host localhost left intact
Hivelog, written by hand. Try /hives
```

There is the request, exactly as the table described: `GET / HTTP/1.1`, three headers, an empty line (`>` alone),
no body. Then the response: the status line, five headers, the empty line, and 36 bytes of body. `localhost` is the
name every machine uses for itself; `::1` and `127.0.0.1` are its two addresses (IPv6 and IPv4). `Host` tells the
server which website you want, because one server can hold many. `Transfer-Encoding: chunked` means the body is sent
in pieces with their sizes, because this server did not say the total length in advance.

The server's terminal printed one line per request, from line 6 of `raw-server.js`:

```text
GET /
```
:::

:::step{type=concept title="A server by hand, line by line" file="02-how-the-web-works/raw-server.js" line="1-27"}
Open `raw-server.js`. It is short, and every line is work Express usually does for you:

- `require("node:http")` loads Node's own HTTP module. The `node:` prefix means "built into Node", nothing to
  install.
- `function handler(req, res)` is called **once for every request**. `req.method` is the method (`"GET"`) and
  `req.url` is the path (`"/"`, or `"/hives?status=weak"` with a query, chapter 4).
- `if (req.method === "GET" && req.url === "/")` is **routing by hand**: compare the method and the path yourself.
  This is what `app.get("/", ...)` does for you.
- `res.writeHead(200, { "Content-Type": "text/plain; charset=utf-8" })` writes the **status line and the headers**.
  `charset=utf-8` says how the letters are encoded, so text in Marathi or Hindi arrives intact.
- `res.end("Hivelog, written by hand. Try /hives")` sends the **body** and **ends** the response. Until `end` is
  called, the client keeps waiting.
- `return;` stops the function, so no later code runs for this request.
- `module.exports = handler;` lets the checks load the handler without starting a server.
- `if (require.main === module)` is true only when you run this file with `node raw-server.js`. Then
  `http.createServer(handler)` makes a server that calls `handler` for every request, and `.listen(3000, ...)` opens
  the port.

Note what is missing: Node does not turn objects into JSON for you, and it does not answer 404 for unknown paths.
If your code forgets to call `res.end`, the request simply waits.
:::

:::step{type=predict title="Guess first"}
:::question
The starter's `handler` has no code for `/hives`. What happens when curl asks for `GET /hives`?
:::
- [ ] Node answers 404 by itself, like Express does
- [x] Nothing comes back: the handler never calls `res.end`, so curl waits until it gives up
- [ ] The server crashes
:::explain
Plain Node does only what your handler does. No `res.end` means no response, ever. That is why every path through a
handler must end the response.
:::
:::

:::step{type=try title="A request that never ends"}
Try it, with `-m 5` (give up after 5 seconds) and `-sS` (quiet, but show errors):

```text
$ curl -sS -m 5 localhost:3000/hives
curl: (28) Operation timed out after 5001 milliseconds with 0 bytes received
```

Zero bytes in five seconds: the request reached the handler (the server's terminal printed `GET /hives`), but no
answer ever left. A real phone app would show a spinner until its own timeout. This is one of the most common bugs in
Node servers: a branch of code that forgets to answer. Express helps with some of it (it answers 404 when no route
matches), but inside your own routes the rule stays: **every path through a handler ends the response**.
:::

:::step{type=task task=raw_server title="Your turn: GET /hives, by hand" file="02-how-the-web-works/raw-server.js" line="14-15"}
Answer `GET /hives` with status 200, the header `Content-Type: application/json`, and the hives array as JSON text.

Step by step:

1. Delete the two TODO lines for this task (14 and 15).
2. Write `if (req.method === "GET" && req.url === "/hives") {`.
3. Inside: `res.writeHead(200, { "Content-Type": "application/json" });`, then
   `res.end(JSON.stringify(hives));` (`JSON.stringify` turns the array into JSON text: `res.end` only sends text),
   then `return;` and `}`.
4. Restart with Ctrl + C and `node raw-server.js`, then `curl -i localhost:3000/hives`: `HTTP/1.1 200 OK`,
   `Content-Type: application/json`, and the seven hives.

The usual slips:

- **`res.end(hives)`** without `JSON.stringify`. Node refuses an array, and the whole server stops with this in its
  terminal:

```text
TypeError [ERR_INVALID_ARG_TYPE]: The "chunk" argument must be of type string or an instance of Buffer or Uint8Array. Received an instance of Array
```

  and curl says `curl: (52) Empty reply from server`. `res.end` only sends text (or raw bytes). Stringify first,
  and start the server again.
- **Forgetting the Content-Type.** The body is right, but the client is not told it is JSON, and Check says
  `GET /hives should answer with JSON`.

Press **Check**.
:::

:::step{type=task task=status_codes title="Your turn: honest status codes" file="02-how-the-web-works/raw-server.js" line="17-19"}
Now give every other request an honest answer:

- any method other than GET on `/hives` (POST, DELETE, ...): **405 Method Not Allowed**, with the header
  `Allow: GET` (HTTP's rules say a 405 must list the methods that are allowed) and the body
  `{"error":"method not allowed"}`;
- any other path: **404 Not Found**, with `{"error":"not found"}`. Both with `Content-Type: application/json`.

Step by step:

1. Delete the TODO lines (17 to 19).
2. A second `if` for `req.url === "/hives"` (any method reaching it is not GET, because GET already returned):
   `res.writeHead(405, { "Content-Type": "application/json", Allow: "GET" });`, then `res.end(JSON.stringify({ error: "method not allowed" }));` and `return;`.
3. After all the `if`s, the last lines of the handler: `res.writeHead(404, ...)` and `res.end(...)` with the not-found
   body. No `if` around them: whatever reaches the end of the handler is a path Hivelog does not have.
4. Restart, then try:

```text
$ curl -i -X POST localhost:3000/hives
HTTP/1.1 405 Method Not Allowed
Content-Type: application/json
Allow: GET
...
{"error":"method not allowed"}
$ curl -i localhost:3000/queens
HTTP/1.1 404 Not Found
Content-Type: application/json
...
{"error":"not found"}
```

(Shortened with "...". `-X POST` makes curl send a POST instead of a GET.)

The usual slip: **putting the 404 lines before the `/hives` checks.** Every request then gets 404, even the ones that
had an answer, and Check says `POST /hives should answer 405, but it answered 404` (and the first task fails again
too). Order matters: the most specific checks first, the catch-all last.

Press **Check**.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
A keeper's app sends `DELETE /hives`, which Hivelog does not support. Why is 405 better than 404 here?
:::
- [ ] They mean the same
- [x] 404 says the path does not exist; 405 says the path exists but not with that method, and `Allow` says which ones work
- [ ] 405 is a server error
:::explain
Precise codes save the client's developer from guessing. With `Allow: GET` they know at once what to change.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
What does `res.end(text)` do in Node's `http` module?
:::
- [ ] It closes the server
- [x] It sends the last piece of the body and finishes this one response
- [ ] It logs the text
:::explain
One `res.end` per request. The server keeps running and waits for the next request.
:::
:::

:::step{type=deep-dive title="Go deeper: what Express adds, and HTTPS"}
**Express is a layer over this.** An Express app is itself a function `(req, res)`: `http.createServer(app)` works,
and `app.listen` does exactly that. Every `req` and `res` you use in Express is Node's own object with extra
methods added: `res.json(value)` is, roughly, `res.setHeader("Content-Type", "application/json")` plus
`res.end(JSON.stringify(value))`, with a status of 200 unless you set another one.

**Query strings by hand.** `req.url` holds the whole path with its query (`/hives?status=weak`). Plain Node makes
you split it yourself (`new URL(req.url, "http://localhost")` helps); Express gives you `req.query` (chapter 4).

**HTTPS.** On the internet, HTTP travels inside **TLS** (Transport Layer Security), which encrypts it: that is the
"S" in HTTPS. The conversation inside is the same plain HTTP. Usually a proxy in front of the app (nginx, a cloud
load balancer) handles TLS, and the app speaks plain HTTP behind it (chapter 16 shows what that changes).

**Keep-alive.** `Connection: keep-alive` and `Keep-Alive: timeout=5` mean the connection stays open for 5 seconds for
the next request, which saves setting up a new connection each time. Chapter 20 meets it again at shutdown.
:::

:::step{type=recap}
You can now:

- read a whole HTTP request and response: the first line, headers, an empty line, the body;
- choose the right method (GET, POST, PUT, PATCH, DELETE) and status code (2xx, 4xx, 5xx);
- write a server with Node's `http` module: route by `req.method` and `req.url`, `res.writeHead`, `res.end`;
- explain why every request must end with a response, and what Express does for you.

Next, chapter 3: npm and `package.json`, how Express got into Hivelog in the first place.
:::

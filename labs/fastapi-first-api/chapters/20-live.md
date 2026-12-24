:::step{type=story title="How does a screen know something new was found?"}
Every station will get a screen in its lost-property corner, showing the newest finds across the network. A
passenger glancing at it should see a phone the moment a clerk logs it, not five minutes later.

Departure boards had the same job long before screens: this split-flap board in Philadelphia rattles through its
letters whenever a train changes, and everyone looking up sees it at once. The photo caught it halfway through a
change.

:::photo{src="/lesson-images/fastapi/solari-board.webp" alt="A black split-flap departure board listing trains, their numbers and destinations in white letters; one line is caught mid-change with jumbled characters, and a yellow line of text runs across the bottom" credit="Foxtod" license="CC0" source="https://commons.wikimedia.org/wiki/File:Solari_board_at_Amtrak_30th_Street_Station_in_Philadelphia.jpg"}
A split-flap board at Amtrak's 30th Street Station, Philadelphia, caught mid-change.
:::

So far, every exchange with Lostdesk has been one request and one answer, and the answer came in one piece. Today an
answer becomes a **stream**: Lostdesk writes one item into it, and then the next, and a screen can use each of them as soon
as it arrives.

:::mission
Add `GET /items/feed`, a stream of Server-Sent Events, one per found item, with event names and ids so a screen that
reconnects carries on where it stopped.
:::
:::

:::step{type=concept title="Server-Sent Events"}
**Server-Sent Events** (SSE) are a simple, old idea built into every modern browser: the server answers one normal
HTTP request with the type `text/event-stream`, keeps the connection open, and writes **events** into it, one after
another, as plain text. Opera shipped an early version in 2006; it is now part of the HTML standard, and browsers
read it with a built-in object called `EventSource`.

There are other ways to bring news to a screen. With **polling**, it simply asks again and again. And **WebSockets** turn the
connection into a line on which both sides can talk:

| | Polling | Server-Sent Events | WebSockets |
|---|---|---|---|
| who speaks | the client asks again and again | the server pushes | both, either way |
| what it is | ordinary requests | one long HTTP response | a different protocol after an upgrade |
| reconnects by itself | not needed | yes, with `Last-Event-ID` | no, your code must |
| good for | rare changes | feeds, notifications, progress | chat, games, editing together |

A lost-property feed only flows one way, from Lostdesk to screens, which is exactly SSE's job. FastAPI has its own tools for
SSE since version 0.135 (March 2026), in `fastapi.sse`. WebSockets are in its advanced guide.
:::

:::step{type=example title="Worked example: a train says its stops" file="20-live/try_stream.py" line="1-18"}
`try_stream.py` is a small app of its own. A train tells its next stops, and there is a second between two of them:

```python
STOPS = ["Riverside", "Central", "Old Market", "Airport"]


@app.get("/train", response_class=EventSourceResponse)
async def train() -> AsyncIterable[ServerSentEvent]:
    for stop in STOPS:
        yield ServerSentEvent(data={"next_stop": stop})
        await asyncio.sleep(1)
```

Three things are new:

- **`yield` instead of `return`.** `return` ends a function, and `yield` does not: it hands out one value, and when the next
  one is wanted, the function goes on right behind it. You met it in chapter 12, in `get_session`. Here every `yield` sends
  one event, at once.
- **`ServerSentEvent(data=...)`** is one event. `data` can be anything that fits into JSON.
- **`response_class=EventSourceResponse`** in the decorator tells FastAPI to send the events in the format of SSE.

`AsyncIterable[ServerSentEvent]` is the return type of such a function: "many events, one after the other".

Stop the server of the last chapter (**Ctrl + C** in its terminal), and start this app there:

```bash run
cd /workspace/20-live && fastapi dev try_stream.py --host 0.0.0.0 --port 8000
```

In the second terminal, listen to the train. `-N` makes curl show each piece as soon as it arrives:

```bash run
curl -s -i -N localhost:8000/train
```

```text
HTTP/1.1 200 OK
date: Wed, 23 Dec 2026 23:06:02 GMT
server: uvicorn
content-type: text/event-stream; charset=utf-8
cache-control: no-cache
x-accel-buffering: no
transfer-encoding: chunked

data: {"next_stop": "Riverside"}

data: {"next_stop": "Central"}

data: {"next_stop": "Old Market"}

data: {"next_stop": "Airport"}

```

Watch it: the headers and the first stop are there at once, and then comes one stop every second. It is still **one** answer
to one request. When the function ends, the answer ends too.

An event is a line that starts with `data:`, and an empty line behind it. The headers have some news as well.
`transfer-encoding: chunked` means that nobody knows the length yet, because the answer is still being written.
`cache-control` and `x-accel-buffering` ask the servers in between not to hold anything back.
:::

:::step{type=task task=sse_feed title="Your turn: the feed" file="20-live/main.py" line="31-32"}
Add the feed for the screens, `GET /items/feed`:

- It is a stream of Server-Sent Events, with one event for each item in `FOUND`. The data of an event is the whole item.
- The query parameter `since` is the id of the last item that the screen knows. The feed sends only items with a greater
  id. Without `since`, it starts from the beginning.
- When all these items are sent, the answer ends. (An answer that never ends comes at the end of this chapter.)

Stop the train, and start Lostdesk in the first terminal:

```bash run
cd /workspace/20-live && fastapi dev main.py --host 0.0.0.0 --port 8000 --root-path /preview/fastapi-first-api/8000
```

When it works, a new item is in the feed right after a clerk has logged it:

```bash run
curl -s -N "localhost:8000/items/feed?since=1"
curl -s --json '{"title": "red scarf", "station": "University"}' localhost:8000/items; echo
curl -s -N "localhost:8000/items/feed?since=3"
```

```text
data: {"id": 2, "title": "blue school bag", "station": "Old Market"}

data: {"id": 3, "title": "silver phone", "station": "Tech Park"}

{"id":4,"title":"red scarf","station":"University"}
data: {"id": 4, "title": "red scarf", "station": "University"}

```

Then press **Check**.

The usual slip: one `yield` with the whole list. That is one event with all items in it, and a screen would have to take it
apart. `yield` belongs inside the loop. And give `data` the item itself, not `json.dumps(item)`: `ServerSentEvent` turns it
into JSON for you, and twice is once too often.
:::

:::step{type=concept title="Event names, ids, and carrying on"}
A screen's connection will drop: a router restarts, a laptop sleeps. `EventSource` then connects again by itself. But where
should the feed start? From the beginning, the screen would see everything twice. From now on, it would miss whatever was
found in between.

So SSE has two more lines for an event. `id:` gives it a number, and `event:` gives it a name:

```text
event: stop
data: {"next_stop": "Central"}
id: 2
```

The browser remembers the last `id` that it saw. When it connects again, it sends that id along, in a header called
`Last-Event-ID`. A good feed reads this header, and carries on behind that event. Press Play:

:::diagram{name="fastapi-sse"}
One long response, one event per item; after a drop, the browser reconnects with Last-Event-ID and the feed carries on.
:::

The name is for sorting. One feed can carry several kinds of events, for example `found` and `collected`, and the screen
listens to the kinds that it wants. On the screen, this takes a few lines of JavaScript (code for the browser, not a part of
Lostdesk):

```js
const feed = new EventSource("/items/feed");
feed.addEventListener("found", (e) => showItem(JSON.parse(e.data)));
```
:::

:::step{type=predict title="Guess first"}
:::question
A screen received the events with the ids 1 to 7, and then lost its connection. What does its browser do?
:::
- [ ] It asks for the same address again, and gets everything from the start
- [ ] It asks for the feed with `?since=7` behind the address
- [x] It asks for the same address, with the header `Last-Event-ID: 7`
:::explain
`EventSource` does this by itself, as long as the events had ids. It knows nothing about your parameter `since`. Reading the
header is the work of your feed.
:::
:::

:::step{type=example title="Worked example: get on the train again" file="20-live/try_stream.py" line="21-27"}
The train has a second route, with a name and an id for every event. A passenger who lost the connection in the tunnel can
carry on:

```python
@app.get("/train/numbered", response_class=EventSourceResponse)
async def numbered_train(last_event_id: Annotated[str | None, Header()] = None) -> AsyncIterable[ServerSentEvent]:
    seen = int(last_event_id) if last_event_id else 0
    for number, stop in enumerate(STOPS, start=1):
        if number > seen:
            yield ServerSentEvent(data={"next_stop": stop}, event="stop", id=str(number))
            await asyncio.sleep(1)
```

- `ServerSentEvent` takes the name as `event`, and the id as `id`. The id has to be a **text**, so the number goes through
  `str(...)`.
- `Header()` reads the header `Last-Event-ID` into `last_event_id`, as with `X-Desk-Key` in chapter 10. What arrives is a text
  or `None`, so it becomes a number first, and 0 when there is no header.

Stop Lostdesk, and start the train again in the first terminal:

```bash run
cd /workspace/20-live && fastapi dev try_stream.py --host 0.0.0.0 --port 8000
```

First the whole ride, and then as somebody who has seen stop 2 already:

```bash run
curl -s -N localhost:8000/train/numbered
echo "again, after stop 2:"
curl -s -N localhost:8000/train/numbered -H "Last-Event-ID: 2"
```

```text
event: stop
data: {"next_stop": "Riverside"}
id: 1

event: stop
data: {"next_stop": "Central"}
id: 2

event: stop
data: {"next_stop": "Old Market"}
id: 3

event: stop
data: {"next_stop": "Airport"}
id: 4

again, after stop 2:
event: stop
data: {"next_stop": "Old Market"}
id: 3

event: stop
data: {"next_stop": "Airport"}
id: 4

```
:::

:::step{type=task task=sse_resume title="Your turn: names, ids, and Last-Event-ID" file="20-live/main.py" line="31-36"}
Now teach your feed to carry on:

- Every event is called `found`, and carries the id of its item.
- When `since` is not given, the feed starts behind the id in the header `Last-Event-ID`. When there is no such header
  either, it starts from the beginning, as before.
- With `since`, everything stays as it is.

Think about one thing first: how can your route know that `since` was **not** given? With 0 as its default you cannot see
the difference between "0" and "nothing". Chapter 3 had a default for "nothing".

Stop the train, and start Lostdesk again in the first terminal:

```bash run
cd /workspace/20-live && fastapi dev main.py --host 0.0.0.0 --port 8000 --root-path /preview/fastapi-first-api/8000
```

When it works, a screen that saw item 2 last gets item 3, and one that asks with `since` gets what it asked for:

```bash run
curl -s -N localhost:8000/items/feed -H "Last-Event-ID: 2"
echo "with since=1:"
curl -s -N "localhost:8000/items/feed?since=1"
```

```text
event: found
data: {"id": 3, "title": "silver phone", "station": "Tech Park"}
id: 3

with since=1:
event: found
data: {"id": 2, "title": "blue school bag", "station": "Old Market"}
id: 2

event: found
data: {"id": 3, "title": "silver phone", "station": "Tech Park"}
id: 3

```

(The red scarf is gone: `FOUND` lives in memory, and the server was started again.) Then press **Check**.

Two usual slips. Without `Header()`, FastAPI looks for `last_event_id` in the address, so the header has no effect. And a header
that stays a text cannot be compared with an id: `TypeError: '>' not supported between instances of 'int' and 'str'`.
:::

:::step{type=try title="The screen itself: a page that listens to your feed" file="20-live/templates/screen.html" line="9-26"}
Only the screen is still missing. It shows a web page, and so far Lostdesk has sent nothing but JSON. It can send HTML just as
well. `try_screen.py` takes your Lostdesk from `main.py`, and adds this:

```python
templates = Jinja2Templates(directory="templates")
app.mount("/static", StaticFiles(directory="static"), name="static")


@app.get("/screen", response_class=HTMLResponse)
def screen(request: Request, station: str = "Riverside"):
    return templates.TemplateResponse(
        request=request, name="screen.html", context={"station": station, "items": list(FOUND.values())}
    )
```

- A **template** is an HTML page with gaps in it. In `templates/screen.html`, `{{ station }}` is the gap for one value, and
  what stands between `{% for item in items %}` and `{% endfor %}` comes once for every item. `context` holds the values.
  This way of writing gaps is called Jinja, and many Python programs use it.
- **Static files** are sent exactly as they are: pictures, scripts, or the colours of the page (CSS). `app.mount` hands every
  address below `/static` to the folder `static`.

Stop Lostdesk, and start this app in the first terminal:

```bash run
cd /workspace/20-live && fastapi dev try_screen.py --host 0.0.0.0 --port 8000 --root-path /preview/fastapi-first-api/8000
```

Open the **Preview**, and write `/screen` into its address line. There are three items on a dark page. In the second
terminal you see what the template made of its loop:

```bash run
curl -s localhost:8000/screen | grep "<li id"
```

```text
      <li id="1">black umbrella (Riverside)</li>
      <li id="2">blue school bag (Old Market)</li>
      <li id="3">silver phone (Tech Park)</li>
```

Now be the clerk, and keep an eye on the page:

```bash run
curl -s --json '{"title": "red scarf", "station": "Airport"}' localhost:8000/items; echo
curl -s --json '{"title": "<b>umbrella</b>", "station": "Central"}' localhost:8000/items; echo
```

Within a few seconds, two new lines stand on the page, and nobody has loaded it again. The end of the template does that,
with a few lines of JavaScript, the language of the browser. They open your feed, and add a line for every event called
`found`. They need your ids too: an item whose id is on the page already is left out.

Look at the second line: `<b>umbrella</b>`, with all its brackets. `<b>` means bold in HTML, and we tried to sneak it in.
In the same way, a stranger could sneak in a whole script, and it would run in the browser of everybody who opens the page.
The attack is called **cross-site scripting**. Here it fails twice. The script on the page uses `textContent`, which takes
every value as plain text. And Jinja writes each `<` in a value as `&lt;`, which a browser shows but does not obey:

```bash run
curl -s localhost:8000/screen | grep "Central"
```

```text
      <li id="5">&lt;b&gt;umbrella&lt;/b&gt; (Central)</li>
```
:::

:::step{type=try title="What a real screen does with your feed"}
Why did the scarf need a few seconds? Your feed ends when everything is sent, so the screen has to come back for more.
We opened the finished feed in Chrome, and wrote down what happened:

| After | What happened |
|---|---|
| 0.1 s | Chrome asks for `/items/feed`. It gets items 1, 2 and 3, and the answer ends |
| 3.1 s | Chrome asks again by itself, with `Last-Event-ID: 3`. Nothing new |
| 6.1 s | and again, with `Last-Event-ID: 3`. Nothing new |
| 8.1 s | a clerk logs a red scarf |
| 9.1 s | Chrome asks with `Last-Event-ID: 3`, and gets item 4 |
| 12.1 s | Chrome asks with `Last-Event-ID: 4`. Nothing new |

For `EventSource`, the end of the answer is just another lost connection. Chrome waits for three seconds, and asks again. So
with ids and the header, even this short feed keeps a screen up to date: a few seconds late at most, and nothing comes twice.

A feed can also stay open and send every find at once. `try_live.py` does that. Its function never comes to an end:

```python
@app.get("/items/live", response_class=EventSourceResponse)
async def live(since: int = 0) -> AsyncIterable[ServerSentEvent]:
    while True:
        for item in [i for i in FOUND.values() if i["id"] > since]:
            yield ServerSentEvent(data=item)
            since = item["id"]
        await asyncio.sleep(1)
```

Stop the server, and start this app in the first terminal:

```bash run
cd /workspace/20-live && fastapi dev try_live.py --host 0.0.0.0 --port 8000
```

Be the screen in the second terminal. The black umbrella comes at once, and then the command waits:

```bash run
curl -s -N localhost:8000/items/live
```

And be the clerk in a **third** terminal (the **+** beside the names of the terminals opens one). Then look at the second one:

```bash run
curl -s --json '{"title": "red scarf", "station": "Airport"}' localhost:8000/items; echo
```

The scarf appears on the screen within a second, without a new request. Leave the screen alone for a while, and a line
`: ping` comes too. FastAPI sends it when a stream has been silent for 15 seconds, because many servers in between close a
connection on which nothing happens. A line that starts with a colon is a comment, and `EventSource` ignores it.

```text
data: {"id": 1, "title": "black umbrella", "station": "Riverside"}

data: {"id": 2, "title": "red scarf", "station": "Airport"}

: ping

```

**Ctrl + C** ends the screen. FastAPI notices that nobody listens any more, and stops the function at its next `await`.
:::

:::step{type=predict title="Quick check (1 of 3)"}
:::question
What makes a FastAPI route send Server-Sent Events, one by one?
:::
- [x] It yields them, with `response_class=EventSourceResponse`
- [ ] It returns a very long list, and FastAPI cuts it into events
- [ ] It adds each event to the `BackgroundTasks`
:::explain
Each `yield` is sent as soon as it happens. The answer ends when the function does.
:::
:::

:::step{type=predict title="Quick check (2 of 3)"}
:::question
A clerk and a passenger want to chat, and both may write at any time. What fits best?
:::
- [ ] Server-Sent Events, because the server can push
- [x] WebSockets, because both sides can talk
- [ ] Polling, because it needs only ordinary requests
:::explain
SSE flows one way, from the server to the client. For a quick talk in both directions, WebSockets are made.
:::
:::

:::step{type=predict title="Quick check (3 of 3)"}
:::question
A feed sends its events without an `id`. What happens to a screen that loses its connection?
:::
- [x] It connects again, but cannot say what it saw last
- [ ] It does not connect again, because `EventSource` needs ids for that
- [ ] Nothing special: the browser counts the events by itself
:::explain
`EventSource` connects again in any case. But without ids there is no `Last-Event-ID`, so the feed has to start from the
beginning, or skip what was missed.
:::
:::

:::step{type=deep-dive title="Go deeper: many screens, a queue, and a chat"}
**Thousands of open screens.** The `await asyncio.sleep(1)` in `live` matters: it gives the event loop back (chapter 18), so
one server can hold thousands of open connections. With `time.sleep(1)`, a single screen would stop the whole server.

**Waiting instead of looking.** `live` looks once a second whether there is something new. Better still, wait on an
`asyncio.Queue`: `POST /items` puts each new item into it, and the feed wakes up in that moment. Every screen needs a queue
of its own, because an item that is taken out of a queue is gone.

**When `since` and the header both come.** A screen that opened `/items/feed?since=1` asks for exactly this address again when
it reconnects, now together with the header. Then the header knows better: it says what the screen saw last. Our screens
open the feed without `since`, so for them the question never comes up. If yours do, let the header win.

**A talk in both directions.** The table at the beginning named WebSockets, for a chat. A route for one looks like this:

```python
@app.websocket("/chat")
async def chat(socket: WebSocket):
    await socket.accept()
    try:
        while True:
            question = await socket.receive_text()
            await socket.send_text(f"The desk heard: {question}")
    except WebSocketDisconnect:
        pass  # the passenger has closed the page
```

`WebSocket` and `WebSocketDisconnect` come from `fastapi`. The connection stays open, and both sides may speak at any time.
Put the route into `try_live.py`, and talk to it from the second terminal with `websockets ws://localhost:8000/chat`: every
line that you type comes back. What `EventSource` does for you is your own work here: to connect again, and to carry on where
the talk stopped.

**A whole front end.** One template is enough for a screen. A large website is often a program of its own, written with React
or Vue, and its finished files lie in a folder. `app.frontend("/", directory="dist")` serves such a folder (since FastAPI
0.138, June 2026). Your API routes come first, and everything else goes to the files.
:::

:::step{type=recap title="What you can do now"}
You can now:

- Choose between polling, Server-Sent Events and WebSockets.
- Write an SSE route: `response_class=EventSourceResponse` and an `async def` that yields `ServerSentEvent`s.
- Read the `text/event-stream` format: `event:`, `data:`, `id:` and an empty line.
- Name events and give them ids, and carry on after `Last-Event-ID` when a client reconnects.
- Send a web page with a template and static files, let it listen to your feed, and keep strangers' HTML out of it.

:::photo{src="/lesson-images/fastapi/fa-20-sketch.webp" alt="Sketchnote: Live updates with SSE. Server-Sent Events keep one HTTP response open and write events into it as they happen, server to client. Flow: the screen opens the stream, text/event-stream, one event per item, the connection drops, reconnect with Last-Event-ID. Remember: yield events with response_class=EventSourceResponse; An event: event, data, id, then an empty line; Ids let a client carry on after a drop; Two-way talk needs WebSockets instead." ai="true"}
One page of notes for this chapter.
:::

Next, chapter 21: the capstone. Claims, a whole flow end to end, and running Lostdesk for real.
:::

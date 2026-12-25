:::step{type=story title="Fieldbook goes on the radio network"}
Everything Fieldbook can do lives in `fieldbook.py`: load and chunk the documents, embed them, search by meaning and by
words, fuse, rerank, gate and answer with sources. Rangers do not run Python scripts, though. The control room wants
Fieldbook on the sanctuary's network, where the rangers' phones app, the control room's dashboard and any future tool
can ask it questions.

That means a **web service**: a program that waits on the network and answers requests sent with **HTTP**, the
protocol web browsers use. Each kind of request it accepts is an **endpoint**: a path, like `/search`, plus a method.
**GET** asks to read something (its inputs go in the address, after `?`); **POST** sends data in the request's body.
Fieldbook gets two endpoints:

| Endpoint | For | Returns |
|---|---|---|
| `GET /search?q=...&kind=...&zone=...` | the dashboard: "show me the documents" | the best chunks with their scores |
| `POST /ask` with a question | the phones: "just tell me" | an answer with its sources, or an honest "not found" |

You will build it with **FastAPI**, the Python web framework that turns type hints into an API, and then use it the way
its users will: with HTTP requests. At the end you measure the finished service with chapter 12's numbers.

The kind of forest Fieldbook serves: evergreen forest in the Western Ghats.

:::photo{src="/lesson-images/rag/western-ghats.webp" alt="Tall trees in an evergreen forest with sunlight streaming through the canopy" credit="Rohitjahnavi" license="CC0" source="https://commons.wikimedia.org/wiki/File%3AEvergreen_forest%2C_rainforest%2C_Makutta_Range%2C_Western_Ghats%2C_Karnataka%2C_India.jpg"}
Evergreen forest in the Makutta Range, Western Ghats, Karnataka.
:::
:::mission
Write the two endpoints on top of the pipeline you built, run Fieldbook as a service, ask it questions over HTTP, and check with
the 26 test questions that nothing got lost on the way.
:::
:::

:::step{type=concept title="The service around the pipeline" file="13-capstone/app.py" line="11-38"}
`app.py` has everything except the two endpoints:

| Piece | Does |
|---|---|
| `app = FastAPI(title="Fieldbook")` | the web application |
| `index()` | builds the `Index` once, on the first request (`@lru_cache`): all 55 chunks embedded and tokenized |
| `client()` | one OpenAI client for the model, reused |
| `find(q, kind, zone, k)` | the two-stage search from chapter 10, among the chunks that match the filters |
| `Question` | the shape of a POST body: `{"question": "..."}`; FastAPI checks it and answers with the error code 422 ("Unprocessable Entity") if it is wrong |

Building the index once matters: embedding every chunk on every request would add more than a second to each one. A real
service pays that cost at start-up (or loads saved vectors from a vector database, chapter 8) and then answers from memory.

**Look closely at `find`: it filters first and cuts afterwards.** It ranks all the chunks by meaning and by words, keeps only the
ones that match the filters, and only then takes the first 20 of each ranking. It would be shorter to call chapter 9's
`hybrid()` and drop the chunks that do not match. But `hybrid()` starts from the 20 best by meaning and the 20 best by words
**of all chunks**. We tried both ways with the same questions:

| Question and filters | Drop afterwards | Filter first, as `find` does |
|---|---|---|
| "signs of poaching", reports, core zone | R-0401, R-0311, R-0409, R-0306, R-0303 | R-0401, R-0311, **R-0304**, R-0409, R-0306 |
| "fire", reports, tourism zone | nothing at all | R-0407, R-0305, R-0310, all with scores below -10 |

R-0304 is the report about two wire snares on a deer path: just what this question is about. It shares no word with the
question, and by meaning it is only 31st of the 55 chunks. So `hybrid()` never had it, and no filter can bring back what is not
there. This is what chapter 8 warned about. The second row shows the other danger, an empty list, although three reports match
the filters. (None of the three is about fire, and their low scores say so.)

Without filters, both ways give the same results: we compared them on all 26 test questions.

:::diagram{name="rag-service"}
One request through the service. `find` filters before it cuts to 20, the first request takes about 2 seconds, and reranking
20 chunks takes about half a second.
:::
:::

:::step{type=concept title="Endpoints from functions" file="13-capstone/app.py" line="41-51"}
In FastAPI an endpoint is a function with a decorator. The function's parameters become the request's inputs. Here is a complete
little service about the sanctuary's gates:

```python
from fastapi import FastAPI

app = FastAPI()
GATES = [{"name": "Ghatmatha Gate", "km": 11.68, "open": True, "staff": 6},
         {"name": "River Gate", "km": 4.24, "open": True, "staff": 2},
         {"name": "Kolhi Gate", "km": 7.05, "open": False, "staff": 3}]


@app.get("/gates")
def gates(near: str, open_only: bool = False, k: int = 5):
    usable = [g for g in GATES if g["open"] or not open_only]
    return {"near": near, "gates": [{"name": g["name"], "km": round(g["km"], 1)} for g in usable[:k]]}
```

Everything after `?` in an address is the **query string**: `name=value` pairs joined by `&`, with `+` for a space. So
`GET /gates?near=Vanrai+Base&open_only=true&k=2` calls `gates(near="Vanrai Base", open_only=True, k=2)`, and the answer is:

```text
{"near":"Vanrai Base","gates":[{"name":"Ghatmatha Gate","km":11.7},{"name":"River Gate","km":4.2}]}
```

- FastAPI reads the types in the first line of the function. It turns the text "2" into the number 2, and answers with an error
  of its own (422) if `k` is not a number or if `near` is missing.
- An input with a default value, like `k`, may be left out.
- Whatever the function returns (a dict, a list) is sent back as JSON, the text format for keys and values you met in chapter 8.
- The answer holds what the caller needs and no more. The number of staff stays inside, and the distance is rounded.
:::

:::step{type=task task=search_endpoint title="Your turn: GET /search with filters" file="13-capstone/app.py" line="46-51"}
**The goal:** `GET /search` gives the dashboard its list of documents. For every chunk it shows the id, the title and the score,
so that is all the answer holds.

For `GET /search?q=leopard+in+a+village&kind=report&k=2`, the answer must be:

```json
{"query": "leopard in a village",
 "results": [{"id": "R-0302", "title": "Patrol report R-0302, 2026-03-05, beat B-11", "score": 5.03},
             {"id": "R-0410", "title": "Patrol report R-0410, 2026-04-28, beat B-10", "score": 4.04}]}
```

- `find` does the searching. It needs all four inputs: the filters and `k` count too.
- The score is what the reranker gave the chunk, its `"rerank"` value, rounded to 2 places.
- The chunks themselves do not go out. They carry their full text, and the dashboard does not show it.
- Leave the first line of the function as it is: FastAPI reads the inputs from it.

Write it in `13-capstone/app.py`. An endpoint is still an ordinary Python function, so you can call it yourself before there is any
service:

```bash run
cd /workspace/13-capstone
python - <<'EOF'
from app import search
answer = search("leopard in a village", kind="report", k=2)
print(answer["query"])
for result in answer["results"]:
    print(result)
EOF
```

```text
leopard in a village
{'id': 'R-0302', 'title': 'Patrol report R-0302, 2026-03-05, beat B-11', 'score': 5.03}
{'id': 'R-0410', 'title': 'Patrol report R-0410, 2026-04-28, beat B-10', 'score': 4.04}
```

When the two results are the same as in the example, press **Check**.
:::

:::step{type=task task=ask_endpoint title="Your turn: POST /ask with sources" file="13-capstone/app.py" line="54-58"}
**The goal:** `POST /ask` answers one question of a ranger from the documents, or says honestly that they are silent. A phone sends
`{"question": "..."}`, and it always gets a dict with two keys, `{"answer": "...", "sources": [...]}`:

| The phone asks | `answer` | `sources` | Calls to the model |
|---|---|---|---|
| something the documents cover | the model's text with its [n] | the ids of the five best chunks, best first | one |
| something unrelated, like the entry fee | "I could not find this in the Fieldbook." | an empty list | none |

Two more things hold for every question. The phone sends no filters, so all documents count. And the search and the model both get the
question word for word, as the ranger typed it.

Everything that this needs is written already, and `app.py` has it at hand. Your part is to put it together. Take care what you hand
on. `body` is the whole request, an object of the class `Question`, and none of Fieldbook's functions can work with that. The service
would start as if all was well, and then answer every single question with `500 Internal Server Error`.

Write it in `13-capstone/app.py`. Then call this one yourself, too, before any service runs. `Question(question=...)` is what FastAPI
makes of the JSON that a phone sends:

```bash run
cd /workspace/13-capstone
python - <<'EOF'
from app import Question, ask
print(ask(Question(question="Which animal injures the most people?")))
print(ask(Question(question="What is the entry fee for a foreign tourist?")))
EOF
```

```text
{'answer': 'The sloth bear injures more people in India than any other wild animal. [1]', 'sources': ['FM-4.5', 'FM-4.1', 'FM-4.6', 'FM-8.1', 'FM-7.3']}
{'answer': 'I could not find this in the Fieldbook.', 'sources': []}
```

The first answer comes from the model, so its words may differ a little. The second must be exactly this one. If it is, press
**Check**.
:::

:::step{type=try title="Start the service"}
Both endpoints are written. Now they need a program that listens on the network:

```bash run
cd /workspace/13-capstone && uvicorn app:app --host 0.0.0.0 --port 8000
```

| Part | Means |
|---|---|
| `uvicorn` | the program that waits for requests and hands each one to your code. FastAPI describes the endpoints; it does not listen by itself |
| `app:app` | "in the file `app.py`, the object called `app`" |
| `--host 0.0.0.0` | accept requests from other machines too, like the rangers' phones. Without it, only this machine can ask |
| `--port 8000` | a machine can run many services, and each one has its own number, its **port** |

The terminal shows this. The number in the first line is different every time:

```text
INFO:     Started server process [541]
INFO:     Waiting for application startup.
INFO:     Application startup complete.
INFO:     Uvicorn running on http://0.0.0.0:8000 (Press CTRL+C to quit)
```

The prompt does not come back, and that is right: the service is waiting. **Leave it running** and open a second terminal for
everything that follows, with the **+** next to the Terminal tab.

- **To stop it**, go to its terminal and press Ctrl+C.
- **After a change in `app.py`**, stop it and start it again. uvicorn reads your file once, when it starts.
- **If it says `address already in use`**, the service is still running in another terminal.
:::

:::step{type=try title="Fieldbook over HTTP"}
In the **second** terminal, send requests with **curl**, a program that sends one HTTP request and prints the answer:

| Part | Means |
|---|---|
| `curl "address"` | send a GET request to this address. The quotes are needed because of the `&` |
| `-s` | silent: do not show a progress display |
| `-X POST` | use the method POST |
| `-H "content-type: application/json"` | a header, extra information about the request: the body is JSON |
| `-d '...'` | the body to send |
| `-i` | also print the first line and the headers of the answer |
| `; echo` | not part of curl: it starts a new line after the answer |

**The dashboard's search**, reports only. `time` in front measures how long it takes:

```bash run
time curl -s "localhost:8000/search?q=leopard+in+a+village&kind=report&k=3"; echo
```

```text
{"query":"leopard in a village","results":[{"id":"R-0302","title":"Patrol report R-0302, 2026-03-05, beat B-11","score":5.03},{"id":"R-0410","title":"Patrol report R-0410, 2026-04-28, beat B-10","score":4.04},{"id":"R-0407","title":"Patrol report R-0407, 2026-04-19, beat B-12","score":-6.28}]}
real	0m2.137s
user	0m0.002s
sys	0m0.003s
```

`real` is the time you waited: about 2 seconds. This first request built the index and loaded both models. (On a machine that
has just started it can take a few seconds more.) Now press Run on the same block again. In our run the second one took
0.355 seconds, almost all of it reranking. The scores do not change.

**The same search in the buffer zone only:**

```bash run
curl -s "localhost:8000/search?q=leopard+in+a+village&kind=report&zone=buffer&k=3"; echo
```

```text
{"query":"leopard in a village","results":[{"id":"R-0302","title":"Patrol report R-0302, 2026-03-05, beat B-11","score":5.03},{"id":"R-0410","title":"Patrol report R-0410, 2026-04-28, beat B-10","score":4.04},{"id":"R-0309","title":"Patrol report R-0309, 2026-03-24, beat B-10","score":-8.54}]}
```

The two leopard-in-a-village reports come first with high scores (5.03 and 4.04). The third result is weak in both
cases (-6.28 for the leopard on the safari viewpoint; -8.54 for the snakebite near Rajur once the filter removes the
tourism zone): as chapter 8 showed, a filter makes the pool smaller and the last places go to whatever is left. The
scores let the dashboard grey out such results.

**The snares**, the report that a filter after the search would have lost. It comes third:

```bash run
curl -s "localhost:8000/search?q=signs+of+poaching&kind=report&zone=core&k=3"; echo
```

```text
{"query":"signs of poaching","results":[{"id":"R-0401","title":"Patrol report R-0401, 2026-04-02, beat B-04","score":-6.41},{"id":"R-0311","title":"Patrol report R-0311, 2026-03-30, beat B-06","score":-10.98},{"id":"R-0304","title":"Patrol report R-0304, 2026-03-09, beat B-07","score":-11.18}]}
```

**A phone asks.** The answer comes from the language model, so your words may differ a little:

```bash run
curl -s -X POST localhost:8000/ask -H "content-type: application/json" -d '{"question": "Which animal injures the most people?"}'; echo
```

```text
{"answer":"The sloth bear injures more people in India than any other wild animal. [1]","sources":["FM-4.5","FM-4.1","FM-4.6","FM-8.1","FM-7.3"]}
```

**A question the documents do not cover:**

```bash run
curl -s -X POST localhost:8000/ask -H "content-type: application/json" -d '{"question": "What is the entry fee for a foreign tourist?"}'; echo
```

```text
{"answer":"I could not find this in the Fieldbook.","sources":[]}
```

This honest "not found" never reached the model. We checked it: with the way to the model cut off, the same answer still came
back.

**A mistake in the request.** The body says `q`, but `/ask` wants `question`:

```bash run
curl -s -i -X POST localhost:8000/ask -H "content-type: application/json" -d '{"q": "Which gate sells safari permits?"}'; echo
```

```text
HTTP/1.1 422 Unprocessable Entity
date: Wed, 23 Dec 2026 21:30:51 GMT
server: uvicorn
content-length: 129
content-type: application/json

{"detail":[{"type":"missing","loc":["body","question"],"msg":"Field required","input":{"q":"Which gate sells safari permits?"}}]}
```

FastAPI refused it before your code ran, and the error names the missing field.

Now look at the service's own terminal. It has written one line for each request:

```text
INFO:     127.0.0.1:42184 - "GET /search?q=leopard+in+a+village&kind=report&k=3 HTTP/1.1" 200 OK
INFO:     127.0.0.1:42186 - "POST /ask HTTP/1.1" 200 OK
INFO:     127.0.0.1:42206 - "POST /ask HTTP/1.1" 422 Unprocessable Entity
```

200 means that all went well. When your own code stops with an error, the line says 500, and the reason stands below it. Fieldbook
is a service.
:::

:::step{type=try title="As good as the pipeline you measured?" file="13-capstone/measure.py" line="15-27"}
In chapter 12 you measured the pipeline from inside Python. The phones do not use Python. They use the service, and a service can
spoil good results in small ways: a `k` that is not passed on, a filter that is always on, an old file that is still running. So
measure what the users really get.

`measure.py` sends the 26 test questions to `/search`, one by one, and gives the ids that come back to your `hit_rate` and `mrr`.
It uses **httpx**, a Python library that sends HTTP requests, as curl does in the terminal. Run it in the second terminal, while the
service runs in the first:

```bash run
cd /workspace/13-capstone && python measure.py
```

```text
26 questions, asked over HTTP
hit@1 88%   hit@5 100%   MRR 0.94   518 ms a question
```

These are the same three numbers as in chapter 12's last line, hybrid + rerank. Nothing got lost between the pipeline and the
network.

**And the time?** Here it is higher than in chapter 12's table, and the network is not the reason. We timed the same questions in
turns, in Python and over HTTP, and could not tell the two apart: the request itself takes about one millisecond, and nearly all the
rest is reranking. The computer was simply busier during this run. So compare two times only when you have measured them one right
after the other.

Look at the line with `httpx.Client` in `measure.py`, too. It makes one client for all 26 questions. Our first version made a new one
for every question. That alone took about 20 ms each time, so the script measured itself together with the service.

Keep this habit. When you change a setting, a model or a line of `find`, restart the service and run this again before you tell
anyone that it got better.
:::

:::step{type=history title="From scripts to services"}
:::before{title="Programs for one user"}
A program on one computer served the person sitting at it. Sharing it meant copying it to every machine.
:::

Tim Berners-Lee's **HTTP** (**1991**) let any program ask another for a document by its address. Roy Fielding described
the style of **REST** in **2000**: resources at paths, read with GET, changed with POST and PUT. **JSON**, popularised by
Douglas Crockford in the early **2000s**, became the common language of these services. In Python, Flask (**2010**) made
small web services easy, and Sebastián Ramírez's **FastAPI** (**2018**) used type hints to check requests and write
interactive documentation automatically. A RAG system that many people use is often a service like this one: an index in
memory, a model behind it, and a few endpoints in front.

:::solved
**One Fieldbook for every client.** Phones, dashboards and other services ask the same endpoint and get the same,
cited answers.
:::

:::timeline
- **1991** HTTP.
- **2000** REST.
- **2010** Flask.
- **2018** FastAPI.
:::

Tim Berners-Lee, who invented the web and HTTP at CERN, the protocol every request in this chapter uses.

:::photo{src="/lesson-images/rag/berners-lee.webp" alt="Tim Berners-Lee, an older man with thinning grey hair and a headset microphone, in a dark jacket, on a stage with a pink screen behind him" credit="Amy Martin Photography" license="CC BY-SA 4.0" source="https://commons.wikimedia.org/wiki/File%3ASir_Tim_Berners-_Lee.jpg"}
Tim Berners-Lee at SXSW London, 2026.
:::
:::

:::step{type=try title="On your own: the report from tonight" file="13-capstone/app.py" line="14-17"}
It is 21 May, and it has rained since noon. The patrol of beat B-06 turns back at the southern ford, because the water is above
the knee. An hour later two other rangers stand there in the dark. "Is it safe to cross the southern ford tonight?" they ask, and
Fieldbook says: "I could not find this in the Fieldbook." The report is written. But somebody has to put it into
`data/reports.jsonl` and start the service again.

So Vanrai Base has one more wish: a phone hands in its report itself, with `POST /reports`, and whoever asks next gets the answer
from it.

| What happens | What Fieldbook does |
|---|---|
| a phone sends the report R-0504 | the next `/search` and the next `/ask` find it, without a restart |
| it sends R-0504 again, with a corrected text | only the new text is found, and only once |
| beat B-11 sends a report called R-0504, too | refused with the code 409 ("Conflict"), and the report of B-06 stays |
| a report has the zone "river", or no text | refused with 422, and nothing has changed |
| the service stops and starts again | R-0504 is still there |
| `python measure.py` runs | 88%, 100% and 0.94, as before |

You can see for yourself whether it works. This puts the report into a file:

```bash run
cd /workspace/13-capstone && cat > r-0504.json <<'EOF'
{"id": "R-0504", "date": "2026-05-21", "beat": "B-06", "zone": "core",
 "text": "Heavy rain since noon. The water at the southern ford is above the knee and still rising. The patrol turned back. Nobody should cross there tonight."}
EOF
```

With your endpoint in the running service, send it and ask:

```bash
curl -s -X POST localhost:8000/reports -H "content-type: application/json" -d @r-0504.json; echo
curl -s -X POST localhost:8000/ask -H "content-type: application/json" -d '{"question": "Is it safe to cross the southern ford tonight?"}'; echo
```

```text
{"id":"R-0504","reports":25}
{"answer":"No. The water is above knee height and still rising, and the patrol turned back; nobody should cross there tonight. [1]","sources":["R-0504","R-0502","FM-6.5","FM-4.7","FM-1.2"]}
```

What `/reports` answers is up to you. For the other rows, change the file and send it again. And give the golden set a 27th question,
if you like, so that `measure.py` watches over this answer, too.

One warning. The report stands in the file, and Fieldbook still does not find it? An index is a copy (chapter 8), and `index()`
makes it only once.

This time there is no Check and no TODO. Chapters 4, 8 and 12 hold pieces that fit. Take an hour, or come back tomorrow. One way to
do it is further down, in "Go deeper: Fieldbook in production".
:::

:::step{type=predict title="Guess first"}
:::question
The service has just started. The first search took about 2 seconds, the same search again about a third of a second. Why?
:::
- [ ] The language model has to wake up for the first request, and stays awake afterwards
- [ ] The service remembers the answer to each search and sends it again without searching
- [x] The first request builds the index and loads the models; later ones reuse them
:::explain
`@lru_cache` keeps the built index and the loaded reranker. The search itself runs again every time, and `/search` never calls the
language model. A real service builds or loads its index at start-up, so that no user waits.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
A client sends `POST /ask` with `{"q": "Which gate sells safari permits?"}`. What happens?
:::
- [x] FastAPI answers 422 and names the field that is missing
- [ ] Fieldbook answers the question, because there is only one text in the body
- [ ] Your function runs and stops with an error, so the client gets a 500
:::explain
The request is checked against the model class before your function runs, and the error names the missing field.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why does /search return only ids, titles and scores, not the chunks' text?
:::
- [ ] JSON cannot hold texts with line breaks and quotation marks in them
- [x] The dashboard shows a list, and it needs no more than that
- [ ] The texts are secret, and only the language model may read them
:::explain
Design an endpoint's response for what its client shows, not for everything you have. Smaller answers are faster, and the full
text can be fetched for the one document that somebody opens.
:::
:::

:::step{type=deep-dive title="Go deeper: Fieldbook in production"}
**One way to take a report from tonight.** Look here after your own try. All of it stands in `app.py`. The index needs a place where
a new one can take over from the old one, and `@lru_cache` has none:

```python
in_use = {}


def index():
    """The index in use: built on the first request, and replaced when a report arrives."""
    if "index" not in in_use:
        in_use["index"] = Index(load_corpus())
    return in_use["index"]
```

Then the report and its endpoint. (New at the top of the file: `datetime`, `json`, `threading`, `Path` from `pathlib`, `Literal` from
`typing`, `Field` from `pydantic` and `HTTPException` from `fastapi`.)

```python
class Report(BaseModel, str_strip_whitespace=True):   # a text of blanks is no text
    id: str = Field(pattern=r"^R-\d{4}$")
    date: datetime.date
    beat: str = Field(pattern=r"^B-(0[1-9]|1[0-2])$")
    zone: Literal["core", "buffer", "tourism"]        # one of these three
    text: str = Field(min_length=1)


REPORTS = Path("data/reports.jsonl")
one_at_a_time = threading.Lock()


@app.post("/reports")
def add_report(report: Report):
    with one_at_a_time:
        known = {r["id"]: r for r in map(json.loads, REPORTS.read_text().splitlines())}
        if report.id in known and known[report.id]["beat"] != report.beat:
            raise HTTPException(409, f"{report.id} is already a report of beat {known[report.id]['beat']}")
        known[report.id] = report.model_dump(mode="json")
        fresh = REPORTS.with_suffix(".new")            # complete first, then in the old one's place
        fresh.write_text("".join(json.dumps(r) + "\n" for r in known.values()))
        fresh.replace(REPORTS)
        in_use["index"] = Index(load_corpus())
    return {"id": report.id, "reports": len(known)}
```

The class `Report` says what a good report is, so FastAPI refuses every other one before our function runs. The file stays the
truth, and the index is a copy of it, so a restart needs nothing new. The phone that reports waits about two seconds, while all 56
chunks are embedded again, and the others search in the old index until the new one is complete. The `Lock` lets one request at a
time into its block: without it, of twelve reports that came in pairs, only six were in the file afterwards. And an R-0504 from
another beat is no correction. Two patrols have counted up on the same evening, and a person has to decide.

Just as right would be to keep `@lru_cache` and to call `index.cache_clear()` after the writing. Then the next phone that asks waits
for the two seconds. With ten thousand reports neither is good enough, and the next paragraph has the answer.

**Persist the index.** Rebuilding embeddings at every start does not scale. Chapter 8's `keep.py` shows the way: the vectors stay
on disk in Qdrant, only new or changed chunks are embedded, and chunks that are gone are deleted. Also record which embedding
model made the vectors: with another model, everything must be embedded again.

**Filters in the database.** `find` ranks every chunk for every question and then filters. With 55 chunks that takes no time.
With a million it would, so let the vector database do it: give it the filters inside the query (chapter 8). Then it looks only
among the chunks that match, and none of them is skipped.

**When the model does not answer.** We cut the way to the model and asked again. The entry fee still got its "not found". The
question about the most dangerous animal got `500 Internal Server Error`, because nothing in the service catches a failed call.
Catch it in `/ask`, and send the phone a sentence that a person can use, such as "I cannot reach the model now. Try again in a
minute." `/search` does not need the model at all, so it goes on working.

**Cost and safety.** Log every question, the sources found and the answer (for chapter 12's golden set and for audits),
rate-limit the endpoint, and cache answers to repeated questions. Only `/ask` costs money (one model call), and only
when the gate lets it through. The LabBox course "Evals and observability" goes further: from chapter 2 on it records every step of
a request, with its time and its tokens, so that you can see later what went wrong.

**A cache that compares meaning.** Two people rarely ask in the same words. A **semantic cache** embeds the question, and when an
earlier question is close enough, it gives that answer again, without a search and without a call. Be careful with it. We measured
two pairs with this course's model. "Which animal injures the most people?" and "What animal hurts the most people?" have a cosine
of 0.913 and the same answer. "Is cooking allowed at the gate in March?" and the same question for July have 0.907, and the fire
season makes their answers different. No limit separates such pairs safely.
:::

:::step{type=deep-dive title="You built Fieldbook from nothing"}
Thirteen chapters ago, a model answered a ranger's question with general advice, because it had never seen the sanctuary's own
manual. Since then you have built every part of a RAG system yourself:

| Part | You built | And measured |
|---|---|---|
| Retrieval from scratch | keyword search, embeddings, brute-force search, chunking | "big cat" found by meaning; 91% first-time hits by chunking along sections (22 questions) |
| Inside a vector database | IVF, HNSW, int8 and binary quantization, Qdrant with filters | on 100,000 synthetic vectors: HNSW about 38 times faster than brute force at 98.9% recall; bits 32 times smaller, 99.8% recall after rescoring 200 |
| RAG that works | BM25, rank fusion, reranking, grounded answers, evaluation, a service | where hybrid helps and hurts; 88% right first time with reranking (26 questions) |

Where to go next: read the documentation of the vector database you will use in production (Qdrant, pgvector, Weaviate
or Milvus), now that you know what is inside it; build a golden set for your own documents before anything else; and
read the original papers behind this course (the RAG paper, HNSW, product quantization, BM25, reciprocal rank fusion):
every one of them is readable now.
:::

:::step{type=recap}
You can now:

- wrap a retrieval pipeline in a FastAPI service with filtered search and cited answers;
- design endpoint responses for their clients;
- measure a running service with the same test questions as the pipeline inside it;
- explain what changes for production: a persistent index, updates, filters in the database, failed calls, logging and caching;
- build, measure and explain a RAG system from the first embedding to the last citation.

That is the end of the course. Fieldbook is on the sanctuary's network, and every answer can say where it came from.

:::photo{src="/lesson-images/rag/rag-13-notes.webp" alt="Handwritten notes about the capstone: An endpoint is a path plus a method, like GET /search. GET reads with a query string; POST sends a body. FastAPI checks requests and answers 422 when they are wrong. Build the index once, not on every request. Return what the client shows, not everything you have. A real service usually keeps its vectors in a database." ai="true"}
One page of notes for this chapter.
:::
:::

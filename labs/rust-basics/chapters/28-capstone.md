:::step{type=story title="Windwatch goes online"}
The last step for Windwatch: the turbines stop writing log files and **send** their readings over the network as they
happen, and the control room asks for a turbine's summary whenever it wants one. Windwatch becomes a **web service**,
running all day, answering many requests at once, and refusing nonsense such as a 2.5 MW turbine claiming 9,999 kW.

Everything in this course comes together here: structs for the data, `Result` and `?` for errors, closures and iterators
for the numbers, `Arc` and `Mutex` (chapter 25) for data shared by many requests, async (chapter 26) for waiting on the
network, and serde (chapter 23), this time for JSON. The web framework is **axum**, built by the Tokio team.

:::mission
Accept readings with `POST /readings` and refuse impossible ones, then answer `GET /turbines/{id}/summary` with a summary
of that turbine's readings, or say that nobody has heard from it.
:::
:::

:::step{type=concept title="A request, a handler, an answer" file="28-capstone/examples/parts.rs" line="11-28"}
A web service waits for **requests** and answers each one. A request and its answer are short texts that travel over the
network:

| In a request | Example | Says |
|---|---|---|
| the method | `POST` | what you want: `GET` asks for something, `POST` hands something in |
| the path | `/parts` | what it is about |
| the body | `{"name":"bolt","count":40}` | the data. This format is called **JSON**: names and values in curly brackets |

The answer, often called the **response**, has a body, too, and before it a **status code**. The codes from 200 on mean that it
worked, like `201 Created`. The codes from 400 on mean that something is wrong with the request, like `404 Not Found`. From 500 on, the
problem is in the service itself.

In axum you write a function for each kind of request, a **handler**. The example is a service for the farm's store room, and
this handler counts a delivery of spare parts:

```rust
#[derive(Deserialize, Serialize)]
struct Part {
    name: String,
    count: u32,
}

/// How many pieces of each part are in the store room.
type Stock = Arc<Mutex<HashMap<String, u32>>>;

/// POST /parts: a delivery. 201 when it is counted, 422 for a delivery of nothing.
async fn deliver(State(stock): State<Stock>, Json(part): Json<Part>) -> StatusCode {
    if part.count == 0 {
        return StatusCode::UNPROCESSABLE_ENTITY;
    }
    let mut stock = stock.lock().unwrap();
    *stock.entry(part.name).or_default() += part.count;
    StatusCode::CREATED
}
```

A handler names in its parameters what it needs, and axum hands it over. Such parameters are called **extractors**:

| Parameter | axum hands over |
|---|---|
| `State(stock): State<Stock>` | what all requests share, here the stock |
| `Json(part): Json<Part>` | the body of the request, turned into a `Part` by serde |

Before the colon stands a pattern, as in a `match` (chapter 11): `Json(part)` takes the `Part` out of its `Json` wrapper. After the
colon stands the type.

- `type Stock = ...` gives a long type a short name. Many requests run at the same time, on several threads. So the map is
  inside an `Arc<Mutex<...>>`: every request has its own pointer to the one map, and only one request at a time may change it.
- `StatusCode::UNPROCESSABLE_ENTITY` is axum's name for status 422. It means: "I can read your request, but it makes no sense."
  Here, a delivery of nothing gets it.
- `stock.lock().unwrap()` waits until no other request has the stock. The guard is kept in a variable, so this request has the
  stock until the function ends.
- `entry(part.name)` is the place of this part in the map (chapter 14). `or_default()` puts the empty value of the map's type
  there if the place is new. For a number that is 0, and for a `Vec` it is an empty list.
- `StatusCode::CREATED` is status 201: the delivery is counted.
- The function is `async`, because axum runs every handler as a future. This one never has to wait, so it has no `.await`.
:::

:::step{type=concept title="Routes, and a program that stays on" file="28-capstone/examples/parts.rs" line="37-50"}
Which request goes to which handler? The **routes** say it:

```rust
fn app(stock: Stock) -> Router {
    Router::new()
        .route("/parts", post(deliver))
        .route("/parts/{name}", get(look_up))
        .with_state(stock)
}

#[tokio::main]
async fn main() -> anyhow::Result<()> {
    let listener = tokio::net::TcpListener::bind("0.0.0.0:3001").await?;
    println!("The store room is listening on http://localhost:3001");
    axum::serve(listener, app(Stock::default())).await?;
    Ok(())
}
```

- `.route("/parts", post(deliver))`: a `POST` to `/parts` calls `deliver`.
- `.route("/parts/{name}", get(look_up))`: a `GET` to `/parts/bolt` or `/parts/fuse` calls `look_up`, which you will read later in
  this chapter. `{name}` stands for one piece of a path, whatever it is.
- `.with_state(stock)` gives the stock to every handler that asks for `State`. Each of these methods takes the router, adds one
  thing and gives it back, so the calls can stand in a chain. That is a **builder** (chapter 9, "Go deeper").
- `bind("0.0.0.0:3001")` opens **port** 3001. The port number tells the services on one machine apart. The `0.0.0.0` in front of
  it lets other machines ask, too.
- `axum::serve(...)` answers requests until you stop the program.

Start it:

```bash run
cd /workspace/28-capstone && cargo run -q --example parts
```

```text
The store room is listening on http://localhost:3001
```

This terminal is now busy with the service. Open a **second terminal** with the **+** next to the Terminal tab. There, the
program `curl` can send a request and print the answer:

```bash run
curl -i --json '{"name":"bolt","count":40}' localhost:3001/parts
```

```text
HTTP/1.1 201 Created
content-length: 0
date: Wed, 23 Dec 2026 23:07:34 GMT
```

- `--json` makes it a `POST` with this text as its body, and tells the service that the body is JSON.
- `-i` shows not only the body of the answer. It also shows the status and the **headers**, which are lines that describe the
  answer, like its length.
- `localhost` is always the machine that you are on.

Now a delivery without a count, and then a delivery of nothing:

```bash run
curl -i --json '{"name":"bolt"}' localhost:3001/parts
```

```text
HTTP/1.1 422 Unprocessable Entity
content-type: text/plain; charset=utf-8
content-length: 99
date: Wed, 23 Dec 2026 23:07:34 GMT

Failed to deserialize the JSON body into the target type: missing field `count` at line 1 column 15
```

```bash run
curl -i --json '{"name":"bolt","count":0}' localhost:3001/parts
```

```text
HTTP/1.1 422 Unprocessable Entity
content-length: 0
date: Wed, 23 Dec 2026 23:07:34 GMT
```

Both answers are a 422, but they come from two places. The first body does not fit into a `Part`. So axum refused it by itself and
said why, and `deliver` was never called. The second body fits. It was `deliver` that refused it, with its `if`.

Go back to the first terminal and stop the service with **Ctrl+C**.
:::

:::step{type=example title="Windwatch's own routes" file="28-capstone/src/lib.rs" line="26-40"}
Windwatch's service is built in the same way. All of it is there already, except the inside of two handlers:

```rust
pub type Store = Arc<Mutex<HashMap<String, Vec<Reading>>>>;

pub fn app(store: Store) -> Router {
    Router::new()
        .route("/health", get(|| async { "ok" }))
        .route("/readings", post(add_reading))
        .route("/turbines/{id}/summary", get(summary))
        .with_state(store)
}
```

- The store keeps a **list** of readings for each turbine. The store room only had one number for each part.
- The handler of `/health` is a closure (chapter 20) that answers `ok` to everybody. Many services have such a route. A monitor
  calls it every few seconds to see whether the service is still alive.

Start it as it is:

```bash run
cd /workspace/28-capstone && cargo run -q
```

```text
Windwatch listening on http://localhost:3000
```

And in the second terminal:

```bash run
curl -i localhost:3000/health
```

```text
HTTP/1.1 200 OK
content-type: text/plain; charset=utf-8
content-length: 2
date: Wed, 23 Dec 2026 23:06:05 GMT

ok
```

```bash run
curl -i --json '{"turbine":"T12","wind_ms":7.5,"power_kw":140}' localhost:3000/readings
```

```text
HTTP/1.1 501 Not Implemented
content-length: 0
date: Wed, 23 Dec 2026 23:06:05 GMT
```

`501 Not Implemented` is honest. `add_reading` takes the reading, does nothing with it, and says so. Your first task changes that.
:::

:::step{type=task task=post_reading title="Your turn: accept a reading" file="28-capstone/src/lib.rs" line="42-48"}
Finish `add_reading`. A turbine sends one reading, and the service either keeps it or refuses it:

| The reading | Answer | In the store |
|---|---|---|
| T12 with 140 kW | `201 Created` | in T12's list |
| T12 again, with 305 kW | `201 Created` | in T12's list, after the first one. Both are kept |
| exactly 0 kW, or exactly 2,500 kW | `201 Created` | kept: a turbine that stands still, and full power |
| 9,999 kW | `422 Unprocessable Entity` | not kept: no turbine of this farm makes more than 2,500 kW |
| -50 kW | `422 Unprocessable Entity` | not kept: this service counts only power that a turbine makes, from 0 up |

(The idle turbine of chapter 9, whose meter showed -5 kW, has to send 0 here.) A refused reading leaves nothing behind in the
store, not even an empty list for its turbine.

The key in the store is the turbine's id, and the list holds the whole `Reading`. Every name that you need is in the example's
`deliver`. The two lines below the TODO only let the starter run: `let _ = ...` tells the compiler that the values are not used
yet, and `StatusCode::NOT_IMPLEMENTED` is the 501. Your code replaces both.

Then stop the service with Ctrl+C in the first terminal, and start it again:

```bash run
cd /workspace/28-capstone && cargo run -q
```

In the second terminal, this line sends five readings of a turbine T30 and prints the first line of each answer. (`-s` leaves out
curl's progress display, and `head -1` keeps only the first line.)

```bash run
for kw in 140 2500 0 9999 -50; do echo "$kw kW: $(curl -si --json '{"turbine":"T30","wind_ms":13,"power_kw":'$kw'}' localhost:3000/readings | head -1)"; done
```

You should see `201 Created` three times, and then `422 Unprocessable Entity` twice.

The usual slips, tried on this lab's machine:

- **The old service still runs.** A running program does not change when you change its code. You get `501 Not Implemented` until
  you stop it and start it again.
- **The id is given away too early.** You need the id for the key, and then the whole reading for the list. If the id has moved
  out of the reading, the compiler says "use of partially moved value: `reading`". Chapter 6 has the remedy.
- **The store is locked twice.** If the handler calls `lock()` again while it still has the first guard, it waits for itself, and
  `curl` never gets an answer. Lock once, and keep the guard in a variable.

Press **Check**. It sends nine readings from three turbines and then looks into the store.
:::

:::step{type=history title="From one web page to a web of services"}
:::before{title="Programs that could not talk"}
Before the web, two programs on different machines often talked through formats and protocols made for that one pair,
documented in binders, and understood by nothing else.
:::

Tim Berners-Lee's **HTTP** (**1991**) was meant for fetching documents, and turned out to suit programs too: a method,
a path, a status code. Roy Fielding's thesis (**2000**) described the style of "resources at paths, changed with
methods" as **REST**. Douglas Crockford popularised **JSON** (early **2000s**) as a lighter format than XML, and it
became the language web services speak. Status **422** comes from WebDAV (**1999**), an extension of HTTP for editing
files on a server. Since **RFC 9110** (**2022**) it is part of HTTP itself, with a new name, "Unprocessable Content".
(axum still prints the older one, "Unprocessable Entity".) In Rust, Sean
McArthur's **hyper** (**2014**) gave a fast HTTP implementation, and **axum** (**2021**) put a friendly layer on top,
where a handler is just a function and its parameters say what it needs.

:::solved
**A typed web service.** Requests are parsed into structs before your code sees them, and each handler's return type
says every answer it can give.
:::

:::timeline
- **1991** HTTP.
- **2000** REST.
- **2014** hyper, HTTP for Rust.
- **2021** axum.
- **2022** RFC 9110: HTTP's meaning, written down again.
:::

Tim Berners-Lee, who invented the web and HTTP at CERN in 1989 to 1991.

:::photo{src="/lesson-images/rust/berners-lee.webp" alt="Tim Berners-Lee, an older man with thinning grey hair and a headset microphone, in a dark jacket, on a stage with a pink screen behind him" credit="Amy Martin Photography" license="CC BY-SA 4.0" source="https://commons.wikimedia.org/wiki/File%3ASir_Tim_Berners-_Lee.jpg"}
Tim Berners-Lee at SXSW London, 2026.
:::
:::

:::step{type=concept title="An answer, or a 404" file="28-capstone/examples/parts.rs" line="30-35"}
The second handler of the store room answers a question: how many pieces of a part are there?

```rust
/// GET /parts/{name}: how many there are. 404 for a part that was never delivered.
async fn look_up(State(stock): State<Stock>, Path(name): Path<String>) -> Result<Json<Part>, StatusCode> {
    let stock = stock.lock().unwrap();
    let count = stock.get(&name).ok_or(StatusCode::NOT_FOUND)?;
    Ok(Json(Part { name, count: *count }))
}
```

- `Path(name)` is a third extractor. It hands over the piece of the path that stands where the route has `{name}`.
- The return type names two kinds of answers. `Ok(Json(...))` becomes a 200 with the struct as JSON. (`Part` has `Serialize` for
  that. `Deserialize` is for the other direction.) `Err(...)` becomes an answer with only a status.
- `stock.get(&name)` gives an `Option`. `ok_or(...)` makes a `Result` out of it: `Some(count)` becomes `Ok(count)`, and `None`
  becomes an `Err` with the value in the brackets. The `?` (chapter 15) returns that `Err` from the handler, and axum sends
  the 404.

Stop Windwatch in the first terminal with Ctrl+C, and start the store room there again. Every start begins with an empty stock.

```bash run
cd /workspace/28-capstone && cargo run -q --example parts
```

In the second terminal, deliver some bolts. Then ask for them, and for a part that never came:

```bash run
curl -i --json '{"name":"bolt","count":40}' localhost:3001/parts
```

```bash run
curl -i localhost:3001/parts/bolt
```

```text
HTTP/1.1 200 OK
content-type: application/json
content-length: 26
date: Wed, 23 Dec 2026 23:07:34 GMT

{"name":"bolt","count":40}
```

```bash run
curl -i localhost:3001/parts/fuse
```

```text
HTTP/1.1 404 Not Found
content-length: 0
date: Wed, 23 Dec 2026 23:07:34 GMT
```

**About the lock.** `lock()` gives an `Err` only if another request panicked while it had the stock. Then the numbers may be half
changed, so it is right that `unwrap()` stops this request, too. And there is one rule for async code: let go of such a lock
before every `.await`. While your request waits, all the others would wait for the lock. axum does not even accept such a handler.
We tried it, and the program did not compile.

When you are done, stop the store room with Ctrl+C.
:::

:::step{type=task task=summary_route title="Your turn: the summary route" file="28-capstone/src/lib.rs" line="50-56"}
Finish `summary`. The control room asks for one turbine, and gets a `Summary` as JSON:

| Field | Value |
|---|---|
| `turbine` | the id from the path |
| `readings` | how many readings this turbine has sent |
| `average_kw` | the average power of these readings |
| `underperforming` | how many of them are **weak**: less than 80% of what the power curve expects in that wind |

`expected_kw(wind_ms)` in the same file is the power curve of chapter 9. There, the rule needed a second condition for a turbine below
0 kW. Here it does not, because the service refuses such readings. If the turbine has never sent anything, the answer is
`404 Not Found`.

For example, T12 sends 140 kW at 7.5 m/s and 305 kW at 7.9 m/s. The curve expects 312.5 and about 403 kW there, and 80% of that is
250 and about 323 kW. So both readings are weak.

Start Windwatch in the first terminal, and send these two readings from the second one:

```bash run
cd /workspace/28-capstone && cargo run -q
```

```bash run
curl -i --json '{"turbine":"T12","wind_ms":7.5,"power_kw":140}' localhost:3000/readings
```

```bash run
curl -i --json '{"turbine":"T12","wind_ms":7.9,"power_kw":305}' localhost:3000/readings
```

```bash run
curl -s localhost:3000/turbines/T12/summary
```

You should see `{"turbine":"T12","readings":2,"average_kw":222.5,"underperforming":2}`.

The usual slip, tried on this lab's machine: dividing the sum by the number of readings as it is. `len()` gives a whole number, and
the compiler says "cannot divide `f64` by `usize`". Chapter 7 had the same average to work out.

Press **Check**. It uses two turbines with seven readings, and asks for a third one that is unknown.
:::

:::step{type=try title="Windwatch, live"}
Now the whole story once more, from an empty store. Stop the service, start it again, and use the second terminal for the
rest:

```bash run
cd /workspace/28-capstone && cargo run -q
```

T12 sends two readings:

```bash run
curl -si --json '{"turbine":"T12","wind_ms":7.5,"power_kw":140}' localhost:3000/readings | head -1
```

```text
HTTP/1.1 201 Created
```

```bash run
curl -si --json '{"turbine":"T12","wind_ms":7.9,"power_kw":305}' localhost:3000/readings | head -1
```

```text
HTTP/1.1 201 Created
```

Then two faulty ones arrive. The first has an impossible power. In the second, the program of the turbine writes `wind` and not
`wind_ms`:

```bash run
curl -i --json '{"turbine":"T12","wind_ms":8.1,"power_kw":9999}' localhost:3000/readings
```

```text
HTTP/1.1 422 Unprocessable Entity
content-length: 0
date: Wed, 23 Dec 2026 23:06:43 GMT
```

```bash run
curl -i --json '{"turbine":"T12","wind":8.1}' localhost:3000/readings
```

```text
HTTP/1.1 422 Unprocessable Entity
content-type: text/plain; charset=utf-8
content-length: 101
date: Wed, 23 Dec 2026 23:06:43 GMT

Failed to deserialize the JSON body into the target type: missing field `wind_ms` at line 1 column 28
```

The control room asks for T12, and for a turbine that has never sent anything:

```bash run
curl -s localhost:3000/turbines/T12/summary
```

```text
{"turbine":"T12","readings":2,"average_kw":222.5,"underperforming":2}
```

```bash run
curl -si localhost:3000/turbines/T99/summary | head -1
```

```text
HTTP/1.1 404 Not Found
```

**Your** rule refused the 9,999 kW. serde refused the reading with the wrong name, before your handler was called, and its message
names the missing field. Neither of them is in the summary. T12 made much less than the wind allows, twice, so it is the turbine to
send the North crew to.

:::diagram{name="rs-capstone"}
A POST and a GET travel through the router to their handlers, which lock the one shared store.
:::
:::

:::step{type=example title="A test without a network" file="28-capstone/examples/parts.rs" line="52-66"}
Trying a service by hand with `curl` gets tiring. A test can send a request, too, and it needs no running service. The example ends
with one:

```rust
#[cfg(test)]
mod tests {
    use super::*;
    use axum::body::Body;
    use axum::http::Request;
    use tower::ServiceExt; // brings oneshot

    #[tokio::test]
    async fn a_part_that_never_came_is_a_404() {
        let request = Request::get("/parts/fuse").body(Body::empty()).unwrap();
        let answer = app(Stock::default()).oneshot(request).await.unwrap();
        assert_eq!(answer.status(), StatusCode::NOT_FOUND);
    }
}
```

```bash run
cd /workspace/28-capstone && cargo test -q --example parts
```

```text
running 1 test
.
test result: ok. 1 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.00s
```

- `#[tokio::test]` is `#[test]` (chapter 22) for an `async fn`.
- `Request::get(...)` builds the request that `curl` would send. A `GET` has no body, so `Body::empty()`.
- `app(Stock::default())` is the whole service, with an empty stock of its own.
- `oneshot(request)` hands the request straight to the routes and gives back the answer. It comes from the crate `tower`. No port is
  opened, so many such tests can run at once.

Check tests your service in the same way.
:::

:::step{type=try title="On your own: one more route" file="28-capstone/src/lib.rs" line="34-40"}
One wish of the control room is still open, and this time there is no Check and no TODO. It wants to know which turbines have sent
anything at all:

| Request | When | Answer |
|---|---|---|
| `GET /turbines` | T12, T07 and T12 again have sent readings | `200 OK` with `["T07","T12"]`: each id once, sorted |
| `GET /turbines` | the store is empty | `200 OK` with `[]` |

You know nearly all of it: a route in `app`, a new `pub async fn` that asks for the state, a sorted list. Two things are new. A map's
`keys()` hands out its keys, like `iter()` does with the items of a list (chapter 21). And `Json` can carry a `Vec<String>`, which
becomes a JSON list.

You can see for yourself whether it works. Restart the service, send some readings, and ask:

```bash run
curl -i localhost:3000/turbines
```

Without the route, axum answers `404 Not Found`. If you like, write a test for it as well, in a new file
`28-capstone/tests/turbines.rs`. There, `use ch28_capstone::{app, Store};` brings in your service (chapter 22).

One warning. When something about a handler does not fit, the compiler's message is long and begins with
``the trait bound `fn(...) -> _ {turbines}: Handler<_, _>` is not satisfied``. It points at the route, but the mistake is in the
function. The usual reasons: `Json(...)` is not the last parameter, the return type is nothing that axum can send, or a lock is still
held at an `.await`.

One way to write the route is further down, in "Go deeper: a service in production".
:::

:::step{type=predict title="Guess first"}
:::question
T12 has sent two readings. You stop the service with Ctrl+C, start it again, and ask for T12's summary. What does it answer?
:::
- [x] `404 Not Found`, because the store lived in the old program's memory
- [ ] The same summary as before, because the readings were answered with 201
- [ ] `500 Internal Server Error`, because the stop came in the middle of the work
:::explain
We tried it, and the answer was `HTTP/1.1 404 Not Found`. The map is a value in the program's memory, and it is gone when the program
ends. "Go deeper" says what real services do about that.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why is the store an `Arc<Mutex<...>>` and not an `Rc<RefCell<...>>`?
:::
- [ ] A `RefCell` cannot hold something as big as a `HashMap`
- [ ] It answers faster when only one request comes at a time
- [x] Requests run on several threads at the same time
:::explain
Chapter 25 showed it: the compiler does not let an `Rc` go to another thread, because its counter is not safe there. `Arc` and
`Mutex` do the same two jobs for several threads.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
In `look_up`, what happens at `ok_or(StatusCode::NOT_FOUND)?` when the part is not in the map?
:::
- [ ] The program panics, and the service stops for everybody
- [x] The handler ends there, and the answer is a 404
- [ ] The handler waits there until somebody delivers the part
:::explain
`ok_or` turns the `None` into an `Err`, and `?` returns it, as in chapter 15. The error type of this handler is a `StatusCode`, so
axum knows how to send it. The service goes on with the next request.
:::
:::

:::step{type=deep-dive title="Go deeper: a service in production"}
**One way to write `GET /turbines`.** Your own may look different and be just as good:

```rust
/// GET /turbines: the ids of all turbines that have sent something, sorted.
pub async fn turbines(State(store): State<Store>) -> Json<Vec<String>> {
    let mut ids: Vec<String> = store.lock().unwrap().keys().cloned().collect();
    ids.sort();
    Json(ids)
}
```

The route for it is `.route("/turbines", get(turbines))`. `keys()` gives references, and `cloned()` makes a copy of each id, so that
the list owns its texts. The lock is free again at the end of that line.

**A real database.** The `HashMap` is lost when the service stops. The crate `sqlx` talks to PostgreSQL asynchronously, and it
can compare your SQL with the real tables while your program is being compiled.

**Layers.** The crate `tower-http` adds logging, compression, size limits and time limits to every route, with a line for each:
`.layer(TimeoutLayer::with_status_code(StatusCode::REQUEST_TIMEOUT, Duration::from_secs(10)))`.

**Shipping it.** `cargo build --release` makes one file. For this service we measured 2.2 MB, and in the fastest of ten starts the
first answer came after 2 milliseconds. To run, it needs only the C library of the system, or nothing at all when it is built for the
`musl` target. So a container image for it can be very small.
:::

:::step{type=deep-dive title="You finished Rust from zero"}
Twenty-eight chapters ago Windwatch was one `println!`. Since then you have built:

| Part | Windwatch learned to... | With |
|---|---|---|
| First steps | compute a turbine's power and a day of readings | variables, types, functions, loops |
| Ownership | pass logs around without copies or leaks | ownership, borrowing, slices |
| Shaping data | describe turbines, states and faults | structs, enums, match, modules |
| Collections and errors | keep a farm's readings and report bad ones | Vec, HashMap, Result, ?, error types |
| Abstractions without cost | work with any sensor and any rule, fast | generics, traits, lifetimes, closures, iterators, tests |
| Real programs | run as a tool, in parallel, over the network, as a service | clap, Rc, threads, async, axum |

**Your next project.** You need nobody's starter for it. This makes a project with everything that this chapter used, and it works in
this lab, too:

```bash run
cd ~ && cargo new my-service && cd my-service && cargo add axum && cargo add tokio --features full && cargo add serde --features derive && cargo run -q
```

The program in it only says `Hello, world!` so far, and Cargo warns that `axum` is not used yet. That is true: the rest of
`src/main.rs` is up to you. On your own computer, install Rust first, from [rustup.rs](https://rustup.rs) (chapter 1). There,
`cargo add` can fetch every crate on crates.io.

**Giving it to others.** A finished program is one file, the one that `cargo build --release` makes. A library, or a tool for
other Rust programmers, goes to crates.io. Cargo packs it first, and you can watch that here:

```bash run
cd ~/my-service && cargo package --allow-dirty
```

```text
warning: manifest has no description, license, license-file, documentation, homepage or repository
  |
  = note: see https://doc.rust-lang.org/cargo/reference/manifest.html#package-metadata for more info
   Packaging my-service v0.1.0 (/home/learner/my-service)
    Packaged 4 files, 13.5KiB (4.1KiB compressed)
   Verifying my-service v0.1.0 (/home/learner/my-service)
...
```

(Shortened with "...".) Cargo put four files into one package, unpacked it in another place, and built it there. So it is sure
that nothing is missing. (`--allow-dirty` means "I know that I have not committed these files to Git yet".) The warning names
what other people will ask for. crates.io insists on two of these lines in `Cargo.toml`, `description` and `license` (or
`license-file`, for a text of your own).

The upload needs the internet and an account, so it is for your own computer. Log in on crates.io with a GitHub account, confirm
your email address, and create an API token in the settings of your account. Then:

```bash
cargo login               # paste the token; keep it secret, like a password
cargo publish --dry-run   # packs and builds, and uploads nothing
cargo publish
```

Think before the last line. A name can be taken only once, and a version that is published stays: you can add a newer one, but
you cannot overwrite it.

**What this course left out.** Two things stand in most books about Rust, and not here. You can write Rust for a long time before
you need them, but you should know what they are for.

- **`unsafe`.** Some things the compiler cannot check: following a raw address in memory, calling a library written in C, talking to
  a device. A block with the word `unsafe` in front of it allows such actions, five kinds of them, and nothing else. The borrow
  checker stays on. The word means "here I promise, and not the compiler, that the memory is used correctly". `Vec`, `Rc` and `Mutex`
  have such blocks inside, and a safe surface around them, so you have used them since chapter 6 without noticing.
- **Macros of your own.** A function takes a fixed number of inputs. `println!` and `vec!` take as many as you like, because a macro
  writes code before the compiler reads it. With `macro_rules!` you write one yourself: a pattern on the left, the code to write on
  the right. `#[derive(Serialize)]` is another kind, a small program that reads your struct and writes an `impl` for it. Macros are
  harder to read than functions, so try a function first, then a generic, and a macro only when neither can do it.

Both have a place in the Book below, in its chapter "Advanced Features".

**Where to go next.** **The Rust Programming Language** (the free official book, "the Book") goes deeper into every chapter
here; **Rust by Example** is the same ideas as short programs; **Rustlings** is small exercises in your own terminal. For
async services, the **Tokio tutorial**. And read other people's code: ripgrep and the crates you used here are open source,
and written in the Rust you now know.
:::

:::step{type=recap}
You can now:

- build a web service with axum: routes, handlers and extractors;
- share data between requests with `Arc<Mutex<...>>`, and let go of the lock in time;
- answer with the right status code: 201, 404 and 422, with `?` turning a missing value into an answer;
- trust serde to refuse a body that does not fit, before your code runs;
- try a service with `curl`, and test it without a network;
- start a project of your own, and pack it for others.

That is the end of the course. Windwatch is a real program now, and so is everything you write next.

:::photo{src="/lesson-images/rust/rs-28-notes.webp" alt="Handwritten notes about a web service: Router: path -> handler; State, Json, Path = extractors; Arc of Mutex: shared store; 201 created, 404, 422; ? turns errors into responses" ai="true"}
One page of notes for this chapter.
:::
:::

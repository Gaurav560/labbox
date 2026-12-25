:::step{type=story title="The Shop API is not alone"}
A real backend talks to other systems all day: a supplier's API for stock levels, a payment provider to charge
cards, a courier's API for delivery times, an SMS service for order updates. Each of those calls goes over the
network, to a server you do not control. It can be fast, slow, down, or answer something unexpected.

This chapter calls another service with Spring's **`RestClient`**, and, just as important, handles the ways it can
fail. You will run a pretend supplier yourself, in its own terminal, make it misbehave, and watch your API stay calm.
That is a real production skill: most outages in connected systems start with one slow dependency.

:::mission
Read the supplier's stock over HTTP, treat "not stocked" as 0, and answer 503 quickly when the supplier is too slow.
:::
:::

:::step{type=concept title="Your app as a client"}
Since chapter 1, curl has been the client and your app the server. Now your app plays **both** roles in one
request:

```text
curl  ->  Shop API (server)  ->  supplier (server)
          Shop API (client)  <-  supplier's JSON
curl  <-  Shop API's answer
```

A customer asks the Shop API "how many kulfis can the supplier deliver?". The Shop API cannot know; it **asks the
supplier** with its own HTTP request, waits for the answer, and builds its response from it. Everything you know
about HTTP (methods, paths, status codes, JSON) applies, from the other side.

The supplier's API (pretend, but realistic) works like this:

```text
GET /stock/KUL-1     ->  200  {"sku": "KUL-1", "available": 120}
GET /stock/MISSING   ->  404  (the supplier does not stock it)
```
:::

:::step{type=concept title="RestClient"}
**`RestClient`** is Spring's HTTP client. Spring Boot provides a **`RestClient.Builder`** bean, already set up with the
same Jackson JSON handling as your controllers. It comes with a starter of its own, `spring-boot-starter-restclient`,
which is in this chapter's `pom.xml`. (Before Spring Boot 4, it was part of the web starter.)

Here a program asks a weather service for today's temperature:

```java
RestClient http = builder.baseUrl("https://weather.example").build();

Forecast f = http.get()                       // prepare a GET request...
        .uri("/today/{city}", "Pune")         // ...to /today/Pune (the placeholder is filled in, safely encoded)
        .retrieve()                           // "I want the response" (nothing is sent yet)
        .body(Forecast.class);                // now send it, and read the JSON answer into a record
```

Read it as a sentence: get, from this URI, retrieve the response, and give me its body as a `Forecast`.
`body(...)` is `@RequestBody` (chapter 12) in reverse: Jackson turns the service's JSON into your record, matching
fields by name. Extra fields are ignored.

**The last step is the one that sends the request.** `get()`, `uri(...)` and `retrieve()` only prepare it. When you do
not need a body, end with `.toBodilessEntity()`: it sends the request too, and gives you the status and the headers.
End with `.retrieve()`, and nothing is sent at all. We tried it on our lab machine: no error, and not one line in the
other server's log.

When the answer is **not** a success, that last step throws:

- **4xx**: `HttpClientErrorException` (for 404 specifically, `HttpClientErrorException.NotFound`);
- **5xx**: `HttpServerErrorException`;
- **no answer at all** (connection refused, timeout): `ResourceAccessException`.

All three are kinds of **`RestClientException`**, so you can catch them separately or together.

**Sending** JSON works the same way. A `body(...)` before `retrieve()` is what you send, the one after it is what you
get back:

```java
Saved saved = http.post()
        .uri("/reports")
        .body(new Report("Pune", "rain"))     // this record goes out as JSON
        .retrieve()
        .body(Saved.class);                   // and this one is made from the answer
```
:::

:::step{type=try title="Start the pretend supplier" file="29-calling-services/supplier/FakeSupplier.java"}
The project includes a small **fake supplier**, `supplier/FakeSupplier.java`, on the right. It is a tiny HTTP server
on port **9099**: any sku has 120 available, `MISSING` answers 404, and `SLOW` takes **3 seconds** to answer.

You need three terminals for this chapter (use **+** to open them). In **Terminal 1**, start the supplier (Java can
run a single source file directly):

```bash run
cd /workspace/29-calling-services/supplier && java FakeSupplier.java
```

```text
Fake supplier listening on port 9099. Stop it with Ctrl+C.
```

Leave it running. In **Terminal 2**, build and start the Shop API (its `supplier.base-url` setting points to
`http://localhost:9099`):

```bash run
cd /workspace/29-calling-services && mvn -q -o package -DskipTests && java -jar target/calling-services.jar
```

In **Terminal 3**, ask the Shop API about kulfi:

```bash run
curl -i localhost:8080/supplier-stock/KUL-1
```

```text
HTTP/1.1 200
Content-Type: application/json
Transfer-Encoding: chunked
Date: Wed, 23 Dec 2026 21:09:18 GMT

{"available":-1,"sku":"KUL-1"}
```

`-1`: the client code is not written yet, and the supplier's terminal shows nobody called it. (That is our lab
machine's answer. The two keys may come in either order.)
:::

:::step{type=example title="Worked example: a weather client"}
Here is a complete client for a different service, a weather API:

```java
@Component
public class WeatherClient {

    public record Forecast(String city, int celsius) { }

    private final RestClient http;

    public WeatherClient(RestClient.Builder builder, @Value("${weather.base-url}") String baseUrl) {
        this.http = builder.baseUrl(baseUrl).build();
    }

    public int celsius(String city) {
        Forecast f = http.get().uri("/today/{city}", city).retrieve().body(Forecast.class);
        return f.celsius();
    }
}
```

- The client is a **bean**, so controllers and services inject it like anything else.
- The base URL is a **setting** (chapter 7): tests, your laptop and production each point it somewhere else.
- The constructor builds the `RestClient` once; every call reuses it.
- `celsius(...)` asks, and picks the one number it needs out of the answer.
:::

:::step{type=task task=fetch_stock title="Your turn: read the supplier's stock" file="29-calling-services/src/main/java/com/shop/supplier/SupplierClient.java" line="23-29"}
In `29-calling-services/src/main/java/com/shop/supplier/SupplierClient.java`, make `available(sku)` call
**`GET /stock/{sku}`** on the supplier, read the JSON into **`SupplierStock`**, and return its **`available`**.

The supplier must still run in Terminal 1. If you have stopped it, start it again there:

```bash run
cd /workspace/29-calling-services/supplier && java FakeSupplier.java
```

In Terminal 2, stop the Shop API with Ctrl+C, build it and start it again:

```bash run
cd /workspace/29-calling-services && mvn -q -o package -DskipTests && java -jar target/calling-services.jar
```

Then ask again in Terminal 3:

```bash run
curl localhost:8080/supplier-stock/KUL-1
```

```text
{"available":120,"sku":"KUL-1"}
```

And in Terminal 1, the supplier says `Supplier: someone asked for KUL-1`. Two servers just talked. (Both lines are
what our lab machine showed.) Press **Check**.

Usual slips:

- The chain ends with `.retrieve()`. It compiles, but nobody asks the supplier (see the RestClient step).
- `.body(...)` without `.retrieve()` before it. That does not compile (`cannot find symbol`, `method body`): before
  `retrieve()` there is no answer to read yet.
- `.uri("/stock/" + sku)`, glued together. It works for simple skus, but the placeholder form encodes odd characters
  safely.
- A `SupplierStock` whose field names differ from the JSON, for example `stock` instead of `available`. The JSON then has
  no value for that `int`, and Jackson refuses to invent one (chapter 12). The answer is 500, and the log says
  ``Cannot map `null` into type `int` ``.
:::

:::step{type=concept title="When the other side says no: 404"}
Now ask about something the supplier does not stock:

```bash run
curl -i localhost:8080/supplier-stock/MISSING
```

On our lab machine:

```text
HTTP/1.1 500
Content-Type: application/json
Transfer-Encoding: chunked
Date: Wed, 23 Dec 2026 23:00:42 GMT
Connection: close

{"timestamp":"2026-12-23T23:00:42.030Z","status":500,"error":"Internal Server Error","path":"/supplier-stock/MISSING"}
```

The supplier answered 404, so `body(...)` threw `HttpClientErrorException.NotFound`, nobody caught it, and your
API answered **500**. But for this supplier, 404 is a perfectly normal answer: "we do not stock that". It means
**0 available**, not "the server broke".

This is a decision you make for every call to another service: **what does each of its answers mean for you?**
Here: 200 means "use the number", 404 means "0". You express it with a `try`/`catch` around the call.

The weather client has the same question to answer. Its service sends 404 for a city it does not know. Zero degrees would
be a lie there, so this method answers with an empty `Optional`:

```java
public Optional<Integer> celsius(String city) {
    try {
        Forecast f = http.get().uri("/today/{city}", city).retrieve().body(Forecast.class);
        return Optional.of(f.celsius());
    } catch (HttpClientErrorException.NotFound e) {       // the 404, and only the 404
        return Optional.empty();
    }
}
```

`HttpClientErrorException` comes from `org.springframework.web.client`. Every other failure is not caught here and goes
on to the caller. That is right: a 500 or a timeout does not mean "unknown city", it means "we do not know".
:::

:::step{type=concept title="Timeouts: never wait forever"}
The most dangerous answer is **no answer**. Try the slow item (the supplier waits 3 seconds), and let curl measure the
time:

```bash run
curl -i -w "\ntook %{time_total}s\n" localhost:8080/supplier-stock/SLOW
```

Your request waits the full 3 seconds (on our lab machine: `took 3.025300s`). Now imagine the supplier is having a bad
day and *every* call takes 30 seconds. Each waiting request holds one of Tomcat's worker threads (at most 200 by
default, chapter 10). Within a minute, all 200 are waiting on the supplier, and the Shop API stops answering
**everyone**, even customers who just want the product list. One slow dependency has taken your whole app down. This is
one of the most common real outages.

The defence is a **timeout**: a limit on how long to wait. After that, give up, and answer quickly. The weather client
sets its limits in the constructor, on the part of `RestClient` that opens the connections, the **request factory**:

```java
SimpleClientHttpRequestFactory factory = new SimpleClientHttpRequestFactory();
factory.setConnectTimeout(Duration.ofSeconds(2));   // the longest time to get connected
factory.setReadTimeout(Duration.ofSeconds(5));      // the longest time to wait for the answer
this.http = builder.baseUrl(baseUrl).requestFactory(factory).build();
```

(`SimpleClientHttpRequestFactory` comes from `org.springframework.http.client`, `Duration` from `java.time`.) How long is
right? Longer than the service needs on a normal day, and as short as your own caller can accept. The weather is fetched
at night, when nobody waits for it, so five seconds do no harm. A customer in front of a shop page will not wait that
long.

When the time is up, the call throws `ResourceAccessException`. Your API then answers **503 Service Unavailable**,
which means "I am fine, but something I depend on is not, try again later". That is honest, and fast.

:::trace{title="GET /supplier-stock/SLOW, with and without a timeout"}
| time | no timeout | 1 second read timeout |
|---|---|---|
| 0 s | request sent to the supplier | request sent to the supplier |
| 1 s | still waiting, thread busy | timeout: ResourceAccessException |
| 1 s | still waiting, thread busy | the Shop API answers 503; the thread is free |
| 3 s | the supplier answers at last | (long done) |
:::
:::

:::step{type=task task=handle_supplier_errors title="Your turn: not stocked, down, or too slow" file="29-calling-services/src/main/java/com/shop/supplier/SupplierClient.java"}
Three changes:

1. In **`SupplierClient.available`**: when the supplier answers **404**, return **0**. Every other failure must still
   reach the caller.
2. In **`SupplierClient`'s constructor**: wait at most **1 second** for the supplier's answer, and at most 1 second for
   the connection.
3. In **`SupplierController`**: when the client throws a **`RestClientException`** (supplier down, broken or too slow),
   answer **503** instead of 500. A `ResponseEntity` can carry any status and a body (chapter 13). The body is up to you;
   ours says `{"sku":"SLOW","error":"Supplier unavailable"}`.

New imports, first for `SupplierClient.java`, then for `SupplierController.java`:

```java
import java.time.Duration;
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.web.client.HttpClientErrorException;
```

```java
import org.springframework.http.HttpStatus;
import org.springframework.web.client.RestClientException;
```

In Terminal 2, stop the Shop API with Ctrl+C, build it and start it again:

```bash run
cd /workspace/29-calling-services && mvn -q -o package -DskipTests && java -jar target/calling-services.jar
```

Then try the cases in Terminal 3, the healthy one too:

```bash run
curl localhost:8080/supplier-stock/KUL-1; echo; curl -i localhost:8080/supplier-stock/MISSING; echo; curl -i -w "\ntook %{time_total}s\n" localhost:8080/supplier-stock/SLOW
```

You should see `"available":120`, then `200` with `"available":0`, then `503` after about **1 second**, not 3 (on our lab
machine: `took 1.009319s`). Finally, stop the supplier (Ctrl+C in Terminal 1) and ask for kulfi once more: still a calm
`503`. All these answers are what our lab machine gave. Press **Check**.

Usual slips:

- The request factory is made, but not given to the builder: `.requestFactory(factory)` is easy to forget. The slow call
  then still takes 3 seconds.
- `setReadTimeout(1)`. A bare number counts **milliseconds**, and then even a healthy supplier is too slow.
- Only the read timeout is set. Its clock starts when the connection is there. A computer that never opens the connection
  still holds your thread: `setConnectTimeout` is the limit for that.
- `HttpClientErrorException` caught in the controller instead of `RestClientException`. A timeout is not a client error,
  so it still becomes a 500.
- 0 for *every* error. Then "supplier down" looks like "out of stock".

One more line belongs in that branch of the controller: a **WARN** line with the reason (chapter 27). The customer only
needs to know "not now", but you will want to know tomorrow whether the supplier was down or too slow. Our finished
version writes `log.warn("Supplier failed for {}: {}", sku, e.getMessage())`.
:::

:::step{type=try title="Ask ahead of time: a job on a clock" file="29-calling-services/src/main/java/com/shop/supplier/StockWatch.java" line="26-35"}
Your API now stays calm on a bad day. But look at a good day too. Say the shop's start page shows how many kulfis and samosas
the supplier has. Ten thousand customers open the page, so the supplier is asked ten thousand times, and every customer
waits for its answer. And yet the number hardly changes from one second to the next.

So turn it around. The app asks **ahead of time**, every ten seconds, and remembers the answer. A customer gets the
remembered number at once. For this you need a method that no request calls. A clock calls it: a **scheduled job**.

Most of it is there already. `StockWatch`, on the right, asks for the shop's favourites and keeps the numbers. When the
supplier fails, the last number stays:

```java
    public void ask() {
        for (String sku : FAVOURITES) {
            try {
                known.put(sku, supplier.available(sku));
            } catch (RestClientException e) {
                log.warn("Supplier failed for {}, the last number stays: {}", sku, e.getMessage());
            }
        }
    }
```

`FavouritesController` answers `GET /favourites` with the numbers that are known. Right now that is `{}`, because nobody ever
calls `ask()`. Two annotations change that.

**1. Give the method its clock.** In `StockWatch.java`, above `public void ask()`:

```java
    @Scheduled(fixedDelay = 10, timeUnit = TimeUnit.SECONDS)
```

```java
import java.util.concurrent.TimeUnit;
import org.springframework.scheduling.annotation.Scheduled;
```

It means: run once right after the start, and then again whenever ten seconds have passed since the last run ended.

**2. Switch the clocks on.** Spring looks for such methods only when you ask for it. In `ShopApiApplication.java`, above the
class:

```java
@EnableScheduling
```

```java
import org.springframework.scheduling.annotation.EnableScheduling;
```

The supplier must run again, in Terminal 1:

```bash run
cd /workspace/29-calling-services/supplier && java FakeSupplier.java
```

Build the Shop API and start it again in Terminal 2:

```bash run
cd /workspace/29-calling-services && mvn -q -o package -DskipTests && java -jar target/calling-services.jar
```

And ask in Terminal 3, twice:

```bash run
curl -w "\ntook %{time_total}s\n" localhost:8080/favourites
```

The second time, our lab machine said:

```text
{"SAM-1":120,"KUL-1":120}
took 0.003578s
```

(The first request after a start is always slower; ours took 0.05 seconds. The two favourites may come in either order.)

Then only watch for a while. Every ten seconds the supplier's terminal shows two more questions, and nobody has sent a
request. Now stop the supplier with Ctrl+C, wait ten seconds, and send the same request again. The customers still get their
answer at once. Only Terminal 2 tells you what is going on, in a thread called `scheduling-1`:

```text
WARN 6189 --- [shop-api] [   scheduling-1] com.shop.supplier.StockWatch             : Supplier failed for KUL-1, the last number stays: I/O error on GET request for "http://localhost:9099/stock/KUL-1": Connection refused (connect failed)
```

Start the supplier again, and the next run finds it. You need not do anything.

An answer that you keep and give out again is called a **cache**. Its price: the number can be ten seconds old. That is fine
for "about 120 left" on a start page. At the checkout it is not, and there you ask the supplier directly, as before. So
before you keep an answer, ask yourself how old it may be.

What you should know before you write a job at work:

- **All jobs share one thread**, unless you set `spring.task.scheduling.pool.size`. We gave a second job a pause of three
  seconds, and the first one had to wait for it every time. So the timeout from your last task helps here as well.
- **An exception does not stop the clock.** Spring writes it into the log, and the next run comes as planned.
- **Every copy of your app has its own clock.** With three copies, the job runs three times. For a question to the supplier
  that does no harm. For a job that sends out invoices, it does.
- **For a fixed time of day** there is `@Scheduled(cron = "0 0 6 * * *")`: every day at six, in the time zone of the machine
  (on servers often UTC). The six places are second, minute, hour, day, month and day of the week.
:::

:::step{type=predict title="Quick check (1 of 3)"}
:::question
Which exception does RestClient throw when the read timeout passes?
:::
- [ ] HttpClientErrorException
- [x] ResourceAccessException
- [ ] HttpServerErrorException
:::explain
Network problems, refused connections and timeouts are `ResourceAccessException`. Status codes from the other side
are `HttpClientErrorException` (4xx) and `HttpServerErrorException` (5xx).
:::
:::

:::step{type=predict title="Quick check (2 of 3)"}
:::question
Why is 503 better than 500 when the supplier is down?
:::
- [x] It says that the problem is temporary, so trying again later makes sense
- [ ] It says that the client's request was wrong
- [ ] A 500 cannot have a body with a message
:::explain
500 means "this service has a bug". 503 means "this service is fine, but cannot do this right now".
:::
:::

:::step{type=predict title="Quick check (3 of 3)"}
:::question
Without timeouts, a supplier starts taking 60 seconds per answer. What happens to `GET /products`, which never calls the supplier?
:::
- [ ] Nothing changes, because it never calls the supplier
- [ ] It answers 503, like every other request
- [x] It slows down or stops too, once every worker thread waits for the supplier
:::explain
Threads are shared. When enough requests wait on the slow supplier, none are left for anything else. Timeouts
protect the whole app, not just one endpoint.
:::
:::

:::step{type=deep-dive title="Go deeper: other clients, retries, circuit breakers, and caches"}
**Other clients you will meet.** `RestTemplate` is Spring's older HTTP client, and nearly every older project uses it. It
is deprecated since Spring Framework 7.1 and will be removed in version 8, so write new code with `RestClient`.
`WebClient` belongs to Spring's other, reactive web framework (WebFlux), where no thread ever waits. In an app like this
one, `RestClient` is the right choice.

**The timeout as a setting.** `spring.http.clients.connect-timeout=1s` and `spring.http.clients.read-timeout=1s` in
`application.properties` set the limits for every client that is built with Spring Boot's builder and has no request
factory of its own.

**Retries.** A short glitch often succeeds on a second try. Retry with a growing wait (1s, 2s, 4s), a few times at
most, and only for requests that are safe to repeat (GET, or calls with an idempotency key, chapter 30). Spring
Framework 7 has this built in: `@Retryable` on a method, switched on with `@EnableResilientMethods`.

**Circuit breakers.** If a service keeps failing, stop calling it for a while and answer at once instead: a
**circuit breaker** (Resilience4j) "opens" after repeated failures and "closes" again when the service recovers.
It stops you from hammering a struggling service.

**HTTP interfaces.** Spring can write the client for you. Declare an interface:

```java
public interface WeatherApi {

    @GetExchange("/today/{city}")
    Forecast today(@PathVariable String city);
}
```

Since Spring Boot 4, two lines more are enough. `@ImportHttpServices(group = "weather", types = WeatherApi.class)` on a
configuration class makes it a bean, and `spring.http.serviceclient.weather.base-url` in `application.properties` says
where the service lives. Spring builds the implementation, much like Spring Data builds repositories.

**Spring keeps answers too.** With `spring-boot-starter-cache` in the `pom.xml` and `@EnableCaching`, a method marked
`@Cacheable("stock")` runs only once for each sku, and after that Spring gives out the kept answer. The simple store it
starts with never forgets anything. For answers that must not get old, teams put Caffeine or Redis behind it, which can
throw an answer away after some seconds.

**Work after the answer.** With `@EnableAsync`, a call to a method marked `@Async` returns at once, and the method runs in
another thread. It is meant for work the customer need not wait for, like the mail after an order. Like `@Transactional`, it
works only when another bean makes the call (chapter 23).

**Testing clients.** The hidden check for this chapter starts its own fake supplier inside the test (with
`@DynamicPropertySource` to point `supplier.base-url` at it). WireMock is a popular library for exactly that.
:::

:::step{type=recap title="What you can do now"}
You can now call other services safely:

- Your app can be a **client**: `RestClient` from Spring Boot's `RestClient.Builder`, with the base URL as a setting.
- `http.get().uri("/path/{x}", x).retrieve().body(Type.class)` reads the answer into a record. The last step is the one
  that sends the request.
- Failures are exceptions: 4xx `HttpClientErrorException`, 5xx `HttpServerErrorException`, no answer
  `ResourceAccessException`, all `RestClientException`s. Decide what each answer **means** for you (404 = 0 here).
- **Always set timeouts**; one slow dependency can otherwise use up every thread.
- A failing dependency becomes a fast **503** from your API.
- **`@Scheduled`** (with `@EnableScheduling`) runs a method on a clock, without any request. A job can fetch answers ahead of
  time, so that customers never wait for another service.

:::photo{src="/lesson-images/spring/spring-29-notes.webp" alt="Sketchnote: Calling other services. Your app becomes a client, and every answer needs a meaning. Flow: RestClient GET, the supplier answers or not, you decide what each answer means, too slow gives a fast 503. Remember: the base URL is a setting; 4xx, 5xx and no answer become exceptions; always set timeouts; a failing dependency becomes a fast 503." ai="true"}
One page of notes for this chapter.
:::

Next, chapter 30, the capstone: a complete checkout, built by you, using everything from this course.
:::

:::step{type=story title="Seeing a server you cannot see"}
On your laptop, you watch the app in a terminal. On a production server, nobody watches anything. The app runs on
a machine you may never log into, maybe ten copies of it behind a load balancer, serving customers at 3 a.m. When a
customer says "my order failed", you have two ways to find out what happened: the app's **logs**, and its
**health**.

:::photo{src="/lesson-images/spring/cern-server-room.webp" alt="A large server room at CERN: long rows of metal racks under bright ceiling lights, with no person in sight" credit="Florian Hirzinger" license="CC BY-SA 3.0" source="https://commons.wikimedia.org/wiki/File:CERN_Server_03.jpg"}
A server room at CERN. Rows of machines, and nobody watching a terminal: logs and health checks are how you see inside.
:::

Spring Boot has both built in. Logging, through **SLF4J** and **Logback**, writes structured, filterable log lines.
**Actuator**, which you added in chapter 2, exposes operational endpoints like `/actuator/health`. This chapter
teaches you to use both the way production teams do.

:::mission
Replace a `System.out.println` with a proper WARN log line, and expose the health and info endpoints.
:::
:::

:::step{type=concept title="Why not System.out.println?"}
The word **log** comes from the sea. Sailors measured a ship's speed by throwing a wooden log overboard on a knotted
rope, and wrote the result, with the time, in the ship's **log book**. Every app's log is that book: what happened,
and when.

:::photo{src="/lesson-images/spring/ships-log.webp" alt="The cloth-bound log book of the ship Belgica from the Belgian Antarctic Expedition of 1897, with a label on the cover" credit="Till.niermann" license="CC BY 3.0" source="https://commons.wikimedia.org/wiki/File:Belgica_Ship%27s_log.jpg"}
The log book of the Belgica, Antarctic expedition, 1897: a record of what happened, and when, which is what an
app's log is too.
:::

`System.out.println("out of stock " + sku)` writes one bare line. Compare it with a line from a **logger**:

```text
2026-12-23T22:51:06.272Z  WARN 19518 --- [shop-api] [nio-8080-exec-2] com.shop.stock.StockService              : Out of stock: SAM-1
```

(That is the line this chapter's finished project wrote on our lab machine.) Every part of it is useful:

- **When**: an exact timestamp, so you can match it with the customer's "at 14:02". (The `Z` means the time is
  in UTC, the world's reference time zone.)
- **How serious**: the **level**, `WARN`.
- **Which app** (`[shop-api]`, your `spring.application.name` from chapter 0), and which process (`19518`, the
  process id the operating system gave the app).
- **Which thread**: `nio-8080-exec-2`, a Tomcat request thread (chapter 10). All lines of one request share it.
- **Which class** wrote it: `com.shop.stock.StockService`.
- **The message**.

And because every line has a level, you can **choose** what to keep: everything on your laptop, only warnings and
errors in production, and an alert to your phone for every `ERROR`. `println` has none of that: no level, no time,
no class, and no way to switch it off.

:::

:::step{type=concept title="Log levels"}
There are five levels, from the chattiest to the most serious:

- **TRACE**: extremely detailed, step-by-step internals. You saw Spring's TRACE log in chapter 10.
- **DEBUG**: details useful while developing or investigating ("loaded 3 prices", "cache miss for KUL-1").
- **INFO**: normal, important events ("Started ShopApiApplication", "order 4711 placed").
- **WARN**: something unusual that the app handled, but someone may want to know ("out of stock", "retrying a
  slow supplier").
- **ERROR**: something failed and needs attention ("payment provider unreachable", an unexpected exception).

You set a **threshold** per package; only that level and the more serious ones are written. Spring Boot's
default is `INFO`. In `application.properties`:

```properties
# everything from your code, DEBUG and up
logging.level.com.shop=DEBUG
# Hibernate's SQL statements (like show-sql, but through the logger)
logging.level.org.hibernate.SQL=DEBUG
# everything else: only WARN and ERROR
logging.level.root=WARN
```

(In a `.properties` file, a comment needs a line of its own. Write it behind a value, as in
`logging.level.com.shop=DEBUG   # my code`, and it becomes part of the value. The app then stops at start-up, because
`DEBUG   # my code` is not a level.)

Choosing the right level is a skill. A good rule: in production, **INFO** should tell the story of what happened,
**WARN** should be rare enough that someone reads them, and **ERROR** should always mean someone must act.
:::

:::step{type=example title="Worked example: logging from a class"}
```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

@Service
public class PaymentService {

    private static final Logger log = LoggerFactory.getLogger(PaymentService.class);

    public void charge(String orderId, int paise) {
        log.info("Charging order {} for {} paise", orderId, paise);
        if (paise > 1_000_000) {
            log.warn("Large payment for order {}", orderId);
        }
    }
}
```

- **`Logger`** and **`LoggerFactory`** come from **`org.slf4j`**. SLF4J is the logging *interface* that most Java
  libraries use; **Logback** (from the starter, chapter 2) is the library that actually writes the lines.
- One logger per class, **`private static final`**, created with the class itself, so every line names its source.
- **`{}` placeholders**: SLF4J fills them from the arguments, in order. And it only builds the text **if the line
  will actually be written**, so a `DEBUG` line costs almost nothing when DEBUG is off. Never write
  `log.debug("total " + total)`: the `+` builds the string every time, even when the line is thrown away.
- To log an exception with its stack trace, pass it as the **last** argument: `log.error("Payment failed for {}",
  orderId, e)`.
:::

:::step{type=try title="Find the println" file="27-logging-and-health/src/main/java/com/shop/stock/StockService.java" line="13-20"}
`StockService.take`, on the right, prints with `System.out.println` when an item is out of stock. Start the app and
trigger it (the samosa stock starts at 0). In Terminal 1:

```bash run
cd /workspace/27-logging-and-health && mvn -q -o package -DskipTests && java -jar target/logging-and-health.jar
```

In a second terminal, take one samosa:

```bash run
curl -i -X POST localhost:8080/stock/SAM-1/take
```

The answer is `409`, with the text `Out of stock: SAM-1`: that is what the customer sees. Now look at Terminal 1. Below
the neat log lines, there is a bare one:

```text
out of stock SAM-1
```

No time, no level, no class. On a server producing thousands of lines a minute, nobody would ever find it, and no alert
could ever be set on it.
:::

:::step{type=task task=log_warning title="Your turn: a proper WARN line" file="27-logging-and-health/src/main/java/com/shop/stock/StockService.java" line="13-20"}
In `StockService`, turn the printed line into a log line:

1. Give the class a **logger** of its own, the way `PaymentService` has one in the example.
2. Replace the `println` with one **WARN** line. Its text is `Out of stock: ` and then the sku, for example
   `Out of stock: SAM-1`, and the sku gets into the text through a `{}` placeholder.

Stop the app with Ctrl+C. Build and start again in Terminal 1:

```bash run
cd /workspace/27-logging-and-health && mvn -q -o package -DskipTests && java -jar target/logging-and-health.jar
```

In the second terminal, take a samosa again, and then a mango kulfi, of which there are ten:

```bash run
curl -X POST localhost:8080/stock/SAM-1/take; echo; curl -X POST localhost:8080/stock/KUL-1/take
```

The log in Terminal 1 must show one new line for the samosa, and none for the kulfi. On our lab machine:

```text
2026-12-23T22:51:06.272Z  WARN 19518 --- [shop-api] [nio-8080-exec-2] com.shop.stock.StockService              : Out of stock: SAM-1
```

(Your time, process number and thread number will differ.) Press **Check**.

Usual slips:

- `Logger` imported from `java.util.logging` or `org.apache.logging.log4j` instead of `org.slf4j`. Then the class does
  not compile: `org.slf4j.Logger cannot be converted to ...`.
- `log.info` instead of `log.warn`: the line says `INFO`.
- `PaymentService.class` copied from the example: the line then names the wrong class, or the class does not compile.
- `"Out of stock: " + sku` instead of the placeholder. The line looks the same, but Java builds the text even when the
  line is not written.
:::

:::step{type=concept title="Actuator: is the app healthy?"}
A load balancer sits in front of your app's copies and spreads requests between them. It needs to know, every few
seconds, which copies are **healthy**, so it stops sending customers to a broken one. Kubernetes does the same to
decide when to restart a container. They ask the app itself, at **`/actuator/health`**.

:::diagram{name="actuator-endpoints"}
The load balancer calls health; people and dashboards read info and metrics.
:::

- **`/actuator/health`** answers `"status":"UP"` (with 200) when the app works, and `"status":"DOWN"` (with **503**)
  when it does not. Spring Boot adds a check for each thing the app depends on: with a database, the health includes
  "can I reach the database?". One part DOWN makes the whole status DOWN.
- **`/actuator/info`** shows facts you choose: app name, version, git commit, so you know exactly what is running.
- **`/actuator/metrics`** gives numbers: request counts and times, memory, database connections.

By default, only **health** is reachable over HTTP. The others can reveal internal details, so you expose them on
purpose. The log tells you how many are exposed:

```text
o.s.b.a.e.web.EndpointLinksResolver      : Exposing 1 endpoint beneath base path '/actuator'
```
:::

:::step{type=example title="Worked example: exposing and filling info"}
Which endpoints answer over HTTP is a setting: a list of names, with commas between them. A team that wants to read info
and metrics in the browser writes:

```properties
management.endpoints.web.exposure.include=info,metrics
```

Your own list **replaces** the default one. In this app `/actuator/health` now answers 404, because `health` is not in
the list.

The info endpoint is empty until something fills it. What fills it is called an **info contributor**, and each one has
a switch, `management.info.<its name>.enabled`. The contributor called `java` tells which Java runs the app:

```properties
management.info.java.enabled=true
```

On our lab machine, `curl localhost:8080/actuator/info` then answered (shortened):

```text
{"java":{"jvm":{...},"runtime":{...},"vendor":{"name":"Eclipse Adoptium","version":"Temurin-25.0.5.1+2"},"version":"25.0.5.1"}}
```

The one you will use most is called **`env`**, for facts you write yourself. It takes every property whose name starts
with `info.` and shows it without that first word. Every dot in the rest of the name opens a level in the JSON. With
this contributor switched on, `info.support.phone=022-4000` became:

```text
{"support":{"phone":"022-4000"}}
```

(Remember chapter 8? These settings switch auto-configured features on and off through conditions, just like ShopKit's
festival banner.)
:::

:::step{type=task task=health_info title="Your turn: expose health and info" file="27-logging-and-health/src/main/resources/application.properties"}
In `27-logging-and-health/src/main/resources/application.properties`:

1. expose **`health`** and **`info`** over HTTP, and nothing else;
2. switch on the info contributor that shows your own `info.` properties;
3. set **`info.app.name`** to `Shop API`.

Stop the app with Ctrl+C. Build and start again in Terminal 1:

```bash run
cd /workspace/27-logging-and-health && mvn -q -o package -DskipTests && java -jar target/logging-and-health.jar
```

The start-up log now says `Exposing 2 endpoints beneath base path '/actuator'`. Look at all three addresses in the
second terminal:

```bash run
curl localhost:8080/actuator/health; echo; curl localhost:8080/actuator/info; echo; curl localhost:8080/actuator
```

```text
{"groups":["liveness","readiness"],"status":"UP"}
{"app":{"name":"Shop API"}}
{"_links":{"self":{"href":"http://localhost:8080/actuator","templated":false},"info":{"href":"http://localhost:8080/actuator/info","templated":false},"health":{"href":"http://localhost:8080/actuator/health","templated":false},"health-path":{"href":"http://localhost:8080/actuator/health/{*path}","templated":true}}}
```

Those are our lab machine's answers. `/actuator` on its own lists every exposed endpoint. `health-path` is the pattern
for the parts of health: the two `groups` of the first line have the addresses `/actuator/health/liveness` and
`/actuator/health/readiness` (the last step of this chapter says what they are for). Press **Check**.

Usual slips:

- The contributor is not switched on. Then `/actuator/info` answers `{}`.
- `info.app.name` is written with quotes. They become part of the name: `{"app":{"name":"\"Shop API\""}}`.
- `*` instead of the two names. It exposes everything, also what strangers should not read.
:::

:::step{type=try title="A number of your own: how often were we sold out?" file="27-logging-and-health/src/main/java/com/shop/stock/StockService.java" line="13-20"}
Your WARN line tells the story of one customer. But how many customers went away with nothing today? Nobody wants to count
log lines. For questions like "how many" and "how long", an app keeps **numbers**. They are called **metrics**, and the
library for them, **Micrometer**, came into the project with Actuator.

Spring Boot counts many things by itself: requests and how long they took, memory, threads. What is special about **your**
shop, only you can count. For that you need a **counter**, a number that only goes up. Three small additions to
`StockService` are enough. The imports:

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
```

The counter and a constructor, below the field `stock`:

```java
    private final Counter refused;

    public StockService(MeterRegistry numbers) {
        this.refused = numbers.counter("shop.stock.refused");
    }
```

And one more line, right below your WARN line:

```java
            refused.increment();
```

**`MeterRegistry`** is a bean that Spring Boot has ready. It holds all numbers of the app, and `counter(...)` adds one more,
under a name that you choose.

To read the numbers, you need the endpoint `metrics`. Your file opens only health and info, and that is right for strangers.
So leave the file alone, and open `metrics` for this one run. A setting behind the start command beats the file (chapter 7).
In Terminal 1:

```bash run
cd /workspace/27-logging-and-health && mvn -q -o package -DskipTests && java -jar target/logging-and-health.jar --management.endpoints.web.exposure.include=health,info,metrics
```

In the second terminal, ask three times for a samosa, and then for the number:

```bash run
for i in 1 2 3; do curl -X POST localhost:8080/stock/SAM-1/take; echo; done; curl localhost:8080/actuator/metrics/shop.stock.refused
```

```text
Out of stock: SAM-1
Out of stock: SAM-1
Out of stock: SAM-1
{"availableTags":[],"measurements":[{"statistic":"COUNT","value":3.0}],"name":"shop.stock.refused"}
```

Three customers, three refusals. And this is what Spring Boot has counted in the meantime, without one line from you:

```bash run
curl localhost:8080/actuator/metrics/http.server.requests
```

On our lab machine, the part with the numbers was:

```text
"baseUnit":"seconds","measurements":[{"statistic":"COUNT","value":4.0},{"statistic":"TOTAL_TIME","value":0.144284836},{"statistic":"MAX","value":0.076029375}]
```

Four requests, 0.14 seconds of work in all, and 0.08 seconds for the slowest one.

Now stop the app and start it again: your counter is back at 0. An app knows its numbers only as long as it runs. In
production, a **monitoring system** such as Prometheus asks every copy of the app every few seconds, keeps all the answers,
and draws them as a curve. It can also wake somebody up: "more than 20 refusals in ten minutes". This is how the two work
together. A metric tells you **that** something is wrong, and the log then tells you **what**.
:::

:::step{type=predict title="Quick check (1 of 3)"}
:::question
Production runs with the INFO threshold. Which lines are written?
:::
- [ ] ERROR only
- [x] INFO, WARN and ERROR
- [ ] TRACE, DEBUG and INFO
:::explain
A threshold writes its own level and everything more serious. DEBUG and TRACE are skipped (and, with
placeholders, cost almost nothing).
:::
:::

:::step{type=predict title="Quick check (2 of 3)"}
:::question
The database goes down. What does /actuator/health answer?
:::
- [x] 503, with the status DOWN: one part that fails is enough
- [ ] 200, with the status UP: the app still runs
- [ ] 500, because the check itself has failed
:::explain
Each dependency adds its own check. One DOWN makes the status DOWN, and the load balancer stops sending customers
to this copy.
:::
:::

:::step{type=predict title="Quick check (3 of 3)"}
:::question
Why is `log.debug("total {}", total)` better than `log.debug("total " + total)`?
:::
- [ ] The total is shown with its type and its name
- [ ] The version with `+` does not compile
- [x] The text is only built if the line is really written
:::explain
With `+`, Java builds the string before calling `debug`, even when DEBUG is off and the line is thrown away. In a
loop running a million times, that adds up.
:::
:::

:::step{type=deep-dive title="Go deeper: JSON logs, request ids, traces, and DevTools"}
**Logs as JSON.** Log systems (ELK, Loki, Datadog) search logs by field. Since version 3.4, Spring Boot can write each
line as a JSON object. One setting is enough, `logging.structured.format.console=ecs` (`ecs` is the name of a common
format), and our warning becomes:

```text
{"@timestamp":"2026-12-23T22:51:11.676440047Z","log":{"level":"WARN","logger":"com.shop.stock.StockService"},"process":{"pid":19643,"thread":{"name":"http-nio-8080-exec-1"}},"service":{"name":"shop-api","version":"1.0"},"message":"Out of stock: SAM-1","ecs":{"version":"8.11"}}
```

**Request ids in every line.** Put chapter 18's request id into SLF4J's **MDC** in the filter, add it to the log
pattern, and every line of a request carries it: one search finds a request's whole story.

**Numbers for a dashboard, and traces.** One more library, `micrometer-registry-prometheus`, adds one more endpoint,
`prometheus`. You open it like the others, and at `/actuator/prometheus` it gives all your numbers at once, in the form that
Prometheus reads. Grafana draws the dashboards. A **trace** follows one single request through all the services that it
visits, and shows how long it stayed in each. Spring Boot 4 has a starter for **OpenTelemetry**, the common standard for
sending traces and numbers to any monitoring system.

**Health groups.** Kubernetes asks two different questions. Is the app **alive**, or must it be restarted? Is it
**ready** for requests, or should they go to another copy for now? Spring Boot answers them at
`/actuator/health/liveness` and `/actuator/health/readiness`. Since version 4.0 both are always there. Before, an app had
them by itself only when it ran inside Kubernetes; anywhere else you had to switch them on. To see the single parts of
health too (the database, the disk), set `management.endpoint.health.show-components=always`.

**DevTools.** While developing, `spring-boot-devtools` restarts the app automatically when you rebuild, so you stop
pressing Ctrl+C after every change. It switches itself off in a packaged production jar.
:::

:::step{type=recap title="What you can do now"}
You can now see what a running app is doing:

- Use an **SLF4J `Logger`** (`LoggerFactory.getLogger(YourClass.class)`), never `System.out.println`.
- **Levels**: TRACE, DEBUG, INFO, WARN, ERROR; set thresholds per package with `logging.level.<package>=...`.
- **`{}` placeholders** build text only when the line is written; pass exceptions as the last argument.
- **Actuator**: `/actuator/health` (UP 200 / DOWN 503, for load balancers), `/actuator/info` (facts you choose),
  `/actuator/metrics`. Expose them on purpose with `management.endpoints.web.exposure.include`.
- `management.info.env.enabled=true` + `info.*` properties fill the info endpoint.
- **Metrics** are the numbers of a running app. Your own: `numbers.counter("shop.stock.refused")` from the `MeterRegistry`,
  then `increment()`. A metric says that something is wrong, the log says what.

:::photo{src="/lesson-images/spring/spring-27-notes.webp" alt="Sketchnote: Logging and health. Logs tell you what happened; health tells you if the app works now. Flow: a logger per class, a level for each line, a threshold per package, Actuator health and info. Remember: never System.out.println; TRACE, DEBUG, INFO, WARN, ERROR; use curly-brace placeholders; health answers UP with 200 or DOWN with 503." ai="true"}
One page of notes for this chapter.
:::

Next, chapter 28: right now anyone can call any endpoint. Security.
:::

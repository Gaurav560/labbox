:::step{type=story title="All or nothing"}
Placing an order changes several rows: the stock of each item, then maybe a payment record, then the order
itself. Now imagine the third item turns out to be sold out, after the first two have already been taken off
the shelf. Or the card is declined after the stock has gone down. If the changes made so far stay in the
database, the shop's stock is now wrong: it says items are gone that were never sold.

Databases have a precise answer to this, built in for decades: the **transaction**. A group of changes that are
saved **together, or not at all**. Spring makes using one a single annotation, but with two rules that surprise
almost everyone. You will run into the first one in this chapter's project, on purpose. For the second one we tried six
methods, and you will see which of them got a transaction.

:::mission
Make placing an order all-or-nothing, and make a declined card undo the stock changes too.
:::
:::

:::step{type=concept title="What a transaction guarantees"}
A **transaction** is a group of database changes that the database treats as one unit. It guarantees four
things, usually remembered as **ACID**:

- **Atomic**: either every change is saved (**commit**), or none is (**rollback**). Never half.
- **Consistent**: the database's rules (like the unique SKU from chapter 19) hold before and after.
- **Isolated**: other requests do not see your half-finished changes while the transaction runs.
- **Durable**: once committed, the changes survive even a crash a second later.

Banks needed all-or-nothing before anyone else. On 27 June 1967, the world's first cash machine was switched on at
this branch in Enfield, London. Taking money out is two changes, the cash and the balance, and they must happen
together or not at all.

:::photo{src="/lesson-images/spring/first-cash-machine-bank.webp" alt="The front of Barclays Bank in Enfield Town, London, where the world's first cash machine was installed in 1967" credit="Christine Matthews" license="CC BY-SA 2.0" source="https://commons.wikimedia.org/wiki/File:Barclays_Bank,_Enfield_Town_-_geograph.org.uk_-_271511.jpg"}
Barclays, Enfield Town: home of the first cash machine, 1967, where "both changes or neither" first mattered to
customers at a machine.
:::

Atomic is the one this chapter is about. Without a transaction, **each statement is saved on its own**, the
moment it runs. So if a method runs three updates and the third fails, the first two are already permanent.

:::

:::step{type=try title="See the half-done order" file="23-transactions/src/main/java/com/shop/stock/OrderService.java" line="17-25"}
`OrderService.placeOrder`, on the right, loops over the ordered items. For each one it loads the stock, takes
the quantity (which throws `OutOfStockException` if there is not enough), and saves. The stock starts at: kulfi
10, samosa **1**, custard 5.

Build the app and start it in Terminal 1:

```bash run
cd /workspace/23-transactions && mvn -q -o package -DskipTests && java -jar target/transactions.jar
```

Now order 2 kulfis and 5 samosas in the second terminal, then look at the kulfi:

```bash run
curl -i -X POST localhost:8080/orders -H "Content-Type: application/json" -d '{"KUL-1": 2, "SAM-1": 5}'; echo; curl localhost:8080/stock/KUL-1
```

```text
HTTP/1.1 409 
Content-Type: text/plain;charset=UTF-8
Content-Length: 26
Date: Wed, 23 Dec 2026 22:12:21 GMT

Not enough stock for SAM-1
{"quantity":8,"sku":"KUL-1"}
```

(In the last line, `sku` may come first on your machine. The controller builds this answer with `Map.of`, which promises
no order.)

The order failed with 409, correctly. But the kulfi stock is **8**. Two kulfis left the shelf for an order that
never happened. Follow it step by step:

:::trace{title="placeOrder(kulfi x2, samosa x5) without a transaction"}
| step | kulfi in the database | samosa in the database | note |
|---|---|---|---|
| start | 10 | 1 | |
| take 2 kulfi, save | 8 | 1 | saved immediately: a statement on its own is committed at once |
| take 5 samosa | 8 | 1 | only 1 left: OutOfStockException |
| the request fails | 8 | 1 | the kulfi change is already permanent |
:::
:::

:::step{type=concept title="@Transactional"}
In Spring, you put a method in a transaction with one annotation:

```java
@Transactional
public void transfer(long from, long to, int points) {
    Wallet a = wallets.findById(from).orElseThrow();
    Wallet b = wallets.findById(to).orElseThrow();
    a.withdraw(points);      // throws if there are not enough points
    b.deposit(points);
}
```

When `transfer` is called, Spring:

1. **starts** a transaction, before the method's first line;
2. runs the method; every database change inside it belongs to the transaction;
3. if the method **returns normally**, **commits**: all the changes become permanent together;
4. if the method **throws a `RuntimeException`**, Spring **rolls back**: the database undoes every change since the
   start, as if none had happened. The exception then continues on to the caller as usual.

Notice that `transfer` does not even call `save`. Inside a transaction, JPA **tracks the entities it loaded**,
and at commit it writes whatever changed. (That tracking is the persistence context from chapter 21.)

:::diagram{name="transaction-flow"}
One failure anywhere inside the method undoes every change made before it.
:::
:::

:::step{type=task task=place_order_atomic title="Your turn: all or nothing"}
In `OrderService`, make `placeOrder` run in **one transaction**. (`org.springframework.transaction.annotation.Transactional`.)

`OutOfStockException` extends `RuntimeException`, so it already triggers a rollback.

Build and start again in Terminal 1 (the stock is reset at every start):

```bash run
cd /workspace/23-transactions && mvn -q -o package -DskipTests && java -jar target/transactions.jar
```

And repeat the order in the second terminal:

```bash run
curl -i -X POST localhost:8080/orders -H "Content-Type: application/json" -d '{"KUL-1": 2, "SAM-1": 5}'; echo; curl localhost:8080/stock/KUL-1
```

The answer is still a `409`, but the last line has changed:

```text
{"quantity":10,"sku":"KUL-1"}
```

The kulfi stays at **10**. Its change was made, inside the transaction, then undone when the samosas ran out. Press
**Check**.

Usual slips: `@Transactional` from `jakarta.transaction` instead of Spring's
`org.springframework.transaction.annotation` (prefer Spring's: it is the one with `rollbackFor`), or putting it on
the controller method instead of the service method. The controller catches the exception, so a transaction around the
controller ends normally, and commits.

You may also think of another way: look first whether there is enough of every item, and only then take them. That is useful,
but it does not replace the transaction. A save in the middle can still fail, for example because the connection to the
database breaks. Then half of the order stays in the database.
:::

:::step{type=concept title="The surprise: checked exceptions commit"}
Here is the first rule that surprises nearly everyone. Spring rolls back **only for unchecked exceptions**
(`RuntimeException` and its subclasses, and `Error`). For a **checked exception** (one that `extends Exception`
and must be declared with `throws`), Spring **commits** the transaction anyway.

Why? Historically, checked exceptions were meant for "expected business outcomes" that the caller handles, so
the work done so far was considered valid. In practice, it means a method can look transactional, throw, and
still keep its changes.

The fix is to say which checked exceptions should roll back:

```java
@Transactional(rollbackFor = InsufficientFundsException.class)
public void pay(...) throws InsufficientFundsException { ... }
```

`rollbackFor` lists exception classes that roll back too. (Some teams simply use `rollbackFor = Exception.class`
everywhere, to make every exception roll back.)
:::

:::step{type=example title="The declined card that keeps the stock"}
`placePaidOrder` in the project takes the stock, then charges the card. It is already `@Transactional`. But
`PaymentDeclinedException` is a **checked** exception (`extends Exception`). Your app still runs in Terminal 1. Order one
custard with a card that will be declined:

```bash run
curl -i -X POST "localhost:8080/paid-orders?card=DECLINE-4242" -H "Content-Type: application/json" -d '{"CUS-1": 1}'; echo; curl localhost:8080/stock/CUS-1
```

```text
HTTP/1.1 402 
Content-Type: text/plain;charset=UTF-8
Content-Length: 30
Date: Wed, 23 Dec 2026 22:12:21 GMT

Card DECLINE-4242 was declined
{"quantity":4,"sku":"CUS-1"}
```

(`402 Payment Required` is the HTTP status for exactly this.) The card was declined, the customer pays nothing, and yet the
custard stock went from 5 to 4. The transaction **committed**, because the exception was checked. That is a real, common
bug: in production it shows up as stock that slowly drifts away from reality.
:::

:::step{type=task task=rollback_checked title="Your turn: a declined card undoes the order"}
In `OrderService`, change the `@Transactional` on `placePaidOrder` so that **`PaymentDeclinedException` rolls the
transaction back** too.

Build and start again in Terminal 1:

```bash run
cd /workspace/23-transactions && mvn -q -o package -DskipTests && java -jar target/transactions.jar
```

And decline the card again:

```bash run
curl -i -X POST "localhost:8080/paid-orders?card=DECLINE-4242" -H "Content-Type: application/json" -d '{"CUS-1": 1}'; echo; curl localhost:8080/stock/CUS-1
```

The answer is still a `402`, and now the custard stays at **5**:

```text
{"quantity":5,"sku":"CUS-1"}
```

Press **Check**.

Usual slips: `rollbackFor = "PaymentDeclinedException"` as text (it takes the class: `PaymentDeclinedException.class`),
or adding a second `@Transactional` instead of changing the existing one (Java allows it only once on a method).
:::

:::step{type=concept title="The other surprise: calls inside the same class"}
The second rule. `@Transactional` works through a **proxy**: an object that stands in front of another and passes
calls on to it, doing a little extra work around each call. When Spring creates your `OrderService` bean, it
actually hands out such a wrapper around it. When another bean calls `orders.placeOrder(...)`, the call goes through
the wrapper, which starts the transaction, calls your real method, then commits or rolls back.

But a call **from inside the same object** (`this.placeOrder(...)`, or just `placeOrder(...)` from another
method of `OrderService`) goes straight to the real method, **skipping the wrapper**. No wrapper, no
transaction, even though the annotation is right there.

```java
public void checkout(Map<String, Integer> items) {
    placeOrder(items);          // same class: @Transactional on placeOrder is IGNORED here
}
```

The fix: put `@Transactional` on the method that is called **from outside** (here, `checkout`), or move the
transactional method to another bean.

The proxy also decides **which** methods can be transactional. It is a subclass that Spring makes of your class, so it can only
stand in front of methods that a subclass can override. We put `@Transactional` on six methods, and asked inside each one
whether a transaction was running:

| the method | called from | a transaction? |
|---|---|---|
| `public` | another bean | yes |
| `protected`, or with no access word | another bean in the same package | yes (since Spring 6) |
| `final` | another bean | no, and Spring warns about it in the log |
| `private` | its own class | no, and nothing warns you |
| `public` | its own class | no, and nothing warns you |

So make your transactional methods `public` and call them from another bean. Then you never have to think about this table.

This is the same proxy mechanism behind other Spring annotations too (caching, security on methods). Once you
know it, the behaviour makes sense. In the next step you give the proxy some work of your own.
:::

:::step{type=try title="An aspect of your own: time every service method" file="23-transactions/src/main/java/com/shop/timing/TimingAspect.java" line="1-3"}
`@Transactional` adds work around a method, and the code of the method stays as it was. You can do the same with your own
code.

Say the shop feels slow, and you want to know which service method takes the time. You could write a stopwatch into every
method of every service: the same four lines again and again, in methods that are about orders and stock. An **aspect** is
a class that holds such code **once**. Spring's proxy then runs it around every method you choose. The technique is called
**aspect-oriented programming**, or **AOP** for short.

`TimingAspect.java`, on the right, is still empty. Replace what is in it with this class:

```java
package com.shop.timing;

import org.aspectj.lang.ProceedingJoinPoint;
import org.aspectj.lang.annotation.Around;
import org.aspectj.lang.annotation.Aspect;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Component;

@Aspect
@Component
public class TimingAspect {

    private static final Logger log = LoggerFactory.getLogger(TimingAspect.class);

    @Around("execution(* com.shop..*Service.*(..))")
    public Object time(ProceedingJoinPoint call) throws Throwable {
        long start = System.nanoTime();
        try {
            return call.proceed();
        } finally {
            long millis = (System.nanoTime() - start) / 1_000_000;
            log.info("{} took {} ms", call.getSignature().toShortString(), millis);
        }
    }
}
```

- **`@Aspect`** says that this class holds code to run around other methods. **`@Component`** makes it a bean, as always.
  Spring looks for aspects only among its beans.
- **`@Around("...")`** says around which methods. The text in it is called a **pointcut** (more on it below).
- **`call.proceed()`** runs the real method. Whatever that returns must go back to the caller, so we `return` it.
- The line in **`finally`** is written when the method ends normally, and also when it throws.
- `log` writes a line of your own into the app's log, as in chapter 9. Chapter 27 is about such loggers.

Now the pointcut, `execution(* com.shop..*Service.*(..))`, piece by piece:

| piece | what it means |
|---|---|
| `execution(...)` | whenever a method like this runs |
| `*` | it may return anything |
| `com.shop..` | its class is in the package `com.shop`, or in a package below it (that is what the two dots say) |
| `*Service` | the name of its class ends in `Service` |
| `.*` | the method may have any name |
| `(..)` | and any parameters |

Build and start again in Terminal 1:

```bash run
cd /workspace/23-transactions && mvn -q -o package -DskipTests && java -jar target/transactions.jar
```

Then send three requests in the second terminal: an order that works, an order that fails, and a question about the stock.

```bash run
curl -X POST localhost:8080/orders -H "Content-Type: application/json" -d '{"KUL-1": 2}'; echo; curl -X POST localhost:8080/orders -H "Content-Type: application/json" -d '{"KUL-1": 2, "SAM-1": 5}'; echo; curl localhost:8080/stock/KUL-1
```

Terminal 1 has two new lines. On our lab machine (the start of each line is cut):

```text
com.shop.timing.TimingAspect             : OrderService.placeOrder(..) took 76 ms
com.shop.timing.TimingAspect             : OrderService.placeOrder(..) took 2 ms
```

Both orders were measured, also the one that failed, and you did not change a letter of `OrderService`. (The first request
after a start is always slower: Java and Spring load many classes only when they are needed for the first time.) The
question about the stock left no line: `StockController` answers it, and that name does not end in `Service`.

**Now change one word of the pointcut**, so that the aspect measures the controllers instead. Build, start, and send the
three requests again. Before you look: how many lines will there be? We got three:

```text
com.shop.timing.TimingAspect             : OrderController.place(..) took 93 ms
com.shop.timing.TimingAspect             : OrderController.place(..) took 13 ms
com.shop.timing.TimingAspect             : StockController.one(..) took 1 ms
```

Four things to know before you write an aspect at work:

- **A wrong pointcut is silent.** If no line comes, the text fits no method, and Spring does not say so. We even left out the
  last bracket, and the app started as if all were well. Only with
  `--logging.level.org.springframework.aop=debug` behind the start command did it tell us `Pointcut is not well-formed`.
- **The rule from the last step holds here too.** The stopwatch sits in the proxy, next to the transaction. A call inside
  the same class passes by both.
- **The library.** `@Aspect` belongs to AspectJ, and in this project it came along with the JPA starter. A project without
  JPA adds `spring-boot-starter-aspectj`.
- **What belongs in an aspect.** Work that many methods need, and that has nothing to do with what each of them does: times,
  logs, permissions, transactions. A rule of the shop, like "never sell more than there is", belongs in the service. Whoever
  reads `OrderService` cannot see that an aspect stands around it.
:::

:::step{type=predict title="Quick check (1 of 3)"}
:::question
A `@Transactional` method throws `IllegalStateException`. What happens to its database changes?
:::
- [ ] They are committed
- [ ] It depends on the database
- [x] They are rolled back
:::explain
`IllegalStateException` is a `RuntimeException`: unchecked, so Spring rolls back by default.
:::
:::

:::step{type=predict title="Quick check (2 of 3)"}
:::question
A `@Transactional` method throws `IOException` (a checked exception). With no `rollbackFor`, what happens?
:::
- [x] Its changes are committed
- [ ] Its changes are rolled back
- [ ] The exception never reaches the caller
:::explain
Spring commits for checked exceptions unless they are listed in `rollbackFor`. The exception still reaches the
caller.
:::
:::

:::step{type=predict title="Quick check (3 of 3)"}
:::question
`OrderService.checkout()` (no annotation) calls `this.placeOrder()`, which is `@Transactional`. Is placeOrder transactional here?
:::
- [ ] Yes: the annotation works for every call of it
- [x] No: a call inside the same object does not go through the proxy
- [ ] Only if `placeOrder()` is a private method
:::explain
The transaction is added by the proxy around the bean. Calls from other beans go through it; calls on `this`
do not. Annotate the method that outsiders call.
:::
:::

:::step{type=deep-dive title="Go deeper: read-only, propagation, isolation, and keeping them short"}
**readOnly.** `@Transactional(readOnly = true)` on methods that only read (you saw it in chapter 21) lets
Hibernate skip change tracking, and some setups send such work to read replicas.

**Propagation.** What happens when a transactional method calls another? By default (`REQUIRED`), the inner one
**joins** the outer transaction: one unit. `REQUIRES_NEW` suspends the outer one and starts a separate
transaction, useful for an audit log entry that must be saved even if the main work rolls back.

**Isolation.** How much concurrent transactions see of each other. The database's default is usually right; two
customers buying the last samosa at the same moment is a concurrency problem solved with locking (`@Version`,
optimistic locking), a topic for after this course.

**Keep them short.** A transaction holds database locks until it ends. Never call a slow external service
(payment provider, email) *inside* one; do the database work, commit, then call out. Our `placePaidOrder` only pretends to
charge a card, so it may do that inside. A real shop reserves the stock, commits, charges the card, and then confirms the
order or gives the stock back.
:::

:::step{type=recap title="What you can do now"}
Your multi-step changes are now safe:

- A **transaction** saves changes together or not at all (**ACID**: atomic, consistent, isolated, durable).
  Without one, each statement commits on its own.
- **`@Transactional`**: Spring starts a transaction, **commits** on normal return, **rolls back** on a
  `RuntimeException`. Changes to loaded entities are saved at commit, even without `save`.
- **Checked exceptions commit** by default: add `rollbackFor = SomeException.class`.
- It works through a **proxy**: use it on `public` methods that **another bean** calls. Calls on `this` skip it, and on
  `private` methods it does nothing.
- An **aspect** (`@Aspect`, `@Around`) puts code of your own around many methods without changing them. A **pointcut** says
  around which ones, and `proceed()` runs the real method.

:::photo{src="/lesson-images/spring/spring-23-notes.webp" alt="Sketchnote: Transactions. A transaction saves changes together, or not at all. Flow: start, change rows, then return or throw, then commit all or roll back all. Remember: a RuntimeException rolls back; a checked exception commits unless listed in rollbackFor; calls on this skip the proxy; keep transactions short." ai="true"}
One page of notes for this chapter.
:::

Next, chapter 24: so far Hibernate creates the tables on start-up. In real life the database outlives every
version of your app. Migrations with Flyway.
:::

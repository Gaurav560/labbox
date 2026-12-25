:::step{type=story title="What happens in those two seconds"}
Every time you have started the Shop API, a second or two passed between `java -jar` and `Started
ShopApiApplication` (for this chapter's project, 2.451 seconds of Spring's own work on our lab machine, which was busy
at the time). In that short time, Spring did a surprising amount of work: it found your controller (without you ever
mentioning it anywhere), set up a web server, prepared JSON, and wired everything together.

Most beginners treat those seconds as a black box. That is why, when something goes wrong at start-up (and
it will), the error messages feel impossible. This chapter opens the box. We will follow the start-up step
by step, read the real log line by line, and learn the two rules behind most "my controller is not
found" and "my setting is not read" problems.

:::mission
Understand Spring Boot's start-up, make Spring find a controller it cannot see, and read a setting from
application.properties.
:::
:::

:::step{type=concept title="It all starts in main" file="04-app-startup/src/main/java/com/shop/ShopApiApplication.java" line="10"}
Every Java program begins at a `main` method, and the JVM (the Java Virtual Machine, the program that runs
compiled Java) runs it. Ours has one line, highlighted on the right:

```java
SpringApplication.run(ShopApiApplication.class, args);
```

Two arguments go in:

- `ShopApiApplication.class`: the class to start from. (`.class` gives Java's description of a class, so Spring
  can look at it.) Spring reads its annotations to learn how to start, and uses its **package** (`com.shop`) as the
  place to look for your code.
- `args`: whatever was typed after `java -jar app.jar` on the command line. Spring can read settings from
  there too (for example `--server.port=9090`).

Everything Spring does at start-up happens *inside this one call*. When start-up is done, `run` returns, and `main`
is finished. Why does the program not end there? Because the web server has threads of its own (a thread is a line of
work inside a program). One of them stays awake for as long as the server runs, and a Java program lives until its last
such thread ends. So `main` is over after two seconds, and the server goes on serving requests.

Let's look inside the call.
:::

:::step{type=concept title="What SpringApplication.run does" file="04-app-startup/src/main/java/com/shop/ShopApiApplication.java" line="10"}
Start-up is a sequence in time, so this picture plays. Press **▶ Play** to watch it one step at a time (or use
**Next** to go at your own pace), and read the line under the picture at each step.

:::diagram{name="startup-sequence"}
Everything happens once, at start-up. After that, the application only answers requests.
:::

The important thing to take away: start-up is where Spring *prepares everything*. It reads settings,
finds your classes, creates objects, connects them, and opens the server. Once it says `Started`, the
preparation is over, and from then on it only does one thing: receive requests and call your methods.
That is why most configuration mistakes show up immediately, at start-up, and not later.
:::

:::step{type=example title="Reading the start-up log"}
The log you see when the app starts tells this same story. Here is the real one from this chapter's project on
our lab machine. To make it fit, we cut the date, the time, the process number and some spaces from each line, and the
end of the first line:

```text
 :: Spring Boot ::                (v4.2.1)

INFO [shop-api] [main] com.shop.ShopApiApplication : Starting ShopApiApplication v1.0 using Java 25.0.5.1 with PID 1052
INFO [shop-api] [main] com.shop.ShopApiApplication : No active profile set, falling back to 1 default profile: "default"
INFO [shop-api] [main] o.s.boot.tomcat.TomcatWebServer : Tomcat initialized with port 8080 (http)
INFO [shop-api] [main] o.apache.catalina.core.StandardService : Starting service [Tomcat]
INFO [shop-api] [main] o.apache.catalina.core.StandardEngine : Starting Servlet engine: [Apache Tomcat/11.0.30]
INFO [shop-api] [main] b.w.c.s.WebApplicationContextInitializer : Root WebApplicationContext: initialization completed in 1058 ms
INFO [shop-api] [main] o.s.boot.tomcat.TomcatWebServer : Tomcat started on port 8080 (http) with context path '/'
INFO [shop-api] [main] com.shop.ShopApiApplication : Started ShopApiApplication in 2.451 seconds (process running for 3.132)
```

Every line has the same parts: the **level** (`INFO`, meaning ordinary information; chapter 27 covers levels), the
**app name** in brackets (the `spring.application.name` you set in chapter 0), the **thread** (`main`, the start-up
thread), the **class** that wrote it (with the package shortened to initials where it is long, so `o.s.boot.tomcat` is
`org.springframework.boot.tomcat`), and the **message**. Now the messages, in order:

1. **Starting...**: which app, which Java version, the process id (PID).
2. **No active profile set**: Spring uses the default settings. (Profiles let you have different settings
   for development and production; chapter 7.)
3. **Tomcat initialized with port 8080**: auto-configuration saw the web starter and set up Tomcat.
4. **Starting service** and **Starting Servlet engine**: two lines from Tomcat itself, with its version.
5. **initialization completed in 1058 ms** (on our lab machine): Spring's container is set up. This container is called
   the **application context** (chapter 5). Your classes have been found by now; their objects are created next.
6. **Tomcat started on port 8080**: the server is listening.
7. **Started ShopApiApplication**: done. Ready for requests.

Then, when the *first* request arrives, three more lines appear, on a different thread called
`nio-8080-exec-1` (one of Tomcat's request threads): `Initializing Spring DispatcherServlet 'dispatcherServlet'` and
two more. Spring prepares the part that routes requests (chapter 10) only when it is first needed.

When something fails, the log stops at the step that broke, followed by an error. So reading where it stopped
already tells you a lot.
:::

:::step{type=concept title="@SpringBootApplication: three annotations in one" file="04-app-startup/src/main/java/com/shop/ShopApiApplication.java" line="6-7"}
Now look at the annotation on the class: `@SpringBootApplication`. It is a shortcut for **three**
annotations, and each one switches on one part of the start-up you just watched:

- **`@Configuration`** (strictly, `@SpringBootConfiguration`, a special kind of `@Configuration`): this class may
  define objects for Spring to manage (chapter 8 shows how).
- **`@EnableAutoConfiguration`**: switch on Spring Boot's auto-configuration (step 3 of the animation: look at
  which libraries are on the classpath and set them up). Chapter 8 opens this box completely.
- **`@ComponentScan`**: **scan for components** (step 2). Search this class's package, and every package
  inside it, for classes marked `@RestController`, `@Component`, `@Service` and similar, and create them.

That last one is the answer to the mystery from chapter 3: nobody ever told Spring about
`MerchantController`. Component scanning found it, because it was marked `@RestController` and it lived
in the right place.

"The right place" is the key phrase. Let's be precise about it.
:::

:::step{type=concept title="The scanning rule: same package, or below"}
Component scanning starts at the package of the class marked `@SpringBootApplication`, and searches **that
package and every package below it**. Nothing else.

Our main class is in `com.shop`. So:

```text
com.shop.MerchantController            found      (same package)
com.shop.orders.OrderController        found      (com.shop.orders is below com.shop)
com.shop.orders.web.CartController     found      (any depth below)
com.shopping.ProductController         NOT found  (com.shopping is a different package, not below com.shop)
status.StatusController                NOT found  (status is not below com.shop)
```

A **package** in Java is like a folder name for classes, written with dots. `com.shop.orders` is "inside"
`com.shop` in the same way the folder `com/shop/orders` is inside `com/shop`. (Chapter 2 said it: the folders under
`src/main/java` follow the package names.)

This is why every Spring Boot project puts its main class in the **top-level package**, and all other
classes in packages below it. If you ever see a controller that "should work" but always returns 404, the
first thing to check is: is it below the main class's package?
:::

:::step{type=predict title="Guess first"}
:::question
The main class is `com.shop.ShopApiApplication`. A colleague adds `com.payments.PaymentController` with `@RestController` and `@GetMapping("/pay")`. What does GET /pay return?
:::
- [ ] The controller's answer: Spring finds every `@RestController`
- [x] 404: `com.payments` is not inside `com.shop`, and scanning looks only there
- [ ] Nothing: the app stops at start-up with an error
:::explain
Scanning only looks at `com.shop` and the packages below it. The class compiles and sits in the jar, but
Spring never creates it, so no route for `/pay` exists. No error, just a quiet 404, which is exactly why
this mistake is so confusing the first time.
:::
:::

:::step{type=try title="Find the missing controller" file="04-app-startup/src/main/java/status/StatusController.java" line="1-8"}
This chapter's project has a controller with exactly this problem. It has opened on the right:
`StatusController`. Look at its first lines: `package status;`. And look at the file tree: it is in
`src/main/java/status/`, not under `com/shop/`.

Start the app and see the result (stop the app of the last chapter first, if it still runs):

```bash run
cd /workspace/04-app-startup && mvn -q -o package -DskipTests && java -jar target/app-startup.jar
```

In a second terminal:

```bash run
curl -i localhost:8080/status
```

404. The class is perfectly fine; it is just in a place Spring never looks. There is no error or warning in the
log either: Spring does not know the class exists. Stop the app with Ctrl+C.
:::

:::step{type=task task=component_scan title="Your turn: let Spring find StatusController"}
Move `StatusController` into a package **below `com.shop`**: make it `com.shop.status`. That takes two
changes, and both are needed:

1. **The file's location:** it must be in `src/main/java/com/shop/status/StatusController.java`. In the
   editor, you can create the new file there and paste the code, then delete the old one. Or in the terminal:

   ```bash run
   cd /workspace/04-app-startup && mkdir -p src/main/java/com/shop/status && mv -n src/main/java/status/StatusController.java src/main/java/com/shop/status/
   ```

   (`mkdir -p` makes the folder, `mv` moves the file into it, and `-n` means: never overwrite a file that is already
   there.)

2. **The package line** at the top of the file: it still says that the class belongs to the package `status`. Make it
   name the new package.

Then build and start the app again in Terminal 1:

```bash run
cd /workspace/04-app-startup && mvn -q -o package -DskipTests && java -jar target/app-startup.jar
```

And ask again in the second terminal. This time the answer should be `ok`:

```bash run
curl localhost:8080/status
```

Press **Check**.

Usual slips: moving the file but leaving the line `package status;`. The build does not complain, because Maven does not
compare the folder with the package line. But the class is still in the package `status`, so you still get a 404. The
other way round, with the right package line in the old folder, `/status` does answer. But the next person will look for
the file in the wrong place, so Check asks you to move it.
:::

:::step{type=concept title="Settings, read into your code: @Value" file="04-app-startup/src/main/java/com/shop/GreetingController.java" line="10-12"}
The second thing Spring does at start-up, before creating your objects, is read your settings. In chapter 0
you set `spring.application.name`, a setting Spring itself uses. Your own code can read settings too.

`GreetingController` has opened. Look at the highlighted field:

```java
@Value("${shop.greeting:not set}")
private String greeting;
```

`@Value` tells Spring: "when you create this object, fill this field from the settings". The text inside
is a small expression:

- `${shop.greeting}` means "the value of the property named `shop.greeting`". You choose property names
  for your own settings; using your app's name as the first part (`shop.`) keeps them apart from Spring's.
- `:not set` is a **default**: if the property does not exist, use the text `not set` instead.

The method `greeting()` simply returns that field. Right now, `application.properties` has no
`shop.greeting`, so `GET /greeting` answers `not set`.

Why not just write the greeting in the Java code? Because settings can change **without rebuilding**: on
the real server, someone can change the file (or an environment variable, chapter 7) and restart. Code is
for logic; settings are for values that depend on where and how the app runs.
:::

:::step{type=example title="When a setting is missing"}
The default after the colon is not decoration. Look at what happens without it:

```java
@Value("${shop.support-email}")     // no default
private String supportEmail;
```

If `shop.support-email` is not in the settings, **the application refuses to start**. The log stops before
`Started`. We tried it on our lab machine by adding those two lines to `GreetingController`. The log ended with a long error; these
two lines of it matter:

```text
org.springframework.beans.factory.BeanCreationException: Error creating bean with name 'greetingController': Injection of autowired dependencies failed
Caused by: org.springframework.util.PlaceholderResolutionException: Could not resolve placeholder 'shop.support-email' in value "${shop.support-email}"
```

("Bean" is Spring's word for an object it creates and manages; chapter 5 explains it.)

That is actually helpful: a required setting is missing, and Spring tells you at start-up, with the exact
property name, instead of letting the app run with a broken value. So the choice is yours:

- **With a default** (`${name:value}`): the setting is optional.
- **Without a default** (`${name}`): the setting is required, and the app will not start without it.
:::

:::step{type=task task=greeting_property title="Your turn: set the greeting"}
In `04-app-startup/src/main/resources/application.properties`, add a property `shop.greeting` with the
value `Welcome to the Shop API`.

Write it as one line: the property name, `=`, the text (no quotes). Then stop the app, build it and start it again in
Terminal 1:

```bash run
cd /workspace/04-app-startup && mvn -q -o package -DskipTests && java -jar target/app-startup.jar
```

And in the second terminal:

```bash run
curl localhost:8080/greeting
```

It should answer `Welcome to the Shop API`. You did not touch any Java code: the controller read the new value from
the settings when Spring created it. Press **Check**.

Usual slips: quotes around the value (they become part of the greeting, and so does a space at the end of the line), a
different property name (the field asks for exactly `shop.greeting`), or not restarting the app (a running app keeps the
value it read at start-up).
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Which annotation, hidden inside @SpringBootApplication, makes Spring find your controllers?
:::
- [x] @ComponentScan
- [ ] @EnableAutoConfiguration
- [ ] @Configuration
:::explain
`@ComponentScan` searches the main class's package and everything below it for annotated classes.
Auto-configuration sets up libraries (Tomcat, Jackson); it does not look for your classes.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
A field has `@Value("${shop.max-cart-items}")`, and the property is not set anywhere. What happens?
:::
- [ ] The app starts, and the field stays empty (`null`)
- [ ] The app starts, and the field gets the default 0
- [x] The app stops at start-up and names the property
:::explain
Without a default after a colon, the property is required. Spring stops at start-up and names the missing
property. Add `:20` (or any default) to make it optional.
:::
:::

:::step{type=deep-dive title="Go deeper: the banner, and the conditions report"}
**The banner.** The big ASCII-art "Spring" at the top of the log is the **banner**. You can replace it with
your own text in a `banner.txt` file in `src/main/resources`, or switch it off with
`spring.main.banner-mode=off`.

**The conditions report.** Run the app with `--debug` at the end of the command
(`java -jar target/app-startup.jar --debug`). Spring then prints a long **conditions evaluation report**:
every auto-configuration it considered, and whether it was used and why. On our lab machine the log grew from 15 lines
to 413. The report began with "Positive matches", including:

```text
   DispatcherServletAutoConfiguration matched:
      - @ConditionalOnClass found required class 'org.springframework.web.servlet.DispatcherServlet' (OnClassCondition)
```

then a list of "Negative matches" (set-ups it skipped, each with the reason). It looks overwhelming at
first, but it is the best tool for answering "why did Spring set up X?" or "why not?". Chapter 8 uses it.
:::

:::step{type=recap title="What you can do now"}
The start-up is no longer a black box. You know:

- `SpringApplication.run` reads settings, scans for your classes, applies auto-configuration, creates and
  connects the objects, starts Tomcat, and logs `Started`. All once, at start-up.
- How to read the start-up log, line by line, and that a failing start-up stops at the step that broke.
- `@SpringBootApplication` = `@Configuration` + `@EnableAutoConfiguration` + `@ComponentScan`.
- **The scanning rule:** only the main class's package and the packages below it. A class elsewhere is
  silently ignored, so its endpoints answer 404.
- `@Value("${name:default}")` reads a setting into a field; without a default, a missing setting stops the app.

:::photo{src="/lesson-images/spring/spring-04-notes.webp" alt="Sketchnote: How the app starts. SpringApplication.run prepares everything once, then serves requests. Flow: read settings, scan com.shop and below, auto-configure, create the beans, start Tomcat. Remember: @SpringBootApplication is three annotations in one; a class not under com.shop is silently ignored; @Value with a default is optional, without one it is required." ai="true"}
One page of notes for this chapter.
:::

Next, chapter 5: what exactly are those "objects Spring creates and connects"? Beans, and the application context.
:::

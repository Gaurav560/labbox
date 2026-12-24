:::step{type=story title="Who is calling, and may they?"}
Right now, anyone who can reach the Shop API can read the sales report and delete products. There is no login,
no difference between a customer, a staff member and the owner. A real API must answer two questions for every
request: **who is calling?** and **are they allowed to do this?**

Spring Security answers both. It is powerful, and it has a reputation for being confusing, mostly because it does
a lot by default and beginners do not know where to look. This chapter goes step by step: what happens when you
add it, how its rules work, and why the details (rule order, CSRF, password storage) matter.

:::mission
Keep the product list public, require a login for everything else, and let only admins delete products.
:::
:::

:::step{type=concept title="Two questions, two status codes"}
Security has two separate parts, and HTTP has a status code for each:

- **Authentication**: *who are you?* The client proves its identity, usually with a username and password or a
  token. If it cannot (no credentials, wrong password), the answer is **401 Unauthorized**. (A confusing old name:
  401 really means "not authenticated".)
- **Authorization**: *are you allowed to do this?* The client is known, but this action is not for them. A staff
  member trying to delete products gets **403 Forbidden**.

Keep them apart in your head: 401 means "I do not know who you are"; 403 means "I know who you are, and no".
:::

:::step{type=try title="Add Spring Security, and everything locks" file="28-security/pom.xml"}
This chapter's project has `spring-boot-starter-security` in its pom, and no security configuration yet. Start it in
Terminal 1:

```bash run
cd /workspace/28-security && mvn -q -o package -DskipTests && java -jar target/security.jar
```

Look in the start-up log:

```text
Using generated security password: 58b40413-2676-4f5b-a06f-a42d94bbc590

This generated password is for development use only. Your security configuration must be updated before running your application in production.
```

Then try the product list, which should be public, in a second terminal:

```bash run
curl -i localhost:8080/products
```

On our lab machine (your password above will be a different random one):

```text
HTTP/1.1 401
Set-Cookie: JSESSIONID=BC05223D8E7B53BD9CB5B3D0813E83AB; Path=/; HttpOnly
WWW-Authenticate: Basic realm="Realm", charset="UTF-8"
X-Content-Type-Options: nosniff
X-XSS-Protection: 0
Cache-Control: no-cache, no-store, max-age=0, must-revalidate
Pragma: no-cache
Expires: 0
X-Frame-Options: DENY
Content-Length: 0
Date: Wed, 23 Dec 2026 21:08:42 GMT
```

**Everything** is locked. That is Spring Boot's secure default (auto-configuration again, chapter 8): add the
security starter and every endpoint requires a login, with one user called `user` and a random password printed at
start-up. Locked by default is the right default, but it is not what the shop wants. Notice the extra headers too: Spring
Security also adds protective headers to every response, for free (`X-Frame-Options: DENY`, for example, stops other
sites from showing your pages inside theirs). The `Set-Cookie: JSESSIONID` line is a **session cookie**. Spring Security
has opened a session on the server and keeps the refused request in it, so that a browser can be sent back there after
the login. Websites with a login form also remember the login itself this way. Keep that in mind for the CSRF step.

`WWW-Authenticate: Basic` tells the client: "authenticate with HTTP Basic". Let's see what that is.
:::

:::step{type=concept title="HTTP Basic, and why it needs HTTPS"}
**HTTP Basic** is the simplest way to send a login: the client adds a header to **every** request:

```text
Authorization: Basic c3RhZmY6c3RhZmYxMjM=
```

That strange text is just `staff:staff123` (username, colon, password) written in **Base64**, an encoding that
turns any bytes into plain letters. curl builds it for you with `-u staff:staff123`. The program `base64` writes it, and
with `-d` (decode) it reads it back:

```bash run
echo -n staff:staff123 | base64; echo c3RhZmY6c3RhZmYxMjM= | base64 -d; echo
```

```text
c3RhZmY6c3RhZmYxMjM=
staff:staff123
```

Base64 is an encoding, not a secret. Real secrets need real encryption, and the race to break it changed history:
machines like this Enigma encrypted German messages in the Second World War. Polish mathematicians were the first to read
them, and Alan Turing and the code breakers at Bletchley Park went on from there. HTTPS is the modern, unbroken version
of what Enigma tried to be.

:::photo{src="/lesson-images/spring/enigma.webp" alt="An Enigma cipher machine in its open wooden case, with a keyboard, lamp board and rotors" credit="National Security Agency" license="Public domain" source="https://commons.wikimedia.org/wiki/File:Enigma_Machine_at_NSA.jpg"}
An Enigma machine, at the US National Security Agency's museum.
:::

Base64 is **not encryption**: anyone can turn it back into `staff:staff123` in a second. So Basic is only safe
over **HTTPS**, where the whole request is encrypted on the wire. That holds for every login method, really: never
send credentials over plain HTTP outside your own machine.

Basic is fine for internal tools and for learning. Public APIs usually use **tokens** (OAuth2, JWT): the user logs in
once with an identity provider and the client sends a short-lived token instead of a password. They plug into the
same filter chain you are about to configure.

:::

:::step{type=concept title="The security filter chain"}
Spring Security is a chain of **filters** (chapter 18) that every request passes **before** it reaches the
DispatcherServlet:

:::diagram{name="security-chain"}
Every request passes the filters first; only allowed requests reach the controller.
:::

You describe what it should do with a **`SecurityFilterChain`** bean, built from an `HttpSecurity` object:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class LibrarySecurity {

    @Bean
    SecurityFilterChain security(HttpSecurity http) {
        return http
                .authorizeHttpRequests(auth -> auth
                        .requestMatchers(HttpMethod.GET, "/books/**").permitAll()     // rule 1
                        .requestMatchers("/librarian/**").hasRole("LIBRARIAN")        // rule 2
                        .anyRequest().authenticated())                                // rule 3
                .httpBasic(Customizer.withDefaults())                                 // logins by HTTP Basic
                .build();
    }
}
```

Spring hands you `http`, you add one setting after the other with a dot, and `build()` makes the chain. `auth -> auth...`
is a small function (a lambda): Spring Security gives you its empty list of rules under the name `auth`, and you add
yours to it.

These **rules** are checked **top to bottom**, and **the first rule that matches the request decides**:

- `requestMatchers(HttpMethod.GET, "/books/**").permitAll()`: anyone may GET books, even without a login. `/books/**`
  means `/books` and everything below it.
- `requestMatchers("/librarian/**").hasRole("LIBRARIAN")`: those paths need a logged-in user with that role.
- `anyRequest().authenticated()`: everything else needs a login (any role).

Because the first match wins, put **specific rules first** and `anyRequest()` **last**. (Spring Security even refuses to
start if you put rules after `anyRequest()`, since they could never apply. We tried it on our lab machine: the app
stopped with `Can't configure requestMatchers after anyRequest`.)

In older tutorials the method ends with `throws Exception`. Since Spring Security 7, nothing in it needs that any more.
:::

:::step{type=example title="Worked example: who gets in"}
With the library rules above, and two users (meera, a LIBRARIAN, and ravi, a READER), follow four requests:

:::trace{title="Who gets in"}
| request | user | first rule that matches | answer |
|---|---|---|---|
| GET /books/7 | nobody | GET /books/** permitAll | 200 |
| GET /librarian/loans | nobody | /librarian/** hasRole | 401: who are you? |
| GET /librarian/loans | ravi (READER) | /librarian/** hasRole | 403: not for you |
| GET /librarian/loans | meera (LIBRARIAN) | /librarian/** hasRole | 200 |
:::

Users can come from a database, an identity provider or LDAP. For learning, Spring Security can keep them in memory.
This is a second bean in the same class, with two more imports at the top of the file:

```java
import org.springframework.security.core.userdetails.User;
import org.springframework.security.provisioning.InMemoryUserDetailsManager;
```

```java
@Bean
InMemoryUserDetailsManager users() {
    return new InMemoryUserDetailsManager(
            User.withUsername("meera").password("{noop}books1").roles("LIBRARIAN").build(),
            User.withUsername("ravi").password("{noop}read2").roles("READER").build());
}
```

Defining your own users makes the generated password disappear (the default backs off, chapter 8 again). The
`{noop}` prefix says "this password is stored as plain text": acceptable in a lab, never in a real system (see the
Go deeper step).
:::

:::step{type=concept title="CSRF, and why this API turns it off"}
One more default, which trips up nearly everyone building an API: **CSRF protection**.

**CSRF** (cross-site request forgery) is an attack on **browsers**: a malicious web page makes your browser send a
request to a site where you are logged in, and the browser helpfully attaches your login. To block it, Spring
Security requires a secret **CSRF token** on every `POST`, `PUT`, `PATCH` and `DELETE`. A request without the token
is refused, even with the right password.

The danger is there whenever a browser attaches the login **by itself**. It does that with cookies. It also does it with
HTTP Basic: type the password into the browser's login window once, and the browser sends it again with every request to
that site. So the question is not only which login you use, but **who calls the API**:

- **People with a browser** log in, with a form or with Basic. Keep CSRF protection on.
- **Only programs** call it: another service, a mobile app, curl. No web page can make them send a request, so there is
  nothing to protect, and the token is only in the way. APIs like that switch it off. The same goes for an API that wants
  a token in the `Authorization` header, because a browser never adds such a token by itself.

Our Shop API is called by programs only, so we switch it off:

```java
.csrf(csrf -> csrf.disable())
```

If you forget, the symptom is confusing: GETs work, and every DELETE is refused, even for an admin. We tried it on
our lab machine (the finished project with the `csrf` line removed): staff could still read the report, and the
admin's DELETE answered **401**, as if the password were wrong. The reason is the order of the filters: the CSRF
filter runs *before* the login filter, so when it refuses the request, nobody is logged in yet, and Spring Security
answers as it does for anyone not logged in. (With a form login, where the user logged in on an earlier request, the
same refusal shows as 403. We tried that too.)
:::

:::step{type=task task=public_and_protected title="Your turn: a public list, a protected rest" file="28-security/src/main/java/com/shop/SecurityConfig.java"}
In `28-security/src/main/java/com/shop/SecurityConfig.java`, define two beans:

1. A **`SecurityFilterChain`**. `GET /products`, the list and nothing else, is open to everyone; any other request needs
   a login; logins by **HTTP Basic**; **CSRF off**.
2. An **`InMemoryUserDetailsManager`** with two users: `staff` / `staff123` with role `STAFF`, and `admin` /
   `admin123` with role `ADMIN` (passwords prefixed with `{noop}`).

The imports you need are those of the two library examples. (`Configuration` is there already.)

Stop the app with Ctrl+C. Build and start again in Terminal 1:

```bash run
cd /workspace/28-security && mvn -q -o package -DskipTests && java -jar target/security.jar
```

And knock on every door from the second terminal:

```bash run
curl -i localhost:8080/products; echo; curl -i localhost:8080/admin/report; echo; curl -u staff:staff123 localhost:8080/admin/report; echo; curl -i -u staff:nope localhost:8080/admin/report
```

You should see `200` with the products (ours: `["Mango kulfi","Samosa"]`), `401`, `Sales today: 42 orders`, and
`401` for the wrong password. The generated password is gone from the log. Press **Check**.

Usual slips:

- The passwords without `{noop}`. Even the right password then answers 401. The log in Terminal 1 says why: `each
  password must have a password encoding prefix`.
- `.roles("ROLE_ADMIN")`. The app does not start: `ROLE_ADMIN cannot start with ROLE_ (it is automatically added)`.
  Write `ADMIN`.
- `anyRequest()` placed before the `permitAll` rule. The app does not start either (see the step about the filter chain).
- A rule without `HttpMethod.GET`. It opens the address for every method, so for POST and DELETE too.
:::

:::step{type=concept title="Roles"}
A **role** is a label on a user that rules can check: `STAFF`, `ADMIN`, `LIBRARIAN`. `hasRole("ADMIN")` lets in only
users with that role; `hasAnyRole("STAFF", "ADMIN")` lets in either.

Combine a method and a path in one rule to protect a single action:

```java
.requestMatchers(HttpMethod.DELETE, "/books/**").hasRole("LIBRARIAN")
```

Readers can still GET books (another rule allows that), but only librarians can delete them. The order matters again:
this rule must come **before** a broader rule that would match the same request first.

(Behind the scenes, a role is stored as an **authority** named `ROLE_ADMIN`. `.roles("ADMIN")` adds the prefix when
you build the user, and `hasRole("ADMIN")` adds it when it checks, so you rarely see it. You will, in some error
messages.)
:::

:::step{type=task task=admin_only title="Your turn: only admins delete"}
Add a rule so that only **ADMIN** may **DELETE `/products/{id}`** (use the pattern `/products/**`). A logged-in
STAFF user gets **403**, and can still read the report.

Stop the app with Ctrl+C. Build and start again in Terminal 1:

```bash run
cd /workspace/28-security && mvn -q -o package -DskipTests && java -jar target/security.jar
```

Try both users in the second terminal:

```bash run
curl -i -X DELETE -u staff:staff123 localhost:8080/products/1; echo; curl -i -X DELETE -u admin:admin123 localhost:8080/products/1
```

`403` for staff (known, but not allowed), `204` for admin; that is what our lab machine answered. If the admin gets
401 here, CSRF is probably still on (see the CSRF step). Press **Check**.

Usual slips:

- The DELETE rule stands after `anyRequest()`: the app does not start.
- It stands after a broader rule that already matches DELETE requests: then that rule decides.
- `hasRole("admin")` in lower case. Roles are compared exactly, so even the admin gets 403.
:::

:::step{type=predict title="Quick check (1 of 3)"}
:::question
A request has the right username and the wrong password. Which status?
:::
- [ ] 403
- [ ] 400
- [x] 401
:::explain
The caller could not be identified: authentication failed, so 401.
:::
:::

:::step{type=predict title="Quick check (2 of 3)"}
:::question
CSRF is on (the default), and an admin sends `DELETE /products/1` with curl and correct Basic credentials. What happens?
:::
- [ ] The product is deleted: the admin may do that
- [x] The request is refused, even with the right password: it has no CSRF token
- [ ] The request is refused: curl cannot send a login
:::explain
With CSRF on, every state-changing request needs a CSRF token, whoever sends it. The CSRF filter runs before the
Basic login is read, so here the refusal comes back as 401. An API that only programs call switches CSRF off.
:::
:::

:::step{type=predict title="Quick check (3 of 3)"}
:::question
The rules are `.anyRequest().authenticated()` first, then `.requestMatchers(GET, "/products").permitAll()`. What happens?
:::
- [ ] `GET /products` is open to everyone
- [ ] Every request needs a login, also `GET /products`
- [x] The app does not start
:::explain
The first matching rule decides, and `anyRequest()` matches everything, so a rule after it could never apply. Spring
Security reports that at start-up.
:::
:::

:::step{type=deep-dive title="Go deeper: storing passwords, method security, and tokens"}
**Never store plain passwords.** Real systems store a **hash**: a one-way scramble, so even someone who steals the
database cannot read the passwords. Spring Security's `PasswordEncoder` (with **BCrypt**) does it:
`passwordEncoder.encode("staff123")` gives something like `$2a$10$...`, stored as `{bcrypt}$2a$10$...`. At login,
Spring hashes what the user typed and compares.

**Method security.** With `@EnableMethodSecurity`, you can protect service methods directly:
`@PreAuthorize("hasRole('ADMIN')")`. Then the rule holds whichever URL calls the method.

**Who is logged in?** A controller method can take `@AuthenticationPrincipal UserDetails user` (or `Principal`) to know
who is calling, for example to show "my orders".

**Tokens.** For public APIs, `spring-boot-starter-security-oauth2-resource-server` checks **JWT** access tokens issued
by an identity provider (Keycloak, Auth0, Google, Microsoft Entra ID). Your API never sees passwords at all. (Before
Spring Boot 4, the name of this starter had no `security` in it.)
:::

:::step{type=recap title="What you can do now"}
You can now secure an API:

- **401** = not authenticated (who are you?); **403** = authenticated but not allowed.
- Adding the security starter locks **everything** by default, with a generated password.
- A **`SecurityFilterChain`** bean: `authorizeHttpRequests` rules, checked top to bottom, **first match wins**
  (`permitAll`, `authenticated`, `hasRole`, `hasAnyRole`); specific rules first, `anyRequest()` last.
- **HTTP Basic** sends `username:password` in Base64 on every request: only over **HTTPS**.
- **CSRF** protection is for logins that a **browser** sends by itself: cookies, and HTTP Basic too. An API that only
  programs call **disables** it (left on, every POST, PUT, PATCH and DELETE without the token is refused).
- Users in memory for learning; hashed passwords (**BCrypt**) and tokens (**JWT**) in real systems.

:::photo{src="/lesson-images/spring/spring-28-notes.webp" alt="Sketchnote: Security. Every request answers two questions: who are you, and may you do this? Flow: request, security filters, the first matching rule, the controller or 401 or 403. Remember: 401 means not logged in, 403 means not allowed; the first matching rule wins and anyRequest goes last; HTTP Basic only over HTTPS; turn CSRF off for header-authenticated APIs." ai="true"}
One page of notes for this chapter. (Its line about CSRF is too short to be the whole truth: a browser can send a Basic
login again by itself. The step about CSRF says when to switch the protection off.)
:::

Next, chapter 29: the Shop API is not alone. Calling other services, and surviving when they are slow.
:::

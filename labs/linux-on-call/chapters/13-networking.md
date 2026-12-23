:::step{type=story title="Is it up?"}
Tara has a small app that tells the world what the dishes are doing: ask it for `/tonight` and it answers with tonight's
plan; ask it for `/health` and it answers `ok` if all is well. The website and the schools' science displays ask it
every minute.

Most questions on call are network questions in disguise. "The site is down": is the app running? Is it **listening**?
On which **port**? Does it answer, and with what? Engineers answer these in seconds with four tools: `ss`, `curl`, `nc`
and a little knowledge of how computers find each other.

A hundred years ago, telephone calls were connected by hand. An operator took your call and plugged a cable into the
socket of the person you wanted: one switchboard, hundreds of sockets, each leading to someone. A server works much the
same: one address, and many numbered **ports**, each with a program listening behind it.

:::photo{src="/lesson-images/linux/switchboard.webp" alt="A long row of telephone operators in the 1940s, sitting at a switchboard full of sockets and cables" credit="U.S. National Archives" license="Public domain" source="https://commons.wikimedia.org/wiki/File:Photograph_of_Women_Working_at_a_Bell_System_Telephone_Switchboard_(3660047829).jpg"}
Telephone operators at a switchboard.
:::

:::mission
Start the observatory's app, fetch tonight's plan from it over HTTP, and write a health check script that answers UP or
DOWN.
:::
:::

:::step{type=concept title="Addresses, ports and localhost"}
Three ideas carry all of server networking:

1. An **IP address** names a machine on a network, like `10.0.0.12` or `142.250.183.46`. Names like `example.com` are
   turned into addresses by **DNS**, the internet's phone book.
2. A **port** is a number from 1 to 65535 that picks one program on that machine. Well-known ones: **22** for SSH,
   **80** for HTTP, **443** for HTTPS, **5432** for PostgreSQL. Apps often use **8080** or **8000** while developing.
3. **localhost**, address `127.0.0.1`, means "this machine itself". Traffic to it never leaves the computer.

A program that waits for connections is **listening** on a port; a program that connects is a **client**. Only one
program can listen on a given port at a time.

:::diagram{name="linux-ports"}
One address, many ports. Each port leads to one listening program; a client names both: address and port.
:::

`ip -brief address` lists this machine's network cards and their addresses:

```bash run
ip -brief address
```

```text
lo               UNKNOWN        127.0.0.1/8 ::1/128 
eth0@if7159      UP             10.88.242.34/28 
```

`lo` is the loopback, localhost. It is not a real card, so there is no cable that could be up or down: `UNKNOWN` is normal for
it. `eth0` is a network card on a small private network of your own (your address will be different). Two more things you
see here again and again:

- The number after the `/` says how big the network is: how many of the address's 32 bits all its machines share. `/28` leaves 4
  bits, so 16 addresses.
- `::1` is localhost once more, in the newer **IPv6** form of an address.

That small network has no way out to the internet, on purpose, so your work stays private. Ask for a page outside, and see:

```bash run
curl https://example.com
echo "exit $?"
```

```text
curl: (6) Could not resolve host: example.com
exit 6
```

"Could not resolve" means: nobody could turn that name into an address. A real server's `eth0` would lead to the internet
through a router.

**Check yourself:** an app listens on port 5432. What is it, most likely? (PostgreSQL.)
:::

:::step{type=try title="Start the app, and see it listen"}
`ss` (socket statistics) lists listening ports: `-l` listening, `-t` TCP (the kind of connection that HTTP and SSH use; more
about it in the last step), `-n` numbers instead of names. First with nothing running:

```bash run
cd /workspace/13-networking
ss -ltn
```

```text
State      Recv-Q     Send-Q         Local Address:Port           Peer Address:Port     Process     
LISTEN     0          4096              127.0.0.11:46547               0.0.0.0:*                    
```

One line is already there: `127.0.0.11` on a high port (the number changes from machine to machine). That is the small name
server of the lab machine's private network, the thing that turns a name into an address on this network. It is not yours;
leave it alone.

Now start the app in the background. Its output goes to a file, so it does not get in your way, and `-p` adds the program
that listens:

```bash run
python3 server.py 8080 > /tmp/server.log 2>&1 &
sleep 1
ss -ltnp
```

```text
[1] 388
State   Recv-Q  Send-Q   Local Address:Port    Peer Address:Port Process                            
LISTEN  0       5              0.0.0.0:8080         0.0.0.0:*     users:(("python3",pid=388,fd=3))  
LISTEN  0       4096        127.0.0.11:46547        0.0.0.0:*                                       
```

The app (`python3`, PID 388) is **LISTEN**ing on port **8080**. `0.0.0.0` means "on every address of this machine".
On a real incident this one command answers "is anything listening on the port, and which program is it?".

Leave the app running: the rest of the chapter talks to it. It lives in this terminal, so if you close the tab or come back
tomorrow, start it again with the first line above.

Try to start a second copy, and Linux refuses:

```bash run
python3 server.py 8080
```

```text
Traceback (most recent call last):
  File "/workspace/13-networking/server.py", line 31, in <module>
    server = ThreadingHTTPServer(("0.0.0.0", PORT), Handler)
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/usr/lib/python3.12/socketserver.py", line 457, in __init__
    self.server_bind()
  File "/usr/lib/python3.12/http/server.py", line 136, in server_bind
    socketserver.TCPServer.server_bind(self)
  File "/usr/lib/python3.12/socketserver.py", line 473, in server_bind
    self.socket.bind(self.server_address)
OSError: [Errno 98] Address already in use
```

Read a Python error from the **bottom**: the last line is what went wrong. **Address already in use** means another
program holds the port: `ss -ltnp` tells you which one.
:::

:::step{type=concept title="HTTP with curl"}
**HTTP** is how browsers and apps talk to web servers: the client sends a request ("GET /tonight"), the server sends
back a **status code** (chapter 5's 200, 404, 500) and a **body**. `curl` is HTTP from the terminal. Ask the app how it is:

```bash run
curl http://localhost:8080/health
```

```text
ok
```

With `-i`, curl shows the **headers** too: the status line `200 OK`, then facts about the answer, then an empty line,
then the body:

```bash run
curl -i http://localhost:8080/health
```

```text
HTTP/1.0 200 OK
Server: BaseHTTP/0.6 Python/3.12.3
Date: Wed, 23 Dec 2026 21:30:08 GMT
Content-Type: text/plain
Content-Length: 3

ok
```

For scripts, the status code alone is what matters. Here for a page that exists, for one that does not, and for a port where
nobody listens:

```bash run
curl -s -o /dev/null -w "%{http_code}\n" http://localhost:8080/health
curl -s -o /dev/null -w "%{http_code}\n" http://localhost:8080/nothing
curl -s -o /dev/null -w "%{http_code}\n" http://localhost:9999/health
echo "exit $?"
```

```text
200
404
000
exit 7
```

| Option | Does |
|---|---|
| `-s` | silent: no progress bar, no error message |
| `-o FILE` | write the body to FILE (`/dev/null` throws it away) |
| `-w "%{http_code}"` | print the status code at the end |
| `-f` | fail (exit code 22) on an error status like 404 or 500 |
| `--max-time 3` | give up after 3 seconds |

For port 9999, curl got no answer at all, prints `000` as the code, and ends with 7. Without `-s` it says why:

```bash run
curl http://localhost:9999/health
```

```text
curl: (7) Failed to connect to localhost port 9999 after 0 ms: Couldn't connect to server
```

In a script, `$( )` catches the status code in a variable, and an `if` decides (chapter 10). This one looks for a missing page:

```bash run
code=$(curl -s -o /dev/null -w "%{http_code}" http://localhost:8080/nothing)
if [ "$code" = 404 ]; then echo "no such page"; fi
```

```text
no such page
```

**Check yourself:** what does `curl -s -o /dev/null -w "%{http_code}"` print for a server that answers "500 Internal
Server Error"? (`500`.)
:::

:::step{type=task task=fetch_tonight title="Your turn: fetch tonight's plan"}
The website needs tonight's plan. In `/workspace/13-networking`, get it **from the running app**, which gives it at
`http://localhost:8080/tonight`, and save the **body** of the answer, and nothing else, in a file called
`tonight-fetched.json`.

When you send curl's output into a file, a small table with its progress appears on the screen. That is normal, and none of it goes
into the file; `-s` switches it off.

Look at what you saved:

```bash run
cd /workspace/13-networking
head -3 tonight-fetched.json
```

You are done when that shows a `{` and the first two lines of the plan, with the date and the site. Press **Check**.

The usual slips, each one tried against the check:

- `curl -i`. The headers go into the file too, so it no longer starts with `{`, and Check says the headers are in it.
- The app is not running any more. Then curl gets no answer, and the file is empty. `ss -ltnp` shows whether port 8080 has
  a listener; start the app again as in the step before.
:::

:::step{type=example title="Worked example: reading JSON answers"}
Most APIs answer in **JSON**, text that holds structured data. `jq` picks values out of it:

```bash run
curl -s http://localhost:8080/tonight | jq -r ".targets[].name"
```

```text
Crab Nebula
Orion Nebula
Jupiter
```

1. `.targets` is the list of targets; `[]` goes through each one; `.name` takes its name.
2. `-r` prints plain text, without JSON's quotes.

And the app keeps its own access log, like chapter 5's, one line per request. Here are its first six lines; yours show what
**you** asked for:

```bash run
head -6 /tmp/server.log
```

```text
Tara observatory app listening on port 8080
127.0.0.1 "GET /health HTTP/1.1" 200 -
127.0.0.1 "GET /health HTTP/1.1" 200 -
127.0.0.1 "GET /health HTTP/1.1" 200 -
127.0.0.1 code 404, message No such page
127.0.0.1 "GET /nothing HTTP/1.1" 404 -
```

Three ways to ask "is it up?", each a step deeper: `ss -ltn` (is something listening?), `nc -zv` (can I connect to the
port?), and `curl` (does it answer correctly?). You know the first and the last. `nc` only knocks on the door: `-z` sends
nothing, `-v` says what happened:

```bash run
nc -zv localhost 8080
nc -zv localhost 9999
```

```text
nc: connect to localhost (::1) port 8080 (tcp) failed: Connection refused
Connection to localhost (127.0.0.1) 8080 port [tcp/http-alt] succeeded!
nc: connect to localhost (::1) port 9999 (tcp) failed: Connection refused
nc: connect to localhost (127.0.0.1) port 9999 (tcp) failed: Connection refused
```

It tries both forms of localhost. On 8080 the IPv6 form, `::1`, is refused, because the app listens on IPv4 only, and then
`127.0.0.1` works. On 9999 both are refused. **Connection refused** is what most programs say when nothing listens on a port;
curl says it in its own words, "Couldn't connect to server".

A health check needs the last way, curl: an app can be listening and still answer 500 to everyone.
:::

:::step{type=predict title="Guess first"}
:::question
The app is running but every request gets status 500. What does plain `curl -s http://localhost:8080/health` do?
:::
- [ ] It prints the error page, and its exit code is 22
- [x] It prints the error page, and its exit code is 0
- [ ] It prints nothing, because `-s` hides the errors of the server
:::explain
curl's exit code says whether the conversation worked, not whether the answer was good. Check the status code with
`-w "%{http_code}"`, or use `-f` to make error statuses fail, with 22. (`-s` only silences curl itself, not the server's answer.)
:::
:::

:::step{type=task task=health_check title="Your turn: health.sh" file="13-networking/health.sh" line="5"}
Finish `health.sh` in `/workspace/13-networking`. Given an address as `"$1"`:

- if it answers with status **200** within **3 seconds**, print `UP` and exit with 0;
- otherwise (nothing listening, an error status, too slow), print `DOWN` and exit with 1.

Everything it needs is in the table of curl options and in the little `if` below it. Try it on a healthy page, on a missing one,
and on a port where nothing listens:

```bash run
cd /workspace/13-networking
bash health.sh http://localhost:8080/health; echo "exit $?"
bash health.sh http://localhost:8080/nothing; echo "exit $?"
bash health.sh http://localhost:9999/health; echo "exit $?"
```

You are done when these say `UP` and 0, then `DOWN` and 1 twice. (Does the first one say DOWN as well? Is the app still
running?) The check also tests a very slow server. Press **Check**.

The usual slips, each one tried against the check:

- Trusting curl's exit code, `if curl -s ... "$1"; then echo UP`. A server that answers 500 is still "a conversation that
  worked", so it said UP. Look at the status code.
- No time limit. A server that takes eight seconds still answers 200 in the end, so it said UP.
- `DOWN` without `exit 1`. The word is right, and every program that runs the script believes that all is well.
- Strict mode, and then silence. For a closed port curl itself fails, with 7, and `set -e` ends the script on that very line,
  before your `if`. Write `|| true` behind the closing `)`: "if this fails, carry on". The code is then `000`.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
`curl` says "Failed to connect to localhost port 8080 after 0 ms: Couldn't connect to server" (exit code 7). What does that
tell you?
:::
- [ ] The app is running, but it answers with an error like 500
- [ ] The name `localhost` could not be turned into an address
- [x] No program is listening on port 8080 of this machine
:::explain
There is no program behind that port, so the machine itself turns the connection away. (Many other programs, and older versions
of curl, call it "Connection refused".) `ss -ltnp` shows what is listening and where.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why does a health check need a time limit like `--max-time 3`?
:::
- [ ] Without it, curl asks again and again, and the log fills up
- [x] Without it, a server that hangs makes the check hang as well
- [ ] Without it, a slow answer gets a status other than 200
:::explain
Slow is a kind of down. A check that gives up after a few seconds turns "hanging" into a clear DOWN that can raise an
alarm.
:::
:::

:::step{type=deep-dive title="Go deeper: DNS, firewalls and the internet's plumbing"}
**DNS.** `example.com` becomes an address by asking DNS servers. Before that, every program looks into one small file,
`/etc/hosts`, which can name machines without any server. `getent hosts` asks the same way as the programs do:

```bash run
head -1 /etc/hosts
getent hosts localhost
```

```text
127.0.0.1	localhost
::1             localhost ip6-localhost ip6-loopback
```

For a name on the internet, `getent hosts example.com` prints nothing here, because this machine cannot ask anybody. On your own
computer it shows the address, and `dig example.com` shows the whole answer of the DNS server. Many mysterious outages are DNS
problems.

**TCP and the handshake.** HTTP travels over **TCP**, which first sets up a connection with three small messages, then
delivers every byte in order, resending what gets lost. Since 1 January 1983, when the ARPANET switched to TCP/IP, it
has been the base of the internet.

**Firewalls.** A server usually allows only a few ports from outside (22, 80, 443) and blocks the rest, with `ufw`,
`nftables` or the cloud provider's security groups. An app listening on `0.0.0.0` is reachable from outside only if the
firewall lets that port through; one listening on `127.0.0.1` is reachable only from the machine itself.

**Ports below 1024** have traditionally needed root to listen on. That is one reason apps listen on 8080 and a web
server like nginx, started as root and then dropping its rights, sits on 80 and 443 in front of them. (Docker switches this
rule off inside its containers, and this lab machine is one.)

**Speed.** A request to localhost takes well under a millisecond (the number is in seconds):

```bash run
curl -s -o /dev/null -w "%{time_total}\n" http://localhost:8080/health
```

```text
0.000675
```

Across a city it takes a few milliseconds, between continents a hundred or more. Each extra round trip is felt by users,
which is why big sites put copies of their pages close to people (a CDN).

**Stopping the app.** You are done with it. `pkill -f` looks at whole command lines (chapter 8):

```bash run
pkill -f "[s]erver.py 8080"
ss -ltn
```

Port 8080 is gone from the list. (The square brackets are a useful habit: the pattern `[s]erver.py` matches the text
`server.py`, but not the command line that contains the pattern itself. So the command never stops the shell that runs it.)
:::

:::step{type=recap}
You can now:

- explain IP addresses, DNS, ports, localhost and listening, and name the well-known ports;
- see what listens where with `ss -ltnp`, and recognise "Address already in use", "Couldn't connect to server" and "Connection
  refused";
- talk HTTP with `curl` (`-i`, `-s`, `-o`, `-w "%{http_code}"`, `-f`, `--max-time`) and read JSON with `jq`;
- write a health check that turns any failure, including a slow answer, into DOWN.

Next, chapter 14: running the app as a proper service, its logs with journalctl, and jobs on a schedule with cron.

:::photo{src="/lesson-images/linux/linux-13-notes.webp" alt="Handwritten notes about networking: address picks the machine; port picks the program; ss -ltnp: who listens?; curl -w '%&#123;http_code&#125;'; refused = nothing listening" ai="true"}
One page of notes for this chapter.
:::
:::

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

A program that waits for connections is **listening** on a port; a program that connects is a **client**. Normally, only one
program at a time can listen on a given port.

:::diagram{name="linux-ports"}
One address, many ports. Each port leads to one listening program; a client names both: address and port.
:::

`ip -brief address` lists this machine's network cards and their addresses:

```bash run
ip -brief address
```

```text
lo               UNKNOWN        127.0.0.1/8 ::1/128 
eth0@if30273     UP             10.88.232.82/28 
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

Two things are missing here, and on a bad day both can be missing on a real server.

**The name.** "Could not resolve host" means that nobody could turn the name into an address. A program looks into a small file
first, `/etc/hosts`, and then asks a DNS server. `getent hosts` asks in the same way as the programs do:

```bash run
head -1 /etc/hosts
getent hosts localhost
getent hosts example.com || echo "no address for that name"
```

```text
127.0.0.1	localhost
::1             localhost ip6-localhost ip6-loopback
no address for that name
```

**The way.** Even with an address, the packets must know where to go. That stands in the **routing table**:

```bash run
ip route
```

```text
10.88.232.80/28 dev eth0 proto kernel scope link src 10.88.232.82 
```

One line: the 16 addresses of your own small network are reached directly, through `eth0`. For any other address there is no line, and
so no way. Ask for the way to 8.8.8.8, a public DNS server:

```bash run
ip route get 8.8.8.8
```

```text
RTNETLINK answers: Network is unreachable
```

On a server with internet, `ip route` begins with the line that counts:

```text
default via 10.0.2.2 dev ens4 proto dhcp src 10.0.2.15 metric 100
```

`default` means "everything else", and `10.0.2.2` is the **router** that takes it from there. Without this line, a server reaches its
neighbours and nobody more.

**Check yourself:** an app listens on port 5432. What is it, most likely? (PostgreSQL.)
:::

:::step{type=try title="Start the app, and see it listen"}
`ss` (socket statistics) lists listening ports: `-l` listening, `-t` TCP (the kind of connection that HTTP and SSH use; more
about it in "Go deeper"), `-n` numbers instead of names. First with nothing running:

```bash run
cd /workspace/13-networking
ss -ltn
```

```text
State      Recv-Q     Send-Q         Local Address:Port           Peer Address:Port     Process     
LISTEN     0          4096              127.0.0.11:44295               0.0.0.0:*                    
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
[1] 129
State   Recv-Q  Send-Q   Local Address:Port    Peer Address:Port Process                            
LISTEN  0       5              0.0.0.0:8080         0.0.0.0:*     users:(("python3",pid=129,fd=3))  
LISTEN  0       4096        127.0.0.11:44295        0.0.0.0:*                                       
```

The app (`python3`, PID 129) is **LISTEN**ing on port **8080**. `0.0.0.0` means "on every address of this machine".
On a real incident this one command answers "is anything listening on the port, and which program is it?". (On a server, type
`sudo ss -ltnp`: without `sudo`, the last column stays empty for the programs of other users.) `Send-Q` says how many connections may
wait in line for the program to pick them up, and `Recv-Q` how many are waiting now. If that number stays high, the program cannot
keep up.

Leave the app running: the rest of the chapter talks to it. It lives in this terminal. If you close the tab, or come back tomorrow,
run the two boxes above again: the first one goes into the folder, and the second one starts the app.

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
back a **status code** (chapter 5's 200, 404, 500) and a **body**. `curl` is HTTP from the terminal. Ask the app how it is. (Back
after a break? Start the app again first, as the step before says.)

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
  a listener; start the app again as in "Start the app, and see it listen".
:::

:::step{type=example title="Worked example: JSON answers, and where a connection breaks"}
Most APIs answer in **JSON**, text that holds structured data. `jq` picks values out of it. (If nothing comes, the app is not running:
start it again as in "Start the app, and see it listen".)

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

**And when no answer comes?** "The site is down" can have five different reasons. Ask in this order, and stop at the first question
that gets a no:

| Question | Ask with | If the answer is no |
|---|---|---|
| 1. Does the name have an address? | `getent hosts NAME` | DNS has a problem, or the name is mistyped |
| 2. Is there a way to the address? | `ip route get ADDRESS` | no network, or no `default` line |
| 3. Is the machine there? | `ping -c 3 NAME` | it is off, or it was told not to answer |
| 4. Does somebody listen on the port? | `nc -zv -w 3 NAME PORT` | refused or timed out: see below |
| 5. Is the answer right? | `curl -i URL` | the network is fine; read the program's log |

Numbers 1, 2 and 5 you have done. (`ping` is not installed on this lab machine. On your own computer, `ping -c 3 example.com` shows
three answers, and how long each one took. When none comes, `traceroute example.com` lists the routers on the way, one by one, and
you see how far your packets get.) `nc` only knocks on the door: `-z` sends nothing, `-v` says what happened:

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

**Refused or timed out?** The two send you to different places. "Refused" is an answer: the machine is there and says that nobody
listens, so look at the **program**. A firewall usually throws the packet away, and then nobody answers at all. From a practice server
we asked an address behind which there is nothing (`-w 3` waits 3 seconds at most):

```other-machine
$ nc -zv -w 3 203.0.113.7 80
nc: connect to 203.0.113.7 port 80 (tcp) timed out: Operation now in progress
$ curl --max-time 3 http://203.0.113.7/
curl: (28) Connection timed out after 3002 milliseconds
```

Silence, until the time is up. A timeout points to the **way**: a firewall, a wrong address, or a machine that is off. Restarting the
program would not help.

A health check needs the last question, and so it needs curl: an app can be listening and still answer 500 to everyone.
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

:::step{type=concept title="Signing in to a server: ssh and keys"}
You reach this lab machine through a browser. A real server has no such page. You sit at your own computer and open a terminal **on the
server** with `ssh`, the secure shell: everything you type travels encrypted, to port 22 of the other machine.

This lab machine has no `ssh`, and there is no second machine to go to. So first the idea, which you can try here, and then the commands
for your own computer.

**Two keys instead of a password.** A password can be guessed, and on the open internet programs try to guess it all day long. So
people use a **key pair**, two small files that belong together. The **private key** stays on your computer, and nobody else
ever sees it. The **public key** may be known to the whole world: you put it on each server that you want to reach.

But how can a server know that you have the private key, if you never send it? Try it with `openssl`. Make a pair of the same kind that
`ssh` uses today, ed25519:

```bash run
cd /tmp
openssl genpkey -algorithm ed25519 -out my.key
openssl pkey -in my.key -pubout -out my.pub
ls -l my.key my.pub
```

```text
-rw------- 1 learner learner 119 Dec 24 00:48 my.key
-rw-r--r-- 1 learner learner 113 Dec 24 00:48 my.pub
```

(The private one got `600` by itself: chapter 7's rule for keys.) Now play the server, and invent a question that nobody has ever
asked. You, the visitor, **sign** it with the private key. The server checks the signature, and for that the public key is enough:

```bash run
echo "prove it: 83617" > question.txt
openssl pkeyutl -sign -inkey my.key -rawin -in question.txt -out answer.sig
openssl pkeyutl -verify -pubin -inkey my.pub -rawin -in question.txt -sigfile answer.sig
```

```text
Signature Verified Successfully
```

The private key never left your side, and still the server is sure. And if somebody listens to the line, and uses your signature the
next time? The next question is another one:

```bash run
echo "prove it: 99999" > question.txt
openssl pkeyutl -verify -pubin -inkey my.pub -rawin -in question.txt -sigfile answer.sig
rm my.key my.pub question.txt answer.sig
```

```text
Signature Verification Failure
```

The old answer is worth nothing. That is, in short, what `ssh` does each time you sign in. (What you sign there also holds a
number that belongs to this one connection, so your answer is good for this connection and no other.)

**On your own computer.** Linux, macOS and Windows have `ssh` (on Windows, in PowerShell). We ran this from a laptop to a practice
server; put your own user name and server in place of ours.

**1. Make the pair**, once. Press Enter to accept the place, and choose a passphrase: it locks the file, so that a stolen laptop is not
a stolen server.

```other-machine
$ ssh-keygen -t ed25519
Generating public/private ed25519 key pair.
Enter file in which to save the key (/home/learner/.ssh/id_ed25519):
Enter passphrase (empty for no passphrase):
Enter same passphrase again:
Your identification has been saved in /home/learner/.ssh/id_ed25519
Your public key has been saved in /home/learner/.ssh/id_ed25519.pub
```

**2. Bring the public half to the server.** This asks for your password on the server, for the last time:

```other-machine
$ ssh-copy-id learner@tara.example.org
The authenticity of host 'tara.example.org (172.25.0.10)' can't be established.
ED25519 key fingerprint is SHA256:RRtmBSbhQ36JT430zhE1Sj7fozOKF4XFHc7XbIduZbY.
This key is not known by any other names.
Are you sure you want to continue connecting (yes/no/[fingerprint])? yes
learner@tara.example.org's password:
Number of key(s) added: 1
```

The question in the middle comes at the first visit only. A server has a key pair too, and your computer has never seen this one.
Compare the fingerprint with the one that the administrator, or the page of your cloud, gives you. If it changes one day, `ssh` refuses
with a loud warning: the server was set up anew, or somebody stands between you and it. Find out which. (Windows has no `ssh-copy-id`.
There, sign in once with the password, and add the one line of your `.pub` file to `~/.ssh/authorized_keys` on the server.)

**3. Sign in**, work, and leave with `exit`:

```other-machine
$ ssh learner@tara.example.org
Enter passphrase for key '/home/learner/.ssh/id_ed25519':
Welcome to Ubuntu 24.04.5 LTS (GNU/Linux 6.8.0-155-generic x86_64)
learner@tara:~$ exit
logout
Connection to tara.example.org closed.
```

**4. Copy files.** `scp` works like `cp`, with the machine's name and a colon in front of the path. Nothing behind the colon means your
home folder there:

```other-machine
$ scp wind.sh learner@tara.example.org:
wind.sh                                                           100%  321   110.8KB/s   00:00
```

(We left out some lines of the server's greeting and of `ssh-copy-id`.) For a whole folder that you copy again and again,
`rsync -av photos/ learner@tara.example.org:photos/` sends only what has changed.

**What lies where:**

| File | On | What it is |
|---|---|---|
| `~/.ssh/id_ed25519` | your computer, nowhere else | the private key, mode `600`. Never copy it, never send it, never put it into Git |
| `~/.ssh/id_ed25519.pub` | your computer | the public key: one line of text |
| `~/.ssh/authorized_keys` | the server | the public keys that may sign in as this user, one on each line |
| `~/.ssh/known_hosts` | your computer | the public keys of the servers you have visited |

When it says `Permission denied (publickey)`, the server was reached and has no line for your key: a wrong user name, or the key was
never copied there. When it says `refused` or `timed out`, go back to the five questions.

**Check yourself:** a colleague needs access to the server. Which file do you ask for? (Only `id_ed25519.pub`. If the other one is sent
around, it is no longer private, and your colleague must make a new pair.)
:::

:::step{type=concept title="Closing doors: who can reach your server"}
A server on the internet gets visitors whom nobody invited: programs that try every address, every port and every common password. So
leave open only what must be open. That takes three steps, and you can try the first one here.

**1. Let a program listen to its own machine only.** Every line in the list of `ss` is a door, and the address in front of the port says
for whom it is. Start a second small web server, this time with `--bind 127.0.0.1`, and look:

```bash run
cd /workspace/13-networking
python3 -m http.server 8092 --bind 127.0.0.1 > /dev/null 2>&1 &
sleep 1
ss -ltn
```

```text
[2] 132
State      Recv-Q     Send-Q         Local Address:Port           Peer Address:Port     Process     
LISTEN     0          5                    0.0.0.0:8080                0.0.0.0:*                    
LISTEN     0          5                  127.0.0.1:8092                0.0.0.0:*                    
LISTEN     0          4096              127.0.0.11:44295               0.0.0.0:*                    
```

(Is 8080 missing in your list? Then the observatory app is not running: start it again first.)

Now knock at both with the address that other computers would use, the one of `eth0`. `hostname -I` prints it:

```bash run
me=$(hostname -I | cut -d' ' -f1)
curl -s -o /dev/null -w "$me:8080 gives %{http_code}\n" http://$me:8080/health
curl -s -o /dev/null -w "$me:8092 gives %{http_code}\n" http://$me:8092/
curl -s -o /dev/null -w "localhost:8092 gives %{http_code}\n" http://localhost:8092/
```

```text
10.88.232.82:8080 gives 200
10.88.232.82:8092 gives 000
localhost:8092 gives 200
```

The observatory app answers there. The new server does not: `000`, no answer at all, although it runs and answers on `localhost`. So a
database that only the app beside it needs should listen on `127.0.0.1`, and nobody outside can even try a password on it. Stop the
second server again (the square brackets keep the command from finding itself; "Go deeper" has more about them):

```bash run
pkill -f "[h]ttp.server 8092"
```

**2. Put a firewall in front of all doors.** It lets a few ports through (22, 80 and 443 on most servers) and drops the rest, also the
port of a program that somebody started and forgot. It can run on the server itself (`ufw`, `nftables`), and cloud providers have one in
front of it (security groups). On Ubuntu, `ufw` needs four lines. They need root, so this is the practice server again. **Let ssh in
first**, before you switch it on, or you lock yourself out:

```other-machine
$ sudo ufw allow OpenSSH
$ sudo ufw allow 443/tcp
$ sudo ufw enable
Command may disrupt existing ssh connections. Proceed with operation (y|n)? y
Firewall is active and enabled on system startup
$ sudo ufw status
Status: active

To                         Action      From
--                         ------      ----
OpenSSH                    ALLOW       Anywhere
443/tcp                    ALLOW       Anywhere
OpenSSH (v6)               ALLOW       Anywhere (v6)
443/tcp (v6)               ALLOW       Anywhere (v6)
```

The two lines with `(v6)` are the same rules for the longer addresses of IPv6. Whoever knocks at any other port gets no answer: a
timeout, not a refusal.

**3. Let nobody in without a key.** Once your key works, switch the passwords off, and all the guessing ends. Keep the terminal in
which you are signed in open until a second one has worked:

```other-machine
$ echo "PasswordAuthentication no" | sudo tee /etc/ssh/sshd_config.d/10-keys-only.conf
$ sudo sshd -t
$ sudo systemctl reload ssh
$ sudo sshd -T | grep -i passwordauth
passwordauthentication no
```

`sshd -t` checks the settings before they count, and `sshd -T` prints what holds now. Whoever comes without a key reads
`Permission denied (publickey).`

**A second set of rules.** Ubuntu's **AppArmor**, and **SELinux** on Fedora and Red Hat, also say what each *program* may touch,
whichever user runs it. If a service gets "Permission denied" although every `rwx` is right, look there: `sudo aa-status` on Ubuntu,
`getenforce` on the others. Do not switch it off to make an error go away; it limits what a broken-into program can do.

**Check yourself:** `ss -ltn` on a server shows `0.0.0.0:5432`, and only the app on the same machine uses that database. What do you
change first? (The database's own settings, so that it listens on `127.0.0.1`. The firewall is the second lock, for the day when
somebody changes them back.)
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

:::step{type=deep-dive title="Go deeper: DNS, the handshake, and the internet's plumbing"}
**DNS.** On your own computer, `dig example.com` shows the whole answer of the DNS server, with the number of seconds for which it may
be remembered. That is why a changed address reaches everybody only after a while. Many mysterious outages are DNS problems.

**TCP and the handshake.** HTTP travels over **TCP**, which first sets up a connection with three small messages, then
delivers every byte in order, resending what gets lost. Since 1 January 1983, when the ARPANET switched to TCP/IP, it
has been the base of the internet. You can watch the three messages with `tcpdump`, which prints the packets that pass a network card.
It needs root, so here is a practice server, while `curl` asks a program on port 8080:

```other-machine
$ sudo tcpdump -n -q -i lo -c 3 tcp port 8080
00:50:32.757139 IP 127.0.0.1.38686 > 127.0.0.1.8080: tcp 0
00:50:32.757157 IP 127.0.0.1.8080 > 127.0.0.1.38686: tcp 0
00:50:32.757171 IP 127.0.0.1.38686 > 127.0.0.1.8080: tcp 0
```

"May I?", "yes, and may I?", "yes", in 32 millionths of a second, and none of them carries data yet (`tcp 0`). When everything else
looks right, `tcpdump` settles the argument: does the packet arrive at all?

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
- find where a connection breaks, one question at a time: name, way, machine, port, answer; and tell "refused" from "timed out";
- sign in to a server of your own with `ssh` and a key pair, copy files with `scp`, and say which key stays at home;
- leave open only what must be open: a program that listens on `127.0.0.1`, a firewall, and sign-in with a key only;
- see what listens where with `ss -ltnp`, and recognise "Address already in use", "Couldn't connect to server" and "Connection
  refused";
- talk HTTP with `curl` (`-i`, `-s`, `-o`, `-w "%{http_code}"`, `-f`, `--max-time`) and read JSON with `jq`;
- write a health check that turns any failure, including a slow answer, into DOWN.

Next, chapter 14: running the app as a proper service, its logs with journalctl, and jobs on a schedule with cron.

:::photo{src="/lesson-images/linux/linux-13-notes.webp" alt="Handwritten notes about networking: address picks the machine; port picks the program; ss -ltnp: who listens?; curl -w '%&#123;http_code&#125;'; refused = nothing listening" ai="true"}
One page of notes for this chapter.
:::
:::

# Decisions

Important technical decisions, newest first: what was chosen, what else was considered, and why. Each entry says who
decided and when. Change a decision only with the owner, and add a new entry rather than editing an old one.

## 10 December 2026: Caddy, not nginx, carries the VS Code and Preview websockets

Decided by the owner ("go with caddy"), on this recommendation. Pre-launch item 3 (`ROADMAP.md`).

**The problem.** The Python backend relays every websocket message between the browser and the learner's machine:
each keystroke in VS Code, each message of a learner's app in Preview. With 100 learners typing, the backend spends
its time copying bytes instead of answering the API, and a slow relay is felt as typing lag.

**The choice.** The web server connects the browser straight to the learner's machine. The backend only decides, once
per connection, whether it may open and to which machine (Caddy's `forward_auth` calls `/api/proxy/auth`; the answer
carries the machine's address). Then Caddy carries the messages.

**Why Caddy rather than nginx:**

1. **Caddy is already there.** It is the site's front server on AWS: HTTPS certificates (it renews them itself), the
   security headers, the single page app, and the reverse proxy to the backend. nginx would be a second web server in
   the chain: another package to install, configure, upgrade, log and monitor, and another hop for every message.
2. **It can do the job as it is.** `forward_auth` (ask the backend, copy chosen headers from its answer), an upstream
   address taken from that header, websocket upgrades by default, and regular-expression edits of the Cookie header
   (LabBox's own cookies never reach a learner's app). nginx has the same pieces (`auth_request`,
   `auth_request_set`, `proxy_pass` with a variable), but needs a `resolver` line and its own websocket headers, and
   gives nothing Caddy lacks here.
3. **One configuration, one place.** The rules live in `deploy/aws/Caddyfile` and `Caddyfile.ide`, next to the rules
   they sit beside, and release.sh already installs and reloads them.
4. **Measured needs are small.** At most about 100 learners at once (`ROADMAP.md`, capacity target): a few hundred
   open websockets. Caddy (Go) carries that easily; nginx's lower per-connection memory does not matter at this size.

**When to look again:** if one server must carry thousands of open connections, or if a load test shows Caddy's
memory or latency as the limit, measure nginx then.

**What stays in Python, and why:**

- The Python relay itself, as the fallback: local development (Vite in front, no Caddy) and the tests use it, and the
  site keeps working if the Caddy rule is ever removed.
- VS Code's start page (the backend edits it: text sizes, the bridge script), the redirects a preview app sends, and
  the cookie filtering on ordinary page loads: these are plain requests, few and small.
- The terminal: it attaches inside the machine through the Docker API (`docker exec`), so there is no address inside
  the machine a web server could connect to.

**Safety rules that come with it:**

- Caddy deletes any machine-address header the browser sends before it asks the backend, so a learner cannot point
  the proxy at another machine; the address comes only from the backend's answer.
- The backend answers only with the address of the learner's own running machine, and only for ports the lab opens.
- Rollbacks stay safe: the Caddyfiles import the rule from the current release as `machine_ws*.caddy`, a pattern.
  A release from before the rule has no such file; Caddy then imports nothing and still starts (a missing plain import
  would stop it, and the whole site with it), and the backend's own relay carries the websockets again.
- Idle shutdown: the relay used to see typing; now the lab page tells the backend while the learner types in VS Code
  (it already hears "typing" from VS Code's bridge), so a busy machine is never stopped as idle.

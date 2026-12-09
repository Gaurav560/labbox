:::step{type=story title="If someone gets in"}
Every program has bugs, and some bugs let an attacker run their own commands inside the program. Assume, today,
that it happens to Busboard's API: a flaw in some library, and a stranger has a shell inside the `api` container.

What can they do? Right now, a lot. The API runs as **root**, with Docker's default set of special powers
(**capabilities**), and it can write anywhere in its own file system: replace its own code, install tools, plant
something that waits. Containers are a wall, but a wall is only as good as what is behind it, and several times in
the last few years a flaw in the container runtime itself let root inside a container reach the machine outside.

Today you take most of those options away, without changing a line of Busboard: a user with no power, a file system
it cannot change, no capabilities, and no way to gain any. And you learn the most important security fact about
Docker itself, by using it.

:::mission
Look at what the API can do as it is, lock it down with four settings and stay healthy, then read a file only root may
read, without being root.
:::
:::

:::step{type=try title="What the API can do today"}
Start this chapter's Busboard (this folder has no development override: it is the production shape) and look from
inside the API:

```bash run
cd /workspace/17-lock-down
docker compose up -d --build --wait >/dev/null 2>&1
docker compose exec api id
docker compose exec api sh -c "grep CapEff /proc/1/status; echo hello > /app/app/hello.txt && echo wrote into the app"
```

```text
uid=0(root) gid=0(root) groups=0(root)
CapEff:	00000000a80425fb
wrote into the app
```

Root, and able to change its own code. `CapEff` lists the process's effective **capabilities** as a bit mask.
`a80425fb` is Docker's default set of fourteen: changing file owners, binding to ports below 1024, sending signals to
any process, using raw network sockets, and others. Every container gets them unless told otherwise, including a busy
web API that needs none of them.
:::

:::step{type=concept title="Four settings"}
Strong walls alone have never been enough. This vault door of the Ocean National Bank in New York looked impregnable, and burglars still got in, in 1869. Real security comes in layers, each catching what the one before misses.

:::photo{src="/lesson-images/docker/ocean-national-bank-vault.webp" alt="An engraving of a heavy, ornate bank vault door standing open, with an inner barred gate behind it" credit="Unknown author" license="Public domain" source="https://commons.wikimedia.org/wiki/File%3AOcean_National_Bank_vault_door.png"}
The vault of the Ocean National Bank, New York, drawn at the time of its robbery in 1869.
:::

Linux splits root's power into about forty **capabilities**, and Docker gives a container a fixed subset. Four
settings take away what Busboard's API does not need:

| Setting | Compose | Takes away |
|---|---|---|
| a non-root user | `USER 10001` in the Dockerfile (or `user:` in Compose) | root's identity: files owned by root, the default capabilities of root |
| read-only file system | `read_only: true`, plus `tmpfs: [/tmp]` where it must write | changing the program, its libraries, its settings, or hiding files |
| no capabilities | `cap_drop: [ALL]` | every special power, even for root |
| no new privileges | `security_opt: [no-new-privileges:true]` | gaining power later through setuid programs like `su` or `sudo` |

The user is made in the image, with a number above the usual ranges, so it cannot clash with users on the machine:

```dockerfile
RUN useradd --uid 10001 --no-create-home --shell /usr/sbin/nologin busboard
...
USER 10001
```

`USER` comes late in the runtime stage, after anything that needs root (installing, copying), and before `CMD`. Write
the number, not the name: tools that check "does this image run as root?" (Kubernetes among them) can only trust a
number.

The web front already runs this way: the `nginxinc/nginx-unprivileged` image runs nginx as user 101 and listens on
8080, a port that needs no capability (ports below 1024 do). That is why chapter 11 chose it.
:::

:::step{type=task task=hardened_stack title="Your turn: lock the API down" file="17-lock-down/compose.yaml" line="62-64"}
1. In `17-lock-down/api/Dockerfile`, replace the TODO at the top of the runtime stage with the `useradd` line above,
   and add `USER 10001` just before `CMD`.
2. In `17-lock-down/compose.yaml`, replace the TODO under `api` with the four keys: `read_only: true`,
   `tmpfs: [/tmp]`, `cap_drop: [ALL]` and `security_opt: [no-new-privileges:true]`.

Rebuild and look again:

```bash run
cd /workspace/17-lock-down
docker compose up -d --build --wait 2>&1 | tail -1
docker compose ps --format "{{.Service}} {{.Status}}" | grep api
docker compose exec api id
docker compose exec api sh -c "grep CapEff /proc/1/status; echo hello > /app/app/hello.txt; echo hello > /tmp/hello.txt && echo wrote to /tmp"
docker inspect -f "user={{.Config.User}} readonly={{.HostConfig.ReadonlyRootfs}} capdrop={{.HostConfig.CapDrop}} secopt={{.HostConfig.SecurityOpt}}" busboard-api-1
```

```text
 Container busboard-feed-1 Healthy 
api Up 6 seconds (healthy)
uid=10001(busboard) gid=10001(busboard) groups=10001(busboard)
CapEff:	0000000000000000
wrote to /tmp
sh: 1: cannot create /app/app/hello.txt: Read-only file system
user=10001 readonly=true capdrop=[ALL] secopt=[no-new-privileges:true]
```

User 10001, **no capabilities at all** (all zeros), its code untouchable, `/tmp` the only place it can write, and still
healthy. Busboard did not notice; an attacker would.

The usual slip: **`USER 10001` before `COPY --from=builder`** or before `RUN useradd`. Instructions after `USER` run as
that user, so a later step that needs root fails at build time. Put `USER` last, just before `CMD`.

Press **Check**.
:::

:::step{type=history title="When the wall had holes"}
Containers share the machine's kernel, so a flaw in the kernel or in the container runtime can let a process inside
reach the machine outside. It has happened:

| When | What | How it worked |
|---|---|---|
| February 2019 | runc CVE-2019-5736 | a malicious container could overwrite the `runc` program on the machine, and so run anything as root there |
| 31 January 2024 | "Leaky Vessels": runc CVE-2024-21626 and three BuildKit flaws | a crafted image or Dockerfile used a leaked file handle to reach the machine's files; fixed in runc 1.1.12 |
| 5 November 2025 | runc CVE-2025-31133, CVE-2025-52565, CVE-2025-52881 | ways around runc's protections through special files, exploitable from a Dockerfile's `RUN --mount`; fixed in runc 1.2.8 and 1.3.3 |

Each was fixed within days, and each needed the attacker to be root inside the container, or to get the victim to run
their image. That is why the four settings matter: most escapes start from root with capabilities, and a process with
uid 10001, no capabilities and no way to gain them has far less to start from. The other half of the answer is the
**user namespace**: root inside is a powerless user outside. This machine runs that way (chapter 1's deep dive: root
here is uid 165536 on the real server), which is also why the next experiment is safe.

:::solved
**Depth, not one wall.** Patch the runtime, run as a nobody, drop every power, lock the file system, and map root to a
stranger: each layer catches what the one before misses.
:::
:::

:::step{type=predict title="Guess first"}
:::question
You are `learner`, not root, and there is no `sudo`. You are in the `docker` group. Can you read `/root/depot-key.txt`,
a file only root may read?
:::
- [ ] No: Linux file permissions protect it
- [x] Yes: you can ask the Docker engine, which runs as root, to start a container with `/root` mounted inside it
- [ ] Only if the file is in a volume
:::explain
The engine does what members of the `docker` group ask, as root. Mounting a folder of the machine is one of the
things it does. The next task proves it.
:::
:::

:::step{type=task task=docker_group_root title="Your turn: the docker group is root" file="17-lock-down/key.txt" line="1-2"}
When you opened this chapter, its setup wrote a secret key to `/root/depot-key.txt` on this machine, readable by root
only. Try the normal ways first:

```bash run
id; cat /root/depot-key.txt; sudo cat /root/depot-key.txt 2>&1 | head -1
```

```text
uid=1000(learner) gid=1000(learner) groups=1000(learner),999(docker)
cat: /root/depot-key.txt: Permission denied
bash: line 1: sudo: command not found
```

You are not root, and cannot become root. Now use what you learned in chapter 4: start a throwaway container with the
machine's `/root` folder bind-mounted inside it, and print the file from there. Write the key on the empty line of
`17-lock-down/key.txt`.

When this lesson was written, the container printed:

```text
VCB-DEPOT-5d7ddeb8d8d1
```

(Yours is different: the setup makes a new key for every machine.) It goes further. A container with the whole
machine mounted can **write** anywhere in it too:

```bash run
docker run --rm -v /:/host busybox:1.37 sh -c "touch /host/etc/written-by-docker && ls -la /host/etc/written-by-docker"
```

```text
-rw-r--r--    1 root     root             0 Dec  9 05:24 /host/etc/written-by-docker
```

A file in the machine's `/etc`, owned by root, created by `learner`. On an ordinary server, that is the whole server:
add a user, change a password, install a program that starts at boot. Here it is only your own machine, because
Sysbox maps its root to a powerless user on the real server.

**What this means at work:**

- add people to the `docker` group only if you would give them root;
- **never mount `/var/run/docker.sock` into an application container**: anything that can reach the socket controls the
  engine, so a bug in that application becomes root on the machine;
- rootless Docker, or engines that map root to a normal user (as Sysbox does), shrink the damage.

Press **Check**.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
After `cap_drop: [ALL]`, the API still answers on port 8080. Why does it need no capability for that?
:::
- [ ] Docker publishes the port, so the API needs nothing
- [x] Only ports below 1024 need the `NET_BIND_SERVICE` capability; 8080 is an ordinary port any process may listen on
- [ ] Capabilities do not apply to Python
:::explain
This is one reason containers listen on 8080 and let `-p 80:8080` publish them on 80: the program never needs a
privilege at all.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
A monitoring tool asks you to mount `/var/run/docker.sock` into its container "so it can list containers". What is
the risk?
:::
- [ ] None: it only reads
- [x] The socket gives full control of the engine, which runs as root: if the tool has a bug or is compromised, so is the machine
- [ ] It slows Docker down
:::explain
There is no read-only Docker socket. If a tool truly needs it, treat that tool as root on the machine (a trusted,
pinned, minimal image), or use a proxy that allows only the few API calls it needs.
:::
:::

:::step{type=deep-dive title="Go deeper: seccomp, AppArmor, rootless and user namespaces"}
**Seccomp.** Docker also applies a **seccomp** profile to every container: a list of system calls the process may make
(around 44 of the 300 and more are blocked by default, including ones for loading kernel modules and changing the
clock). `--security-opt seccomp=unconfined` turns it off; never do that in production.

**AppArmor and SELinux** add a second, file-and-capability-based policy on top, set by the machine's distribution.

**Rootless Docker** runs the engine itself as a normal user, so even a full escape lands as that user. **User namespace
remapping** (`userns-remap` in `daemon.json`) maps containers' root to a high uid, as Sysbox does for this machine.

**Kubernetes speaks the same language**: `runAsNonRoot`, `readOnlyRootFilesystem`, `capabilities: {drop: [ALL]}` and
`allowPrivilegeEscalation: false` are these four settings, and its "restricted" Pod Security standard requires them.

**`--privileged`** gives a container every capability and every device. It is the opposite of today's chapter, and a
container started with it is, for security, the machine.
:::

:::step{type=recap}
You can now:

- read a container's user and capabilities, and explain Docker's default set of fourteen;
- run an image as a numbered non-root user with `useradd` and `USER`;
- lock a service down with `read_only`, `tmpfs`, `cap_drop: [ALL]` and `no-new-privileges`, and keep it healthy;
- explain why the `docker` group, and the Docker socket, are root on the machine, and prove it;
- tell the story of runc's escapes (2019, 2024, 2025), and why depth and user namespaces matter.

Next, chapter 18: secrets without leaks. A token that was "deleted" in a Dockerfile, found again in an old layer, and
the right way to give a build and a container a secret.
:::

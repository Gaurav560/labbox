# Item 5: lab machines' internet access (plan, 5 December)

## What is true today

- 19 labs already run on a private per-learner network with **no internet**: they reach only their own services
  (databases, Redis) and, for AI labs, the LLM gateway through a small relay that can talk to nothing else.
- Rust from zero has no network at all.
- **9 labs use Docker's normal network, with the whole internet open:** python-basics, python-collections,
  fastapi-first-api, javascript-basics, javascript-inside-out, go-basics, java-basics, java-collections,
  spring-boot-first-api. A free account on one of these can download or send anything, from our server's address.
- Their lessons and checks need almost none of it: Maven runs offline (`-o`) from the warmed cache, Go says the machine
  has no outside modules, npm is only mentioned, checks always run without a network. The one exception: Python from
  zero, chapter 16, "your lab machine can reach PyPI, so `pip install requests` works" (a try-it step, not a check).

## The change

1. Those 9 labs move to the private lab network: no internet.
2. A new lab setting, `workspace.packages`, lets a lab reach its language's package registry and nothing else:
   `pypi` (pypi.org, files.pythonhosted.org), `npm` (registry.npmjs.org), `go` (proxy.golang.org, sum.golang.org).
   It is a tiny proxy per machine (tinyproxy on Alpine, our own image `labbox/egress`, 16 MB of memory), on the private
   network and Docker's network, that refuses every other address. The machine gets `HTTPS_PROXY` pointing at it, so
   `pip install`, `npm install` and `go get` work as before; `curl` to anything else fails.
   - Python labs and FastAPI: `pypi`. JavaScript labs: `npm`. Go: `go`. Java and Spring Boot: none (Maven is offline).
3. A learner's machine built on the old network is rebuilt once on the private one the next time it starts (files and
   home folder kept, as when VS Code was removed from language labs).

## How it is tested

- Backend: the setting is checked (`packages` needs the private network); the proxy allows a registry and refuses
  other sites (Docker test: `pip download` works, `curl https://example.com` fails); an old machine is rebuilt.
- `test-lab` for the 9 labs (starter fails, solution passes); browser tests for Preview in FastAPI and Spring Boot.

## What learners notice

Nothing in the lessons. `pip install` / `npm install` keep working; other downloads from the lab machine stop.

# The POC security checklist, checked line by line (8 December)

The checklist is `labbox-poc-spec.md` section 13 ("must all be true before AWS"). Each line was checked on real
containers (`backend/tests/test_security_checklist_docker.py`, which now runs with every full test run), in the code,
and on the AWS server.

| # | Rule | Result | Evidence |
|---|---|---|---|
| 1 | Learner machines run as uid 1000, never root | Pass | The test reads `Config.User` (`1000:1000`) of every lab machine and runs `id -u` inside one: 1000. |
| 2 | `cap_drop ALL`, `no-new-privileges`, pids, memory and CPU limits on every container | Pass | The test inspects every container a learner causes: their machine, its database (`sql-from-zero`), the AI relay (`agent-from-scratch`), the package proxy (`python-basics`). All have CapDrop ALL, no-new-privileges, PidsLimit, Memory and NanoCpus set. Check containers: recorded during a real Check, same settings. |
| 3 | No `privileged`, no Docker socket in any learner container | Pass | The test: `Privileged` false and no `docker.sock` mount on every container above. |
| 4 | Check containers have no network and read the tests read-only | Pass (fresh checks) | Recorded during a real Check: `network_mode: none`, `/check/tests` mounted `ro`. Live checks (by design) join the learner's private lab network to test their running service; they run the checker image, never learner code, and see the learner's files only read-only. |
| 5 | Hidden tests never reach the workspace and are never served | Pass | The test: no hidden test file appears in a fresh workspace. In the code, `tests_dir` is read only by the checker (copied into the check container) and by the design grader (its rubric, used on the server; learners see their score and one line of feedback). Lab images leave `tests/` out (`.dockerignore`, `test_solution_and_tests_stay_out_of_images`). |
| 6 | The file API blocks path traversal and symlink escape | Pass | `workspace_files.safe_path` resolves every path inside the learner's folder; covered by the existing file API tests. |
| 7 | User A cannot touch user B's workspace: the user comes from the login only | Pass | Every learner route takes the user from the login (`get_current_user`). The only route with a user id in the address is `PUT /api/admin/learners/{id}/lab-limit`, admin only; the plan route is admin only too. Quiz rooms check membership; teams join by code. |
| 8 | WebSockets require a login | Pass | Terminal: a one-minute ticket (or the login token); Preview and VS Code: the preview pass cookie; Jarvis: a one-minute ticket. The test opens each without one: refused. |
| 9 | `JWT_SECRET` comes from `.env`, never hard-coded | Pass | `config.py`: required, no default; shorter than 16 characters refuses to start. |
| 10 | On the server: gVisor (`CONTAINER_RUNTIME=runsc`) | **Not done** | The server runs Docker's default runtime (runc); gVisor is not installed. It adds a second wall between learner code and the server's kernel. Needs a plan and an OK: install `runsc` on the server, then run test-lab for all 30 labs under it (databases and VS Code may need changes), and measure the speed cost. |
| 11 | On the server: no container reaches the cloud metadata service (169.254.169.254) | Pass | The server's `DOCKER-USER` chain has `-d 169.254.169.254/32 -j DROP`; a container on Docker's network cannot reach it (checked 8 December). Lab machines are on internal networks anyway, and the package proxy refuses anything but its registries. The test checks the lab side on every run. |

Added since the POC (spec section 1, "plus"): previews on their own address (built, waiting for the DNS record),
no open internet from lab machines (live 5 December), disk quotas (waiting for an AWS disk), provider keys never in
containers (labs get a gateway key that works only for that learner and lab; the OpenAI key stays on the server).

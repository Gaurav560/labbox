# Load tests: many learners at once

Three small programs against a **development** server (never the live site: they make accounts and machines). The server
is started so that it believes it has 4 processors, like the live one: Python sizes its thread pool by that number, and a
laptop with 16 hides the faults these tests are for (24 December: the ninth open terminal of a worker froze it).

```bash
cd backend
FAKE_CPUS=4 PASSWORD_LOGIN=true SIGNUPS_PER_IP_HOUR=5000 CHECKS_PER_IP_MINUTE=100000 LLM_GATEWAY_ENABLED=false \
  PYTHONPATH=../tools/loadtest:. .venv/bin/python -m uvicorn capped:app --port 8011 --workers 2
```

In a second terminal, from `backend/`:

```bash
.venv/bin/python ../tools/loadtest/terminals.py 8011 100 6            # 100 open terminals of 6 learners, each types and waits
.venv/bin/python ../tools/loadtest/classroom.py 8011 30 python-basics 01-functions   # 30 learners open the lab together
.venv/bin/python ../tools/loadtest/checks.py 8011 30 go-basics 01-first-program   # 30 learners press Check together
```

Good on 24 December (2 workers, a very busy laptop): all 100 terminals answer within 0.04 s; 30 checks at once are all
judged, the last after 62 s, and other pages answer in half a second meanwhile. Afterwards: `scripts/labbox test-accounts
cleanup --since-id <the first new id>`.

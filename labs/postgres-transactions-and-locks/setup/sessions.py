"""Background sessions for an incident: python3 sessions.py NAME[@ROLE]:COUNT[:SQL] ... opens COUNT connections named
NAME (application_name), as ROLE (postgres if none). With SQL, each runs it once. Like many job runners, a job treats a cancelled query as an order to
stop (it stays connected, idle) and a lost connection as a glitch (it reconnects after 3 seconds and starts again).
Started by a chapter's NN.sh with setsid, so chapter.sh can stop the whole group later."""
import sys
import threading
import time

import psycopg


idle = []  # connections kept open (a closed one would vanish from pg_stat_activity)


def connect(name):
    name, _, role = name.partition("@")
    return psycopg.connect(host="db", user=role or "postgres", password="labpass", dbname="gridpay",
                           application_name=name, autocommit=True)


def job(name, sql):
    conn = connect(name)
    while True:
        try:
            conn.execute(sql)
            print(f"{name}: finished", flush=True)
            return
        except psycopg.errors.QueryCanceled:
            print(f"{name}: cancelled, stopping", flush=True)
            idle.append(conn)  # the session stays connected, idle
            return
        except psycopg.OperationalError as e:
            print(f"{name}: connection lost ({str(e).splitlines()[0]}), reconnecting", flush=True)
            time.sleep(3)
            conn = connect(name)


for spec in sys.argv[1:]:
    name, count, *rest = spec.split(":", 2)
    for _ in range(int(count)):
        if rest:
            threading.Thread(target=job, args=(name, rest[0]), daemon=True).start()
        else:
            idle.append(connect(name))
while True:
    time.sleep(3600)

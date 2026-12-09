"""Chapter 7: Postgres as a StatefulSet (headless Service, a claim per pod on busboard-retain), and the migrate Job."""
import time

from common import Fail, get, kubectl, need


def _psql(sql: str) -> tuple[int, str]:
    r = kubectl("exec", "db-0", "-n", "busboard", "-c", "postgres", "--", "psql", "-U", "postgres", "-tAc", sql)
    return r.returncode, (r.stdout or r.stderr).strip()


def db_statefulset(here: str) -> str:
    svc = need("service", "db", how="Apply k8s/db.yaml from 07-postgres.")
    if svc["spec"].get("clusterIP") != "None":
        raise Fail("The Service db should be headless (clusterIP: None), so that db-0 gets a DNS name of its own.",
                   expected="None", actual=svc["spec"].get("clusterIP"))
    sts = need("statefulset", "db", how="Apply k8s/db.yaml from 07-postgres.")
    if sts["spec"].get("serviceName") != "db":
        raise Fail("The StatefulSet db should name its headless Service (serviceName: db).", expected="db",
                   actual=sts["spec"].get("serviceName"))
    tmpl = next((t for t in sts["spec"].get("volumeClaimTemplates", []) if t["metadata"]["name"] == "data"), None)
    if tmpl is None or tmpl["spec"].get("storageClassName") != "busboard-retain":
        raise Fail("db needs a claim template named data on the class busboard-retain.", expected="data on busboard-retain",
                   actual=[(t["metadata"]["name"], t["spec"].get("storageClassName")) for t in sts["spec"].get("volumeClaimTemplates", [])])
    pvc = get("pvc", "data-db-0")
    if not pvc or pvc.get("status", {}).get("phase") != "Bound" or pvc["spec"].get("storageClassName") != "busboard-retain":
        raise Fail("The claim data-db-0 is not Bound on busboard-retain. It is made from the template when db-0 starts.",
                   expected="data-db-0 Bound", actual=(pvc or {}).get("status", {}).get("phase", "missing"))
    if sts.get("status", {}).get("readyReplicas", 0) < 1:
        raise Fail("db has no ready pod. `kubectl logs db-0 -n busboard` shows what Postgres says.", expected="1/1")
    for _ in range(30):
        code, out = _psql("select 1")
        if code == 0 and out == "1":
            return "Postgres runs as db-0, with its own disk on the Retain class and its own DNS name."
        time.sleep(1)
    raise Fail("db-0 runs, but Postgres does not answer `select 1`.", expected="1", actual=out[-200:])


def migrate_job(here: str) -> str:
    cm = need("configmap", "migrations", how="Create it from ../busboard/migrations with kubectl create configmap.")
    keys = sorted(cm.get("data", {}))
    if keys != ["001_stops.sql", "002_route_7.sql"]:
        raise Fail("The ConfigMap migrations should hold the two files of busboard/migrations.",
                   expected=["001_stops.sql", "002_route_7.sql"], actual=keys)
    job = need("job", "migrate", how="Apply k8s/migrate.yaml from 07-postgres.")
    want = {"backoffLimit": 4, "ttlSecondsAfterFinished": 86400}
    got = {k: job["spec"].get(k) for k in want}
    if got != want:
        raise Fail("migrate should try at most four times and be deleted a day after it finishes.", expected=want, actual=got)
    for _ in range(60):
        job = get("job", "migrate") or job
        if job.get("status", {}).get("succeeded", 0) >= 1:
            break
        time.sleep(1)
    else:
        raise Fail("migrate has not completed. `kubectl logs job/migrate -n busboard` shows how far it got.",
                   expected="Complete", actual=job.get("status", {}).get("conditions"))
    code, out = _psql("select count(*) from stops where route = '7'")
    if out != "3":
        raise Fail("The database does not have route 7's three stops: the second migration did not apply.", expected="3", actual=out)
    return "The schema arrived by a Job that ran once, finished, and left its log behind for a day."

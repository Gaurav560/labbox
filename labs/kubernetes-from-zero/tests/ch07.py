"""Chapter 7: Postgres as a StatefulSet (headless Service, a claim per pod on busboard-retain), and the migrate Job."""
import time

from common import Fail, get, kubectl, need, pod_problem, pods_of, quantity, wait_rollout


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
    fresh = (" A StatefulSet's templates cannot be changed: `kubectl delete statefulset db -n busboard`, then apply the corrected "
             "file. A claim that already exists stays as it was made; delete it too (`kubectl delete pvc data-db-0 -n busboard`).")
    size, modes = tmpl["spec"].get("resources", {}).get("requests", {}).get("storage"), tmpl["spec"].get("accessModes", [])
    if quantity(size) != quantity("512Mi"):
        raise Fail("The claim template data should ask for 512 MiB." + fresh, expected="512Mi", actual=size)
    if modes not in (["ReadWriteOnce"], ["ReadWriteOncePod"]):
        raise Fail("The claim template data should be readable and writable from one node." + fresh, expected="one node, read and write", actual=modes)
    for _ in range(40):  # the claim is made when db-0 starts, and its volume right after
        pvc = get("pvc", "data-db-0") or {}
        if pvc.get("status", {}).get("phase") == "Bound":
            break
        time.sleep(1)
    else:
        raise Fail("The claim data-db-0 is not Bound. It is made from the template when db-0 starts; `kubectl describe pvc "
                   "data-db-0 -n busboard` says what it waits for.", expected="Bound", actual=pvc.get("status", {}).get("phase", "missing"))
    if pvc["spec"].get("storageClassName") != "busboard-retain" or quantity(pvc.get("spec", {}).get("resources", {}).get("requests", {}).get("storage")) != quantity("512Mi"):
        raise Fail("The claim data-db-0 is an older one, made from another template: a claim keeps the class and the size it was "
                   "made with. Delete the StatefulSet and this claim, then apply k8s/db.yaml again.", expected="512Mi on busboard-retain",
                   actual=f"{pvc['spec'].get('resources', {}).get('requests', {}).get('storage')} on {pvc['spec'].get('storageClassName')}")
    wait_rollout("statefulset", "db")
    for _ in range(30):
        code, out = _psql("select 1")
        if code == 0 and out == "1":
            return "Postgres runs as db-0, with its own disk on the Retain class and its own DNS name."
        time.sleep(1)
    raise Fail("db-0 runs, but Postgres does not answer `select 1`. `kubectl logs db-0 -n busboard` shows what it says.",
               expected="1", actual=out[-200:])


def migrate_job(here: str) -> str:
    cm = need("configmap", "migrations", how="Create it from ../busboard/migrations with kubectl create configmap.")
    keys = sorted(cm.get("data", {}))
    if keys != ["001_stops.sql", "002_route_7.sql"]:
        raise Fail("The ConfigMap migrations should hold the two files of busboard/migrations.",
                   expected=["001_stops.sql", "002_route_7.sql"], actual=keys)
    job = need("job", "migrate", how="Apply k8s/migrate.yaml from 07-postgres. (A finished Job goes away by itself, a day "
                                     "after it is done. Then apply it once more: the migrations are safe to repeat.)")
    again = " A Job cannot be changed: `kubectl delete job migrate -n busboard`, then apply the corrected file."
    if job["spec"].get("backoffLimit") != 4:
        raise Fail("After a first failure, migrate should try four more times and then give up." + again, expected="4 more tries",
                   actual=f"{job['spec'].get('backoffLimit')} more (a Job that says nothing gets 6)")
    if job["spec"].get("ttlSecondsAfterFinished") != 86400:
        raise Fail("migrate should be deleted one day after it has finished." + again, expected="86400 seconds",
                   actual=job["spec"].get("ttlSecondsAfterFinished", "never"))
    for _ in range(60):
        job = get("job", "migrate") or job
        if job.get("status", {}).get("succeeded", 0) >= 1:
            break
        time.sleep(1)
    else:
        pods = pods_of("batch.kubernetes.io/job-name=migrate")
        raise Fail("migrate has not completed" + (f": {pod_problem(pods[-1])}" if pods else "") + ". `kubectl logs job/migrate -n "
                   "busboard` shows how far it got.", expected="Complete",
                   actual=[x["type"] for x in job.get("status", {}).get("conditions", [])] or "still running")
    for _ in range(20):
        code, out = _psql("select count(*) from stops where route = '7'")
        if code == 0 or "does not exist" in out:
            break
        time.sleep(1)
    if code != 0 and "does not exist" not in out:
        raise Fail("The Job is done, but Postgres in db-0 does not answer, so the schema cannot be checked. Repair the "
                   "StatefulSet db first.", expected="an answer from Postgres", actual=out[-200:])
    if out != "3":
        raise Fail("The database does not have route 7's three stops. If you made the database anew after the Job ran, delete "
                   "the Job and apply it once more: the migrations are safe to repeat.", expected="3 stops", actual=out[-200:])
    return "The schema arrived by a Job that ran once, finished, and left its log behind for a day."

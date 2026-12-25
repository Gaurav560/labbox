"""Chapter 7: Postgres as a StatefulSet (headless Service, a claim per pod on busboard-retain), and the migrate Job."""
import time

from common import Fail, get, kubectl, label_slip, need, needs_a_person, pod_problem, pods_of, quantity, wait_rollout

ROUTE_7 = {"Lake Road", "Fish Market", "Textile Market"}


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
        raise Fail("The StatefulSet db should name its headless Service (serviceName: db). This field cannot be changed later: `kubectl delete statefulset db -n busboard`, then apply the "
                   "corrected file. The claim data-db-0 stays, with its data.", expected="db", actual=sts["spec"].get("serviceName") or "nothing")
    copies = sts["spec"].get("replicas", 1)
    if copies != 1:
        raise Fail(f"The StatefulSet db asks for {copies} copies. " + ("These are separate databases behind one name, and the API meets one of them by chance. Busboard has one"
                   if copies else "Bring the database back") + ": `kubectl scale statefulset/db -n busboard --replicas=1`.", expected="replicas: 1", actual=f"replicas: {copies}")
    fresh = (" A StatefulSet's templates cannot be changed: `kubectl delete statefulset db -n busboard`, then apply the corrected "
             "file. A claim that already exists stays as it was made; delete it too (`kubectl delete pvc data-db-0 -n busboard`).")
    tmpl = next((t for t in sts["spec"].get("volumeClaimTemplates", []) if t["metadata"]["name"] == "data"), None)
    if tmpl is None or tmpl["spec"].get("storageClassName") != "busboard-retain":
        raise Fail("db needs a claim template named data on the class busboard-retain." + (fresh if tmpl else ""), expected="data on busboard-retain",
                   actual=", ".join(f"{t['metadata']['name']} on {t['spec'].get('storageClassName') or 'the default class'}" for t in sts["spec"].get("volumeClaimTemplates", [])) or "no template")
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
                   "made with. Delete the StatefulSet and this claim (`kubectl delete statefulset db -n busboard`, then `kubectl delete pvc data-db-0 -n busboard`), then apply k8s/db.yaml again.",
                   expected="512Mi on busboard-retain",
                   actual=f"{pvc['spec'].get('resources', {}).get('requests', {}).get('storage')} on {pvc['spec'].get('storageClassName')}")
    wait_rollout("statefulset", "db")
    for _ in range(60):          # the first start creates the database's files
        code, out = _psql("select 1")
        if code == 0 and out == "1":
            slip = label_slip(tmpl["metadata"].get("labels"), {"app.kubernetes.io/part-of": "busboard", "app.kubernetes.io/component": "db"})
            return ("Postgres runs as db-0, with its own disk on the Retain class and its own DNS name."
                    + (f" (The claim template {slip}, and the task asks for the two labels there. Here it makes no difference: the StatefulSet puts the labels of its selector on every claim.)" if slip else ""))
        time.sleep(1)
    raise Fail("db-0 runs, but Postgres does not answer `select 1`. `kubectl logs db-0 -n busboard` shows what it says.",
               expected="1", actual=out[-200:])


def migrate_job(here: str) -> str:
    cm = need("configmap", "migrations", how="Create it from ../busboard/migrations with kubectl create configmap.")
    keys, files = sorted(cm.get("data", {})), ["001_stops.sql", "002_route_7.sql"]
    if not set(files) <= set(keys):          # a migration of the learner's own may stand beside them
        raise Fail("The ConfigMap migrations should hold the two files of busboard/migrations. Make it again from the folder: `kubectl delete configmap migrations -n busboard`, then the "
                   "command of step 1.", expected=", ".join(files), actual=", ".join(keys) or "nothing")
    ran = get("job", "migrate") is None and ROUTE_7 <= set(_psql("select name from stops where route = '7'")[1].splitlines())
    job = need("job", "migrate", how="Apply k8s/migrate.yaml from 07-postgres." + (" (The schema is in the database already. A finished Job goes away by itself, a day after it is done, or somebody "
                                     "deleted it. Apply it once more: the migrations are safe to repeat.)" if ran else ""))
    numbers = " Correct the file and apply it again: these two numbers of a Job may change, only its pod template may not."
    if job["spec"].get("backoffLimit") != 4:
        raise Fail("After a first failure, migrate should try four more times and then give up." + numbers, expected="4 more tries",
                   actual=f"{job['spec'].get('backoffLimit')} more (a Job that says nothing gets 6)")
    if job["spec"].get("ttlSecondsAfterFinished") != 86400:
        raise Fail("migrate should be deleted one day after it has finished." + numbers, expected="86400 seconds",
                   actual=job["spec"].get("ttlSecondsAfterFinished", "never"))
    fresh = " A Job's pod template cannot be changed: `kubectl delete job migrate -n busboard`, then apply the corrected file."
    if job.get("status", {}).get("succeeded", 0) < 1:
        made_from = {}
        for v in job["spec"]["template"]["spec"].get("volumes", []):
            for s in [v, *(v.get("projected") or {}).get("sources", [])]:
                made_from |= {("ConfigMap", s["configMap"].get("name")): v["name"]} if s.get("configMap") else {("Secret", s["secret"].get("secretName") or s["secret"].get("name")): v["name"]} if s.get("secret") else {}
        if ("ConfigMap", "migrations") not in made_from:
            raise Fail("No volume of the Job's pod is made from the ConfigMap migrations, so psql finds no SQL files." + fresh, expected="the volume migrations from the ConfigMap migrations",
                       actual=", ".join(f"{name} from the {kind} {source}" for (kind, source), name in made_from.items()) or "no such volumes")
    stuck = ""
    for i in range(90):
        job = get("job", "migrate") or job
        if job.get("status", {}).get("succeeded", 0) >= 1:
            break
        if any(c["type"] == "Failed" and c["status"] == "True" for c in job.get("status", {}).get("conditions", [])):
            break
        if i % 5 == 4:          # a pod that waits for a person does not get better by waiting
            before, stuck = stuck, next(filter(None, map(needs_a_person, pods_of("batch.kubernetes.io/job-name=migrate"))), "")
            if stuck and stuck == before:
                break
        time.sleep(1)
    if job.get("status", {}).get("succeeded", 0) < 1:
        pods = pods_of("batch.kubernetes.io/job-name=migrate")
        if not pods and any(c["type"] == "Failed" and c["status"] == "True" for c in job.get("status", {}).get("conditions", [])):
            raise Fail("migrate has given up after its last try, and its pod is gone, and the log with it. Delete the Job, apply it again, and read `kubectl logs job/migrate -n busboard` while it "
                       "tries.", expected="Complete", actual="Failed")
        if not pods:
            raise Fail("migrate has no pod yet. `kubectl describe job migrate -n busboard` says why, in its last lines.", expected="Complete", actual="no pod")
        raise Fail(f"migrate has not completed: {pod_problem(pods[-1])}. `kubectl logs job/migrate -n busboard` shows how far it got.", expected="Complete",
                   actual=", ".join(x["type"] for x in job.get("status", {}).get("conditions", [])) or "still running")
    for _ in range(20):
        code, out = _psql("select name from stops where route = '7'")
        if code == 0 or "does not exist" in out:
            break
        time.sleep(1)
    if code != 0 and "does not exist" not in out:
        raise Fail("The Job is done, but Postgres in db-0 does not answer, so the schema cannot be checked. Repair the "
                   "StatefulSet db first.", expected="an answer from Postgres", actual=out[-200:])
    if missing := sorted(ROUTE_7 - set(out.splitlines())):
        raise Fail("The database does not have route 7's three stops. If you made the database anew after the Job ran, delete "
                   "the Job and apply it once more: the migrations are safe to repeat.", expected=", ".join(sorted(ROUTE_7)),
                   actual="there is no table stops" if "does not exist" in out else f"without {', '.join(missing)}")
    return "The schema arrived by a Job that ran once, finished, and left its log behind for a day."

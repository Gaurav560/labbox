"""Busboard's route operator (chapter 23), written with kopf.

For every BusRoute it keeps a ConfigMap busroute-<number> holding the route as JSON, owned by the BusRoute (so it is
deleted with it), and sets the BusRoute's status.phase to Synced. Every 10 seconds it checks again, so a ConfigMap
deleted by hand comes back: the same reconcile loop that runs every Deployment.
"""
import json

import kopf
import kubernetes

kubernetes.config.load_incluster_config()
core = kubernetes.client.CoreV1Api()


def desired_configmap(body: dict) -> dict:
    spec, meta = body["spec"], body["metadata"]
    data = {"route": spec["number"], "name": spec["name"], "every_min": spec["everyMinutes"],
            "offset_min": spec.get("offsetMinutes", 0), "stops": spec["stops"]}
    cm = {"apiVersion": "v1", "kind": "ConfigMap",
          "metadata": {"name": f"busroute-{spec['number']}", "namespace": meta["namespace"],
                       "labels": {"app.kubernetes.io/part-of": "busboard", "app.kubernetes.io/managed-by": "busroute-operator"}},
          "data": {"route.json": json.dumps(data, ensure_ascii=False)}}
    kopf.adopt(cm, owner=body)  # an ownerReference: delete the BusRoute, and its ConfigMap goes too
    return cm


def reconcile(body: dict, patch: kopf.Patch, logger) -> None:
    cm = desired_configmap(body)
    name, ns = cm["metadata"]["name"], cm["metadata"]["namespace"]
    try:
        current = core.read_namespaced_config_map(name, ns)
        if current.data != cm["data"]:
            core.replace_namespaced_config_map(name, ns, cm)
            logger.info(f"updated ConfigMap {name}")
    except kubernetes.client.ApiException as e:
        if e.status != 404:
            raise
        core.create_namespaced_config_map(ns, cm)
        logger.info(f"created ConfigMap {name}")
    if body.get("status", {}).get("phase") != "Synced" or body.get("status", {}).get("configMap") != name:
        patch.status["phase"] = "Synced"
        patch.status["configMap"] = name


@kopf.on.resume("busboard.io", "v1", "busroutes")
@kopf.on.create("busboard.io", "v1", "busroutes")
@kopf.on.update("busboard.io", "v1", "busroutes")
def on_change(body, patch, logger, **_):
    reconcile(body, patch, logger)


@kopf.timer("busboard.io", "v1", "busroutes", interval=10, initial_delay=10)
def every_ten_seconds(body, patch, logger, **_):
    reconcile(body, patch, logger)

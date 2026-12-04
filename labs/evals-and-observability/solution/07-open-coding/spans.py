"""Read spans from an OTLP JSON file (the Collector's file exporter): one dict per span, attributes as plain values."""
import json


def value(v: dict):
    """An OTLP attribute value ({"stringValue": "x"}, {"intValue": "3"}, ...) as a Python value."""
    if "intValue" in v:
        return int(v["intValue"])
    if "arrayValue" in v:
        return [value(x) for x in v["arrayValue"].get("values", [])]
    return next(iter(v.values()), None)


def read(path: str) -> list[dict]:
    """[{"trace_id", "span_id", "parent", "name", "start_ns", "end_ns", "duration_ms", "attributes"}], in file order."""
    out = []
    for line in open(path):
        for rs in json.loads(line)["resourceSpans"]:
            for ss in rs["scopeSpans"]:
                for s in ss["spans"]:
                    start, end = int(s["startTimeUnixNano"]), int(s["endTimeUnixNano"])
                    out.append({"trace_id": s["traceId"], "span_id": s["spanId"], "parent": s.get("parentSpanId") or None,
                                "name": s["name"], "start_ns": start, "end_ns": end, "duration_ms": (end - start) / 1e6,
                                "attributes": {a["key"]: value(a["value"]) for a in s.get("attributes", [])}})
    return out

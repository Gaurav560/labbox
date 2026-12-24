"""Read spans from an OTLP JSON file (the Collector's file exporter): one dict per span, attributes as plain values."""
import json


def value(v: dict):
    """An OTLP attribute value ({"stringValue": "x"}, {"intValue": "3"}, ...) as a Python value."""
    if "intValue" in v:
        return int(v["intValue"])
    if "arrayValue" in v:
        return [value(x) for x in v["arrayValue"].get("values", [])]
    if "kvlistValue" in v:
        return {x["key"]: value(x["value"]) for x in v["kvlistValue"].get("values", [])}
    return next(iter(v.values()), None)


def messages(attribute) -> list[dict]:
    """gen_ai.input.messages or gen_ai.output.messages as [{"role", "content"}], in whichever form it was written: a list
    or JSON text, each message with "parts" (Ledgerline since chapter 5) or with a plain "content" (the recorded week)."""
    out = []
    for m in json.loads(attribute) if isinstance(attribute, str) else attribute or []:
        texts = [p.get("content") or p.get("response") or "" for p in m["parts"]] if "parts" in m else [m["content"] or ""]
        out.append({"role": m["role"], "content": "\n".join(t for t in texts if t)})
    return out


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

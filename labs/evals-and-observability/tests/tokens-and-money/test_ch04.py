"""Chapter 4: costs.json and latency.json for the recorded week, recomputed here from the same spans."""
import json
import math
import os
import subprocess
import sys

import r

WEEK = "/opt/ledgerline/traces/week_traces.jsonl"


def run(script, out):
    if os.path.exists(out):
        os.remove(out)
    p = subprocess.run([sys.executable, script, WEEK], capture_output=True, text=True, timeout=120)
    if not os.path.exists(out):
        return None, r.said(p)
    return json.load(open(out)), None


OTHER_MODEL = {"gen_ai.request.model": "check-model", "gen_ai.response.model": "check-model-2026", "gen_ai.usage.input_tokens": 3_000_000,
               "gen_ai.usage.output_tokens": 1_000_000}


def other_model(prices):
    """span_cost() on a span of another model, which the week does not have: (its result, or None and why)."""
    with open("prices.json", "w") as f:
        json.dump({**prices, "check-model": {"input": 1.0, "output": 2.0}}, f)
    p = subprocess.run([sys.executable, "-c", f"import costs; print(costs.span_cost({OTHER_MODEL!r}))"], capture_output=True, text=True, timeout=60)
    with open("prices.json", "w") as f:
        json.dump(prices, f, indent=1)
    try:
        return float(p.stdout.strip().splitlines()[-1]), None
    except (IndexError, ValueError):
        return None, r.said(p)


def small_week(turns: int) -> str:
    """A made-up week of so many trader messages, as the Collector writes one: the file's name. Message i makes 1 to 3 model calls and waits a time of its own."""
    def attribute(key, value):
        kind = "intValue" if isinstance(value, int) else "stringValue"
        return {"key": key, "value": {"arrayValue": {"values": [{"stringValue": x} for x in value]}} if isinstance(value, list) else {kind: str(value)}}

    def span(trace, number, parent, name, start, ms, attributes):
        return {"traceId": trace, "spanId": f"{trace[-6:]}{number:010x}", **({"parentSpanId": parent} if parent else {}), "flags": 256, "name": name,
                "kind": 3 if name.startswith("chat") else 1, "startTimeUnixNano": str(start), "endTimeUnixNano": str(start + int(ms * 1e6)),
                "attributes": [attribute(k, v) for k, v in attributes.items()], "status": {}}
    resource = {"telemetry.sdk.language": "python", "telemetry.sdk.name": "opentelemetry", "telemetry.sdk.version": "1.45.3",
                "service.instance.id": "3f83877d-06b2-458c-a335-629e1d179728", "service.name": "ledgerline"}
    path = f"small_week_{turns}.jsonl"
    with open(path, "w") as f:
        for i in range(1, turns + 1):
            trace, start, waited = f"{i:032x}", 1_797_000_000_000_000_000 + i * 60_000_000_000, 700 + (i * 1370) % 6100
            root = f"{trace[-6:]}{0:010x}"
            spans = [span(trace, 0, None, "invoke_agent ledgerline", start, waited, {"gen_ai.operation.name": "invoke_agent", "gen_ai.agent.name": "ledgerline"})]
            for call in range(1, i % 3 + 2):
                spans.append(span(trace, call, root, "chat lab-chat", start + call * 1_000_000, waited / 4, {
                    "gen_ai.operation.name": "chat", "gen_ai.provider.name": "openai", "gen_ai.request.model": "lab-chat", "gen_ai.response.model": "lab-chat",
                    "gen_ai.response.finish_reasons": ["stop"], "gen_ai.usage.input_tokens": 400 + 37 * i + call, "gen_ai.usage.output_tokens": 20 + i}))
            f.write(json.dumps({"resourceSpans": [{"resource": {"attributes": [attribute(k, v) for k, v in resource.items()]}, "scopeSpans": [{"scope": {"name": "ledgerline"}, "spans": spans}]}]}) + "\n")
    return path


def returned(module: str, path: str):
    """What main(path) of this module returns, called in a program of its own: (result, None), or (None, why not)."""
    p = subprocess.run([sys.executable, "-c", f"import json, {module}; print('RETURNED ' + json.dumps({module}.main({path!r})))"], capture_output=True, text=True, timeout=60)
    line = next((x for x in p.stdout.splitlines() if x.startswith("RETURNED ")), None)
    return (json.loads(line[9:]), None) if line else (None, r.said(p))


def bill(path: str, prices: dict) -> dict:
    """The week's bill, not rounded, with the cost of every message."""
    import spans
    per, tokens = {}, {"input": 0, "output": 0}
    for s in spans.read(path):
        if s["name"].startswith("chat "):
            a = s["attributes"]
            p = prices[a["gen_ai.request.model"]]
            per[s["trace_id"]] = per.get(s["trace_id"], 0) + (a["gen_ai.usage.input_tokens"] * p["input"] + a["gen_ai.usage.output_tokens"] * p["output"]) / 1e6
            tokens["input"] += a["gen_ai.usage.input_tokens"]
            tokens["output"] += a["gen_ai.usage.output_tokens"]
    return {"per": per, "tokens": tokens, "total": sum(per.values())}


def holds(got, want: dict) -> bool:
    """These values stand in the learner's dict. Something of their own beside them, like a total, does no harm."""
    return isinstance(got, dict) and all(got.get(k) == v for k, v in want.items())


def beside(got: dict, want: dict, key: str) -> str:
    """A sentence for the pass message about what stands beside these values, or nothing."""
    more = [str(k) for k in got[key] if k not in want[key]]
    return f' (Your "{key}" also has {", ".join(more)}. The task did not ask for that, and it does no harm.)' if more else ""


def wrong_bill(got, want: dict) -> tuple | None:
    """The first key of the bill that is off, as (why, expected, actual)."""
    per, total = want["per"], want["total"]
    if not isinstance(got, dict):
        return "main() has to return the dict of the lesson's table.", "a dict with five keys", "nothing" if got is None else got
    if got.get("turns") != len(per):
        return "\"turns\" is the number of traces that have chat spans.", len(per), got.get("turns")
    if not holds(got.get("tokens"), want["tokens"]):
        return "\"tokens\" adds gen_ai.usage.input_tokens and output_tokens over every chat span.", want["tokens"], got.get("tokens")
    for key, value, why in (("total_usd", total, "the week's total is wrong: input tokens times the input price plus output tokens times the output price, divided by a million, summed over every chat span."),
                            ("mean_usd_per_turn", total / len(per), "\"mean_usd_per_turn\" is the total divided by the number of turns.")):
        if not isinstance(got.get(key), (int, float)) or abs(got[key] - value) > 1.1e-8:
            near = isinstance(got.get(key), (int, float)) and abs(got[key] - value) < 1e-3 and got[key] != 0
            return why + (" Yours is close, so look at the rounding: only the result is rounded, to 8 places." if near and abs(got[key] - value) < 0.05 * value else ""), round(value, 8), got.get(key)
        if not r.rounded(got[key], 8):
            return f"\"{key}\" is right. The table asks for 8 places.", round(value, 8), got[key]
    top = sorted(per, key=lambda t: -per[t])[:5]
    theirs = got.get("top5")
    if not isinstance(theirs, list) or len(theirs) != 5 or any(not isinstance(t, str) or t not in per for t in theirs) or len(set(theirs)) != 5 or \
            any(abs(per[a] - per[b]) > 1e-10 for a, b in zip(theirs, top)):  # two messages of equal cost may stand in either order
        return "\"top5\": the trace ids of the five most expensive messages, the most expensive first. A message costs what all its model calls cost together.", top[:2], theirs[:2] if isinstance(theirs, list) else theirs
    return None


def test_cost_per_conversation():
    def check():
        got, err = run("costs.py", "costs.json")
        if got is None:
            return r.failed("cost_per_conversation", "costs.py wrote no costs.json: " + err)
        prices = json.load(open("prices.json"))
        want = bill(WEEK, prices)
        wrong = wrong_bill(got, want)
        if wrong:
            return r.failed("cost_per_conversation", *wrong)
        path = small_week(12)
        got, err = returned("costs", path)
        wrong = ("main() stops there: " + err,) if err else wrong_bill(got, bill(path, prices))
        if wrong:
            return r.failed("cost_per_conversation", f"costs.json is right for the recorded week. But main(\"{path}\"), for a made-up week of 12 messages in another file, does not return the bill of that file. "
                            + wrong[0], *wrong[1:])
        cost, err = other_model(prices)
        if cost is None or abs(cost - 5.0) > 1e-6:
            return r.failed("cost_per_conversation", "the week is right, but span_cost() has to work for any model in prices.json. The span says in "
                            "gen_ai.request.model which one it was. The check added a model at 1 dollar per million tokens in and 2 out, and gave "
                            "it 3 million in and 1 million out." + (f" {err}" if err else ""), 5.0, "an error" if cost is None else cost)
        tokens, total, n = want["tokens"], want["total"], len(want["per"])
        r.passed("cost_per_conversation", f"{n} trader messages cost ${total:.4f} in all, ${total / n:.6f} each; input "
                 f"tokens were {tokens['input'] / (tokens['input'] + tokens['output']):.0%} of everything Ledgerline read and wrote." + beside(got, want, "tokens"))
    r.task("cost_per_conversation", check)


def waiting(path: str) -> dict:
    """The right latency.json for this file, and the waiting time of every turn."""
    import spans
    everything = spans.read(path)
    turns = {s["trace_id"]: s["duration_ms"] for s in everything if s["name"] == "invoke_agent ledgerline"}
    ordered, chats = sorted(turns.values()), {}
    for s in everything:
        if s["name"].startswith("chat "):
            chats[s["trace_id"]] = chats.get(s["trace_id"], 0) + 1
    slow = sorted(turns, key=lambda t: -turns[t])[:math.ceil(len(turns) / 20)]
    mean = lambda ids: round(sum(chats.get(t, 0) for t in ids) / len(ids), 2)  # noqa: E731
    pct = lambda p: round(ordered[max(0, math.ceil(p / 100 * len(ordered)) - 1)], 1)  # noqa: E731
    return {"turns": len(turns), "p50_ms": pct(50), "p95_ms": pct(95), "slowest": slow, "chat_calls": {"slowest": mean(slow), "others": mean([t for t in turns if t not in slow])}, "waited": turns}


def wrong_waiting(got, want: dict) -> tuple | None:
    """The first key of latency.json that is off, as (why, expected, actual)."""
    turns, slow = want["waited"], want["slowest"]
    if not isinstance(got, dict):
        return "main() has to return the dict of the lesson's table.", "a dict with five keys", "nothing" if got is None else got
    for k in ("p50_ms", "p95_ms"):
        if abs((got.get(k) or 0) - want[k]) > 0.11:
            return f"{k} is the nearest-rank percentile of the invoke_agent durations (use percentile()).", want[k], got.get(k)
    if got.get("turns") != want["turns"]:
        return "\"turns\" is the number of trader messages: one invoke_agent span each.", want["turns"], got.get("turns")
    mine = got.get("slowest")
    if isinstance(mine, list) and mine and not isinstance(mine[0], str):
        return "\"slowest\" is a list of trace ids, one text for each turn.", slow[0], mine[0]
    if mine != slow and isinstance(mine, list) and sorted(map(str, mine)) == sorted(slow):
        return "\"slowest\" has the right trace ids, but not the slowest one first.", slow[0], mine[0]
    if mine != slow:
        ids = mine if isinstance(mine, list) else []
        waited = f", the first one waited {turns[ids[0]] / 1000:.1f} s" if ids and isinstance(ids[0], str) and ids[0] in turns else ""
        return (f"\"slowest\": the trace ids of the slowest 5% of the turns, slowest first. 5% of {want['turns']} is {want['turns'] / 20:g}" +
                (f", and rounded up that is {len(slow)}." if want["turns"] % 20 else ".")), f"{len(slow)} ids, the first one waited {turns[slow[0]] / 1000:.1f} s", f"{len(ids)} ids{waited}"
    if not holds(got.get("chat_calls"), want["chat_calls"]):
        return "\"chat_calls\": the mean number of chat spans per turn, in the slowest 5% and in the others, with 2 places.", want["chat_calls"], got.get("chat_calls")
    long = next((k for k in ("p50_ms", "p95_ms") if not r.rounded(got[k], 1)), None)
    return (f"{long} is right. The table asks for 1 place.", want[long], got[long]) if long else None


def test_slowest_turns():
    def check():
        got, err = run("latency.py", "latency.json")
        if got is None:
            return r.failed("slowest_turns", "latency.py wrote no latency.json: " + err)
        want = waiting(WEEK)
        wrong = wrong_waiting(got, want)
        if wrong:
            return r.failed("slowest_turns", *wrong)
        for n in (21, 40):
            path = small_week(n)
            got, err = returned("latency", path)
            wrong = ("main() stops there: " + err,) if err else wrong_waiting(got, waiting(path))
            if wrong:
                return r.failed("slowest_turns", f"latency.json is right for the recorded week. But main(\"{path}\"), for a made-up week of {n} messages in another file, does not return the right dict. {wrong[0]}",
                                *wrong[1:])
        r.passed("slowest_turns", f"Half the turns took {want['p50_ms'] / 1000:.1f} s or less, one in twenty more than {want['p95_ms'] / 1000:.1f} s; the slowest "
                 f"made {want['chat_calls']['slowest']} model calls each, the others {want['chat_calls']['others']}." + beside(got, want, "chat_calls"))
    r.task("slowest_turns", check)

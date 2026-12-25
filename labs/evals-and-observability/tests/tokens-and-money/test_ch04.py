"""Chapter 4: costs.json and latency.json for the recorded week, recomputed here from the same spans."""
import json
import math
import os
import subprocess
import sys

import r

WEEK = "/opt/ledgerline/traces/week_traces.jsonl"


def week():
    import spans
    return spans.read(WEEK)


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


def test_cost_per_conversation():
    def check():
        got, err = run("costs.py", "costs.json")
        if got is None:
            return r.failed("cost_per_conversation", "costs.py wrote no costs.json: " + err)
        prices = json.load(open("prices.json"))
        per, tokens = {}, {"input": 0, "output": 0}
        for s in week():
            if s["name"].startswith("chat "):
                a = s["attributes"]
                p = prices[a["gen_ai.request.model"]]
                per[s["trace_id"]] = per.get(s["trace_id"], 0) + (a["gen_ai.usage.input_tokens"] * p["input"] + a["gen_ai.usage.output_tokens"] * p["output"]) / 1e6
                tokens["input"] += a["gen_ai.usage.input_tokens"]
                tokens["output"] += a["gen_ai.usage.output_tokens"]
        total = sum(per.values())
        if got.get("turns") != len(per):
            return r.failed("cost_per_conversation", "\"turns\" is the number of traces that have chat spans.", len(per), got.get("turns"))
        if got.get("tokens") != tokens:
            return r.failed("cost_per_conversation", "\"tokens\" adds gen_ai.usage.input_tokens and output_tokens over every chat span.", tokens, got.get("tokens"))
        if abs(got.get("total_usd", 0) - total) > 1e-6:
            return r.failed("cost_per_conversation", "the week's total is wrong: input tokens times the input price plus output tokens "
                            "times the output price, divided by a million, summed over every chat span.", round(total, 8), got.get("total_usd"))
        if abs(got.get("mean_usd_per_turn", 0) - total / len(per)) > 1e-7:
            return r.failed("cost_per_conversation", "\"mean_usd_per_turn\" is the total divided by the number of turns.", round(total / len(per), 8), got.get("mean_usd_per_turn"))
        top = sorted(per, key=lambda t: -per[t])[:5]
        if got.get("top5") != top:
            return r.failed("cost_per_conversation", "\"top5\": the five most expensive trace ids, most expensive first.", top[:2], got.get("top5", [])[:2])
        cost, err = other_model(prices)
        if cost is None or abs(cost - 5.0) > 1e-6:
            return r.failed("cost_per_conversation", "the week is right, but span_cost() has to work for any model in prices.json. The span says in "
                            "gen_ai.request.model which one it was. The check added a model at 1 dollar per million tokens in and 2 out, and gave "
                            "it 3 million in and 1 million out." + (f" {err}" if err else ""), 5.0, "an error" if cost is None else cost)
        r.passed("cost_per_conversation", f"{len(per)} trader messages cost ${total:.4f} in all, ${total / len(per):.6f} each; input "
                 f"tokens were {tokens['input'] / (tokens['input'] + tokens['output']):.0%} of everything Ledgerline read and wrote.")
    r.task("cost_per_conversation", check)


def test_slowest_turns():
    def check():
        got, err = run("latency.py", "latency.json")
        if got is None:
            return r.failed("slowest_turns", "latency.py wrote no latency.json: " + err)
        all_spans = week()
        turns = {s["trace_id"]: s["duration_ms"] for s in all_spans if s["name"] == "invoke_agent ledgerline"}
        ordered = sorted(turns.values())
        pct = lambda p: round(ordered[max(0, math.ceil(p / 100 * len(ordered)) - 1)], 1)  # noqa: E731
        for k, p in (("p50_ms", 50), ("p95_ms", 95)):
            if abs((got.get(k) or 0) - pct(p)) > 0.11:
                return r.failed("slowest_turns", f"{k} is the nearest-rank percentile of the invoke_agent durations (use percentile()).", pct(p), got.get(k))
        if "turns" in got and got["turns"] != len(turns):
            return r.failed("slowest_turns", "\"turns\" is the number of trader messages: one invoke_agent span each.", len(turns), got["turns"])
        slow = sorted(turns, key=lambda t: -turns[t])[:math.ceil(0.05 * len(turns))]
        if got.get("slowest") != slow and sorted(map(str, got.get("slowest") or [])) == sorted(slow):
            return r.failed("slowest_turns", "\"slowest\" has the right trace ids, but not the slowest one first.", slow[0], got["slowest"][0])
        if got.get("slowest") != slow:
            ids = got.get("slowest") if isinstance(got.get("slowest"), list) else []
            waited = f", the first one waited {turns[ids[0]] / 1000:.1f} s" if ids and isinstance(ids[0], str) and ids[0] in turns else ""
            return r.failed("slowest_turns", "\"slowest\": the trace ids of the slowest 5% of turns (math.ceil of 5% of the count), "
                            "slowest first.", f"{len(slow)} ids, the first one waited {turns[slow[0]] / 1000:.1f} s", f"{len(ids)} ids{waited}")
        chats = {}
        for s in all_spans:
            if s["name"].startswith("chat "):
                chats[s["trace_id"]] = chats.get(s["trace_id"], 0) + 1
        others = [t for t in turns if t not in slow]
        want = {"slowest": round(sum(chats.get(t, 0) for t in slow) / len(slow), 2), "others": round(sum(chats.get(t, 0) for t in others) / len(others), 2)}
        if got.get("chat_calls") != want:
            return r.failed("slowest_turns", "\"chat_calls\": the mean number of chat spans per turn, in the slowest 5% and in the others.", want, got.get("chat_calls"))
        r.passed("slowest_turns", f"Half the turns took {pct(50) / 1000:.1f} s or less, one in twenty more than {pct(95) / 1000:.1f} s; the slowest "
                 f"made {want['slowest']} model calls each, the others {want['others']}.")
    r.task("slowest_turns", check)

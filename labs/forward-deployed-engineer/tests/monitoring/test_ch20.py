import math

import r


def request(day, ms, tokens_in, tokens_out, error, draft, found):
    return {"day": day, "ms": ms, "in": tokens_in, "out": tokens_out, "error": error, "draft": draft, "amount_found": found}


ROWS = [
    request("2026-11-02", 1000, 400, 50, None, "pay", True),
    request("2026-11-02", 3000, 0, 0, "APITimeoutError", "refer", False),
    request("2026-11-01", 1200, 1_000_000, 0, None, "refer", True),
    request("2026-11-02", 2000, 400, 50, None, "refer", True),
    request("2026-11-02", 1500, 400, 50, None, "refer", False),
    request("2026-11-02", 1700, 400, 50, None, "pay", True),
    request("2026-11-02", 1100, 400, 50, None, "pay", True),
]
MEANING = {
    "day": "day is the date, as in the log.",
    "n": "n is the number of requests on that day, also those that ended with an error.",
    "p50_ms": "p50_ms is the 50th percentile of the day's ms values. percentile() works it out for you.",
    "p95_ms": "p95_ms is the 95th percentile of the day's ms values. percentile() works it out for you.",
    "error_pct": "error_pct is the percentage of the day's requests with an error (error is not None), rounded to 1 decimal place.",
    "refer_pct": 'refer_pct is the percentage of the day\'s requests with the draft "refer", rounded to 1 decimal place.',
    "no_amount_pct": "no_amount_pct is the percentage of the day's requests where amount_found is False, rounded to 1 decimal place.",
    "cost_rs": "cost_rs is the price of the day's input and output tokens in rupees, rounded to 2 decimal places.",
}
WATCH = ["p95_ms", "error_pct", "refer_pct", "no_amount_pct"]


def prices():
    """The learner's own prices: a file from November 2026 still has the older model's."""
    import monitor
    return (getattr(monitor, "USD_PER_MILLION_IN", 0.10), getattr(monitor, "USD_PER_MILLION_OUT", 0.50), getattr(monitor, "RS_PER_USD", 88.0))


def reference(rows):
    dollars_in, dollars_out, rate = prices()
    out = []
    for name in sorted({x["day"] for x in rows}):
        today = [x for x in rows if x["day"] == name]
        n, ms = len(today), sorted(x["ms"] for x in today)
        usd = sum(x["in"] * dollars_in + x["out"] * dollars_out for x in today) / 1_000_000
        out.append({"day": name, "n": n, "p50_ms": ms[math.ceil(n * 50 / 100) - 1], "p95_ms": ms[math.ceil(n * 95 / 100) - 1],
                    "error_pct": round(sum(x["error"] is not None for x in today) / n * 100, 1),
                    "refer_pct": round(sum(x["draft"] == "refer" for x in today) / n * 100, 1),
                    "no_amount_pct": round(sum(not x["amount_found"] for x in today) / n * 100, 1),
                    "cost_rs": round(usd * rate, 2)})
    return out


def same(a, b):
    return a == b or (isinstance(a, (int, float)) and isinstance(b, (int, float)) and abs(a - b) < 0.011 and round(a, 2) == a)


def test_daily_metrics():
    def check():
        from monitor import daily_metrics, load_log
        got = daily_metrics(ROWS)
        if not isinstance(got, list) or not all(isinstance(d, dict) for d in got):
            return r.failed("daily_metrics", "Return a list with one dict per day.", "[{...}, {...}]", got)
        names = [d.get("day") for d in got]
        if names != ["2026-11-01", "2026-11-02"]:
            return r.failed("daily_metrics", "Return one dict per day, in date order. These requests are of two days, and the later one comes first.",
                            ["2026-11-01", "2026-11-02"], names)
        want = reference(ROWS)[1]
        for key, meaning in MEANING.items():
            if key not in got[1]:
                return r.failed("daily_metrics", f'The dict of a day has no "{key}". {meaning}', want, got[1])
            if key != "cost_rs" and got[1][key] != want[key]:
                return r.failed("daily_metrics", f"For a day with six requests: {meaning}", {key: want[key]}, {key: got[1][key]})
        dollars_in, dollars_out, rate = prices()
        million = reference(ROWS)[0]["cost_rs"]
        if not same(got[0].get("cost_rs"), million):
            return r.failed("daily_metrics", f"1,000,000 input tokens cost ${dollars_in:.2f}. At Rs {rate:g} to the dollar that is Rs {million:.2f}.", million, got[0].get("cost_rs"))
        rows = [request("2026-11-03", 900, 0, 1_000_000, None, "pay", True)]
        million, cost = reference(rows)[0]["cost_rs"], daily_metrics(rows)[0].get("cost_rs")
        if not same(cost, million):
            return r.failed("daily_metrics", f"1,000,000 output tokens cost ${dollars_out:.2f}. At Rs {rate:g} to the dollar that is Rs {million:.2f}.", million, cost)
        if got[1]["cost_rs"] != want["cost_rs"]:
            return r.failed("daily_metrics", "For a day with six requests: " + MEANING["cost_rs"], {"cost_rs": want["cost_rs"]}, {"cost_rs": got[1]["cost_rs"]})
        rows = load_log()
        real = daily_metrics(rows)
        for mine, right in zip(real, reference(rows)):
            wrong = [k for k in MEANING if not same(mine.get(k), right[k])]
            if wrong:
                return r.failed("daily_metrics", f"In the real log, {wrong[0]} of {right['day']} is not right yet. {MEANING[wrong[0]]}",
                                right[wrong[0]], mine.get(wrong[0]))
        if len(real) != len(reference(rows)):
            return r.failed("daily_metrics", "The real log has 14 days, so the list has 14 dicts.", 14, len(real))
        r.passed("daily_metrics", "Fourteen days in one table: speed, errors, refers and cost, the numbers someone will ask about.")
    r.task("daily_metrics", check)


def day(name, **v):
    base = {"day": name, "n": 40, "p50_ms": 1300, "p95_ms": 1800, "error_pct": 2.0, "refer_pct": 30.0, "no_amount_pct": 20.0, "cost_rs": 0.3}
    return {**base, **v}


def alerts_of(days, baseline_days=7, factor=1.5):
    base = {m: round(sum(d[m] for d in days[:baseline_days]) / baseline_days, 1) for m in WATCH}
    return [(d["day"], m, base[m], d[m]) for d in days[baseline_days:] for m in WATCH if d[m] > factor * base[m]]


def about(got, want):
    """One more sentence for the usual wrong lists of alerts, or nothing."""
    if not isinstance(got, list) or not got:
        return ""
    if not all(isinstance(a, (tuple, list)) and len(a) == 4 for a in got):
        return " Each alert is a tuple of four things: (day, metric, baseline, value)."
    got = [tuple(a) for a in got]
    if odd := next((a for a in got if a[1] not in WATCH), None):
        return f" Your list has an alert for {odd[1]}. Only the four numbers in WATCH are watched."
    if [(d, m, b, v) for d, m, v, b in got] == want:
        return " In the tuple, the baseline stands before the value."
    if low := next((a for a in got if isinstance(a[3], (int, float)) and isinstance(a[2], (int, float)) and a[3] < a[2]), None):
        return f" Your list has {low[1]} of {low[0]}, which is less than usual. That is no alert: only more than the baseline allows is one."
    usual = {m: b for _, m, b, _ in want}
    for d, m, b, _ in got:
        if m in usual and b != usual[m]:
            return (" The third part of the tuple is the baseline itself, and not the limit that comes from it." if b == 1.5 * usual[m] else
                    f" The baseline of {m} is the average of d1 to d7, {usual[m]}, for every day after them. Yours is {b} on {d}.")
    missing = [a for a in want if a not in got]
    if missing and missing[0][0] == "d10" and all(a in want for a in got):
        return " The alert for d10 is missing. The baseline stays the average of d1 to d7, 30.0 refers, also after d8 and d9."
    if len(got) < len(want) and all(a in want for a in got):
        return " The alerts in your list are right, and others are missing. Your code has to go on after an alert, to the next number and to the next day."
    return ""


def test_drift_alerts():
    def check():
        from monitor import drift_alerts, load_log
        days = [day(f"d{i}") for i in range(1, 8)] + [day("d8", refer_pct=46.0, n=90, p50_ms=2500, cost_rs=1.2), day("d9", refer_pct=45.0, p95_ms=4000, error_pct=3.0),
                                                      day("d10", refer_pct=47.0, no_amount_pct=2.0)]
        want = alerts_of(days)
        got = drift_alerts(days)
        if isinstance(got, list) and not r.same(got, want) and sorted(map(str, r.plain(got))) == sorted(map(str, r.plain(want))):
            return r.failed("drift_alerts", "These are the right alerts in another order. Go day by day, and within a day in the order of WATCH.", want, got)
        if not r.same(got, want):
            return r.failed("drift_alerts", "d1 to d7 are normal: p95 1800, errors 2.0, refers 30.0. On d8 there are 46.0 refers, on d9 45.0 refers, 3.0 errors "
                            "and a p95 of 4000, on d10 47.0 refers. Only what is more than 1.5 times the baseline is an alert; exactly 1.5 times is not." + about(got, want), want, got)
        days = [day(f"d{i}", refer_pct=10.0) for i in range(1, 7)] + [day("d7", refer_pct=81.0), day("d8", refer_pct=31.0)]
        if not r.same(drift_alerts(days), alerts_of(days)):
            return r.failed("drift_alerts", "Here d1 to d6 have 10.0 refers, d7 has 81.0 and d8 has 31.0. The baseline is the average of the first 7 days, rounded to "
                            "1 decimal place: 20.1. Those 7 days are never alerts themselves.", alerts_of(days), drift_alerts(days))
        days = [day(f"d{i}") for i in range(1, 8)] + [day("d8", refer_pct=46.0), day("d9", refer_pct=44.0, p95_ms=4000, error_pct=3.0)]
        if not r.same(drift_alerts(days, baseline_days=8), alerts_of(days, 8)):
            return r.failed("drift_alerts", "With baseline_days=8, the first eight days make the baseline and only d9 is checked.",
                            alerts_of(days, 8), drift_alerts(days, baseline_days=8))
        if not r.same(drift_alerts(days, factor=1.4), alerts_of(days, factor=1.4)):
            return r.failed("drift_alerts", "With factor=1.4 there are four alerts, three of them on d9. Within a day, follow the order of WATCH: p95_ms, "
                            "error_pct, refer_pct, no_amount_pct.", alerts_of(days, factor=1.4), drift_alerts(days, factor=1.4))
        real = reference(load_log())
        if not r.same(drift_alerts(real), alerts_of(real)):
            return r.failed("drift_alerts", "On the real log the first alerts are those of 15 December, for p95_ms and error_pct.", alerts_of(real)[:3], drift_alerts(real)[:3])
        r.passed("drift_alerts", "The slow day and the day the emails changed both stand out, without anyone reading 546 log lines.")
    r.task("drift_alerts", check)

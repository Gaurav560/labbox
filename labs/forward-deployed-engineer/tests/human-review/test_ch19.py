import r


def row(eid, c, a):
    return {"email_id": eid, "kind": "accident", "claimdesk": c, "reasons": [], "adjuster": a, "adjuster_note": ""}


MEANING = {
    "cases": "cases is the number of claims.",
    "agree": "agree is how many claims have the same decision on both sides, here A and D.",
    "agreement": "agreement is that number as a percentage of all claims: 2 of 5 are 40.0.",
    "unsafe": "unsafe has the email_id of every claim that Claimdesk would pay and the adjuster referred, here B and E.",
    "extra_work": "extra_work has the email_id of every claim that Claimdesk referred and the adjuster paid, here C.",
}


def five(report):
    """The five values of the task, without anything that stands beside them."""
    return {k: report[k] for k in MEANING if k in report} if isinstance(report, dict) else report


def about(key, got, want):
    """What is wrong with one value of the report, and what it means."""
    if isinstance(want, list) and not isinstance(got, list):
        return f"{key} is a list of ids, and yours is {r.KINDS.get(type(got), 'something else')}. {MEANING[key]}"
    if isinstance(want, list) and got and isinstance(got[0], dict):
        return f"{key} is a list of ids, and yours has the whole rows in it. {MEANING[key]}"
    if isinstance(want, list) and sorted(map(str, got)) == want:
        return f"{key} has the right ids. Keep them in the order of the rows."
    if not isinstance(want, list) and not isinstance(got, (int, float)):
        return f"{key} is a number, and yours is {r.KINDS.get(type(got), 'something else')}. {MEANING[key]}"
    if key == "agreement" and got == 60.0:
        return "60.0% is the share of the claims on which the two do not agree. agreement is the share on which they do: 2 of 5 are 40.0."
    return MEANING[key]


def test_shadow_report():
    def check():
        from review import load_shadow, shadow_report
        rows = [row("A", "pay", "pay"), row("B", "pay", "refer"), row("C", "refer", "pay"), row("D", "refer", "refer"), row("E", "pay", "refer")]
        got = shadow_report(rows)
        want = {"cases": 5, "agree": 2, "agreement": 40.0, "unsafe": ["B", "E"], "extra_work": ["C"]}
        more = [str(k) for k in got if k not in want] if isinstance(got, dict) else []  # a value of the learner's own beside the five does no harm
        if five(got) != want:
            why = "Return a dict with five values: cases, agree, agreement, unsafe and extra_work."
            if isinstance(got, dict):
                key = next(k for k in want if k not in got or got[k] != want[k])
                why = about(key, got[key], want[key]) if key in got else \
                    f"The dict has no key {key!r}; its keys are {', '.join(map(repr, got))}. {MEANING[key]}"
            return r.failed("shadow_report", why, want, got)
        three = shadow_report([row("A", "pay", "pay"), row("B", "refer", "refer"), row("C", "refer", "pay")])
        if three.get("agreement") != 66.7:
            return r.failed("shadow_report", "Two of three claims agree: 66.7%. Give a percentage, rounded to 1 decimal place.", 66.7, three.get("agreement"))
        real = five(shadow_report(load_shadow("data/shadow_week1.json")))
        want = {"cases": 30, "agree": 25, "agreement": 83.3, "unsafe": ["E-02", "E-25", "E-30"], "extra_work": ["E-15", "E-19"]}
        if real != want:
            return r.failed("shadow_report", "On week 1, 25 of 30 claims agree, three drafts are unsafe and two are extra work.", want, real)
        r.passed("shadow_report", "Two kinds of disagreement, kept apart: one costs an adjuster a minute, the other costs money."
                 + (f" (Your report also has {', '.join(more)}. The task did not ask for that, and it does no harm.)" if more else ""))
    r.task("shadow_report", check)


def broken_rules(got, want):
    """What is wrong with (ok, reasons)."""
    (ok, reasons), (ok_want, texts) = got, want
    if not isinstance(reasons, (list, tuple)):
        return "The second thing is always a list: one text for every rule that is broken, and an empty list when none is."
    if list(reasons) == texts:
        return f"The reasons are right, but ok must be {ok_want}: it is True only when there are no reasons."
    if sorted(map(str, reasons)) == sorted(texts):
        return "The reasons are right, in another order: first the cases, then the unsafe drafts, then the agreement."
    if len(reasons) < len(texts):
        return (f"This report breaks {len(texts)} rule{'s' if len(texts) > 1 else ''}, and your list has {len(reasons)}. Look at all three rules one after the other, also when the "
                "first one is broken already.")
    text = next((t for t in texts if t not in reasons), texts[0] if texts else "")
    return f"The texts are compared letter by letter. One of them is {text!r}." if text else "No rule is broken here, so there is no reason."


def test_go_live_check():
    def check():
        from review import go_live_check
        good = {"cases": 30, "agree": 28, "agreement": 93.3, "unsafe": [], "extra_work": ["E-15", "E-19"]}
        got = go_live_check(good)
        if not isinstance(got, (tuple, list)) or len(got) != 2:
            return r.failed("go_live_check", "Return two things: ok (True or False) and the list of reasons.", (True, []), got)
        if not r.same(got, (True, [])):
            return r.failed("go_live_check", "30 cases, nothing unsafe, 93.3% agreement: ready, so there are no reasons. Exactly 30 cases are enough. " +
                            broken_rules(got, (True, [])), (True, []), got)
        edge = go_live_check({**good, "agreement": 90.0})
        if not r.same(edge, (True, [])):
            return r.failed("go_live_check", "Exactly 90.0% agreement is enough: the rule is broken only below 90.", (True, []), edge)
        bad = {"cases": 12, "agree": 9, "agreement": 75.0, "unsafe": ["E-02", "E-25"], "extra_work": ["E-15"]}
        want = (False, ["only 12 cases, need 30", "unsafe drafts: E-02, E-25", "agreement 75.0% is below 90.0%"])
        if not r.same(go_live_check(bad), want):
            return r.failed("go_live_check", "Twelve cases, two unsafe drafts and 75.0% agreement. " + broken_rules(go_live_check(bad), want), want, go_live_check(bad))
        one = {"cases": 40, "agree": 39, "agreement": 97.5, "unsafe": ["E-30"], "extra_work": []}
        if not r.same(go_live_check(one), (False, ["unsafe drafts: E-30"])):
            return r.failed("go_live_check", "One unsafe draft is enough to stop, however high the agreement.",
                            (False, ["unsafe drafts: E-30"]), go_live_check(one))
        if not r.same(go_live_check({**good, "agreement": 89.9}, min_agreement=85.0), (True, [])):
            return r.failed("go_live_check", "With min_agreement=85.0, an agreement of 89.9% is enough. Use the number you are given.", (True, []),
                            go_live_check({**good, "agreement": 89.9}, min_agreement=85.0))
        want = (False, ["only 30 cases, need 50", "agreement 93.3% is below 95.0%"])
        got = go_live_check(good, min_agreement=95.0, min_cases=50)
        if not r.same(got, want):
            return r.failed("go_live_check", "With min_agreement=95.0 and min_cases=50 the same week is not enough. Use both numbers you are given, also in the texts.", want, got)
        r.passed("go_live_check", "Going live is a checklist with numbers, agreed in advance, not a feeling after a good week.")
    r.task("go_live_check", check)

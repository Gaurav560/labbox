import r


def row(eid, c, a):
    return {"email_id": eid, "kind": "accident", "claimdesk": c, "reasons": [], "adjuster": a, "adjuster_note": ""}


def test_shadow_report():
    def check():
        from review import load_shadow, shadow_report
        rows = [row("A", "pay", "pay"), row("B", "pay", "refer"), row("C", "refer", "pay"), row("D", "refer", "refer"), row("E", "pay", "refer")]
        got = shadow_report(rows)
        want = {"cases": 5, "agree": 2, "agreement": 40.0, "unsafe": ["B", "E"], "extra_work": ["C"]}
        if got != want:
            return r.failed("shadow_report", "pay/refer is unsafe (Claimdesk would pay what a person stopped), refer/pay is extra work, "
                            "the same on both sides is agreement.", want, got)
        three = shadow_report([row("A", "pay", "pay"), row("B", "refer", "refer"), row("C", "refer", "pay")])
        if three.get("agreement") != 66.7:
            return r.failed("shadow_report", "Two of three claims agree: 66.7%. Give a percentage, rounded to 1 decimal place.", 66.7, three.get("agreement"))
        real = shadow_report(load_shadow("data/shadow_week1.json"))
        want = {"cases": 30, "agree": 25, "agreement": 83.3, "unsafe": ["E-02", "E-25", "E-30"], "extra_work": ["E-15", "E-19"]}
        if real != want:
            return r.failed("shadow_report", "On week 1, 25 of 30 claims agree, three drafts are unsafe and two are extra work.", want, real)
        r.passed("shadow_report", "Two kinds of disagreement, kept apart: one costs an adjuster a minute, the other costs money.")
    r.task("shadow_report", check)


def test_go_live_check():
    def check():
        from review import go_live_check
        good = {"cases": 30, "agree": 28, "agreement": 93.3, "unsafe": [], "extra_work": ["E-15", "E-19"]}
        got = go_live_check(good)
        if not isinstance(got, (tuple, list)) or len(got) != 2:
            return r.failed("go_live_check", "Return two things: ok (True or False) and the list of reasons.", (True, []), got)
        if not r.same(got, (True, [])):
            return r.failed("go_live_check", "30 cases, nothing unsafe, 93.3% agreement: ready, so there are no reasons. Exactly 30 cases are enough.", (True, []), got)
        edge = go_live_check({**good, "agreement": 90.0})
        if not r.same(edge, (True, [])):
            return r.failed("go_live_check", "Exactly 90.0% agreement is enough: the rule is broken only below 90.", (True, []), edge)
        bad = {"cases": 12, "agree": 9, "agreement": 75.0, "unsafe": ["E-02", "E-25"], "extra_work": ["E-15"]}
        want = (False, ["only 12 cases, need 30", "unsafe drafts: E-02, E-25", "agreement 75.0% is below 90.0%"])
        if not r.same(go_live_check(bad), want):
            return r.failed("go_live_check", "Check the three rules in order and use the reason texts from the docstring.", want, go_live_check(bad))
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

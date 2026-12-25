import r


def claim(vehicle="two-wheeler", channel="email", amount="20000", cid="X"):
    return {"claim_id": cid, "vehicle": vehicle, "channel": channel, "amount_rs": amount}


def test_pilot_slice():
    def check():
        from scope import load_claims, pilot_slice
        cases = [claim(cid="in"), claim(amount="50000", cid="edge"), claim(amount="50500", cid="big"),
                 claim(vehicle="car", cid="car"), claim(channel="branch", cid="branch")]
        got = pilot_slice(cases)
        if len(cases) != 5:
            return r.failed("pilot_slice", "Your function takes rows out of the list that it is walking through. Then it skips the row after each one that it "
                            "takes out, and the caller's list is changed too. Make a new list with the rows that you keep.", "5 claims in the list, as before",
                            f"{len(cases)} claims in the list")
        if not isinstance(got, (list, tuple)) or not all(isinstance(c, dict) for c in got):
            return r.failed("pilot_slice", "Give back a list with the claims themselves: the whole rows that belong to the pilot, not their number and not "
                            "only one of their values.", "a list of claims", repr(got)[:200])
        got = [c["claim_id"] for c in got]
        if got != ["in", "edge"]:
            if "in" not in got:
                return r.failed("pilot_slice", "The first row of the task's table is a two-wheeler, sent by email, for Rs 20,000. It belongs to the pilot, "
                                "and your function leaves it out. Compare your words with the table letter by letter.", ["in", "edge"], got)
            if "edge" not in got and len(pilot_slice([claim(cid="first"), claim(cid="second")])) == 1:
                return r.failed("pilot_slice", "Your function comes back after the first claim. Is the return inside the loop? It belongs behind it.", ["in", "edge"], got)
            if "edge" not in got:
                return r.failed("pilot_slice", "A Rs 50,000 claim is in the pilot (\"or less\"): use <= 50000, and turn amount_rs into an "
                                "int first (it is a string in the CSV).", ["in", "edge"], got)
            return r.failed("pilot_slice", "Keep a claim only when all three hold: a two-wheeler, sent by email, for Rs 50,000 or less.",
                            ["in", "edge"], got)
        claims = load_claims()
        got = [c["claim_id"] for c in pilot_slice(claims)]
        for c in claims:
            inside = c["vehicle"] == "two-wheeler" and c["channel"] == "email" and int(c["amount_rs"]) <= 50000
            if inside != (c["claim_id"] in got):
                row = f"{c['claim_id']} ({c['vehicle']}, {c['channel']}, amount_rs {c['amount_rs']!r})"
                text = (f" As texts, {c['amount_rs']!r} comes {'after' if inside else 'before'} '50000', because texts are compared letter by letter from the "
                        "left. Compare numbers.") if (c["amount_rs"] <= "50000") != (int(c["amount_rs"]) <= 50000) else ""
                return r.failed("pilot_slice", f"In the real export, the claim {row} {'belongs to the pilot' if inside else 'does not belong to the pilot'}.{text}",
                                "57 claims", f"{len(got)} claims")
        if len(got) != 57:
            return r.failed("pilot_slice", "On the real export the pilot should hold 57 claims, each of them once.", 57, len(got))
        want = [c["claim_id"] for c in claims if c["claim_id"] in got]
        if got != want:
            return r.failed("pilot_slice", "These are the right 57 claims, in another order. Keep the order in which they came.", ", ".join(want[:4]) + ", ...",
                            ", ".join(got[:4]) + ", ...")
        r.passed("pilot_slice", "57 of 240 claims: small enough to finish in weeks, real enough to matter. That is a pilot.")
    r.task("pilot_slice", check)


def test_measurable_goal():
    def check():
        from scope import GOAL, missing_parts
        if missing_parts(GOAL) != []:
            got, why = missing_parts(GOAL), ""
            if got == ["baseline"]:
                why = " Its baseline is 12.2: a number with a fraction (a float) is a number too."
            elif isinstance(got, list) and "metric" in got and "baseline" not in got:
                why = " Only baseline and target have to be numbers. The other three are texts."
            return r.failed("measurable_goal", "The pilot's GOAL has all five parts, so nothing is missing: give back an empty list." + why, [], got)
        vague = missing_parts({"metric": "make claims faster"})
        if vague != ["baseline", "target", "unit", "by"]:
            return r.failed("measurable_goal", "\"Make claims faster\" has a metric and nothing else. List each absent part once, in the order of "
                            "PARTS.", ["baseline", "target", "unit", "by"], vague)
        words = missing_parts({"metric": "m", "baseline": "about 12", "target": "much less", "unit": "days", "by": "2026-12-31"})
        if words != ["baseline", "target"]:
            return r.failed("measurable_goal", "A baseline of \"about 12\" is words, not a number: baseline and target must be int or float "
                            "(isinstance(value, (int, float))).", ["baseline", "target"], words)
        empty = missing_parts({"metric": "", "baseline": 0, "target": 5, "unit": "days", "by": "2026-12-31"})
        if empty != ["metric"]:
            return r.failed("measurable_goal", "An empty metric is missing; a baseline of 0 is a real number and is not missing.",
                            ["metric"], empty)
        nothing = missing_parts({"metric": "m", "baseline": 12.2, "target": 5, "unit": None, "by": ""})
        if nothing != ["unit", "by"]:
            return r.failed("measurable_goal", "A part that is there but holds None or an empty text is missing too.", ["unit", "by"], nothing)
        r.passed("measurable_goal", "A goal with a metric, a baseline, a target, a unit and a date can be won or lost. Anything else is a wish.")
    r.task("measurable_goal", check)

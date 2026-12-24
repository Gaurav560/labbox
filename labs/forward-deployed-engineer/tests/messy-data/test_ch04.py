import r
from datetime import date


def test_parse_amount():
    def check():
        from clean import parse_amount
        cases = [("Rs 21,500", 21500), ("₹ 3,37,500", 337500), ("34500.00", 34500), ("36500", 36500), ("  8000 ", 8000),
                 ("Rs 1,23,45,678", 12345678), ("", None), ("   ", None), ("N/A", None)]
        for text, want in cases:
            try:
                got = parse_amount(text)
            except ValueError as e:
                return r.failed("parse_amount", f"parse_amount({text!r}) stopped with ValueError: {e}. " + (
                                "A text without a number gives None: catch this error." if want is None else
                                "Take away everything that is not part of the number first."), repr(want), "ValueError")
            if got != want:
                why = {"₹ 3,37,500": "Take away the sign ₹ and every comma, wherever it is: Indian amounts have a comma after the lakhs too.",
                       "34500.00": "\"34500.00\" has paise: read it with float() first, then int().",
                       "": "A blank amount means the branch did not type one: return None, never 0.",
                       "N/A": "Text that is not a number should give None (catch the ValueError), not crash."}.get(text,
                       "Take away \"Rs\", \"₹\" and every comma, strip the spaces, then read the number.")
                return r.failed("parse_amount", f"parse_amount({text!r}) should be {want!r}. {why}", want, got)
            if want is not None and not isinstance(got, int):
                return r.failed("parse_amount", f"parse_amount({text!r}) should be an int (whole rupees), not {type(got).__name__}.", want, got)
        r.passed("parse_amount", "Four ways of writing rupees, one number. A blank stays None: nobody claimed Rs 0.")
    r.task("parse_amount", check)


def test_clean_export():
    def check():
        from clean import clean_export, load_raw
        rows = [
            {"claim_id": "A", "received": "02/07/2026", "amount": "Rs 1,000", "vehicle": "car", "channel": "email"},
            {"claim_id": "A", "received": "02/07/2026", "amount": "Rs 1,000", "vehicle": "car", "channel": "email"},
            {"claim_id": "B", "received": "someday", "amount": "500", "vehicle": "car", "channel": "email"},
            {"claim_id": "C", "received": "2026-07-03", "amount": "", "vehicle": "car", "channel": "email"},
            {"claim_id": "C", "received": "2026-07-03", "amount": "", "vehicle": "car", "channel": "email"},
            {"claim_id": "D", "received": "someday", "amount": "", "vehicle": "car", "channel": "email"},
            {"claim_id": "E", "received": "04 Jul 2026", "amount": "700.00", "vehicle": "two-wheeler", "channel": "branch"},
        ]
        got = clean_export(rows)
        if not (isinstance(got, (tuple, list)) and len(got) == 2 and all(isinstance(part, (tuple, list)) for part in got)):
            return r.failed("clean_export", "clean_export returns two lists: first the clean claims, then the rejected ones.",
                            "(clean, rejected)", got)
        clean, rejected = got[0], [tuple(x) if isinstance(x, list) else x for x in got[1]]
        want = [("A", "duplicate"), ("B", "bad date"), ("C", "no amount"), ("C", "duplicate"), ("D", "bad date")]
        if rejected != want:
            why = "The seven rows are the ones in the task's table; rejected lists each refused row, in order, with its reason."
            if rejected.count(("C", "no amount")) == 2:
                why = ("Row C comes twice and has no amount. The second copy is a duplicate, not a second row without an amount: remember a "
                       "claim's id before you read the rest of its row.")
            elif rejected and not isinstance(rejected[0], tuple):
                why = "rejected holds pairs: the claim's id and the reason, together."
            elif ("D", "no amount") in rejected:
                why = "Row D has a bad date and no amount. Only the first problem is reported, and the date is checked first: \"bad date\"."
            return r.failed("clean_export", why, want, rejected)
        need = ["claim_id", "received", "amount_rs", "vehicle", "channel"]
        for c in clean:  # more keys than these do no harm: {**row, ...} leaves the old amount in
            if not isinstance(c, dict) or not set(need) <= set(c):
                lost = [k for k in need if k not in c] if isinstance(c, dict) else need
                return r.failed("clean_export", f"Each clean claim is a dict with the keys claim_id, received, amount_rs, vehicle and channel. Missing here: {', '.join(lost)}.",
                                need, repr(c)[:200])
        if [c["claim_id"] for c in clean] != ["A", "E"]:
            return r.failed("clean_export", "Only the first copy of A and the good row E are clean.", ["A", "E"], [c["claim_id"] for c in clean])
        if clean[0]["received"] != date(2026, 7, 2) or clean[0]["amount_rs"] != 1000:
            return r.failed("clean_export", "A clean row has received as a date (parse_date) and amount_rs as an int (parse_amount). "
                            "02/07/2026 is 2 July: Indian dates put the day first.", (date(2026, 7, 2), 1000),
                            (clean[0].get("received"), clean[0].get("amount_rs")))
        clean, rejected = clean_export(load_raw())
        if len(clean) != 238 or len(rejected) != 7:
            return r.failed("clean_export", "On the real export: 245 rows give 238 clean claims and 7 rejected (5 duplicates, 2 with no amount).",
                            (238, 7), (len(clean), len(rejected)))
        r.passed("clean_export", "238 claims you can trust, and 7 rejections with a reason you can send back to the branch IT team.")
    r.task("clean_export", check, after=("parse_amount", "parse_amount"))

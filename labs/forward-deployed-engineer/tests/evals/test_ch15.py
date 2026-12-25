import r

FIELDS = ["policy_no", "vehicle_reg", "incident_date", "incident_type", "amount_rs", "photos_attached"]
ALL = FIELDS + ["all_fields"]
GOLD = [{"email_id": "A", "truth": {"policy_no": "DS-POL-1", "vehicle_reg": "X", "incident_date": None, "incident_type": "fire",
                                    "amount_rs": 10, "photos_attached": True}},
        {"email_id": "B", "truth": {"policy_no": "DS-POL-2", "vehicle_reg": "Y", "incident_date": "2026-10-01", "incident_type": "glass",
                                    "amount_rs": 20, "photos_attached": False}}]


def right(got, truth):
    """The rule of chapter 14, written once more, so that this check does not depend on the learner's file."""
    if truth is None or got is None:
        return got is truth
    if isinstance(truth, bool):
        return got is truth
    if isinstance(truth, str):
        return isinstance(got, str) and got.strip() == truth
    return isinstance(got, int) and not isinstance(got, bool) and got == truth


def reference(golden, run):
    """What the report must be for this golden set and this run, whichever recording the learner's folder holds."""
    rows = [[run.get(c["email_id"]) is not None and right(run[c["email_id"]][f], c["truth"][f]) for f in FIELDS] for c in golden]
    rep = {f: round(sum(row[i] for row in rows) / len(rows) * 100, 1) for i, f in enumerate(FIELDS)}
    rep["all_fields"] = round(sum(all(row) for row in rows) / len(rows) * 100, 1)
    return rep


def compare(rep, want, about, cases=2):
    """None when the report is right, otherwise a message about the first number that is not."""
    if not isinstance(rep, dict):
        return "eval_report must return a dict with one percentage for each of FIELDS, and one for \"all_fields\"."
    for k in ALL:
        got, w = rep.get(k), want[k]
        if got == w and not isinstance(got, bool):
            continue
        if k not in rep:
            return f"The report has no number for {k!r}. It needs one for each of FIELDS, and one for \"all_fields\"."
        if isinstance(got, str):
            return f"{k} is the text {got!r}. Give the number alone, without a sign behind it: {w}."
        if isinstance(got, int) and not isinstance(got, bool) and got == round(w) and w != round(w):
            return f"{k} is {got}: keep one decimal place, {w}."
        if isinstance(got, int) and not isinstance(got, bool) and w and round(got / cases * 100, 1) == w:
            return f"{k} is {got}: that is how many cases are right. Give the percentage of all {cases} cases, {w}."
        if isinstance(got, float) and round(got, 1) == w:
            return f"{k} is {got}: round each percentage to 1 decimal place."
        if isinstance(got, (int, float)) and w and abs(got * 100 - w) < 0.06:
            return f"{k} is {got}: give a percentage, {w}, not a fraction of 1."
        fields = [want[f] for f in FIELDS]
        if k == "all_fields" and isinstance(got, (int, float)) and abs(got - sum(fields) / 6) < 0.06 and got != w:
            return "all_fields is not the average of the six fields. It is the percentage of emails in which all six are right."
        return f"{about} So {k} is {w}."
    return None


def test_eval_report():
    def check():
        from evals import eval_report, load_golden, load_run
        run = {"A": dict(GOLD[0]["truth"]), "B": None}
        cases = [(run, "There are two cases. A is all right, and B could not be read (None): an unread email is wrong on every field, "
                       "and it still counts as a case."),
                 ({"A": dict(GOLD[0]["truth"])}, "There are two cases. A is all right, and the run does not contain B at all: count B as "
                                                 "wrong on every field."),
                 ({"A": None, "B": dict(GOLD[1]["truth"])}, "There are two cases. B is all right, and A could not be read. A's true incident_date "
                                                            "is empty, but nothing was read at all, so that field is wrong too."),
                 ({"A": {**GOLD[0]["truth"], "amount_rs": 11}, "B": dict(GOLD[1]["truth"])},
                  "There are two cases. A has one wrong amount, and B is all right: only amount_rs is wrong in A, and A is not fully right any more."),
                 ({"A": {**GOLD[0]["truth"], "photos_attached": 1}, "B": {**GOLD[1]["truth"], "policy_no": " DS-POL-2 "}},
                  "A says 1 for photos_attached, and B's policy number has a space at both ends. field_match decides: 1 is not True, and "
                  "outer spaces do not matter.")]
        for run, about in cases:
            want = reference(GOLD, run)
            try:
                rep = eval_report(GOLD, dict(run))
            except (KeyError, TypeError) as e:
                return r.failed("eval_report", f"{about} Your code stopped with {type(e).__name__}: {e}.", want, "an error")
            problem = compare(rep, want, about)
            if problem:
                return r.failed("eval_report", problem, want, rep)
        golden = load_golden()
        for name in ("v1", "v2"):
            run = load_run(f"data/run_{name}.json")
            want = reference(golden, run)
            rep = eval_report(golden, run)
            problem = compare(rep, want, f"This is the real run in data/run_{name}.json, with 30 cases. Use field_match for every comparison.", len(golden))
            if problem:
                return r.failed("eval_report", problem, want, rep)
        r.passed("eval_report", "Now \"how often is it right?\" has an answer per field, on real cases, that anyone can rerun.")
    r.task("eval_report", check)


def test_regression_gate():
    def check():
        from evals import regression_gate
        base = {f: 90.0 for f in ALL}
        fell = {**base, "incident_date": 86.7, "all_fields": 96.7}
        two = {**base, "vehicle_reg": 96.7, "photos_attached": 86.7, "policy_no": 80.0, "all_fields": 70.0}
        cases = [
            (dict(base), 0.0, (True, []), "Nothing changed, so nothing fell."),
            (fell, 0.0, (False, [("incident_date", 90.0, 86.7)]),
             "incident_date fell from 90.0 to 86.7. The gate must stop this version and name the field, even though all_fields went up."),
            (fell, 5.0, (True, []), "With tolerance=5.0 a fall of 3.3 points is allowed: only a fall of more than 5 points counts."),
            (fell, 3.0, (False, [("incident_date", 90.0, 86.7)]),
             "incident_date fell from 90.0 to 86.7, by 3.3 points. tolerance=3.0 means 3 points, not a share of the number: 3.3 is more."),
            ({**base, "all_fields": 80.0}, 0.0, (False, [("all_fields", 90.0, 80.0)]), "all_fields fell from 90.0 to 80.0: look at it too, after the FIELDS."),
            (two, 0.0, (False, [("policy_no", 90.0, 80.0), ("photos_attached", 90.0, 86.7), ("all_fields", 90.0, 70.0)]),
             "Three numbers fell: list all of them, in the order of FIELDS, with all_fields last."),
        ]
        oks = []
        for after, tolerance, want, about in cases:
            got = regression_gate(dict(base), dict(after), tolerance) if tolerance else regression_gate(dict(base), dict(after))
            if not isinstance(got, (tuple, list)) or len(got) != 2:
                return r.failed("regression_gate", "Return two things: ok (True or False) and the list of drops.", want, got)
            ok, drops = got
            oks.append(ok)
            if not r.same(drops, want[1]):
                if isinstance(drops, list) and drops and not all(isinstance(d, (tuple, list)) and len(d) == 3 for d in drops):
                    about = "Each fall is a tuple of three things: the name of the field, the number before, and the number after."
                elif isinstance(drops, list) and drops and all(isinstance(d[1], (int, float)) and isinstance(d[2], (int, float)) and d[1] < d[2] for d in drops):
                    about += (" The tuple has the number before first, and then the number after." if [d[0] for d in drops] == [d[0] for d in want[1]] else
                              f" {drops[0][0]} is in your list, and that number went up.")
                return r.failed("regression_gate", about, want, got)
            if bool(ok) != want[0]:
                return r.failed("regression_gate", f"{about} So ok must be {want[0]}.", want, got)
        r.passed("regression_gate", "A change that makes one field worse is stopped, however good the average looks." + r.not_bool(*oks))
    r.task("regression_gate", check)

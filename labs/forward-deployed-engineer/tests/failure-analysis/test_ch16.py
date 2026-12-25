import os
import re
from datetime import date

import r

SRC = {"policy_no": "DS-POL-40000", "vehicle_reg": "MH12AB1234", "incident_date": "2026-10-06", "incident_type": "accident",
       "amount_rs": 100, "photos_attached": True}


def test_classify_failure():
    def check():
        from failures import classify_failure
        cases = [("amount_rs", None, 12500, "missing", "nothing was read, and the truth has a value"),
                 ("incident_date", None, "2026-10-07", "missing", "nothing was read, and the truth has a value"),
                 ("incident_date", "2026-10-30", None, "invented", "the truth is empty, so there was nothing to read"),
                 ("policy_no", "null", None, "invented", "the truth is empty; the text \"null\" is not None"),
                 ("vehicle_reg", "none", None, "invented", "the truth is empty, and the text \"none\" is a word. (squash(None) gives a word too, so ask for None before you squash)"),
                 ("policy_no", "ds-pol-40592", "DS-POL-40592", "format", "only the capitals differ"),
                 ("policy_no", "DS POL 40999", "DS-POL-40999", "format", "only the spaces and dashes differ"),
                 ("vehicle_reg", "mh12 ab-1234", "MH12AB1234", "format", "only capitals, spaces and dashes differ"),
                 ("incident_date", "2026-01-10", "2026-10-01", "wrong", "these are two different days"),
                 ("incident_type", "accident", "other", "wrong", "these are two different kinds"),
                 ("photos_attached", False, True, "wrong", "False is an answer, only the wrong one; it is not None"),
                 ("amount_rs", 0, 12500, "wrong", "0 is an answer, only the wrong one; it is not None")]
        for field, got, truth, want, why in cases:
            res = classify_failure(field, got, truth)
            if res != want:
                more = " The kind is one word, a text." if not isinstance(res, str) else " Write the kind in small letters." if res.lower() == want else ""
                return r.failed("classify_failure", f"classify_failure({field!r}, {got!r}, {truth!r}) should be {want!r}: {why}.{more}", want, repr(res))
        r.passed("classify_failure", "Six wrong fields became four kinds of problem. Kinds can be fixed; cases can only be patched.")
    r.task("classify_failure", check)


def repaired(fields, today="2026-10-31"):
    """What fix_fields must return, so that this check works on whichever recording the learner's folder holds."""
    out = {k: None if isinstance(v, str) and v.lower() == "null" else v for k, v in fields.items()}
    digits = re.fullmatch(r"DSPOL(\d{5})", re.sub(r"[\s-]", "", str(out["policy_no"])).upper())
    if digits:
        out["policy_no"] = "DS-POL-" + digits[1]
    if out["incident_date"]:
        now, when = date.fromisoformat(today), date.fromisoformat(out["incident_date"])
        if when.year < now.year:
            this_year = when.replace(year=now.year)
            out["incident_date"] = (when.replace(year=now.year - 1) if this_year > now else this_year).isoformat()
    return out


def test_fix_fields():
    def check():
        from failures import fix_fields
        got = fix_fields(dict(SRC))
        if got != SRC:
            why = ""
            if isinstance(got, dict):
                gone, other = [k for k in SRC if k not in got], [k for k in SRC if k in got and got[k] != SRC[k]]
                why = f" {', '.join(gone)}: missing in yours." if gone else f" In yours, {', '.join(other)} became another value." if other else ""
            return r.failed("fix_fields", "Here everything is right already: return a dict with the same six fields and the same values." + why, SRC, got)
        cases = [("policy_no", "ds-pol-40592", "DS-POL-40592", "It squashes to DSPOL and five digits, so it gets the form DS-POL-40592."),
                 ("policy_no", "DS POL 40999", "DS-POL-40999", "It squashes to DSPOL and five digits, so it gets the form DS-POL-40999."),
                 ("policy_no", "ds pol-40999", "DS-POL-40999", "It squashes to DSPOL and five digits, so it gets the form DS-POL-40999."),
                 ("policy_no", "DS-POL-409991", "DS-POL-409991", "These are six digits, one too many. Nobody knows which one is wrong, so leave it as it is."),
                 ("policy_no", "DS-POL-4099", "DS-POL-4099", "These are only four digits. Leave it as it is."),
                 ("policy_no", "ds-pol-4099", "ds-pol-4099", "These are only four digits. A number that is not complete must not look like one that is: leave it as it is."),
                 ("policy_no", None, None, "There is no policy number. Leave the field empty."),
                 ("policy_no", "null", None, "The text \"null\" means empty: use None."),
                 ("vehicle_reg", "NULL", None, "The text \"null\" means empty, in capital letters too, and in any field: use None."),
                 ("incident_date", "null", None, "The text \"null\" means empty: use None, and an empty date has nothing to repair. Look for \"null\" before you look at the date."),
                 ("incident_date", None, None, "There is no date. Leave the field empty."),
                 ("incident_date", "2023-10-06", "2026-10-06", "2023 is over. 6 October of this year is not after today (2026-10-31), so use this year."),
                 ("incident_date", "2023-12-20", "2025-12-20", "20 December of this year would be after today (2026-10-31), so use the year before."),
                 ("incident_date", "2024-10-31", "2026-10-31", "31 October of this year is today. Today is not after today, so use this year."),
                 ("incident_date", "2025-12-20", "2025-12-20", "20 December of this year would be after today (2026-10-31), so the year before is right already."),
                 ("incident_date", "2026-12-20", "2026-12-20", "This date is in today's year already. Only a date of an earlier year gets another year. Leave this one, so that an adjuster "
                                                               "can see that something is odd.")]
        for field, value, want, why in cases:
            src = {**SRC, field: value}
            before = dict(src)
            try:
                got = fix_fields(src)
            except Exception as e:  # noqa: BLE001 - say which value the learner's code could not take
                return r.failed("fix_fields", f"{field} was {value!r}, and your code stopped with {type(e).__name__}: {e}. {why}", want, "an error")
            if not isinstance(got, dict):
                return r.failed("fix_fields", "Return the repaired copy, a dict.", "a dict", got)
            if isinstance(got.get(field), date):
                return r.failed("fix_fields", "incident_date must be a text again, like it was before. A date object has isoformat() for that.", repr(want), repr(got[field]))
            if got.get(field) != want:
                return r.failed("fix_fields", f"{field} was {value!r}. {why}", want, got.get(field))
            if src != before:
                return r.failed("fix_fields", "The dict that came in was changed. Work on a copy (dict(fields)) and return the copy.", before, src)
            if {k: v for k, v in got.items() if k != field} != {k: v for k, v in SRC.items() if k != field}:
                return r.failed("fix_fields", f"Only {field} needed a repair ({value!r}). The other fields must stay as they are.", {**SRC, field: want}, got)
        got = fix_fields({**SRC, "incident_date": "2023-12-20"}, today="2028-03-01").get("incident_date")
        if got != "2027-12-20":
            return r.failed("fix_fields", "With today=\"2028-03-01\", 2023-12-20 becomes 2027-12-20. Take the year from the parameter today, not from a number in the code.", "2027-12-20", got)
        from evals import load_run
        for name in ("v1", "v2", "nov"):
            path = f"data/run_{name}.json"
            if not os.path.exists(path):
                continue
            for email_id, fields in load_run(path).items():
                if fields and fix_fields(dict(fields)) != repaired(fields):
                    return r.failed("fix_fields", f"On the recorded run {name}, email {email_id} comes out wrong. It went in as {fields}.", repaired(fields), fix_fields(dict(fields)))
        r.passed("fix_fields", "The formats, the word \"null\" and the lost years are repaired by code that you can test, whatever model is behind the name.")
    r.task("fix_fields", check)

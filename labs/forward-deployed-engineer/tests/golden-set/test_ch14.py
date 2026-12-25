from collections import Counter

import r


def test_field_match():
    def check():
        from golden import field_match
        cases = [("policy_no", "DS-POL-40000", "DS-POL-40000", True), ("policy_no", " DS-POL-40000 ", "DS-POL-40000", True),
                 ("policy_no", "ds-pol-40592", "DS-POL-40592", False), ("policy_no", "null", None, False),
                 ("policy_no", None, None, True), ("incident_date", None, "2026-10-06", False),
                 ("photos_attached", 1, True, False), ("photos_attached", False, False, True),
                 ("photos_attached", None, False, False), ("policy_no", 40000, "DS-POL-40000", False),
                 ("amount_rs", 12500, 12500, True), ("amount_rs", True, 1, False), ("amount_rs", "12500", 12500, False),
                 ("photos_attached", True, False, False), ("policy_no", "None", None, False), ("vehicle_reg", "", None, False),
                 ("policy_no", "DS-POL- 40000", "DS-POL-40000", False), ("policy_no", "DS-POL-400001", "DS-POL-40000", False),
                 ("amount_rs", 12510, 12500, False), ("amount_rs", 12500.9, 12500, False)]
        said = []
        for field, got, truth, want in cases:
            try:
                res = field_match(field, got, truth)
            except Exception as e:  # noqa: BLE001
                raise r.Told(f"field_match({field!r}, {got!r}, {truth!r}) should be {want}, and {r.explain(e)}") from e
            said.append(res)
            if bool(res) != want:
                why = {("policy_no", "ds-pol-40592"): "The policy lookup is exact SQL: ds-pol-40592 finds nothing, so it is wrong, not \"nearly right\".",
                       ("policy_no", "null"): "The text \"null\" is not None: the model wrote a word, not an empty field.",
                       ("photos_attached", 1): "A yes/no must be a real bool: 1 is not True here. Ask whether the truth is a bool before you ask for a number (a bool is an int "
                                               "too), and compare with is.",
                       ("photos_attached", None): "Nothing was read, and the truth is no: an empty value is not a no.",
                       ("policy_no", 40000): "The number 40000 is not the text DS-POL-40000.",
                       ("amount_rs", True): "True is not the number 1 here: refuse bools where an int is expected.",
                       ("amount_rs", "12500"): "The text \"12500\" is not the number 12500.",
                       ("policy_no", "None"): "The text \"None\" is a word. Only the value None is empty. (str(None) gives that word too.)",
                       ("vehicle_reg", ""): "An empty text is not None. When the truth is None, only None is right.",
                       ("policy_no", "DS-POL- 40000"): "Only the spaces at the two ends do not count. This one stands in the middle, and the lookup finds nothing.",
                       ("policy_no", "DS-POL-400001"): "The right number is a part of it, and that is not enough: it has one digit more.",
                       ("amount_rs", 12510): "Ten rupees more is another amount.",
                       ("amount_rs", 12500.9): "12500.9 is not the whole number 12500. int(...) would cut the rest off.",
                       ("policy_no", " DS-POL-40000 "): "Only the spaces at the two ends differ, and they do not count.",
                       ("policy_no", None): "Both are empty: the email did not say, and Claimdesk said so.",
                       ("incident_date", None): "The email gave a date, and Claimdesk read none."}.get((field, got), "Both are the same, so it is right.")
                if got is True and truth is False:  # the dict above cannot hold it: for Python the keys 1 and True are the same
                    why = "Both are real bools, but one says yes and the other no."
                return r.failed("field_match", f"field_match({field!r}, {got!r}, {truth!r}) should be {want}. {why}", want, repr(res))
        r.passed("field_match", "Strict where the next step is strict: a near miss on a policy number is a miss, because the database says so." + r.not_bool(*said))
    r.task("field_match", check)


def test_stratified():
    def check():
        from golden import load_golden, stratified
        sample = stratified(load_golden(), 2)
        if not isinstance(sample, list) or not all(isinstance(c, dict) and "email_id" in c for c in sample):
            return r.failed("stratified", "stratified gives back a list of whole cases, the dicts of the golden set, not only their ids.", "[{\"email_id\": \"E-01\", ...}, ...]", repr(sample)[:200])
        got = [c["email_id"] for c in sample]
        want = ["E-01", "E-02", "E-03", "E-04", "E-05", "E-06", "E-08", "E-10", "E-12", "E-13", "E-14", "E-21"]
        if got != want:
            if got[:2] == ["E-01", "E-02"] and len(got) == 2:
                return r.failed("stratified", "Keep up to per_kind cases of EACH incident_type, not the first per_kind cases overall.", want, got)
            kinds = {c["email_id"]: c["truth"]["incident_type"] for c in load_golden()}
            have = Counter(kinds.get(x) for x in got)
            why = "Go through the golden set in order, counting per kind, and keep a case while its kind has fewer than per_kind."
            if sorted(got) == want:
                why = "These are the right twelve cases, in another order. Keep the order of the golden set."
            elif len(got) == 30:
                why = "Every case is in your list. Does the count of a kind go up each time you keep a case of it?"
            elif missing := sorted(set(kinds.values()) - set(have)):
                why = f"There is no case of {' and '.join(missing)} in your list. Take the kinds from the truth of the cases, so that none is forgotten."
            elif set(have.values()) == {2}:
                why = "Two of each kind, but not the first two. Go through the set in order, and keep a case while its kind has fewer than per_kind."
            return r.failed("stratified", why, want, got)
        one = [c["email_id"] for c in stratified(load_golden(), 1)]
        if one != ["E-01", "E-02", "E-03", "E-04", "E-06", "E-08"]:
            return r.failed("stratified", "With per_kind=1 you should get the first case of each of the 6 kinds.", ["E-01", "E-02", "E-03", "E-04", "E-06", "E-08"], one)
        every = [c["email_id"] for c in stratified(load_golden(), 100)]
        if len(every) != 30 or every != sorted(every):
            return r.failed("stratified", "With per_kind=100 no kind has that many cases: take them all, in the order of the set.", "30 cases, E-01 to E-30", every)
        r.passed("stratified", "A small set that still has every kind of claim: fires and floods are rare, and still tested.")
    r.task("stratified", check)

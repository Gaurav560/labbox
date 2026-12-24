import r

GOOD = {"claim_id": "DS-26-10501", "policy_no": "DS-POL-40000", "vehicle": "two-wheeler", "amount_rs": "12500",
        "received": "2026-10-02", "vehicle_reg": "MH12AB1234"}


def problems(Claim, row):
    """(field, message) of everything the contract says about a row; an empty list when it accepts it."""
    from pydantic import ValidationError
    try:
        Claim(**row)
        return []
    except ValidationError as e:
        return [(str(p["loc"][0]) if p["loc"] else "", p["msg"]) for p in e.errors()]


def test_claim_model():
    def check():
        from datetime import date
        from contract import Claim
        if refused := problems(Claim, GOOD):
            return r.failed("claim_model", f"A good row was refused. {refused[0][0]}={GOOD.get(refused[0][0])!r}: {refused[0][1]}. Compare the rule of this field "
                            "with the table.", "accepted", refused)
        c = Claim(**GOOD)
        if getattr(c, "amount_rs", None) != 12500 or getattr(c, "received", None) != date(2026, 10, 2):
            return r.failed("claim_model", "A good row should become a Claim with amount_rs the int 12500 and received the date 2 October "
                            "2026: declare amount_rs: int and received: date.", "12500, 2026-10-02",
                            f"{getattr(c, 'amount_rs', None)!r}, {getattr(c, 'received', None)!r}")
        bad = [("vehicle", "bike", "vehicle must be one of the three kinds: Literal[\"two-wheeler\", \"car\", \"commercial\"]"),
               ("amount_rs", "0", "an amount of 0 is not a claim: Field(gt=0)"),
               ("policy_no", "", "an empty policy number must be refused: pattern ^DS-POL-\\d{5}$"),
               ("policy_no", "DS-POL-400001", "a policy number has five digits, not six: end the pattern with $"),
               ("claim_id", "10508", "a claim id without DS-26- is not ours: pattern ^DS-26-\\d{5}$"),
               ("claim_id", "DS-26-105011", "a claim id has five digits, not six: end the pattern with $"),
               ("claim_id", "XDS-26-10501", "nothing may stand before DS-26-: begin the pattern with ^"),
               ("policy_no", "XDS-POL-40000", "nothing may stand before DS-POL-: begin the pattern with ^"),
               ("amount_rs", "-500", "an amount below 0 is not a claim: Field(gt=0)"),
               ("received", "2026-09-31", "31 September does not exist: declare received: date"),
               ("vehicle_reg", "KA01MN", "KA01MN has no number at the end: check it against REG")]
        for field, value, why in bad:
            if not problems(Claim, {**GOOD, field: value}):
                return r.failed("claim_model", f"{field}={value!r} was accepted, but {why}.", "ValidationError", "accepted")
        untidy = {**GOOD, "vehicle_reg": "mh-12 ab 9876"}
        if refused := problems(Claim, untidy):
            why = "Your validator must tidy the value first (capitals, no spaces, no dashes), and compare it with REG after that."
            if refused[0][1].startswith("String should match pattern"):
                why = ("Field(pattern=...) looks at the text as it arrives, before anything can tidy it. So this field needs no pattern: a field_validator tidies "
                       "the value first (capitals, no spaces, no dashes), and then compares it with REG.")
            return r.failed("claim_model", "vehicle_reg='mh-12 ab 9876' was refused. It is a good registration, only untidy. " + why, "accepted, as MH12AB9876", refused[0][1])
        said = problems(Claim, {**GOOD, "vehicle_reg": "KA01MN"})[0][1]
        if "not a vehicle registration like MH12AB1234" not in said:
            return r.failed("claim_model", "KA01MN is refused, but not with the words that you agreed with Priya. Give them to the ValueError.",
                            "not a vehicle registration like MH12AB1234", said)
        reg = Claim(**untidy).vehicle_reg
        if reg != "MH12AB9876":
            return r.failed("claim_model", "Registrations arrive as \"mh-12 ab 9876\": the field_validator should upper-case them and remove "
                            "spaces and dashes before checking, and return the clean value.", "MH12AB9876", reg)
        r.passed("claim_model", "The contract is code now: every claim is the same shape, or it is refused with a reason.")
    r.task("claim_model", check)


def test_contract_report():
    def check():
        from contract import Claim, contract_report, load_incoming
        incoming = load_incoming()
        valid, errors = contract_report(incoming)
        if len(valid) != 5:
            more = " The first bad row must not end the work: the try belongs inside the loop, around one row." if len(valid) == 2 else ""
            return r.failed("contract_report", "5 of the 12 incoming rows keep the contract." + more, 5, len(valid))
        if not all(isinstance(v, Claim) for v in valid):
            return r.failed("contract_report", "valid holds the Claim objects, with a real number and a real date in them, and not the rows of text.",
                            "Claim(...)", repr(valid[0])[:200])
        if any(not isinstance(e, (tuple, list)) or len(e) != 3 for e in errors):
            return r.failed("contract_report", "Every problem is a tuple of three things: the row's number, the field, and pydantic's message.",
                            "(3, 'vehicle', \"Input should be ...\")", repr(errors[0])[:200])
        rows = [e[0] for e in errors]
        if rows != [3, 4, 5, 6, 8, 9, 10]:
            if rows and rows[0] == 2:
                return r.failed("contract_report", "Number the rows from 1: enumerate(rows, start=1).", [3, 4, 5, 6, 8, 9, 10], rows)
            return r.failed("contract_report", "Each rejected row should appear with its number, once per problem.", [3, 4, 5, 6, 8, 9, 10], rows)
        fields = [e[1] for e in errors]
        if fields != ["vehicle", "amount_rs", "policy_no", "received", "claim_id", "amount_rs", "vehicle_reg"]:
            return r.failed("contract_report", "The field is the first part of err[\"loc\"], as a string.",
                            ["vehicle", "amount_rs", "policy_no", "received", "claim_id", "amount_rs", "vehicle_reg"], fields)
        for row_no, field, message in errors:
            said = dict(problems(Claim, incoming[row_no - 1])).get(field)
            if message != said:
                return r.failed("contract_report", f"The third part is pydantic's own message for the problem, err[\"msg\"]. This is about row {row_no}.", said, message)
        two = [GOOD, {**GOOD, "vehicle": "bike", "amount_rs": "0"}]
        valid, errors = contract_report(two)
        if len(valid) != 1 or sorted((e[0], e[1]) for e in errors) != [(2, "amount_rs"), (2, "vehicle")]:
            return r.failed("contract_report", "Row 2 has two problems: vehicle is \"bike\" and amount_rs is 0. The report needs one entry for "
                            "each of them, both with the row number 2: go through all of e.errors(), not only the first.",
                            [(2, "vehicle"), (2, "amount_rs")], [(e[0], e[1]) for e in errors])
        r.passed("contract_report", "Seven rows, seven reasons, by row and field: a report the customer's IT team can fix things from.")
    r.task("contract_report", check, after=("claim_model", "Claim"))

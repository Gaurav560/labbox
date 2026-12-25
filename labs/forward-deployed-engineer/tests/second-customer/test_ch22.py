import json
import sqlite3

import r

ROW = {"Claim No": "KC-1", "Policy Ref": " km/26/004519 ", "Vehicle": "mh 04 cd-5678", "Loss Date": "04-11-2026", "Cause": "THF",
       "Estimate": "28,000.00", "Photos": "Y"}
FORM = {
    "policy_no": "policy_no is the Policy Ref without the spaces around it, in capitals. An empty column gives None.",
    "vehicle_reg": "vehicle_reg is the Vehicle with only its letters and digits, in capitals. An empty column gives None.",
    "incident_date": "incident_date is the Loss Date written as YYYY-MM-DD. An empty column gives None.",
    "incident_type": 'incident_type is the Cause translated with CODES. A code that is not there gives "other".',
    "amount_rs": "amount_rs is the Estimate as a whole number of rupees, rounded, an int. An empty column gives None.",
    "photos_attached": "photos_attached is True for Y and False for everything else.",
}

COLUMN = {"policy_no": "Policy Ref", "vehicle_reg": "Vehicle", "incident_date": "Loss Date", "incident_type": "Cause", "amount_rs": "Estimate",
          "photos_attached": "Photos"}


def test_from_konkan():
    def check():
        from product import from_konkan
        cases = [
            (ROW, {"policy_no": "KM/26/004519", "vehicle_reg": "MH04CD5678", "incident_date": "2026-11-04", "incident_type": "theft",
                   "amount_rs": 28000, "photos_attached": True}),
            ({**ROW, "Policy Ref": "", "Vehicle": "", "Loss Date": "", "Cause": "VAN", "Estimate": "", "Photos": ""},
             {"policy_no": None, "vehicle_reg": None, "incident_date": None, "incident_type": "other", "amount_rs": None, "photos_attached": False}),
            ({**ROW, "Policy Ref": "KM/26/004551", "Vehicle": "MH.04/JK-7890", "Loss Date": "31-12-2026", "Cause": "FIR", "Estimate": "4,999.60", "Photos": "N"},
             {"policy_no": "KM/26/004551", "vehicle_reg": "MH04JK7890", "incident_date": "2026-12-31", "incident_type": "fire",
              "amount_rs": 5000, "photos_attached": False}),
        ]
        for row, want in cases:
            columns = {k: v for k, v in row.items() if k != "Claim No"}
            try:
                got = from_konkan(row)
            except Exception as e:  # noqa: BLE001 - name the row that stops the adapter
                empty = (" Some of its columns are empty. Ask first whether there is anything in a column, and give None when there is not."
                         if isinstance(e, ValueError) and "" in columns.values() else "")
                return r.failed("from_konkan", f"Your function stopped with {type(e).__name__} ({e}) for this row: {columns}.{empty}", want, f"stopped with {type(e).__name__}")
            if not isinstance(got, dict):
                return r.failed("from_konkan", "Return a dict with the six fields.", want, got)
            for field, meaning in FORM.items():
                if field not in got:
                    return r.failed("from_konkan", f'The dict has no "{field}". {meaning}', want, got)
                if got[field] != want[field] or type(got[field]) is not type(want[field]):
                    return r.failed("from_konkan", f"{meaning} Here {COLUMN[field]} is {row[COLUMN[field]]!r}.", repr(want[field]), repr(got[field]))
        r.passed("from_konkan", "Konkan's CSV now looks exactly like what the model reads from Deccan Shield's emails. Everything after it is shared.")
    r.task("from_konkan", check)


DECCAN = {"name": "Deccan Shield", "pilot_limit_rs": 50000, "always_refer": ["theft"], "policy_pattern": r"DS-POL-\d{5}"}
KONKAN = {"name": "Konkan Mutual", "pilot_limit_rs": 30000, "always_refer": ["theft", "fire"], "policy_pattern": r"KM/\d{2}/\d{6}"}
THIRD = {"name": "Third insurer", "pilot_limit_rs": 40000, "always_refer": ["flood"], "policy_pattern": r"KM/\d{2}/\d{6}"}
POLICY = {"vehicle_reg": "MH04CD5678", "start_date": "2026-04-01", "end_date": "2027-03-31"}
CLAIM = {"policy_no": "KM/26/004519", "vehicle_reg": "MH04CD5678", "incident_date": "2026-11-04", "incident_type": "accident",
         "amount_rs": 12000, "photos_attached": True}
RULES = [  # (what the claim is, what differs from CLAIM, the policy, the config, the reasons)
    ("a clean accident of Rs 12,000", {}, POLICY, KONKAN, []),
    ("Rs 31,000, with a limit of 30,000", {"amount_rs": 31000}, POLICY, KONKAN, ["above the pilot limit"]),
    ("Rs 31,000, with a limit of 40,000 in the config", {"amount_rs": 31000}, POLICY, THIRD, []),
    ("exactly Rs 30,000, with a limit of 30,000", {"amount_rs": 30000}, POLICY, KONKAN, []),
    ("no amount", {"amount_rs": None}, POLICY, KONKAN, ["no amount"]),
    ("a fire, and fire is in always_refer", {"incident_type": "fire"}, POLICY, KONKAN, ["fire: always referred"]),
    ("a fire, and only flood is in always_refer", {"incident_type": "fire"}, POLICY, THIRD, []),
    ("a flood, and flood is in always_refer", {"incident_type": "flood"}, POLICY, THIRD, ["flood: always referred"]),
    ("the right form, but no policy was found", {}, None, KONKAN, ["unknown policy"]),
    ("no policy was found, and the amount is Rs 31,000, with a limit of 30,000 (step 3 does not need a policy)", {"amount_rs": 31000}, None, KONKAN,
     ["unknown policy", "above the pilot limit"]),
    ("the number DS-POL-40185, and the pattern in the config is Deccan Shield's", {"policy_no": "DS-POL-40185"}, POLICY, DECCAN, []),
    ("no policy number and no amount", {"policy_no": None, "amount_rs": None}, None, KONKAN, ["no policy number", "no amount"]),
    ("the number KM/26/04577 has five digits instead of six", {"policy_no": "KM/26/04577"}, None, KONKAN, ["policy number not in the expected format"]),
    ("the number KM/26/0045123 has seven digits instead of six (the whole number must fit the pattern)", {"policy_no": "KM/26/0045123"}, None, KONKAN,
     ["policy number not in the expected format"]),
    ("another registration than the policy's", {"vehicle_reg": "MH04ST1122"}, POLICY, KONKAN, ["registration does not match the policy"]),
    ("no registration in the claim (what is unknown is not compared)", {"vehicle_reg": None}, POLICY, KONKAN, []),
    ("no date in the claim (what is unknown is not compared)", {"incident_date": None}, POLICY, KONKAN, []),
    ("the day before the policy starts", {"incident_date": "2026-03-31"}, POLICY, KONKAN, ["incident outside the policy period"]),
    ("the first day of the policy", {"incident_date": "2026-04-01"}, POLICY, KONKAN, []),
    ("the last day of the policy", {"incident_date": "2027-03-31"}, POLICY, KONKAN, []),
    ("the day after the policy ends", {"incident_date": "2027-04-01"}, POLICY, KONKAN, ["incident outside the policy period"]),
    ("a theft of Rs 40,000 with another registration, before the policy starts",
     {"vehicle_reg": "MH04ST1122", "incident_date": "2026-03-01", "amount_rs": 40000, "incident_type": "theft"}, POLICY, KONKAN,
     ["registration does not match the policy", "incident outside the policy period", "above the pilot limit", "theft: always referred"]),
]


def test_customer_rules():
    def check():
        from product import rules
        for what, change, policy, config, want in RULES:
            try:
                got = rules({**CLAIM, **change}, policy, config)
            except Exception as e:  # noqa: BLE001 - name the claim that stops the rules
                return r.failed("customer_rules", f"Your function stopped with {type(e).__name__} ({e}) for this claim: {what}.", want, f"stopped with {type(e).__name__}")
            if got != want:
                order = isinstance(got, list) and sorted(map(str, got)) == sorted(want)
                return r.failed("customer_rules", f"The claim: {what}." + (" The reasons are right, but not in the order of the table." if order else ""), want, got)
        con = sqlite3.connect("file:data/claimdesk.db?mode=ro", uri=True)
        con.row_factory = sqlite3.Row
        counts = {"pay": 0, "refer": 0}
        with open("data/golden.json", encoding="utf-8") as f:
            for case in json.load(f):
                row = con.execute("SELECT * FROM policies WHERE policy_no = ?", (case["truth"]["policy_no"],)).fetchone()
                try:
                    counts["refer" if rules(case["truth"], dict(row) if row else None, DECCAN) else "pay"] += 1
                except Exception as e:  # noqa: BLE001 - name the claim that stops the rules
                    return r.failed("customer_rules", f"Your function stopped with {type(e).__name__} ({e}) for Deccan Shield's claim {case['email_id']}: {case['truth']}")
        if counts != {"pay": 17, "refer": 13}:
            return r.failed("customer_rules", "With Deccan Shield's config, 17 of the 30 golden claims are paid and 13 are referred.", {"pay": 17, "refer": 13}, counts)
        r.passed("customer_rules", "One rules function, two customers, the differences in config. That is a product.")
    r.task("customer_rules", check)

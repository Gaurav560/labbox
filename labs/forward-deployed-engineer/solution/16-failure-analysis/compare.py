"""Version 3 of the prompt against version 1, with and without the code fixes. Run it with: python compare.py"""
from evals import FIELDS, eval_report, field_match, load_golden, load_run, regression_gate
from failures import fix_fields


def fixed(run):
    """The same run after fix_fields. An email that could not be read stays None."""
    return {email_id: fix_fields(fields) if fields else None for email_id, fields in run.items()}


if __name__ == "__main__":
    golden = load_golden()
    raw = load_run("data/run_v3.json")
    final = fixed(raw)
    v1, v3, code = eval_report(golden, load_run("data/run_v1.json")), eval_report(golden, raw), eval_report(golden, final)
    print(f"{'field':<16}{'v1':>7}{'v3':>7}{'v3 + code':>12}")
    for field in FIELDS + ["all_fields"]:
        print(f"{field:<16}{v1[field]:>7}{v3[field]:>7}{code[field]:>12}")
    ok, drops = regression_gate(v1, code)
    print("gate:", "PASS" if ok else "FAIL", drops)
    for case in golden:
        got = final[case["email_id"]] or {f: None for f in FIELDS}
        for field in FIELDS:
            if not field_match(field, got[field], case["truth"][field]):
                print(f"still wrong: {case['email_id']} {field}: got {got[field]!r}, truth {case['truth'][field]!r}")

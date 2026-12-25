"""Shadow mode: Claimdesk drafts silently while the adjusters work as usual; compare before anyone relies on it.
Run it with: python review.py"""
import json
import os


def load_shadow(path):
    """Rows of {email_id, kind, claimdesk, reasons, adjuster, adjuster_note}: Claimdesk's draft and the adjuster's
    decision ("pay" or "refer") for the same claim."""
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def shadow_report(rows):
    """{"cases": n, "agree": how many have the same draft and decision, "agreement": agree / n * 100 rounded to 1 place,
    "unsafe": ids where Claimdesk drafted pay but the adjuster referred, "extra_work": ids where Claimdesk drafted refer
    but the adjuster paid}. Ids in the order of the rows."""
    unsafe, extra = [], []
    for row in rows:
        if row["claimdesk"] == "pay" and row["adjuster"] == "refer":
            unsafe.append(row["email_id"])
        elif row["claimdesk"] == "refer" and row["adjuster"] == "pay":
            extra.append(row["email_id"])
    agree = len(rows) - len(unsafe) - len(extra)
    return {"cases": len(rows), "agree": agree, "agreement": round(agree / len(rows) * 100, 1) if rows else 0.0,
            "unsafe": unsafe, "extra_work": extra}


def go_live_check(report, min_agreement=90.0, min_cases=30):
    """(ok, reasons). Reasons, in this order, each only when it applies:
    "only N cases, need M"; "unsafe drafts: E-02, E-25" (the ids, joined by ", "); "agreement A% is below M%".
    ok is True when there are no reasons."""
    reasons = []
    if report["cases"] < min_cases:
        reasons.append(f"only {report['cases']} cases, need {min_cases}")
    if report["unsafe"]:
        reasons.append("unsafe drafts: " + ", ".join(report["unsafe"]))
    if report["agreement"] < min_agreement:
        reasons.append(f"agreement {report['agreement']}% is below {min_agreement}%")
    return not reasons, reasons


if __name__ == "__main__":
    for name in ("week1", "week1_replayed"):
        path = f"data/shadow_{name}.json"
        if not os.path.exists(path):
            continue  # replay.py writes this one
        rows = load_shadow(path)
        report = shadow_report(rows)
        print(f"{name}: {report['agree']} of {report['cases']} agree ({report['agreement']}%)")
        by_id = {r["email_id"]: r for r in rows}
        for label in ("unsafe", "extra_work"):
            for eid in report[label]:
                r = by_id[eid]
                print(f"   {label:<10} {eid} {r['kind']:<8} Claimdesk {r['claimdesk']}, adjuster: {r['adjuster_note']}")
        print("   go live?", go_live_check(report))

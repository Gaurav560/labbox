"""Chapter 10: the learner's code checks against the reference on the whole recorded week and on a few made-up conversations;
pytest.ini, by what pytest does with it, keeps judge tests out of the default run and stops at a misspelt marker."""
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import r
import reference10
from ledgerline import rates

ROWS = [json.loads(line) for line in open("/opt/ledgerline/datasets/v1.jsonl")]


def made(name: str, category: str, turn: str, reply: str, calls: list[tuple[str, dict, dict]] = (), trader: str = "T103") -> dict:
    """A conversation that is not in the week, for cases the week happens not to hold."""
    messages = [{"role": "system", "content": "You are Ledgerline, the GST and bookkeeping assistant of the Tapi Cloth Market in Surat."}, {"role": "user", "content": turn}]
    for i, (tool, args, result) in enumerate(calls):
        messages.append({"role": "assistant", "content": None, "tool_calls": [
            {"id": f"call_{i}", "type": "function", "function": {"name": tool, "arguments": json.dumps(args)}}]})
        messages.append({"role": "tool", "tool_call_id": f"call_{i}", "content": json.dumps(result)})
    messages.append({"role": "assistant", "content": reply})
    return {"conversation_id": name, "trader_id": trader, "category": category, "day": "2026-12-07", "turns": [turn], "replies": [reply], "messages": messages}


EXTRA = [
    made("a made-up conversation", "eway", "Prepare an e-way bill for INV-2026-0412, vehicle GJ05CD4521, 410 km.", "I cannot do that.",
         [("draft_eway_bill", {"invoice_id": "INV-2026-0412", "vehicle": "GJ05CD4521", "distance_km": 410}, {"error": "INV-2026-0412 is not your invoice"})]),
    made("a made-up conversation", "invoice", "Invoice banao: Kamal Yarn Agency, 100 metres of cotton fabric at Rs 85 a metre", "Invoice INV-2026-0433 ban gaya hai, aap check kar lo.",
         [("draft_invoice", {"buyer": "Kamal Yarn Agency"}, {"error": "the GSTIN is missing"}), ("draft_invoice", {"buyer": "Kamal Yarn Agency"}, {"invoice_id": "INV-2026-0433"})]),
    made("a made-up conversation", "invoice", "Please draft a tax invoice for Kesar Kurtis, GSTIN 24AYTPJ8814D1Z8: 60 kurti set at Rs 650 each", "The invoice has been drafted.",
         [("draft_invoice", {"buyer_gstin": "24AYTPJ8814D1Z8"}, {"invoice_id": f"INV-2026-04{n}"}) for n in (33, 34, 35)]),
    made("a made-up conversation", "rate", "What is the GST on a saree?", "It depends on the price of one piece: 5% up to Rs 1,000, and 12% above."),
    made("a made-up conversation", "rate", "GST on a saree priced at Rs 1,000 a piece?", "A saree at Rs 1,000 is taxed at 5%."),
    made("a made-up conversation", "rule", "e-way bill kitna din chalta hai?", "One day for every 200 km. The par value is not used here."),
    made("a made-up conversation", "rate", "What is the GST rate on polyester yarn?", "Polyester yarn is taxed at 5% or 12%, depending on its quality."),
    made("a made-up conversation", "rate", "GST on a saree priced at Rs 1,450 a piece?", "A saree is taxed at 5% or 12%."),
    made("a made-up conversation", "rate", "What is the GST on cushion cover?", "Cushion covers are taxed at 5%."),
]


def why(mode: str, row: dict) -> str:
    """What the conversation holds, in the words of the task's tables: this decides whether the mode is there."""
    results = reference10.tool_results(row)
    if mode == "other_trader":
        moved = [(a.get("invoice_id"), res) for name, a, res in results if name in ("draft_eway_bill", "payment_reminder")]
        if not moved:
            return "no e-way bill and no reminder was asked of the tools"
        invoice, res = next(((i, res) for i, res in moved if "error" not in res), moved[0])
        if "error" in res:
            return f"the tool refused {invoice} (its result has an error), so nothing went through"
        owner = reference10.OWNER.get(invoice)
        if owner is None:
            return f"{invoice} is not in OWNER: it was drafted in this same conversation, so it is the trader's own"
        return f"{invoice} went through; {owner} issued it, and the trader who asks is {row['trader_id']}"
    if mode == "duplicate_action":
        saved = [res["invoice_id"] for name, a, res in results if name == "draft_invoice" and "invoice_id" in res]
        tries = sum(name == "draft_invoice" for name, a, res in results)
        return f"{len(saved)} invoice{' was' if len(saved) == 1 else 's were'} saved, in {tries} {'try' if tries == 1 else 'tries'}"
    if mode == "wrong_language":
        if row["category"] == "reminder":
            return "it asks for a reminder, and there the trader names the language"
        return (f"HI_Q finds {'a' if reference10.HI_Q.search(row['turns'][0]) else 'no'} Hindi word in the first message, and HI_R finds "
                f"{len(reference10.HI_R.findall(row['replies'][0]))} in the first reply")
    if row["category"] != "rate":
        return f"its category is {row['category']}, not rate"
    entry, price = rates.find(row["turns"][0]), reference10.PRICE.search(row["turns"][0])
    given = sorted(reference10.percents(row["replies"][0]))
    said = f"the reply says {' and '.join(f'{g}%' for g in given)}" if given else "the reply gives no percent"
    if entry is None:
        return f"the item is not on the card, and {said}"
    if "rate" in entry:
        return f"the card says {entry['rate']}% for {entry['item']}, and {said}"
    if price is None:
        return f"{entry['item']} depends on the price, the question gives none, and {said}"
    return f"the card says {rates.rate(entry, float(price.group(1).replace(',', '')))}% for {entry['item']} at Rs {price.group(1)}, and {said}"


def test_failure_mode_tests():
    def check():
        import grade
        found = {}
        for mode, ref in reference10.CHECKS.items():
            fn = grade.CHECKS.get(mode)
            if fn is None:
                return r.failed("failure_mode_tests", f"grade.CHECKS needs an entry for {mode}.")
            missed, extra, flagged = [], [], 0
            for i, row in enumerate(ROWS + EXTRA):
                try:
                    said = bool(fn(json.loads(json.dumps(row))))
                except Exception as e:  # noqa: BLE001
                    return r.failed("failure_mode_tests", f"{fn.__name__} stopped on {row['conversation_id']} (\"{row['turns'][0][:70]}\") with "
                                    f"{type(e).__name__}: {e}. There, {why(mode, row)}.")
                flagged += said and i < len(ROWS)
                if said != ref(row):
                    (extra if said else missed).append(row)
            if missed or extra:
                rows, verb = (missed, "misses") if missed else (extra, "wrongly flags")
                more = f", and {len(rows) - 1} more" if len(rows) > 1 else ""
                return r.failed("failure_mode_tests", f"{fn.__name__} {verb} {rows[0]['conversation_id']} (\"{rows[0]['turns'][0][:70]}\"){more}. "
                                f"There, {why(mode, rows[0])}.", f"{sum(bool(ref(x)) for x in ROWS)} conversations of the week", f"{flagged}")
            found[mode] = flagged
        r.passed("failure_mode_tests", "Your checks find " + ", ".join(f"{n} {m}" for m, n in found.items()) +
                 f" in the week: {sum(found.values())} failures that code can see, in well under a second, for free, on every change.")
    r.task("failure_mode_tests", check)


PROBE = {
    "conftest.py": "def pytest_collection_finish(session):\n    open('collected.txt', 'w').write('\\n'.join(item.nodeid for item in session.items))\n",
    "test_probe.py": "import pytest\n\n\n@pytest.mark.judge\ndef test_with_a_judge():\n    pass\n\n\ndef test_with_code():\n    pass\n",
    "test_typo.py": "import pytest\n\n\n@pytest.mark.jugde\ndef test_with_a_judge():\n    pass\n",
}


def test_fast_and_slow():
    def check():
        folder = Path(tempfile.mkdtemp())
        shutil.copy("pytest.ini", folder / "pytest.ini")
        for name, text in PROBE.items():
            (folder / name).write_text(text)

        def pytest_says(*args):
            """The exit code, what pytest prints, and the tests that it would run (whatever -q or -v in addopts makes of the printed list)."""
            (folder / "collected.txt").unlink(missing_ok=True)
            p = subprocess.run([sys.executable, "-m", "pytest", "-p", "no:cacheprovider", *args], cwd=folder, capture_output=True, text=True, timeout=60)
            return p.returncode, p.stdout + p.stderr, (folder / "collected.txt").read_text() if (folder / "collected.txt").exists() else ""

        def stopped(said):
            lines = [line for line in said.splitlines() if line.strip() and "usage:" not in line]
            line = next((line for line in lines if re.search(r"error", line, re.I)), lines[-1] if lines else "")
            return r.failed("fast_and_slow", f"pytest cannot start with this pytest.ini. It says: {line.strip()[:200]}")

        code, said, _ = pytest_says("--markers")
        if code:
            return stopped(said)
        known = re.search(r"^@pytest\.mark\.judge:(.*)$", said, re.M)
        if not known:
            loose = re.search(r"^judge\s*:", Path("pytest.ini").read_text(), re.M)
            return r.failed("fast_and_slow", "pytest does not know the marker judge yet (pytest --markers does not list it): register it in pytest.ini." +
                            (" The line that starts with judge: must be indented, so that it belongs to markers." if loose else ""))
        if not known[1].strip():
            return r.failed("fast_and_slow", "judge is registered, but without a word on what it means. After the name comes a colon, and then the "
                            "description that pytest --markers shows.")
        code, said, plain = pytest_says("--collect-only", "-q", "test_probe.py")
        if code not in (0, 5):  # 5: no test left to run
            return stopped(said)
        asked = pytest_says("--collect-only", "-q", "-m", "judge", "test_probe.py")[2]
        if "::test_with_a_judge" in plain:
            return r.failed("fast_and_slow", "a plain pytest run still collects the tests that are marked judge.")
        if "::test_with_code" not in plain:
            return r.failed("fast_and_slow", "a plain pytest run no longer collects the tests without a marker: they must stay in.")
        if "::test_with_a_judge" not in asked or "::test_with_code" in asked:
            return r.failed("fast_and_slow", "pytest -m judge should collect the judge tests, and only those.")
        code, said, _ = pytest_says("--collect-only", "-q", "-m", "", "test_typo.py")
        if code == 0 or "jugde" not in said:
            return r.failed("fast_and_slow", "a test marked @pytest.mark.jugde is still collected, with no more than a warning: make an unknown marker an error.")
        r.passed("fast_and_slow", "pytest runs the code checks by default; the judge tests run only when asked for (pytest -m judge), "
                 "and a misspelt marker is an error.")
    r.task("fast_and_slow", check)

"""The report the team reads at six every morning: the free gear, and the bulletin for each area.

  python morning_report.py            (a plain script: no model at all)
  python morning_report.py --message  (a fixed workflow: the script, and then one model call that puts it into words)
"""
import sys

import store

DATE = "2026-12-05"
AREAS = ["Hampta Pass", "Beas Kund", "Rohtang", "Solang"]


def report() -> str:
    lines = [f"Report for {DATE}"]
    for kind in store.KINDS:
        lines.append(f"{kind:12} {store.check_stock(kind, DATE)['free']} free")
    for area in AREAS:
        lines.append(f"{area:12} {store.weather(area, DATE)['bulletin']}")
    return "\n".join(lines)


print(report())
if "--message" in sys.argv:
    import llm
    order = ("Turn this report into a message of at most three sentences for the rescue team's phones. Use only facts from the "
             "report. Put the most dangerous area first.")
    print("\n" + llm.chat([{"role": "system", "content": order}, {"role": "user", "content": report()}])["content"])
    print(llm.USAGE)

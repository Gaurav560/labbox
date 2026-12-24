"""Limits as data: the rules stand in rules.json, and this program reads them again whenever that file changes.
Run it with: python3 rules.py, and change rules.json while it runs. It stops after a minute."""
import asyncio
import json
from pathlib import Path

import limiter

FILE = Path(__file__).parent / "rules.json"
_rules: list[dict] = []
_changed = 0  # the time of the file's last change, as it was when the file was read


def read_again() -> str:
    """Reads rules.json if it has changed. A file with a mistake changes nothing: the last good rules stay."""
    global _rules, _changed
    changed = FILE.stat().st_mtime_ns
    if changed == _changed:
        return ""
    _changed = changed
    try:
        rules = json.loads(FILE.read_text())
        if min(min(rule["capacity"], rule["rate"]) for rule in rules) <= 0:
            raise ValueError("a capacity or a rate is not above 0")
        if (rules[-1]["plan"], rules[-1]["path"]) != ("*", "*"):
            raise ValueError("the last rule has to fit everybody")
    except (ValueError, KeyError, TypeError) as e:
        return f"rules.json has a mistake, so the old rules stay. {type(e).__name__}: {e}"
    _rules = rules
    return f"rules.json: {len(rules)} rules read"


def rule_for(plan: str, path: str) -> dict:
    """The first rule that fits. "*" fits everything."""
    for rule in _rules:
        if rule["plan"] in (plan, "*") and rule["path"] in (path, "*"):
            return rule


async def get_through(plan: str, path: str) -> int:
    """Asks the two-bucket script 40 times in a row, with the numbers of the rule: how many may go through?"""
    rule = rule_for(plan, path)
    through = 0
    for _ in range(40):
        wait = await limiter.buckets(keys=[f"bucket:demo:{plan}:{path}", "bucket:all"],
                                     args=[rule["capacity"], rule["rate"], *limiter.EVERYONE.values(), 1])
        through += float(wait) == 0
    return through


async def main() -> None:
    for _ in range(60):
        news = read_again()
        if news:
            print(news, flush=True)
            if not _rules:
                raise SystemExit("There are no old rules yet. Repair rules.json and start again.")
            print(f"    of 40 at once: free /pin {await get_through('free', '/pin')}, pro /pin {await get_through('pro', '/pin')}, "
                  f"pro /search {await get_through('pro', '/search')}", flush=True)
        await asyncio.sleep(1)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass  # stopped with Ctrl+C

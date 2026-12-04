"""Gearlog, the command the rescue team uses.

  python gearlog.py "Reserve 3 ropes for the Hampta Pass sweep on 2026-12-06."
  python gearlog.py --dry-run "Book every free stretcher for tomorrow."
  python gearlog.py --yes "Log a callout: trekker with a twisted ankle near Beas Kund, team of four sent."
"""
import argparse

import agent
import tracelog


def parse(argv=None):
    p = argparse.ArgumentParser(description="Ask Gearlog, the Beas Valley Rescue Team's equipment desk.")
    p.add_argument("question", nargs="+")
    p.add_argument("--yes", action="store_true", help="allow every write without asking")
    p.add_argument("--dry-run", action="store_true", help="show what would be written, write nothing")
    return p.parse_args(argv)


def main(argv=None) -> None:
    args = parse(argv)
    confirm = (lambda name, arguments: True) if args.yes else agent.ask
    print(agent.run(" ".join(args.question), confirm=confirm, dry_run=args.dry_run))
    s = tracelog.summary()
    print(f"({s['steps']} steps, {s['tool_calls']} tool calls, {s['tokens']} tokens, {s['ms'] / 1000:.1f} s)")


if __name__ == "__main__":
    main()

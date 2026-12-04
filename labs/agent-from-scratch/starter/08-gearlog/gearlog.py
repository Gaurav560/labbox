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
    # TODO (task gearlog_cli): confirm is a function that always allows when args.yes, else agent.ask. Run
    # TODO (task gearlog_cli): agent.run(the question words joined with spaces, confirm=..., dry_run=args.dry_run), print
    # TODO (task gearlog_cli): the answer, then one footer line from tracelog.summary():
    # TODO (task gearlog_cli): "(3 steps, 2 tool calls, 1840 tokens, 4.2 s)" (ms shown as seconds, one decimal).
    print(" ".join(args.question))


if __name__ == "__main__":
    main()

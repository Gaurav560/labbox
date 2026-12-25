# Chapter 20: a small finished report, to read and run. Pocket's report has the same two parts.
import csv


def read_walks(path):
    """Part 1, reading: the good rows as (day, steps) pairs, and the line numbers of the bad ones."""
    good = []
    bad_lines = []
    with open(path, newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            try:
                steps = int(row["steps"])
            except (TypeError, ValueError):
                bad_lines.append(reader.line_num)
                continue
            good.append((row["day"], steps))
    return good, bad_lines


def walk_report(path):
    """Part 2, summarising: what the good rows say."""
    good, bad_lines = read_walks(path)
    best = None
    if good:
        best = max(good, key=lambda walk: walk[1])
    return {"days": len(good), "best": best, "bad_lines": bad_lines}


if __name__ == "__main__":
    print(walk_report("walks.csv"))

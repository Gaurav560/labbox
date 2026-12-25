"""Hidden check for one challenge: the shared ledger. Here stand the inputs, a right function and the typical slips; common.py does the rest."""
import ast
import random

from common import Case, Raised, check, nodes


def problem(line):
    """What is wrong with this line, in words, or None for a good one."""
    parts = line.split(",")
    if len(parts) != 3:
        return f"it has {len(parts)} part{'' if len(parts) == 1 else 's'}"
    if not parts[1]:
        return "the name is empty"
    try:
        int(parts[2])
    except ValueError:
        return f"{parts[2]} is no whole number" if parts[2] else "there is no amount"


def right(lines, bad_line=None, blank=lambda line: not line.strip()):
    """bad_line(line) -> a name and an amount that a wrong function makes of a bad line, or None for a line that it finds bad too."""
    totals, bad = {}, []
    for number, line in enumerate(lines, 1):
        if blank(line):
            continue
        entry = line.split(",")[1:] if not problem(line) else bad_line(line) if bad_line else None
        if entry is None:
            bad.append(number)
        else:
            totals[entry[0]] = totals.get(entry[0], 0) + int(entry[1])
    return totals, bad


# ---------- what people typically get wrong ----------

def counts_from_0(lines):
    totals, bad = right(lines)
    return totals, [n - 1 for n in bad]


def counts_without_the_blank_ones(lines):
    return right([line for line in lines if line.strip()])


def blank_is_bad(lines):
    return right(lines, blank=lambda line: False)


def spaces_are_bad(lines):
    return right(lines, blank=lambda line: line == "")


def no_name_is_fine(lines):
    return right(lines, lambda line: line.split(",")[1:] if problem(line) == "the name is empty" else None)


def more_parts_are_fine(lines):
    return right(lines, lambda line: line.split(",")[1:3] if line.count(",") > 2 and not problem(",".join(line.split(",")[:3])) else None)


def first_and_last(lines):
    return right(lines, lambda line: [line.split(",")[1], line.split(",")[-1]] if line.count(",") > 2 and line.split(",")[1]
                 and not problem("x,x," + line.split(",")[-1]) else None)


def no_minus(lines):
    totals, bad = {}, []
    for number, line in enumerate(lines, 1):
        parts = line.split(",")
        if not line.strip():
            continue
        if problem(line) or not parts[2].isdigit():
            bad.append(number)
        else:
            totals[parts[1]] = totals.get(parts[1], 0) + int(parts[2])
    return totals, bad


def as_float(make):
    """A function that also takes 12.5."""
    def wrong(lines):
        totals, bad = {}, []
        for number, line in enumerate(lines, 1):
            parts = line.split(",")
            try:
                if not line.strip():
                    continue
                if len(parts) != 3 or not parts[1]:
                    raise ValueError
                totals[parts[1]] = totals.get(parts[1], 0) + make(float(parts[2]))
            except ValueError:
                bad.append(number)
        return totals, bad
    return wrong


def words_are_0(lines):
    return right(lines, lambda line: [line.split(",")[1], 0] if line.count(",") == 2 and line.split(",")[1] else None)


def stops_at_the_first(lines):
    first = next((n for n, line in enumerate(lines, 1) if line.strip() and problem(line)), len(lines))
    return right(lines[:first])


def ends_after_one(lines):
    first = next((n for n, line in enumerate(lines, 1) if line.strip()), None)
    return right(lines[:first]) if first else None


def last_amount(lines):
    totals, bad = right(lines)
    return {parts[1]: int(parts[2]) for parts in (line.split(",") for line in lines if not problem(line))}, bad


def no_signs(lines):
    totals, bad = {}, right(lines)[1]
    for parts in (line.split(",") for line in lines if not problem(line)):
        totals[parts[1]] = totals.get(parts[1], 0) + abs(int(parts[2]))
    return totals, bad


def names_of_bad_lines(lines):
    totals, bad = {}, right(lines)[1]
    for line in lines:
        parts = line.split(",")
        if len(parts) == 3 and parts[1]:
            totals[parts[1]] = totals.get(parts[1], 0) + (0 if problem(line) else int(parts[2]))
    return totals, bad


def no_zero(lines):
    totals, bad = right(lines)
    return {name: total for name, total in totals.items() if total}, bad


def looks_up_the_line(lines):
    totals, bad = right(lines)
    return totals, [lines.index(lines[n - 1]) + 1 for n in bad]


def takes_out_while_going(lines):
    totals, bad = {}, []
    for number, line in enumerate(lines, 1):
        if not line.strip():
            lines.remove(line)
        elif problem(line):
            bad.append(number)
        else:
            _, name, amount = line.split(",")
            totals[name] = totals.get(name, 0) + int(amount)
    return totals, bad


FROM_1 = "People count lines from 1, and your numbers begin at 0. enumerate(lines, 1) begins at 1."
FLOAT = "float takes 12.5 as well, and that is no whole number, so the line is bad. int(...) refuses such a text."
SLIPS = [
    (counts_from_0, FROM_1),
    (counts_without_the_blank_ones, "A blank line is skipped, but it has a number like all the others. Yours are taken out before the counting begins."),
    (blank_is_bad, "A blank line is neither good nor bad. Skip it before you look at its parts."),
    (spaces_are_bad, "A line with nothing but spaces is blank too. strip() takes the spaces away, so that you can ask whether anything is left."),
    (no_name_is_fine, "The name in that line is empty, so nobody knows whose money it is: a bad line."),
    (more_parts_are_fine, "A good line has exactly three parts. Ask how many there are, and not only for the first three."),
    (first_and_last, "A good line has exactly three parts, and the amount is the third one. Ask how many parts there are before you take the last."),
    (no_minus, "isdigit says no to -250, because a minus sign is no digit. int(...) can read it."),
    (as_float(float), FLOAT),
    (as_float(int), FLOAT),
    (words_are_0, "An amount that nobody can read is not 0. The whole line is bad, and its number belongs in the list."),
    (stops_at_the_first, "After the first bad line your function gives up. Note its number and go on: one bad line must not hide all the others."),
    (ends_after_one, "Your function ends after the first line. Does the return stand inside the loop? Behind it, it runs once, after the last line."),
    (last_amount, "Every amount takes the place of the one before it. A balance is all of them added up."),
    (no_signs, "The minus signs got lost on the way. An amount below zero makes the balance smaller."),
    (names_of_bad_lines, "A bad line changes nothing in the totals, and yours puts the name in all the same. Look at the amount first."),
    (no_zero, "A balance of 0 is a balance too, so the name stays in the dictionary."),
    (looks_up_the_line, "The same text can stand in two lines, and index always finds the first of them. Count along instead: enumerate does that."),
    (takes_out_while_going, "Your loop takes lines out of the list that it is going through, and then it jumps over the line behind each of them."),
]


def look(fn, args, got, want) -> str:
    """What the answer itself shows, or the learner's code."""
    lines = args[0]
    if isinstance(got, Raised):
        said = str(got.error)
        if isinstance(got.error, FileNotFoundError):
            return "Nothing has to be read from a file: the lines come in as the parameter."
        if "invalid literal for int()" in said:
            return "That error is the news you are waiting for: the amount is no whole number, so the line is bad. Catch it with except ValueError."
        if "to unpack" in said or isinstance(got.error, IndexError):
            return "Not every line has three parts. Count them before you take them apart, or catch the error: such a line is bad."
        return ""
    if not isinstance(got, tuple) or len(got) != 2:
        return "The answer has two parts: a dictionary with the totals, and a list with the numbers of the bad lines."
    totals, bad = got
    if (bad, totals) == want:
        return "The right two, the wrong way round. The totals come first."
    if not isinstance(totals, dict):
        return "The first part has to be a dictionary: under every name, the sum of the amounts."
    if isinstance(bad, int):
        return "The second part is only how many bad lines there are. The task asks for their numbers, in a list."
    if not isinstance(bad, list):
        return f"The second part has to be a list of numbers, and yours is a {type(bad).__name__}."
    if any(isinstance(n, str) for n in bad):
        return "The list of the bad lines holds their numbers alone, such as 2, and no texts."
    if any(isinstance(total, str) for total in totals.values()):
        return "The amounts are still texts, and + glues texts together. int(...) makes a number of each."
    if len(set(bad)) < len(bad):
        return "A line stands twice in your list of bad ones. After the first reason, go on with the next line."
    wrongly = [n for n in bad if n not in want[1]]
    broad = [h for h in nodes(fn, ast.ExceptHandler) if h.type is None or getattr(h.type, "id", "") in ("Exception", "BaseException")]
    if wrongly and broad:
        return (f"Line {wrongly[0]} is fine. An except without a name, or with Exception, catches every error there is, also a slip of the pen in your own "
                "code. Write except ValueError, and Python shows you what is wrong.")
    return difference(lines, totals, bad, want)


def difference(lines, totals, bad, want) -> str:
    """Where the answer and the right one part ways, with the reason."""
    if bad and bad[0] not in want[1] and all(n + 1 in want[1] for n in bad):
        return FROM_1
    for n in range(1, len(lines) + 1):
        line = lines[n - 1]
        if n in want[1] and n not in bad:
            return f"Line {n} is bad: {problem(line)}."
        if n in bad and n not in want[1]:
            return f"Line {n} is not bad: it is {'good' if line.strip() else 'blank, and blank lines are skipped'}."
    if [n for n in bad if n in want[1]] != want[1]:
        return "The numbers of the bad lines stand in the list as the lines come."
    for name, total in want[0].items():
        if totals.get(name) != total:
            amounts = [int(line.split(",")[2]) for line in lines if not problem(line) and line.split(",")[1] == name]
            return f"The good lines of {name} are {' and '.join(map(str, amounts))}, and that makes {total}."
    more = [name for name in totals if name not in want[0]]
    return f"There is no good line of {more[0]}, so that name is not in the totals." if more else ""


def why(lines) -> str:
    """The reason behind the right answer."""
    notes = [f"line {n} is bad, because {problem(line)}" for n, line in enumerate(lines, 1) if line.strip() and problem(line)]
    text = "; ".join(notes)
    return f"{text[0].upper()}{text[1:]}." if notes else "Without a line there is nobody in the totals, and nothing in the list." if not lines else ""


def case(*lines):
    return Case(list(lines), want=right(lines), tip=why(lines))


def thrown(times=60):
    """Small ledgers from a die that always falls the same way."""
    rng = random.Random(5)
    return [case(*(rng.choice([
        f"2026-12-{day:02d},{rng.choice(['Asha', 'Ravi', 'Meera'])},{rng.choice([-250, -40, -5, 0, 5, 40, 100, 250])}",
        f"2026-12-{day:02d},{rng.choice(['Asha', 'Ravi', 'Meera'])},{rng.choice([-120, -9, 7, 60, 300])}",
        rng.choice(["", "   ", "oops", f"2026-12-{day:02d}", f"2026-12-{day:02d},,50", f"2026-12-{day:02d},Ravi", f"2026-12-{day:02d},Asha,",
                    f"2026-12-{day:02d},Asha,two", f"2026-12-{day:02d},Ravi,12.5", f"2026-12-{day:02d},Meera,40,rent",
                    f"2026-12-{day:02d},Meera,1,500", f"2026-12-{day:02d},75"]),
    ]) for day in range(1, rng.randint(3, 7)))) for _ in range(times)]


check("ledger", "w03-ledger/ledger.py", "balances", [
    case("2026-12-01,Asha,-250", "2026-12-02,Ravi,400", "2026-12-03,Asha,100"),
    case("2026-12-01,Asha,-250", "oops", "2026-12-02,Ravi,two", "", "2026-12-03,,5", "2026-12-04,Asha,100"),
    case(),
    case("2026-12-01,Ravi,two hundred", "2026-12-02,Asha,40", "2026-12-03,Asha,12.5"),
    case("2026-12-01,Ravi,two", "oops", "2026-12-02,Asha,50"),
    case("2026-12-01,Asha,100,rent", "2026-12-02,Asha,50"),
    case("2026-12-01,Asha,1,200", "2026-12-02,Asha,50"),
    case("2026-12-01,Asha", "2026-12-02,Asha,50", "2026-12-03,Asha,"),
    case("250", "2026-12-01,250", "2026-12-02,Asha,50"),
    case("2026-12-01,Asha,250", "2026-12-02,Asha,-250", "2026-12-03,Ravi,0"),
    case("oops", "2026-12-01,Asha,5", "oops"),
    case("", "2026-12-01,Asha,5", "   ", "oops"),
    case("2026-12-01,Asha,100", "2026-12-02,Asha,x", "2026-12-03,Asha,1"),
    case("2026-12-01,Asha,--5", "2026-12-02,Asha,-", "2026-12-03,Asha,-5"),
    case("", " "),
    *thrown(),
], slips=SLIPS, look=look, done="Solved. Your function judges every line on its own, so one typing mistake hides nothing: the good lines count, and the bad ones "
                                "come back with a number that somebody can go and find. Every program that reads what people have typed works like this.")

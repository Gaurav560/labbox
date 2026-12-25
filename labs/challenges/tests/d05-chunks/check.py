"""Checks d05: chunks(items, size), a list cut into rows."""
from common import Case, check, show


def rows(items, size, step=None, stop=0):
    if size < 1:
        raise ValueError
    return [items[i:i + size] for i in range(0, len(items) - stop, step or size)]


def filled(items, size):
    return [row + [None] * (size - len(row)) for row in rows(items, size)]


def look(fn, args, got, want):
    items, size = args
    if not isinstance(got, list) or not all(isinstance(row, list) for row in got) or isinstance(want, type):
        return ""
    seated = [x for row in got for x in row]
    lost = [x for x in items if x not in seated]
    if lost:
        return f"{show(lost[0])} sits in none of the rows."
    if [] in got:
        return "There is a row with nobody in it."
    if len(seated) > len(items):
        return "There are more seats taken than there are items: something sits in two rows."
    return f"A row has more than {size} items in it." if any(len(row) > size for row in got) else ""


TOO_SMALL = "A row needs at least one seat. Look at size first, before you split anything."
check("chunks", "d05-chunks/rows.py", "chunks", [
    Case([1, 2, 3, 4, 5], 2, want=[[1, 2], [3, 4], [5]]),
    Case([1, 2, 3, 4, 5, 6], 3, want=[[1, 2, 3], [4, 5, 6]]),
    Case([1, 2], 5, want=[[1, 2]], tip="There are fewer guests than seats: that is one short row."),
    Case(["Asha", "Ravi", "Zoya"], 1, want=[["Asha"], ["Ravi"], ["Zoya"]], tip="A row with a single seat is allowed: only a size below 1 is refused."),
    Case(["a", "b", "c", "d", "e", "f", "g"], 3, want=[["a", "b", "c"], ["d", "e", "f"], ["g"]]),
    Case([], 3, want=[], tip="Without guests there are no rows, so the list is empty."),
    Case([1, 2], 0, want=ValueError, tip=TOO_SMALL),
    Case([1, 2, 3], -1, want=ValueError, tip=TOO_SMALL),
    Case([1, 2, 3], -4, want=ValueError, tip=TOO_SMALL),
], slips=[
    (lambda i, n: [i], "That is one row with everybody in it, whatever size is."),
    (lambda i, n: [r for r in rows(i, n) if len(r) == n], "The last row is missing because it is not full. It may be shorter than the others."),
    (lambda i, n: rows(i, n, stop=1), "The last item is missing when it sits alone in its row. Where does your `range` stop?"),
    (filled, "The last row is filled up with None. It may be shorter: nobody sits on those seats."),
    (lambda i, n: rows(i, n) or [[]], "An empty list has no rows at all: that is [], and not a row with nobody in it."),
    (lambda i, n: rows(i, n)[:1], "Only the first row is there. A return inside the loop ends the work after one row."),
    (lambda i, n: rows(i, -(-len(i) // n) or 1) if n > 0 else rows(i, n), "That makes as many rows as size says. size is how many sit in one row."),
    (lambda i, n: [i[k:k + n - 1] for k in range(0, len(i), n)] if n > 0 else rows(i, n), "Every row has one too few: a slice stops in front of its "
                                                                                          "second number."),
    (lambda i, n: rows(i, n, step=1), "The rows overlap. The next row starts where the last one ended, so the start has to move on by size."),
    (lambda i, n: [[] if len(i) % n == 0 else rows(i, n)[-1]] * len(rows(i, n)) if n > 0 else rows(i, n),
     "Every row is one and the same list, so whatever happens to it later shows in all of them. Every row needs a list of its own."),
], look=look, keep="the list you were given is another one afterwards, and Farah still needs it. Work on a copy, or only read from it.",
      done="Right: the last row may be short, no guest is lost, and a row without seats is refused. Long lists are sent to a server in the same way, piece "
           "by piece.")

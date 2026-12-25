"""Checks d08: rotate(items, k), a new list turned to the right."""
from common import Case, check


def cut(items, k):
    """The part that comes to the front, and the rest."""
    at = len(items) - k % len(items) if items else 0
    return items[at:], items[:at]


def turn(items, k):
    front, rest = cut(items, k)
    return front + rest


def also(args, got):
    return "it is the very list that came in, and the task asks for a new one: whoever changes one of them now changes both." if got and got is args[0] else ""


def look(fn, args, got, want):
    if isinstance(got, list) and len(got) != len(want):
        return f"{len(want)} items went in, and {len(got)} came back. Everybody stays in the list, only the order changes."
    return ""


check("rotate", "d08-rotate/rota.py", "rotate", [
    Case(["a", "b", "c", "d", "e"], 1, want=["e", "a", "b", "c", "d"]),
    Case(["a", "b", "c", "d", "e"], 2, want=["d", "e", "a", "b", "c"]),
    Case(["a", "b", "c"], 4, want=["c", "a", "b"], tip="4 steps are one full turn, and 1 step more."),
    Case([1, 2, 3], 4, want=[3, 1, 2], tip="4 steps are one full turn, and 1 step more."),
    Case([1, 2, 3], 0, want=[1, 2, 3], tip="0 steps leave everybody in place."),
    Case([1, 2, 3], 3, want=[1, 2, 3], tip="3 steps are a full turn, so everybody is back in place."),
    Case([], 3, want=[], tip="An empty list has the length 0, and nothing can be divided by 0. Ask for the empty list first."),
    Case(["Dev", "Mira"], 3, want=["Mira", "Dev"], tip="Two people change places with every step."),
    Case(["Dev"], 7, want=["Dev"], tip="One person alone always stays where they are."),
    Case([1, 2, 3, 4], 137, want=[4, 1, 2, 3], tip="137 steps are 34 full turns, and 1 step more."),
    Case([7, 7, 8], 1, want=[8, 7, 7]),
], slips=[
    (lambda i, k: i, "That is the list just as it came in."),
    (lambda i, k: turn(i, -k), "That turns the list to the left. To the right, the last items come to the front."),
    (lambda i, k: i[-k:] + i[:-k], "A k that is larger than the list has full turns in it. Take them out first: only what is left over counts."),
    (lambda i, k: i[-(k % len(i)):] if i else [], "Only the items that come to the front are there. The others follow behind them."),
    (lambda i, k: turn(i, k + 1), "That is one step too many."),
    (lambda i, k: turn(i, k - 1), "That is one step too few."),
    (lambda i, k: turn(i, 1), "That is one step, whatever k says."),
    (lambda i, k: cut(i, k)[0][::-1] + cut(i, k)[1], "The items at the front stand in reverse order. They come to the front as one block."),
    (lambda i, k: turn(i, len(i) % k) if i and k else i[:], "The remainder is taken the wrong way round: k is divided by the length of the list, and not the "
                                                            "length by k."),
    (lambda i, k: i[-(k // len(i)):] + i[:-(k // len(i))] if i else [], "`//` says how many full turns there are. `%` says how many steps are left over."),
    (lambda i, k: (i[-(k % len(i)):], i[:-(k % len(i))]) if i else [], "Those are the two parts side by side. `+` makes one list of them."),
], keep="the list that came in is turned as well, and the task forbids that. Turn a copy, or build a new list.", also=also, look=look,
      done="Right for any number of weeks, and the old list stays as it was. Printers, game turns and load balancers go round in the same way.")

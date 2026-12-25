"""Checks d12: is_anagram(a, b), the same letters the same number of times."""
import ast

from common import Case, called, check, nodes


def key(text, low=str.lower, away=" "):
    return sorted(low(text).replace(away, "") if away else low(text))


def each(a, b, rule):
    a, b = (t.lower().replace(" ", "") for t in (a, b))
    return all(rule(a, b, c) for c in a)


def look(fn, args, got, want):
    bare = [c for n in nodes(fn, ast.Compare) for c in [n.left, *n.comparators]]
    if want is True and called(fn, "sorted") and any(isinstance(c, ast.Name) for c in bare) and any(isinstance(c, ast.Call) for c in bare):
        return "`sorted(...)` gives back a list, and a list is never equal to a text. Sort both sides."
    return ""


check("is_anagram", "d12-anagram/anagram.py", "is_anagram", [
    Case("listen", "silent", want=True, tip="Both have e, i, l, n, s and t, each of them once."),
    Case("Dormitory", "dirty room", want=True, tip="Capital letters and spaces do not count."),
    Case("apple", "papel", want=True, tip="Both have a, e and l once, and p twice."),
    Case("aab", "abb", want=False, tip="Both have an a and a b, but not the same number of each."),
    Case("apple", "apples", want=False, tip="The second one has an s too many."),
    Case("apples", "apple", want=False, tip="The first one has an s too many."),
    Case("ad", "bc", want=False, tip="They have no letter in common."),
    Case("spot", "pot", want=False, tip="The first one has an s too many."),
    Case("ab", "b", want=False, tip="The first one has an a too many."),
    Case("ab", "c", want=False, tip="They have no letter in common."),
    Case("aa", "b", want=False, tip="They have no letter in common."),
    Case("stop", "Stop", want=True, tip="The same word twice has the same letters, so it counts."),
    Case("Elegant Man", "a gentleman", want=True, tip="Capital letters and spaces do not count."),
    Case("abc", "abd", want=False, tip="c and d are different letters."),
    Case("the eyes", "They See", want=True, tip="Capital letters and spaces do not count."),
    Case("waitress", "a stew sir", want=True, tip="There can be more than one space, and none of them counts."),
    Case("stressed", "desserts", want=True, tip="Both have the same eight letters: d, r and t once, e twice and s three times."),
    Case(" listen ", "silent", want=True, tip="Spaces in front and at the end do not count either."),
], slips=[
    (lambda a, b: set(key(a)) == set(key(b)), "Only which letters there are is compared. How often each one comes matters as well, and a set forgets that."),
    (lambda a, b: key(a, str) == key(b, str), "Small and capital letters are different characters for Python. Make both phrases small first."),
    (lambda a, b: key(a) == key(b, str), "Only the first phrase is made small. The second one can have capital letters too."),
    (lambda a, b: key(a.replace(" ", "", 1), away="") == key(b.replace(" ", "", 1), away=""), "Only one space is taken out. There can be more of them."),
    (lambda a, b: key(a, away="") == key(b, away=""), "The spaces are counted as well. Take them out of both phrases first."),
    (lambda a, b: key(a.strip(), away="") == key(b.strip(), away=""), "`strip` only looks at the two ends. The space between two words has to go as well."),
    (lambda a, b: sum(map(ord, key(a))) == sum(map(ord, key(b))), "Different letters can add up to the same sum: a and d, or b and c. Compare the letters "
                                                                  "themselves."),
    (lambda a, b: each(a, b, lambda a, b, c: a.count(c) == b.count(c)), "Your code only asks about the letters of the first phrase. The second one can have more."),
    (lambda a, b: each(a, b, lambda a, b, c: c in b), "That asks whether each letter is there at all. How often it comes matters, and in both phrases."),
    (lambda a, b: a.lower().replace(" ", "") == b.lower().replace(" ", "")[::-1], "That asks whether one is the other read backwards. The letters may stand in any "
                                                                                 "order."),
    (lambda a, b: len(key(a)) == len(key(b)), "The same length is not enough. The letters have to be the same."),
    (lambda a, b: key(a) == key(b) and a.lower() != b.lower(), "The same word twice has the same letters the same number of times, so it counts as well."),
    (lambda a, b: sorted(a.lower().split()) == sorted(b.lower().split()), "Your code compares whole words. The letters are what counts."),
], look=look, done="Right: capital letters and spaces do not matter, the number of each letter does. Sorting both and counting both lead to the same answer.")

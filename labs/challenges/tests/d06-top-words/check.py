"""Checks d06: top_words(text, n), the most common words, ties from A to Z."""
from collections import Counter

from common import Case, check


def ranked(words, rule=lambda word, count: (-count, word)):
    counts = Counter(words)
    return sorted(counts, key=lambda word: rule(word, counts[word]))


def small(text):
    return text.lower().split()


def look(fn, args, got, want):
    if isinstance(got, list) and got and all(isinstance(pair, tuple) for pair in got):
        return "Those are pairs. The task asks for the words alone."
    if not isinstance(got, list) or not all(isinstance(w, str) for w in got):
        return ""
    if any(w != w.lower() for w in got):
        return "There are capital letters in your list. The words come back in small letters."
    if "" in got:
        return "There is an empty word in your list. Several spaces in a row are one gap."
    if len(got) != len(want):
        return f"Your list has {len(got)} words, and it should have {len(want)}."
    return "The right words, in another order: the most common one first, and a tie in alphabetical order." if sorted(got) == sorted(want) else ""


EARLY = "The list is cut to n words too early: a word that comes just as often is lost then. Put all of them in order first, and cut at the very end."
check("top_words", "d06-top-words/words.py", "top_words", [
    Case("Refund refund delay app delay refund", 2, want=["refund", "delay"]),
    Case("b a c", 2, want=["a", "b"], tip="All three come once. That is a tie, so the alphabet decides."),
    Case("Login login LOGIN otp", 1, want=["login"], tip="n is 1 here: only the most common word."),
    Case("pay otp map app pay otp map app log", 3, want=["app", "map", "otp"], tip="Four words come twice. The alphabet decides which three of them are in "
                                                                                    "the list, and in which order."),
    Case("late app late refund app late", 5, want=["late", "app", "refund"], tip="There are only three different words, so the list has three."),
    Case("otp  late   otp", 5, want=["otp", "late"], tip="Several spaces in a row are one gap. There is no empty word in them."),
    Case("app crash crash login crash login", 3, want=["crash", "login", "app"], tip="crash comes three times, login twice and app once, whatever comes first in the "
                                                                                    "text."),
    Case("", 3, want=[], tip="There is no word in an empty text, so the list is empty."),
    Case("My phone is slow and my app is slow", 4, want=["is", "my", "slow", "and"], tip="is, my and slow come twice, all the others once."),
], slips=[
    (lambda t, n: [w for w, _ in Counter(small(t)).most_common(n)], "The counts are right, but words that come equally often stand there in the order in which "
                                                                    "they came. In a tie, the alphabet decides."),
    (lambda t, n: ranked(t.split())[:n], "Refund and refund are counted as two words. Make all letters small before you count."),
    (lambda t, n: ranked(small(t), lambda w, c: (-c, [-ord(x) for x in w]))[:n], "Words that come equally often stand there from Z to A. `reverse=True` does that: "
                                                                                 "it turns both rules round, and only the count should go from high to low."),
    (lambda t, n: [(w, small(t).count(w)) for w in ranked(small(t))][:n], "Those are pairs of a word and its count. The task asks for the words alone."),
    (lambda t, n: ranked(t.lower().split(" "))[:n], 'There is an empty word in your list. `split(" ")` finds one between two spaces, and `split()` with nothing in its '
                                                    "brackets takes a whole gap at once."),
    (lambda t, n: ranked(small(t), lambda w, c: (c, w))[:n], "The rarest word stands first. It should be the most common one."),
    (lambda t, n: sorted(set(small(t)))[:n], "That is the order of the alphabet. How often a word comes is what counts first."),
    (lambda t, n: ranked(t.lower())[:n], "Those are single letters: a text is walked letter by letter. Cut it into words first."),
    (lambda t, n: ranked(w for w, c in Counter(small(t)).most_common(n) for _ in range(c)), EARLY),
    (lambda t, n: ranked(small(t)), "Your list has all the words. The task asks for the first n of them."),
    (lambda t, n: small(t)[:n], "Those are the first n words of the text. Count first, and then put them in order."),
    *[(lambda t, n, k=k: ranked(w for w in small(t) if len(w) > k)[:n], "Short words are missing. The task counts every word.") for k in (1, 2, 3)],
], look=look, done="Right: Refund and refund are one word, and a tie is settled by the alphabet and not by luck. So Rohan's list looks the same however often he makes it.")

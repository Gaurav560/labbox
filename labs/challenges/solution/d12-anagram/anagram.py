from collections import Counter


def is_anagram(a: str, b: str) -> bool:
    def clean(s: str) -> Counter:
        return Counter(s.replace(" ", "").lower())
    return clean(a) == clean(b)

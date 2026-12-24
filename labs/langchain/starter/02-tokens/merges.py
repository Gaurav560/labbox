"""How a vocabulary grows: join the two neighbours that are seen most often, again and again. Run with  python merges.py"""
import sys
from collections import Counter

names = sys.argv[1:] or ["Pimpalgaon", "Malegaon", "Jalgaon", "Kopargaon"]
cut = [list(name) for name in names]                # at first every letter is a piece of its own
print("start".ljust(26), " ".join("|".join(word) for word in cut))

for number in range(1, 5):
    neighbours = Counter(pair for word in cut for pair in zip(word, word[1:]))
    if not neighbours:
        break                                       # nothing is left to join
    (left, right), times = neighbours.most_common(1)[0]
    for word in cut:
        for i in range(len(word) - 1):
            if word[i:i + 2] == [left, right]:
                word[i:i + 2] = [left + right]      # two pieces become one
    print(f"{number}. {left} + {right}, seen {times} times".ljust(26), " ".join("|".join(word) for word in cut))

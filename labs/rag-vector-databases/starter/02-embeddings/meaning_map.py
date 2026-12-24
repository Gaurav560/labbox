"""Chapter 2: run with  python meaning_map.py   or  python meaning_map.py "a sentence of your own"
Eight sentences as points on a flat map: what the model finds alike stands close together."""
import sys

import numpy as np

from fieldbook import model

sentences = {
    "A": "A tiger crossed the path.",
    "B": "A big cat walked across the trail.",
    "C": "A leopard crossed the road.",
    "D": "Change the camera trap batteries every 21 days.",
    "E": "How often do the trail cameras need new cells?",
    "F": "The core zone is closed to visitors.",
    "G": "Tourists may not enter the core zone.",
    "H": "The core zone is open to visitors.",
}
sentences.update({str(n): text for n, text in enumerate(sys.argv[1:], start=1)})          # your own: 1, 2, 3 ...
points = np.vstack([*model().embed(sentences.values())])                                  # 384 numbers for each

# A map has 2 directions, and the model uses 384. Keep the two in which the sentences A to H differ most
# (principal component analysis, PCA), and leave out the other 382.
middle = points[:8].mean(axis=0)
_, sizes, directions = np.linalg.svd(points[:8] - middle, full_matrices=False)
flat = (points - middle) @ directions[:2].T
flat *= [1 if flat[0, 0] < 0 else -1, 1 if flat[3, 1] < 0 else -1]                        # A to the left, D to the bottom

width, height = 56, 13
low, high = flat.min(axis=0), flat.max(axis=0)
rows = [[" "] * (width + 1) for _ in range(height + 1)]
for name, (x, y) in zip(sentences, (flat - low) / (high - low)):
    column, row = round(x * width), round((1 - y) * height)
    while rows[row][column] != " ":                                                       # somebody stands there already
        column = column + 1 if column < width else 0
    rows[row][column] = name
frame = "+" + "-" * (width + 3) + "+"
print("\n".join([frame, *("| " + "".join(row) + " |" for row in rows), frame]) + "\n")
for name, text in sentences.items():
    print(f"{name}  {text}")
print(f"\nThe map shows {(sizes[:2] ** 2).sum() / (sizes ** 2).sum():.0%} of the differences between the sentences A to H.")

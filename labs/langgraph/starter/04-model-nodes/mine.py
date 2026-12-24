"""Chapter 4: one complaint of your own.  Run with  python mine.py "your complaint" """
import sys

from graph import build_graph

final = build_graph().invoke({"text": sys.argv[1]})
print(f"{final['kind']}, {final['severity']}, street {final['street']!r}\n{final['reply']}")

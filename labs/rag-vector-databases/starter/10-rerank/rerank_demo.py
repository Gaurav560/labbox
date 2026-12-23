"""Chapter 10: run with  python rerank_demo.py   Hybrid search alone, then both stages: a cross-encoder reads every candidate."""
import time

from fieldbook import Index, load_corpus, reranker, two_stage

index = Index(load_corpus())
reranker()                          # loads the model now, so that the times below do not include it
for question in ["A night patrol cannot reach base on the radio. What happens?",
                 "Who is allowed into the core zone?",
                 "Can tourists get out of the jeep to take photos?"]:
    start = time.perf_counter()
    found = index.hybrid(question, k=20)
    middle = time.perf_counter()
    best = two_stage(question, index, first=20, final=5)
    end = time.perf_counter()
    print(question)
    print("  hybrid top 5:   ", [c["id"] for c in found[:5]])
    print("  two_stage top 5:", [f"{c['id']} ({c['rerank']:.1f})" for c in best])
    print(f"  hybrid search took {(middle - start) * 1000:.0f} ms, both stages together {(end - middle) * 1000:.0f} ms\n")

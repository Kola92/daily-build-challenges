"""One command: BM25 vs dense vs RRF on the 15 labelled questions.

    python eval.py               (real model if available)
    DENSE=tfidf python eval.py   (force the TF-IDF fallback)
"""
import os

from corpus import CHUNKS, QUERIES
from fusion import rrf
from metrics import recall_at_k, reciprocal_rank
from retrievers import BM25Retriever, DenseRetriever

DEPTH = 50   # how many results to take from each retriever before fusing
K_RRF = 10   # chosen by sweep.py: matches dense on recall@5 and never misses an exact code

bm25 = BM25Retriever(CHUNKS)
dense = DenseRetriever(CHUNKS, kind=os.environ.get("DENSE", "auto"))

# Each method takes a question and returns a ranked list of chunk ids.
METHODS = {
    "bm25": lambda q: bm25.search(q, DEPTH),
    "dense": lambda q: dense.search(q, DEPTH),
    "rrf": lambda q: rrf([bm25.search(q, DEPTH), dense.search(q, DEPTH)], k=K_RRF, top_n=DEPTH),
}


def run(methods):
    """Per method, per question: (recall@5, reciprocal rank, top 5)."""
    out = {}
    for name, search in methods.items():
        out[name] = {}
        for q in QUERIES:
            ranked = search(q["text"])
            out[name][q["id"]] = (recall_at_k(ranked, q["relevant"]), reciprocal_rank(ranked, q["relevant"]), ranked[:5])
    return out


def average(values):
    values = list(values)
    return sum(values) / len(values) if values else 0.0


def print_table(results):
    groups = [("overall", [q["id"] for q in QUERIES])] + [
        (t, [q["id"] for q in QUERIES if q["type"] == t]) for t in ("identifier", "paraphrase", "mixed")
    ]
    names = list(results)
    print(f"{'':<16}" + "".join(f"{n + ' R@5':>11}{n + ' MRR':>11}" for n in names))
    for label, ids in groups:
        row = f"{label + f' ({len(ids)})':<16}"
        for n in names:
            row += f"{average(results[n][i][0] for i in ids):>11.3f}{average(results[n][i][1] for i in ids):>11.3f}"
        print(row)


if __name__ == "__main__":
    print(f"Dense retriever: {dense.kind}   fusion: RRF k={K_RRF}, top {DEPTH} from each\n")
    results = run(METHODS)
    print_table(results)

    overall = {n: average(r[0] for r in results[n].values()) for n in results}
    best_single = max(("bm25", "dense"), key=lambda n: overall[n])
    ok = overall["rrf"] >= overall[best_single] - 1e-9
    print(f"\nRRF recall@5 {overall['rrf']:.3f} vs best single ({best_single}) {overall[best_single]:.3f}: "
          f"{'matches or beats it' if ok else 'LOSES'}")

    losses = [q for q in QUERIES if results["rrf"][q["id"]][0] < results[best_single][q["id"]][0]]
    if losses:
        print(f"\nQuestions where RRF's recall@5 is lower than {best_single}'s:")
        for q in losses:
            print(f"  {q['id']} {q['text']!r}  right answer {sorted(q['relevant'])}")
            for n in ("bm25", "dense", "rrf"):
                print(f"    {n:<6} top 5: {results[n][q['id']][2]}")

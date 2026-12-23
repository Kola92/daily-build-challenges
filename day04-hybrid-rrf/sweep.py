"""Stretch: try every k and dense weight, and report what wins for each kind of question.

BM25's weight stays at 1.0; the dense weight is how much more its opinion counts.
"""
import os

from corpus import CHUNKS, QUERIES
from fusion import rrf
from metrics import recall_at_k, reciprocal_rank
from retrievers import BM25Retriever, DenseRetriever

DEPTH = 50
KS = [10, 30, 60, 100]
DENSE_WEIGHTS = [0.5, 1.0, 1.5, 2.0, 3.0]   # below 1 favours BM25, above 1 favours dense

bm25 = BM25Retriever(CHUNKS)
dense = DenseRetriever(CHUNKS, kind=os.environ.get("DENSE", "auto"))
# Retrieve once per question, then re-fuse with each setting (fusion is cheap, retrieval isn't).
lists = {q["id"]: (bm25.search(q["text"], DEPTH), dense.search(q["text"], DEPTH)) for q in QUERIES}


def score(k, w, qtype=None):
    qs = [q for q in QUERIES if qtype is None or q["type"] == qtype]
    r5 = mrr = 0.0
    for q in qs:
        fused = rrf(list(lists[q["id"]]), k=k, top_n=DEPTH, weights=[1.0, w])
        r5 += recall_at_k(fused, q["relevant"])
        mrr += reciprocal_rank(fused, q["relevant"])
    return r5 / len(qs), mrr / len(qs)


def single(retriever_index, qtype=None):
    qs = [q for q in QUERIES if qtype is None or q["type"] == qtype]
    r5 = sum(recall_at_k(lists[q["id"]][retriever_index], q["relevant"]) for q in qs) / len(qs)
    mrr = sum(reciprocal_rank(lists[q["id"]][retriever_index], q["relevant"]) for q in qs) / len(qs)
    return r5, mrr


print(f"Dense retriever: {dense.kind}\n")
print(f"{'k':>4} {'w_dense':>8}   {'overall R@5/MRR':>16}   {'identifier':>12}   {'paraphrase':>12}")
rows = []
for k in KS:
    for w in DENSE_WEIGHTS:
        o, i, p = score(k, w), score(k, w, "identifier"), score(k, w, "paraphrase")
        rows.append((k, w, o, i, p))
        print(f"{k:>4} {w:>8.1f}   {o[0]:>7.3f} {o[1]:>7.3f}   {i[0]:>5.3f} {i[1]:>5.3f}   {p[0]:>5.3f} {p[1]:>5.3f}")

print("\nFor comparison, each retriever alone:")
for name, idx in (("bm25", 0), ("dense", 1)):
    o, i, p = single(idx), single(idx, "identifier"), single(idx, "paraphrase")
    print(f"  {name:<6}        {o[0]:>7.3f} {o[1]:>7.3f}   {i[0]:>5.3f} {i[1]:>5.3f}   {p[0]:>5.3f} {p[1]:>5.3f}")

# Best = highest recall@5, then highest MRR. On a tie, prefer the standard
# setting (weight 1.0, then k=60), so you only move off the default when it pays.
best = lambda col: max(rows, key=lambda r: (round(r[col][0], 9), round(r[col][1], 9), r[1] == 1.0, r[0] == 60))
for label, col in (("overall", 2), ("identifier", 3), ("paraphrase", 4)):
    k, w, *_ = best(col)
    print(f"Best for {label:<10}: k={k}, dense weight {w}  ->  R@5 {best(col)[col][0]:.3f}, MRR {best(col)[col][1]:.3f}")

"""Step 2 check: meaning search, side by side with BM25 on the 15 eval questions.

Run as:   python check2.py            (real model if available)
          DENSE=tfidf python check2.py (force the fallback, to compare)
"""
import os

from corpus import CHUNKS, QUERIES
from retrievers import BM25Retriever, DenseRetriever

results = []


def check(label, ok, detail=""):
    results.append(ok)
    print(f"{'PASS' if ok else 'FAIL'}  {label}" + (f"  ({detail})" if detail else ""))


bm25 = BM25Retriever(CHUNKS)
dense = DenseRetriever(CHUNKS, kind=os.environ.get("DENSE", "auto"))
print(f"Dense retriever is using: {dense.kind}\n")


def first_hit(ranked, relevant):
    """Rank (1 = top) of the first right chunk, or None if it isn't in the list."""
    return next((i for i, d in enumerate(ranked, start=1) if d in relevant), None)


print(f"{'query':<5} {'type':<11} {'bm25':>5} {'dense':>6}   question")
hits = {"bm25": {}, "dense": {}}
for q in QUERIES:
    b = first_hit(bm25.search(q["text"]), q["relevant"])
    d = first_hit(dense.search(q["text"]), q["relevant"])
    hits["bm25"][q["id"]], hits["dense"][q["id"]] = b, d
    show = lambda r: "-" if r is None else str(r)
    print(f"{q['id']:<5} {q['type']:<11} {show(b):>5} {show(d):>6}   {q['text']}")
print("(the number is where the first right chunk landed; - means not found at all)\n")


def top5(name, qtype):
    ids = [q["id"] for q in QUERIES if q["type"] == qtype]
    return sum(1 for i in ids if hits[name][i] is not None and hits[name][i] <= 5), len(ids)


for qtype in ("identifier", "paraphrase", "mixed"):
    (b, n), (d, _) = top5("bm25", qtype), top5("dense", qtype)
    print(f"  {qtype:<11} right chunk in top 5:  bm25 {b}/{n}   dense {d}/{n}")
print()

check("dense always returns every chunk (33), even with no shared words", len(dense.search("xyzzy plugh", 50)) == 33)
check("bm25 returns nothing for a question with no shared words", bm25.search("xyzzy plugh") == [])
check("dense gives the same order twice (deterministic)",
      dense.search(QUERIES[6]["text"]) == dense.search(QUERIES[6]["text"]))
if dense.kind == "minilm":
    got = dense.search("somewhere to save money for my daughter", 5)
    check("MiniLM finds KidsVault (c20) in its top 5, where BM25 found nothing", "c20" in got, f"top 5: {got}")

print()
print(f"{sum(results)}/{len(results)} checks passed")

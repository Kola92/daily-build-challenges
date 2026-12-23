"""Step 3 look: what RRF does to two real questions. Nothing to pass; read the lists."""
from corpus import CHUNKS, QUERIES
from fusion import rrf, rrf_scores
from retrievers import BM25Retriever, DenseRetriever

bm25 = BM25Retriever(CHUNKS)
dense = DenseRetriever(CHUNKS)
print(f"Dense retriever is using: {dense.kind}")

for qid in ("q07", "q12"):
    q = next(x for x in QUERIES if x["id"] == qid)
    b, d = bm25.search(q["text"]), dense.search(q["text"])
    scores, _ = rrf_scores([b, d])
    rank = lambda lst, doc: lst.index(doc) + 1 if doc in lst else "-"
    print(f"\n{qid}: {q['text']!r}   right answer: {sorted(q['relevant'])}")
    print("  bm25 top 5: ", b[:5])
    print("  dense top 5:", d[:5])
    print("  rrf top 5:")
    for doc in rrf([b, d], top_n=5):
        mark = "  <- right answer" if doc in q["relevant"] else ""
        print(f"    {doc}  score {scores[doc]:.4f}  (bm25 rank {rank(b, doc)}, dense rank {rank(d, doc)}){mark}")

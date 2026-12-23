# Day 04: hybrid retrieval with Reciprocal Rank Fusion

Keyword search (BM25) and meaning search (all-MiniLM-L6-v2 embeddings) over 33 help-centre chunks for a made-up bank, merged with RRF and scored on 15 labelled questions: 6 with exact codes or product names, 6 in everyday words and 3 mixed.

## Results (recall@5 / MRR@10)

| | overall | identifier | paraphrase |
|---|---|---|---|
| BM25 | 0.867 / 0.732 | 1.000 / 1.000 | 0.667 / 0.524 |
| Dense (MiniLM) | 0.967 / 0.967 | 0.917 / 1.000 | 1.000 / 1.000 |
| RRF, k=60, equal weights | 0.933 / 0.911 | 0.917 / 1.000 | 0.917 / 0.889 |
| RRF, k=10, equal weights (shipped) | 0.967 / 0.911 | 1.000 / 1.000 | 0.917 / 0.889 |

- The textbook default (k=60) lost to dense alone. With both retrievers on an equal vote, BM25's guesses on everyday questions pushed right answers down.
- k=10 makes a confident first place count for more. It matches dense on overall recall@5 and is the only setup that gets every exact-code question right.
- Weighting dense 2 to 3 times at k=10 gave first place on every everyday question but missed an exact-code one. No setting beat dense on everything (see `sweep.py`).

## Where RRF loses

q07, "my money left my account but my brother never got it": the second right chunk (c33) was only dense's 5th result and outside BM25's top 5, so BM25's high-ranked wrong guesses outscored it and pushed it out.
The question has no exact words for BM25 to match, but plain RRF still gives BM25's guesses a full vote.

## What I'd ship for a bank support bot

RRF with k=10, equal weights and the top 50 from each retriever. Customers paste error codes, transaction references and product names, and a missed exact match is the costly failure. On top of that: a cross-encoder reranker on the fused top 20 to win back the MRR that dense alone gets, and a separate relevance check for "I don't know", because an RRF score can't tell you that nothing matched.

Caveat: 15 questions is a small set. One question moves recall@5 by 0.03 to 0.07, and k was picked on the same questions it's scored on. Before trusting the setting, I'd grow the eval set from real support questions and keep half of it back for the final check.

## Notes

- The tokenizer keeps codes like `*7722#` and `E-1042` whole, strips punctuation (so "91?" matches "91") and keeps "not", because "not working" is what the customer is telling you.
- If the model can't be downloaded, `DenseRetriever` falls back to TF-IDF over character pieces and says so. `DENSE=tfidf` forces it.

## Run it

    python -m venv .venv && source .venv/Scripts/activate
    pip install -r requirements.txt
    python -m pytest -q        # 13 tests: fusion and metrics
    python eval.py             # the results table
    python sweep.py            # every k and dense weight

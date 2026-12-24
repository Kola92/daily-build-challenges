"""Stretch: score your day 4 KolaBank search with this tool.

Runs day 4's dense retriever and its hybrid (BM25 + dense, RRF k=10) on the 20
questions in golden_kolabank.jsonl, and writes two run files for compare mode.
Run it inside day 4's venv, which has rank_bm25, scikit-learn and sentence-transformers.
"""
import json
import sys
from pathlib import Path

DAY04 = Path(__file__).resolve().parent.parent / 'day04-hybrid-rrf'
sys.path.append(str(DAY04))  # appended, so this folder's own metrics.py still wins

from corpus import CHUNKS  # noqa: E402  (day 4)
from fusion import rrf  # noqa: E402
from retrievers import BM25Retriever, DenseRetriever  # noqa: E402

DEPTH = 50  # results taken from each retriever before fusing, as in day 4
K_RRF = 10  # the k your day 4 sweep picked
TOP = 10    # how many results each run file keeps


def main():
    with open('golden_kolabank.jsonl', encoding='utf-8') as f:
        golden = [json.loads(line) for line in f if line.strip()]
    bm25 = BM25Retriever(CHUNKS)
    dense = DenseRetriever(CHUNKS)
    print(f'dense retriever: {dense.kind}')

    runs = {'dense': [], 'hybrid': []}
    for row in golden:
        dense_ranked = dense.search(row['query'], DEPTH)
        hybrid_ranked = rrf([bm25.search(row['query'], DEPTH), dense_ranked], k=K_RRF, top_n=TOP)
        runs['dense'].append({'qid': row['qid'], 'ranked': dense_ranked[:TOP]})
        runs['hybrid'].append({'qid': row['qid'], 'ranked': hybrid_ranked})

    for name, rows in runs.items():
        path = Path('runs') / f'kolabank_{name}.jsonl'
        with open(path, 'w', encoding='utf-8') as f:
            f.writelines(json.dumps(r) + '\n' for r in rows)
        print(f'wrote {path} ({len(rows)} queries)')


if __name__ == '__main__':
    main()

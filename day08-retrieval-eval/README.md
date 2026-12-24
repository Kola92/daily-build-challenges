# Day 08: Offline retrieval evaluation

A small tool that scores a search system against a hand-labelled question set, and a CI gate that fails a change that makes search clearly worse. Python standard library only.

## What it measures

- **Recall@k:** of the right documents, how many made the top k.
- **MRR@k:** how high the first right document sits (1st = 1.0, 2nd = 0.5, none = 0).
- **nDCG@k:** the whole top k, with graded labels (2 = answers it, 1 = useful extra) and a discount for lower positions.

Duplicates in a ranking count once, at their first position. A question missing from a run scores 0. A question with no labelled answer is left out and listed.

## Files

| File | What it does |
|------|--------------|
| `metrics.py` | Recall@k, MRR@k, nDCG@k |
| `eval_retrieval.py` | `score` one run, `compare` two runs with a paired bootstrap 95% interval and a gate |
| `golden.jsonl`, `runs/` | 12 KolaBank questions and three test runs (baseline, candidate, broken) |
| `golden_kolabank.jsonl`, `export_runs.py` | Stretch: 20 new questions, and a script that runs day 4's search on them |
| `test_eval.py` | 10 unittest tests for the acceptance criteria |
| `check1.py` to `check3.py` | Step-by-step checks |

## Run it

```bash
python eval_retrieval.py score golden.jsonl runs/baseline.jsonl --k 5
python eval_retrieval.py compare golden.jsonl runs/baseline.jsonl runs/candidate.jsonl --k 5
python -m unittest -v
```

`compare` exits 1 when the top of the 95% interval for the change in nDCG is below `--max-drop` (default -0.02), so CI fails only when a drop is clear, not when it might be noise. Same inputs and seed always give the same interval.

## Results on the test runs (k=5)

- **Candidate:** mean nDCG +0.065, but the 95% interval is [-0.179, +0.312] and it broke 3 questions (q11 -0.670, q08 -0.330, q01 -0.307). Gate passes: not proven worse, also not proven better.
- **Broken:** mean -0.706, interval [-0.889, -0.474]. Gate fails, exit 1.

## Stretch: day 4 dense vs hybrid on 20 new questions

20 questions written the way customers type ("money don comot for my account but my sister never see am", "how much do you charge to send 20000"), labelled by hand against the day 4 KolaBank corpus. Dense is MiniLM. Hybrid is BM25 + MiniLM fused with RRF k=10, the setting day 4's sweep picked.

| | Recall@5 | MRR@5 | nDCG@5 |
|---|---|---|---|
| Dense | 0.950 | 0.975 | 0.952 |
| Hybrid | 0.950 | 0.933 | 0.913 |

Mean change in nDCG@5: **-0.039**, 95% interval [-0.103, +0.007]. Hybrid fixed 1 question and made 4 worse:

- **Fixed:** k04 "error 57 when I try to send 100k" (+0.147). BM25 matches the exact code 57.
- **Worse:** k19 "how much do you charge to send 20000" (-0.500). The help page says "fee", not "charge", so BM25 finds the wrong pages and pushes the right one from 1st to 3rd.
- **Worse:** k18 SMS link (-0.190), k06 tier upgrade (-0.140), k01 Pidgin (-0.100). BM25's word matches outvote dense's better order.

**Decision: keep dense as the default.** The gate passed, but that only means the drop isn't proven. The best guess is that hybrid is a little worse on everyday questions and better only on codes.

## What I learned

- Day 4's sweep picked k=10 on 15 questions, 6 of them codes. On 20 fresh everyday questions the setting didn't hold. Tuning on a small set fits that set.
- A passing gate is a floor, not a reason to ship. Read the interval and the questions that flipped.
- Labels here are chunk IDs. That's fine while the corpus is fixed. Re-chunking would break them, so real labels should point at documents.

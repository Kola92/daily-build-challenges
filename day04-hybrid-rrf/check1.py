"""Step 1 check: the tokenizer keeps codes whole, and BM25 finds exact codes but misses paraphrases."""
from corpus import CHUNKS, QUERIES
from retrievers import BM25Retriever, naive_tokenize, tokenize

results = []


def check(label, ok, detail=""):
    results.append(ok)
    print(f"{'PASS' if ok else 'FAIL'}  {label}" + (f"  ({detail})" if detail else ""))


sample = "Code 91? Dial *7722# or see E-1042."
print(f"Tokenizer on: {sample!r}")
print("  naive:", naive_tokenize(sample))
print("  ours: ", tokenize(sample))
print()

toks = tokenize(sample)
check("USSD code kept whole", "*7722#" in toks)
check("error code kept whole, and its number on its own", "e-1042" in toks and "1042" in toks)
check("'91?' becomes '91', so it can match the chunk", "91" in toks and "91?" not in toks)
check("stopwords dropped", "or" not in toks)
check("'not' kept, because 'not working' means something", "not" in tokenize("*7722# not working"))

print()
ours = BM25Retriever(CHUNKS)
naive = BM25Retriever(CHUNKS, tokenizer=naive_tokenize)
for q, want in [("what is code 91?", "c02"), ("error E-1042?", "c15"), ("*7722# not working", "c14")]:
    o, n = ours.search(q, 3), naive.search(q, 3)
    print(f"  {q!r}  ours: {o}  naive: {n}")
    check(f"ours puts {want} first", o[:1] == [want])

check("naive tokenizer gets 'what is code 91?' wrong (its token is '91?')",
      naive.search("what is code 91?", 1) != ["c02"], "naive first: " + str(naive.search("what is code 91?", 1)))

print()
q12 = next(q for q in QUERIES if q["id"] == "q12")
got = ours.search(q12["text"], 5)
print(f"  {q12['text']!r}  ours top 5: {got}")
check("BM25 misses KidsVault (c20) for an everyday question: no shared words", "c20" not in got)

print()
print(f"{sum(results)}/{len(results)} checks passed")

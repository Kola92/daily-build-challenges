"""Retrievers over the same chunks. Each search() returns chunk ids, best first."""
import re

from rank_bm25 import BM25Okapi

# Words so common they carry no meaning for search. Without this, "my" and "the"
# dominate BM25 scores for everyday questions. "not" and "no" stay in on purpose:
# "not working" and "not responding" are what the customer is telling you.
STOPWORDS = {
    "a", "an", "the", "and", "or", "but", "to", "of", "in", "on", "for", "at", "by", "with",
    "is", "are", "was", "be", "it", "its", "this", "that", "do", "does", "did", "what", "how",
    "why", "where", "when", "i", "me", "my", "you", "your", "can", "has", "have",
    "now", "so", "if", "from", "after", "before", "then", "him", "her", "he", "she", "someone",
}

# One pattern, tried left to right at each position:
#   \*[0-9*]+#            a USSD code such as *7722# or *7722*0#
#   [a-z0-9]+(?:-[a-z0-9]+)+   a hyphenated code such as e-1042 or nip-0001234
#   [a-z0-9]+             an ordinary word or number such as 91
TOKEN_RE = re.compile(r"\*[0-9*]+#|[a-z0-9]+(?:-[a-z0-9]+)+|[a-z0-9]+")


def naive_tokenize(text):
    """What most tutorials do. Shown in check1.py so you can see why it fails."""
    return text.lower().split()


def tokenize(text):
    tokens = []
    for tok in TOKEN_RE.findall(text.lower()):
        if tok in STOPWORDS:
            continue
        tokens.append(tok)
        # Keep the parts of a code too, so "1042" or "7722" alone still matches.
        if "-" in tok or tok.startswith("*"):
            tokens.extend(p for p in re.split(r"[-*#]", tok) if p)
    return tokens


class BM25Retriever:
    name = "bm25"

    def __init__(self, chunks, tokenizer=tokenize):
        self.ids = [c["id"] for c in chunks]
        self.tokenizer = tokenizer
        self.bm25 = BM25Okapi([tokenizer(c["text"]) for c in chunks])

    def search(self, query, n=50):
        scores = self.bm25.get_scores(self.tokenizer(query))
        ranked = sorted(range(len(self.ids)), key=lambda i: scores[i], reverse=True)
        # A chunk that shares no word with the query scores 0: leave it out.
        return [self.ids[i] for i in ranked if scores[i] > 0][:n]


class DenseRetriever:
    """Meaning search. Turns each chunk and the question into a vector of numbers
    (an embedding) and ranks chunks by how close their vector is to the question's.

    kind="auto" tries the real embedding model first (all-MiniLM-L6-v2). If the
    package isn't installed or the model can't be downloaded, it falls back to
    TF-IDF over character pieces, which the drop allows on a locked-down network.
    kind="tfidf" forces the fallback, so you can compare the two.
    """

    name = "dense"

    def __init__(self, chunks, kind="auto"):
        self.ids = [c["id"] for c in chunks]
        texts = [c["text"] for c in chunks]
        self.kind = None

        if kind == "auto":
            try:
                from sentence_transformers import SentenceTransformer

                self.model = SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2")
                # normalize_embeddings=True makes every vector length 1, so a dot
                # product below is the cosine similarity.
                self.matrix = self.model.encode(texts, normalize_embeddings=True)
                self.kind = "minilm"
            except Exception as e:  # not installed, or no network to download the model
                print(f"[dense] MiniLM not available, using TF-IDF instead ({type(e).__name__}: {str(e)[:120]})")

        if self.kind is None:
            from sklearn.feature_extraction.text import TfidfVectorizer

            # Character pieces of 3 to 5 letters inside each word, so "save" and
            # "savings" share pieces ("sav", "save") even though they're different words.
            self.vectorizer = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), sublinear_tf=True)
            self.matrix = self.vectorizer.fit_transform(texts)
            self.kind = "tfidf"

    def scores(self, query):
        if self.kind == "minilm":
            q = self.model.encode([query], normalize_embeddings=True)[0]
            return self.matrix @ q
        from sklearn.metrics.pairwise import cosine_similarity

        return cosine_similarity(self.vectorizer.transform([query]), self.matrix)[0]

    def search(self, query, n=50):
        s = self.scores(query)
        ranked = sorted(range(len(self.ids)), key=lambda i: s[i], reverse=True)
        # No "score > 0" filter here: every chunk gets some similarity, so meaning
        # search always returns a full ranking, even for a nonsense question.
        return [self.ids[i] for i in ranked[:n]]

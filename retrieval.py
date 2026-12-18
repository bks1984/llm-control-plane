"""Hybrid retrieval: BM25 and character n-gram TF-IDF, joined by reciprocal rank fusion.

Access is filtered BEFORE ranking, so a caller's results never depend on documents
that the caller may not read.
"""
import math
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

import yaml
from sklearn.feature_extraction.text import TfidfVectorizer

STOP = set("a an the is are was be to of in on for and or when what how who which does do did can i my "
           "it if by with at from must many much long need needs needed have has that this before after".split())


def tokens(text: str) -> list[str]:
    words = re.findall(r"[a-z0-9]+", text.lower())
    return [re.sub(r"(ing|ed|es|s)$", "", w) if len(w) > 4 else w for w in words if w not in STOP]


@dataclass(frozen=True)
class Chunk:
    id: str
    title: str
    text: str
    roles: frozenset


def load_chunks(folder: Path) -> list[Chunk]:
    chunks = []
    for path in sorted(Path(folder).glob("*.md")):
        _, meta, body = path.read_text(encoding="utf-8").split("---", 2)
        meta = yaml.safe_load(meta)
        for part in re.split(r"^## ", body, flags=re.M)[1:]:
            heading, text = part.split("\n", 1)
            slug = heading.strip().lower().replace(" ", "-")
            chunks.append(Chunk(f"{path.stem}#{slug}", f"{meta['title']} - {heading.strip()}",
                                " ".join(text.split()), frozenset(meta["roles"])))
    return chunks


class Retriever:
    def __init__(self, chunks: list[Chunk]):
        self.chunks = chunks

    def search(self, query: str, roles: set[str], k: int) -> list[Chunk]:
        pool = [c for c in self.chunks if c.roles & roles]
        if not pool:
            return []
        docs = [f"{c.title} {c.text}" for c in pool]
        bm25 = self._bm25(query, docs)
        vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), sublinear_tf=True)
        dense = (vec.fit_transform(docs) @ vec.transform([query]).T).toarray().ravel()
        fused = Counter()
        for scores in (bm25, dense):
            for rank, i in enumerate(sorted(range(len(pool)), key=lambda i: -scores[i])):
                fused[i] += 1 / (60 + rank)
        return [pool[i] for i, _ in fused.most_common(k)]

    @staticmethod
    def _bm25(query, docs, k1=1.5, b=0.75):
        toks = [tokens(d) for d in docs]
        avg = sum(map(len, toks)) / len(toks)
        df = Counter(t for d in toks for t in set(d))
        out = []
        for d in toks:
            tf, score = Counter(d), 0.0
            for t in set(tokens(query)):
                if tf[t]:
                    idf = math.log(1 + (len(docs) - df[t] + 0.5) / (df[t] + 0.5))
                    score += idf * tf[t] * (k1 + 1) / (tf[t] + k1 * (1 - b + b * len(d) / avg))
            out.append(score)
        return out


def coverage(query: str, chunk: Chunk) -> float:
    """Share of the query's content words that appear in the chunk."""
    q = set(tokens(query))
    return len(q & set(tokens(f"{chunk.title} {chunk.text}"))) / len(q) if q else 0.0

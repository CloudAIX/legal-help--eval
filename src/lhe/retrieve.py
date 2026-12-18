"""BM25 keyword retrieval, written out in full so the scoring is easy to inspect.

A production system would add vector search and a reranker (hybrid
retrieval). BM25 alone is a deliberate, explainable baseline: when an answer
is wrong you can see exactly which words pulled which chunk.
"""
from __future__ import annotations

import math
import re
from collections import Counter

from .kb import Chunk

STOP = set("""a an and are as at be but by can do does for from has have how i if in
into is it its me my of on or our so that the their them then there these they
this to us was we what when where which who will with you your am im i'm get""".split())

# Words people use vs words the pages use.
SYNONYMS = {
    "ivo": "intervention order",
    "avo": "intervention order",
    "fvio": "family violence intervention order",
    "toll": "toll tolls",
    "infringement": "infringement fine",
    "ticket": "fine infringement",
    "cops": "police",
    "ex": "former partner family violence",
    "breached": "breach breaching",
    "partner": "partner family violence",
    "court": "court hearing",
    "lawyer": "lawyer legal advice",
    "free": "free eligible",
}


def tokens(text: str) -> list[str]:
    words = re.findall(r"[a-z0-9]+", text.lower())
    out: list[str] = []
    for w in words:
        if w in STOP:
            continue
        out.append(stem(w))
    return out


def stem(w: str) -> str:
    """Very light suffix stripping so 'breached', 'breaching', 'breach' match."""
    for suf in ("ing", "ed", "es", "s"):
        if len(w) > len(suf) + 3 and w.endswith(suf):
            return w[: -len(suf)]
    return w


def expand(query: str) -> str:
    extra = [SYNONYMS[w] for w in re.findall(r"[a-z]+", query.lower()) if w in SYNONYMS]
    return query + " " + " ".join(extra)


class BM25:
    def __init__(self, chunks: list[Chunk], k1: float = 1.4, b: float = 0.75):
        self.chunks = chunks
        self.k1, self.b = k1, b
        # Title and heading count twice: they say what the section is about.
        self.docs = [tokens(f"{c.page_title} {c.heading} {c.page_title} {c.heading} {c.text}")
                     for c in chunks]
        self.tf = [Counter(d) for d in self.docs]
        self.avgdl = sum(map(len, self.docs)) / max(len(self.docs), 1)
        df = Counter(t for d in self.docs for t in set(d))
        n = len(self.docs)
        self.idf = {t: math.log(1 + (n - f + 0.5) / (f + 0.5)) for t, f in df.items()}

    def search(self, query: str, k: int = 4) -> list[tuple[Chunk, float]]:
        q = tokens(expand(query))
        scores = []
        for i, tf in enumerate(self.tf):
            dl = len(self.docs[i])
            s = 0.0
            for t in q:
                if t in tf:
                    f = tf[t]
                    s += self.idf[t] * f * (self.k1 + 1) / (
                        f + self.k1 * (1 - self.b + self.b * dl / self.avgdl))
            scores.append(s)
        ranked = sorted(range(len(scores)), key=lambda i: -scores[i])[:k]
        return [(self.chunks[i], scores[i]) for i in ranked if scores[i] > 0]

"""Task fingerprints and similarity, used to reject near-duplicate tasks.

Similarity = 0.5 * TF-IDF cosine of the task text
           + 0.3 * Jaccard overlap of the functions and classes the patch changes
           + 0.2 * (1 if both tasks use the same behaviour axis else 0)
"""

from __future__ import annotations

import math
import re
from collections import Counter

STOP = set("""a an and are as at be been but by can do does each for from has have if in into is it its
its may must no not of on or other same should so such than that the their then there these this those to
under use used uses using value values was were when where which while will with without would new""".split())


def tokens(text: str) -> list[str]:
    text = re.sub(r"([a-z])([A-Z])", r"\1 \2", text)
    words = re.findall(r"[a-zA-Z][a-zA-Z0-9]+", text.replace("_", " ").lower())
    return [w for w in words if w not in STOP and len(w) > 2]


def fingerprint(cand, symbols: list[str]) -> dict:
    spec = cand.spec or {}
    parts = [spec.get("title", cand.proposal.get("title", "")), spec.get("summary", cand.proposal.get("summary", ""))]
    parts += [r["text"] if isinstance(r, dict) else str(r) for r in spec.get("requirements") or cand.proposal.get("requirements", [])]
    return {"id": cand.slug, "axis": cand.axis, "area": cand.area, "symbols": sorted(set(symbols)),
            "text": " ".join(str(p) for p in parts)}


def _idf(docs: list[list[str]]) -> dict[str, float]:
    df = Counter(w for doc in docs for w in set(doc))
    n = len(docs)
    return {w: math.log((1 + n) / (1 + c)) + 1.0 for w, c in df.items()}


def _vector(doc: list[str], idf: dict[str, float]) -> dict[str, float]:
    counts = Counter(doc)
    return {w: c * idf.get(w, 1.0) for w, c in counts.items()}


def cosine(a: dict[str, float], b: dict[str, float]) -> float:
    dot = sum(v * b.get(k, 0.0) for k, v in a.items())
    na = math.sqrt(sum(v * v for v in a.values()))
    nb = math.sqrt(sum(v * v for v in b.values()))
    return dot / (na * nb) if na and nb else 0.0


def jaccard(a, b) -> float:
    a, b = set(a), set(b)
    return len(a & b) / len(a | b) if a | b else 0.0


def matrix(prints: list[dict]) -> list[list[float]]:
    docs = [tokens(p["text"]) for p in prints]
    idf = _idf(docs)
    vecs = [_vector(d, idf) for d in docs]
    out = []
    for i, p in enumerate(prints):
        row = []
        for j, q in enumerate(prints):
            if i == j:
                row.append(1.0)
                continue
            score = 0.5 * cosine(vecs[i], vecs[j]) + 0.3 * jaccard(p["symbols"], q["symbols"]) \
                + 0.2 * (1.0 if p["axis"] == q["axis"] else 0.0)
            row.append(round(score, 3))
        out.append(row)
    return out


def most_similar(candidate: dict, accepted: list[dict]) -> tuple[str | None, float]:
    if not accepted:
        return None, 0.0
    scores = matrix(accepted + [candidate])[-1][:-1]
    best = max(range(len(scores)), key=lambda i: scores[i])
    return accepted[best]["id"], scores[best]

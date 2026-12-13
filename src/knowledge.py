"""Small BM25 search over markdown sections: no embedding model or vector database needed."""

import math
import re
from collections import Counter
from functools import lru_cache
from pathlib import Path

from src.config import PROJECT_ROOT

KNOWLEDGE_DIR = PROJECT_ROOT / "knowledge"
_STOPWORDS = {"the", "and", "for", "are", "what", "our", "how", "with", "can", "does", "is", "of", "to", "a"}


def tokenize(text: str) -> list[str]:
    words = re.findall(r"[a-z0-9]+", text.lower())
    # trimming a plural "s" lets "refunds" match "refund"
    return [w[:-1] if len(w) > 3 and w.endswith("s") else w for w in words if w not in _STOPWORDS]


@lru_cache
def load_chunks(directory: Path = KNOWLEDGE_DIR) -> tuple[tuple[str, str, Counter], ...]:
    """Split every document at its '##' headings. Cached: restart after editing documents."""
    chunks = []
    for path in sorted([*directory.glob("*.md"), *directory.glob("*.txt")]):
        text = path.read_text(encoding="utf-8", errors="replace")
        title = text.strip().split("\n", 1)[0].lstrip("# ").strip()
        for section in re.split(r"(?m)^(?=##\s)", text):
            if section.strip():
                chunks.append((path.name, section.strip(), Counter(tokenize(f"{title} {section}"))))
    return tuple(chunks)


def search(query: str, top_k: int = 4) -> list[tuple[str, str]]:
    chunks = load_chunks()
    if not chunks:
        return []
    average = sum(sum(c[2].values()) for c in chunks) / len(chunks)
    scores = [0.0] * len(chunks)
    for term in set(tokenize(query)):
        containing = sum(1 for c in chunks if term in c[2])
        if not containing:
            continue
        idf = math.log(1 + (len(chunks) - containing + 0.5) / (containing + 0.5))
        for i, (_, _, counts) in enumerate(chunks):
            tf = counts[term]
            length = sum(counts.values())
            scores[i] += idf * tf * 2.5 / (tf + 1.5 * (0.25 + 0.75 * length / average))
    ranked = sorted(range(len(chunks)), key=lambda i: scores[i], reverse=True)
    return [(chunks[i][0], chunks[i][1]) for i in ranked[:top_k] if scores[i] > 0]

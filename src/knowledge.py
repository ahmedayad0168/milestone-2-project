"""BM25-style search across active Markdown/text policy sections."""

import math
import re
from collections import Counter
from functools import lru_cache
from pathlib import Path

from src.config import PROJECT_ROOT

KNOWLEDGE_DIR = PROJECT_ROOT / "knowledge"
_STOPWORDS = {
    "the", "and", "for", "are", "what", "our", "how", "with", "can", "does", "is",
    "of", "to", "a", "an", "in", "on", "at", "by", "as", "be", "it", "this", "that",
}


def tokenize(text: str) -> list[str]:
    words = re.findall(r"[a-z0-9]+", text.lower())
    return [word[:-1] if len(word) > 3 and word.endswith("s") else word for word in words if word not in _STOPWORDS]


@lru_cache(maxsize=1)
def load_chunks(directory: Path = KNOWLEDGE_DIR) -> tuple[tuple[str, str, Counter], ...]:
    """Split active knowledge files by level-2 headings. Clear cache after updating files."""
    chunks = []
    for path in sorted([*directory.glob("*.md"), *directory.glob("*.txt")]):
        text = path.read_text(encoding="utf-8", errors="replace")
        title = text.strip().split("\n", 1)[0].lstrip("# ").strip()
        for section in re.split(r"(?m)^(?=##\s)", text):
            section = section.strip()
            if section:
                counts = Counter(tokenize(f"{title} {section}"))
                if counts:
                    chunks.append((path.name, section, counts))
    return tuple(chunks)


def search(query: str, top_k: int = 4) -> list[tuple[str, str]]:
    """Return relevant policy chunks; ties are stable by source filename/section order."""
    if not isinstance(query, str) or not query.strip():
        return []
    if isinstance(top_k, bool) or top_k < 1:
        return []
    chunks = load_chunks()
    if not chunks:
        return []
    terms = set(tokenize(query))
    if not terms:
        return []

    lengths = [sum(chunk[2].values()) for chunk in chunks]
    average = sum(lengths) / len(lengths) or 1.0
    scores = [0.0] * len(chunks)
    for term in terms:
        containing = sum(1 for chunk in chunks if term in chunk[2])
        if not containing:
            continue
        inverse_document_frequency = math.log(1 + (len(chunks) - containing + 0.5) / (containing + 0.5))
        for index, (_, _, counts) in enumerate(chunks):
            frequency = counts[term]
            if frequency:
                denominator = frequency + 1.5 * (0.25 + 0.75 * lengths[index] / average)
                scores[index] += inverse_document_frequency * frequency * 2.5 / denominator

    ranked = sorted(range(len(chunks)), key=lambda index: scores[index], reverse=True)
    return [(chunks[index][0], chunks[index][1]) for index in ranked[:top_k] if scores[index] > 0]

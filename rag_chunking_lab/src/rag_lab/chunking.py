"""Contiguous, zero-overlap splitters with identical maximum character budgets."""

import math
import re
from .models import Chunk, Config, Document, Embedder


def cosine(a: list[float], b: list[float]) -> float:
    if len(a) != len(b) or not a or not all(math.isfinite(v) for v in a + b):
        raise ValueError("Embedding vectors must have matching finite dimensions")
    norm = math.sqrt(sum(x*x for x in a) * sum(x*x for x in b))
    return sum(x*y for x, y in zip(a, b)) / norm if norm else 0.0


def _recursive(text: str, start: int, end: int, limit: int, reason="document end"):
    """Try paragraphs, lines, sentences, words, then characters, recursively."""
    if end - start <= limit:
        return [(start, end, reason)]
    for pattern in (r"\n\s*\n", r"\n", r"(?<=[.!?])\s+", r"\s+"):
        cuts = [start + m.end() for m in re.finditer(pattern, text[start:end])
                if start + m.end() < end]
        if cuts:
            ranges, cursor = [], start
            for stop in cuts + [end]:
                if stop > cursor:
                    ranges.append((cursor, stop))
                    cursor = stop
            grouped, left, right = [], start, start
            for a, b in ranges:
                if b - left > limit:
                    if right > left:
                        grouped.append((left, right, "recursive separator"))
                    if b - a > limit:
                        grouped.extend(_recursive(text, a, b, limit, "size cap"))
                        left = right = b
                    else:
                        left, right = a, b
                else:
                    right = b
            if right > left:
                grouped.append((left, right, reason))
            return grouped
    return [(a, min(a + limit, end), "size cap") for a in range(start, end, limit)]


def chunk_document(doc: Document, method: str, cfg: Config, embedder: Embedder) -> list[Chunk]:
    if not doc.text:
        return []
    size = len(doc.text)
    if method == "fixed":
        spans = [(i, min(i + cfg.max_chars, size), "fixed size")
                 for i in range(0, size, cfg.max_chars)]
    elif method == "recursive":
        spans = _recursive(doc.text, 0, size, cfg.max_chars)
    elif method == "semantic":
        # Sentence spans include following whitespace, preserving exact text.
        ends = [m.end() for m in re.finditer(r"(?<=[.!?])\s+|\n\s*\n", doc.text)]
        units, start = [], 0
        for end in sorted(set(ends + [size])):
            if end > start:
                units.extend((a, b) for a, b, _ in _recursive(doc.text, start, end, cfg.max_chars))
                start = end
        vectors = embedder.embed([doc.text[a:b] for a, b in units])
        if len(vectors) != len(units):
            raise ValueError("Embedder returned the wrong number of vectors")
        spans, start = [], 0
        for i in range(1, len(units)):
            boundary, next_end = units[i]
            too_big = next_end - start > cfg.max_chars
            topic_change = (boundary - start >= cfg.min_chars and
                            cosine(vectors[i-1], vectors[i]) < cfg.threshold)
            if too_big or topic_change:
                spans.append((start, boundary, "size cap" if too_big else "semantic change"))
                start = boundary
        spans.append((start, size, "document end"))
    else:
        raise ValueError(f"Unknown chunker: {method}")
    return [Chunk(doc.name, a, b, doc.text[a:b], reason,
                  tuple(page for page, left, right in doc.pages if left < b and right > a))
            for a, b, reason in spans]

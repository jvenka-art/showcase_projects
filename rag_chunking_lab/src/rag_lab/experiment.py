"""Measured retrieval comparison, independent of Streamlit and LangGraph."""

from dataclasses import asdict
import hashlib
from time import perf_counter
from .chunking import chunk_document, cosine
from .models import Config, Document, Embedder, Question

METHODS = ("fixed", "recursive", "semantic")


def retrieve(question, chunks, vectors, embedder, cfg):
    query = embedder.embed([question])[0]
    ranked = sorted(zip(chunks, vectors), key=lambda pair: cosine(query, pair[1]), reverse=True)
    hits, remaining = [], cfg.context_chars
    for chunk, vector in ranked[:cfg.top_k]:
        if remaining <= 0:
            break
        # Evaluate the exact truncated context that the answer model receives.
        text = chunk.text[:remaining]
        hits.append({"document": chunk.document, "start": chunk.start,
                     "end": chunk.start + len(text), "text": text,
                     "pages": list(chunk.pages), "score": cosine(query, vector)})
        remaining -= len(text)
    return hits


def _evidence_intervals(document, quote):
    start, found = 0, []
    while (pos := document.text.find(quote, start)) >= 0:
        found.append((pos, pos + len(quote)))
        start = pos + 1
    return found


def _covered(interval, hits, name):
    cursor, end = interval
    for hit in sorted((h for h in hits if h["document"] == name), key=lambda h: h["start"]):
        if hit["start"] > cursor:
            break
        cursor = max(cursor, hit["end"])
        if cursor >= end:
            return True
    return False


def benchmark(documents: list[Document], questions: list[Question], cfg: Config, embedder: Embedder):
    if not documents or any(not d.text.strip() for d in documents):
        raise ValueError("Supply nonempty extracted documents")
    if len({d.name for d in documents}) != len(documents):
        raise ValueError("Document names must be unique")
    by_name = {d.name: d for d in documents}
    for q in questions:
        if q.document not in by_name or not q.evidence or any(
            not quote or not _evidence_intervals(by_name[q.document], quote) for quote in q.evidence
        ):
            raise ValueError(f"Ground truth does not match extracted text for: {q.text}")
    # Warm query embeddings equally; exclude them from per-method indexing counts.
    embedder.embed([q.text for q in questions])
    results = {}
    for method in METHODS:
        started = perf_counter()
        before_chars = getattr(embedder, "characters", 0)
        before_requests = getattr(embedder, "requests", 0)
        chunks = [c for d in documents for c in chunk_document(d, method, cfg, embedder)]
        vectors = embedder.embed([c.text for c in chunks])
        if len(vectors) != len(chunks):
            raise ValueError("Embedding count does not match chunk count")
        indexing_seconds = perf_counter() - started
        rows = []
        for q in questions:
            hits = retrieve(q.text, chunks, vectors, embedder, cfg)
            coverage = [any(_covered(interval, hits, q.document)
                            for interval in _evidence_intervals(by_name[q.document], quote))
                        for quote in q.evidence]
            reciprocal_rank = 0.0
            for rank, hit in enumerate(hits, 1):
                if any(any(_covered(interval, [hit], q.document)
                           for interval in _evidence_intervals(by_name[q.document], quote))
                       for quote in q.evidence):
                    reciprocal_rank = 1 / rank
                    break
            rows.append({"question": q.text, "evidence_recall": sum(coverage) / len(coverage),
                         "all_evidence": all(coverage), "reciprocal_rank": reciprocal_rank,
                         "context_chars": sum(len(h["text"]) for h in hits), "hits": hits})
        results[method] = {"chunks": [asdict(c) for c in chunks], "vectors": vectors,
                           "indexing_seconds": indexing_seconds,
                           "new_embedding_characters": getattr(embedder, "characters", 0) - before_chars,
                           "new_embedding_requests": getattr(embedder, "requests", 0) - before_requests,
                           "questions": rows}
    return {"provider": embedder.identity, "config": asdict(cfg), "methods": results,
            "documents": [{"name": d.name, "characters": len(d.text),
                           "text_sha256": hashlib.sha256(d.text.encode()).hexdigest()}
                          for d in documents],
            "notes": ["Zero overlap; same character cap, top-k and context character budget.",
                      "Characters are not tokens. No currency cost estimate is inferred.",
                      "Session cache is shared: later methods can reuse embeddings. Timings are warm-cache dependent.",
                      "Evidence recall checks exact annotated spans, not answer correctness."]}


def public_report(report):
    """Vectors are internal; export the settings, source chunks and measurements."""
    return {**report, "methods": {name: {k: v for k, v in data.items() if k != "vectors"}
                                      for name, data in report["methods"].items()}}

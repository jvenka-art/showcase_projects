"""Meaningful invariants and retrieval checks, requiring no paid API calls."""

import json
import random
import unittest
from pathlib import Path
from rag_lab.chunking import chunk_document
from rag_lab.experiment import benchmark, retrieve
from rag_lab.models import Chunk, Config, Document, Question
from rag_lab.providers import Embeddings

ROOT = Path(__file__).resolve().parents[1]


class ChunkingTests(unittest.TestCase):
    def test_exact_reconstruction_and_bounds(self):
        random.seed(12)
        cases = ["", "a"*1400, "Hello.\n", "Alpha. Beta!\n\nGamma? "*70,
                 "தமிழ் text.\nEmoji 🐍 sentence. "*50]
        cases += ["".join(random.choices("abc .!?\n", k=n)) for n in (1, 50, 333, 1200)]
        for text in cases:
            for method in ("fixed", "recursive", "semantic"):
                with self.subTest(length=len(text), method=method):
                    cfg = Config(max_chars=80, min_chars=20)
                    chunks = chunk_document(Document("d", text), method, cfg, Embeddings())
                    self.assertEqual("".join(c.text for c in chunks), text)
                    cursor = 0
                    for c in chunks:
                        self.assertEqual(c.start, cursor)
                        self.assertEqual(c.text, text[c.start:c.end])
                        self.assertLessEqual(len(c.text), 80)
                        self.assertGreater(c.end, c.start)
                        cursor = c.end

    def test_page_provenance(self):
        chunks = chunk_document(Document("d", "alpha beta", ((1, 0, 6), (2, 6, 10))),
                                "fixed", Config(max_chars=20, min_chars=1), Embeddings())
        self.assertEqual(chunks[0].pages, (1, 2))

    def test_semantic_boundary_uses_supplied_vectors(self):
        class Controlled:
            def embed(self, texts):
                return [[1, 0], [1, 0], [0, 1], [0, 1]][:len(texts)]
        text = "Cats sleep. Cats purr. Rockets fly. Rockets launch."
        chunks = chunk_document(Document("d", text), "semantic",
                                Config(max_chars=100, min_chars=1, threshold=.5), Controlled())
        self.assertEqual(len(chunks), 2)
        self.assertEqual(chunks[0].reason, "semantic change")

    def test_context_truncation_affects_evidence_score(self):
        report = benchmark([Document("d", "Alpha hidden evidence.")],
                           [Question("Alpha", "d", ("hidden evidence",))],
                           Config(max_chars=100, min_chars=1, context_chars=5), Embeddings())
        for method in report["methods"].values():
            self.assertEqual(method["questions"][0]["evidence_recall"], 0)

    def test_evidence_can_cross_contiguous_chunks(self):
        report = benchmark([Document("d", "abcdefghijkl")],
                           [Question("abc", "d", ("defghi",))],
                           Config(max_chars=6, min_chars=1, top_k=2, context_chars=12), Embeddings())
        self.assertEqual(report["methods"]["fixed"]["questions"][0]["evidence_recall"], 1)

    def test_invalid_ground_truth_rejected(self):
        with self.assertRaises(ValueError):
            benchmark([Document("d", "Alpha")], [Question("q", "d", ("missing",))], Config(), Embeddings())

    def test_failed_config_and_duplicate_names(self):
        with self.assertRaises(ValueError):
            Config(max_chars=5, min_chars=10)
        with self.assertRaises(ValueError):
            benchmark([Document("d", "a"), Document("d", "b")], [], Config(), Embeddings())

    def test_real_pdf_fixtures_and_graph(self):
        from rag_lab.documents import read_pdf
        from rag_lab.workflow import build_workflow
        docs = [read_pdf(p.name, p.read_bytes()) for p in sorted((ROOT / "data").glob("*_policy.pdf"))]
        self.assertEqual(len(docs), 2)
        questions = [Question(q["text"], q["document"], tuple(q["evidence"]))
                     for q in json.loads((ROOT / "data/questions.json").read_text())]
        result = build_workflow().invoke({"documents": docs, "questions": questions,
                                           "config": Config(), "embedder": Embeddings()})
        self.assertEqual(len(result["trace"]), 3)
        for method in result["report"]["methods"].values():
            self.assertEqual(len(method["questions"]), 5)
            for q in method["questions"]:
                self.assertLessEqual(q["context_chars"], 1950)


if __name__ == "__main__":
    unittest.main()

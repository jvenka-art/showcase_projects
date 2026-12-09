"""Reproduce a fixture comparison without the UI; hosted mode uses API quota."""

import argparse
import json
from pathlib import Path
from rag_lab import Config, Question
from rag_lab.documents import read_pdf
from rag_lab.experiment import public_report
from rag_lab.providers import Embeddings
from rag_lab.workflow import build_workflow


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--provider", choices=["offline", "gemini", "openai"], default="offline")
    parser.add_argument("--model", default="")
    parser.add_argument("--max-chars", type=int, default=650)
    parser.add_argument("--threshold", type=float, default=.65)
    parser.add_argument("--top-k", type=int, default=3)
    parser.add_argument("--challenge", action="store_true")
    args = parser.parse_args()
    root = Path(__file__).parent
    data = root / "data"
    paths = [data / "boundary_challenge.pdf"] if args.challenge else sorted(data.glob("*_policy.pdf"))
    docs = [read_pdf(p.name, p.read_bytes()) for p in paths]
    questions = [Question(q["text"], q["document"], tuple(q["evidence"]))
                 for q in json.loads((data / ("challenge_questions.json" if args.challenge else "questions.json")).read_text(encoding="utf-8"))]
    cfg = Config(max_chars=args.max_chars, min_chars=min(100, args.max_chars), threshold=args.threshold,
                 top_k=args.top_k)
    result = build_workflow().invoke({"documents": docs, "questions": questions, "config": cfg,
                                      "embedder": Embeddings(args.provider, args.model)})
    report = public_report(result["report"])
    output = root / "outputs"
    output.mkdir(exist_ok=True)
    path = output / f"{args.provider}-{'challenge' if args.challenge else 'policies'}-{args.max_chars}-{args.threshold}-k{args.top_k}.json"
    path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    for method, values in report["methods"].items():
        qs = values["questions"]
        recall = sum(q["evidence_recall"] for q in qs) / len(qs)
        print(f"{method}: {len(values['chunks'])} chunks; evidence recall {recall:.2%}")
    print(f"Report: {path}")


if __name__ == "__main__":
    main()

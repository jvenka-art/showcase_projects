# RAG Chunking Lab

A standalone Python/Streamlit project for demonstrating architecture changes in a PDF RAG pipeline. It is independent of SQLEmbedder and does not enable that app's deferred AI integration.

## Run on Windows

From the parent ChatGPT folder (Python 3.11 or newer):

```powershell
python -m venv showcase_projects/.venv
.\showcase_projects\.venv\Scripts\python.exe -m pip install -e ./showcase_projects/rag_chunking_lab
.\showcase_projects\.venv\Scripts\python.exe -m streamlit run showcase_projects/rag_chunking_lab/app.py --server.address 127.0.0.1
```

No activation script or execution-policy change is needed. Dependencies are isolated from SQLEmbedder. `pyproject.toml` contains compatibility ranges; `requirements-tested.txt`, when present, records the successfully tested environment. Python 3.11–3.13 is a conservative deployment choice; the local verification environment is recorded separately.

Use the bundled PDFs immediately. `offline` uses deterministic hashed word counts and does not make API calls. It verifies mechanics, not semantic superiority. Choose `gemini` or `openai` to compare real semantic embeddings. The process reads `GEMINI_API_KEY` / `GOOGLE_API_KEY` or `OPENAI_API_KEY`. Restart your terminal/app after setting persistent Windows environment variables. Never paste keys into source files.

Hosted runs send extracted document text to the selected provider. A separate button sends retrieved excerpts for answer generation. Model IDs are editable because account availability changes. Errors remain errors; there is no silent offline fallback.

## Five-minute presentation

1. Start offline, load the bundled policies and run the comparison. Explain the fictional corpus and labelled evidence.
2. Inspect the relocation rule and exception across all three chunkers. Show offsets, pages and boundary reasons.
3. Switch to Gemini embeddings, run again, and compare evidence recall and indexing work. Do not describe offline results as semantic quality.
4. Change maximum chunk characters from 650 to 350, then 1000. Change threshold or top-k one at a time. Export each report before changing controls.
5. In Ask the PDFs, select a hosted answer provider and ask the probationary relocation question. Inspect the exact sources sent for each answer.
6. Explain a trade-off: smaller chunks can find a sentence yet miss its exception; larger chunks preserve context but consume more budget. Outcomes depend on the corpus and model.
7. Open Architecture. Explain that the RAG graph is a deterministic workflow; collaborating autonomous agents belong in the next project.

## File responsibilities

| File | Responsibility |
|---|---|
| `src/rag_lab/models.py` | Vendor-independent documents, chunks, configurations, annotations and embedding protocol |
| `src/rag_lab/chunking.py` | Fixed, recursive and semantic splitters; exact offsets and size limits |
| `src/rag_lab/providers.py` | Swappable embedding providers, in-session cache and grounded answer generation |
| `src/rag_lab/documents.py` | PDF extraction, page mapping and demo size limits |
| `src/rag_lab/experiment.py` | Retrieval, budget truncation, evidence coverage and JSON reports |
| `src/rag_lab/workflow.py` | LangGraph validation/comparison/report orchestration |
| `app.py` | Streamlit controls, result views, questions and export |
| `data/` | Original PDFs, their source text, five labelled questions and optional public PDF catalogue |
| `build_fixtures.py` | Rebuild only our fictional PDFs using ReportLab |
| `tests/test_lab.py` | Reconstruction, boundary, provenance, budget and integration checks |
| `run_benchmark.py` | Reproduce a bundled comparison without starting the UI |

## A measured boundary teaching case

Select **Boundary teaching case**, **Gemini** (`gemini-embedding-001`), maximum **650** characters, threshold **0.80**, **top-k 1**, and context budget **1950**. This deliberately constructed briefing mixes observatory logistics and a relocation policy inside one paragraph. With those settings, the verified run retrieved 0 of 2 evidence quotes using fixed splitting, 1 of 2 using recursive splitting, and 2 of 2 using semantic splitting. Inspect actual chunks to explain how topic boundaries keep the relocation rule with its exception.

At threshold 0.65, semantic retrieved only 1 of the 2 quotes. That is a useful architecture-change demonstration: the model, boundary threshold and retrieval budget matter. The regular five-question policy comparison at the default settings returned all evidence for all three methods. These are measured teaching cases, not a general claim that semantic chunking is superior. Provider/model updates may change results.

Reproduce the hosted teaching case (uses API quota):

```powershell
.\showcase_projects\.venv\Scripts\python.exe showcase_projects/rag_chunking_lab/run_benchmark.py --provider gemini --challenge --top-k 1 --threshold 0.8
```

Omit `--challenge` to evaluate the regular policies. Omit `--provider gemini` for offline diagnostics. Reports go into ignored `outputs/`; UI exports also contain configuration and canonical text hashes. The fixture source is `data/policies.json`, and the teaching-case labels are in `data/challenge_questions.json`.

## Change the architecture

The public `Embedder` protocol has only `identity` and `embed(texts)`. Implement it for a local model or a hosted model; the chunking and retrieval code do not change. Implement another branch in `chunk_document()` to add a chunking strategy. Replace `retrieve()` to use a vector store or reranker; keep the returned evidence spans. `build_workflow(experiment=my_experiment)` accepts a different experiment without coupling the UI to its internals.

```python
from rag_lab import Config, Document, Question, benchmark
from rag_lab.providers import Embeddings

result = benchmark(
    [Document("policy", "Approval is required. Submit within 30 days.")],
    [Question("When must I submit?", "policy", ("Submit within 30 days.",))],
    Config(max_chars=200, min_chars=20),
    Embeddings("offline"),
)
```

No vector database, server deployment, custom model training or automatic PDF downloads are needed for this small demonstration. Optional public PDFs are linked in `data/pdf_catalog.json`; they are not bundled or included in scored results. Upload them and add exact evidence annotations to score them. Multi-column reading order, tables, scans and OCR require a better extractor.

## How comparison works

PDF extraction uses pypdf layout mode, preserves blank-line paragraph separators, unwraps lines inside each paragraph, and joins pages with blank lines. This removes line wrapping for reliable annotations while retaining paragraph candidates for recursive splitting. Layout heuristics are not a guarantee of semantic structure or correct multi-column reading order. All offsets and reconstruction checks refer to this canonical displayed text, not the PDF's raw extraction or coordinates.

All methods use zero overlap, the same maximum character size, shared embedding provider, top-k and retrieved-text character budget. Fixed uses exact character windows. Recursive tries paragraph, line, sentence and word separators before falling back to character splits. Semantic embeds sentence candidates, splitting at adjacent cosine similarity below the threshold, after the minimum length; it also splits to respect the maximum size. Its minimum is a soft preference; final or forced chunks may be shorter.

Semantic boundary detection and retrieval currently share one embedding adapter using symmetric similarity for Gemini. Separating boundary and retrieval models is a useful future architecture experiment. Canonical chunks do not overlap. Exact source text is reconstructed by concatenating all chunks; offsets refer to extracted Unicode text, not PDF coordinates.

Evidence recall is the fraction of labelled quotes fully covered by retrieved spans in the expected document. Contiguous retrieved chunks can jointly cover a quote. All-evidence rate requires every quote for a question. MRR measures the first retrieved chunk containing any whole annotated quote; it can be zero when several chunks jointly supply the evidence. None measures factual answer correctness. No LLM judge is presented as ground truth.

Retrieval truncation happens before scoring and answering. The text budget excludes citation labels/prompt overhead and is measured in characters, not tokens. Do not set a model input limit from this value. Hosted adapter batching is 32 inputs; there is no automatic token-aware splitting for arbitrary model limits. Lower the chunk maximum or use a tokenizer adapter when needed.

The embedding cache is fresh per comparison but shared between its methods. New input characters and requests measure actual cache misses. Later methods may reuse vectors, so timing is order/cache dependent. These are not fair cold-start cost comparisons. There is no inferred currency cost or claimed speed winner. All report exports include these qualifications.

## Checks

```powershell
.\showcase_projects\.venv\Scripts\python.exe -m unittest discover -s showcase_projects/rag_chunking_lab/tests -v
```

Compilation, automated checks, actual UI inspection, live API checks and user acceptance are reported separately in `VERIFICATION.md`. A green offline test does not prove real embedding quality or provider access.

## Sources

- LangGraph graph/workflow concepts: https://docs.langchain.com/oss/python/langgraph/workflows-agents
- OpenAI embeddings: https://developers.openai.com/api/docs/guides/embeddings
- Gemini embeddings: https://aistudio.google.com/docs/embeddings
- Semantic chunking evidence and limitations: https://aclanthology.org/2025.naacl-findings.114.pdf

User review is pending. The desktop library and ingestion project follow review of this project.

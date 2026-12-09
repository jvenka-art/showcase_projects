"""Run: python -m streamlit run app.py. The UI delegates all retrieval logic."""

import json
import hashlib
from dataclasses import asdict
from pathlib import Path
import streamlit as st
from rag_lab.documents import read_pdf
from rag_lab.experiment import public_report, retrieve
from rag_lab.models import Config, Question
from rag_lab.providers import Embeddings, answer
from rag_lab.workflow import build_workflow

DATA = Path(__file__).parent / "data"
st.set_page_config(page_title="RAG Chunking Lab", page_icon="🔬", layout="wide")
st.title("RAG Chunking Lab")
st.write("Change the architecture. Compare the evidence. Explain the trade-offs.")
st.caption("PDF → three chunkers → shared embedding model → retrieval → evidence checks → optional grounded answer")

with st.sidebar:
    st.header("Architecture controls")
    provider = st.selectbox("Embedding provider", ["offline", "gemini", "openai"])
    default_model = {"offline": "hashed-words-v1", "gemini": "gemini-embedding-001",
                     "openai": "text-embedding-3-small"}[provider]
    embedding_model = st.text_input("Embedding model", value=default_model, key=f"embedding_{provider}")
    maximum = st.slider("Maximum chunk characters", 200, 1800, 650, 50)
    minimum = st.slider("Minimum before semantic split", 20, maximum, min(100, maximum), 10)
    threshold = st.slider("Semantic split similarity threshold", -1.0, 1.0, 0.65, 0.05)
    top_k = st.slider("Retrieved chunks (top-k)", 1, 8, 3)
    budget = st.slider("Retrieved text character budget", 200, 6000, 1950, 50)
    st.caption("Zero overlap in every method. Character limits are visible demo controls, not model token limits.")
    if provider == "offline":
        st.warning("Offline diagnostic uses hashed word counts. It does not test semantic embedding quality or call an LLM.")
    else:
        st.info("Run sends extracted text to your selected provider. Keys are read from the process environment.")

cfg = Config(maximum, minimum, threshold, top_k, budget)
source = st.radio("PDF source", ["Bundled policy PDFs", "Boundary teaching case", "Upload PDFs"], horizontal=True)
uploads = st.file_uploader("English text PDFs (maximum five)", type="pdf", accept_multiple_files=True) if source == "Upload PDFs" else []
if source == "Bundled policy PDFs":
    question_data = json.loads((DATA / "questions.json").read_text(encoding="utf-8"))
    st.write("Two fictional policy manuals and five evidence-labelled questions. These are teaching fixtures, not a general benchmark.")
elif source == "Boundary teaching case":
    question_data = json.loads((DATA / "challenge_questions.json").read_text(encoding="utf-8"))
    st.write("A deliberately constructed mixed-topic paragraph. Try Gemini, 650 maximum characters, threshold 0.80 and top-k 1, then inspect where the rule and exception land. This teaching case is not a general benchmark.")
else:
    question_data = []
    st.caption("Uploads support free questions. To score retrieval, paste questions with exact quotes from extracted text below.")
with st.expander("Evaluation questions and expected evidence"):
    raw_questions = st.text_area("JSON annotations (empty list = retrieval only)",
        json.dumps(question_data, indent=2), height=240, key=f"questions_{source}")
with st.expander("PDF catalogue and research references"):
    st.json(json.loads((DATA / "pdf_catalog.json").read_text(encoding="utf-8")))

signature = (provider, embedding_model, json.dumps(asdict(cfg)), source, raw_questions,
             tuple((u.name, hashlib.sha256(u.getvalue()).hexdigest()) for u in uploads))
if st.button("Run comparison", type="primary"):
    # A failed run must not expose an older report as its result.
    st.session_state.pop("run", None)
    try:
        if len(uploads) > 5:
            raise ValueError("Select at most five PDFs")
        paths = ([DATA / "boundary_challenge.pdf"] if source == "Boundary teaching case" else
                 [DATA / "employee_policy.pdf", DATA / "support_policy.pdf"])
        docs = ([read_pdf(p.name, p.read_bytes()) for p in paths] if source != "Upload PDFs"
                else [read_pdf(u.name, u.getvalue()) for u in uploads])
        if sum(len(d.text) for d in docs) > 150_000:
            raise ValueError("Use at most 150,000 extracted characters across the corpus")
        annotations = json.loads(raw_questions)
        if not isinstance(annotations, list) or len(annotations) > 50:
            raise ValueError("Questions must be a JSON list with at most 50 entries")
        questions = [Question(q["text"], q["document"], tuple(q["evidence"])) for q in annotations]
        embedder = Embeddings(provider, embedding_model)
        with st.spinner("Extracting, splitting and evaluating through LangGraph…"):
            result = build_workflow().invoke({"documents": docs, "questions": questions,
                                              "config": cfg, "embedder": embedder})
        st.session_state.run = {"result": result, "embedder": embedder, "documents": docs,
                                "config": cfg, "signature": signature}
    except Exception as exc:
        # Provider exception messages can contain request details; do not dump them to the UI.
        if isinstance(exc, (ValueError, KeyError, TypeError, FileNotFoundError)):
            st.error(str(exc))
        else:
            st.error(f"Run failed ({type(exc).__name__}). Check model access, quota and network. No offline fallback was substituted.")

if "run" not in st.session_state:
    st.info("Choose your controls, then run a comparison. No API calls happen before you run.")
    st.stop()
run = st.session_state.run
report = run["result"]["report"]
if signature != run["signature"]:
    st.warning("Controls changed. The results below belong to the previous run; run again to apply your changes.")
st.caption(f"Result provider: {report['provider']} | Saved configuration: {report['config']}")
compare_tab, chunks_tab, ask_tab, architecture_tab = st.tabs(["Compare", "Inspect chunks", "Ask the PDFs", "Architecture"])
with compare_tab:
    rows = []
    for method, data in report["methods"].items():
        qs = data["questions"]
        rows.append({"Method": method, "Chunks": len(data["chunks"]),
                     "Evidence recall": round(sum(q["evidence_recall"] for q in qs) / len(qs), 3) if qs else None,
                     "All-evidence question rate": round(sum(q["all_evidence"] for q in qs) / len(qs), 3) if qs else None,
                     "MRR (any complete evidence quote)": round(sum(q["reciprocal_rank"] for q in qs) / len(qs), 3) if qs else None,
                     "Index seconds": round(data["indexing_seconds"], 3),
                     "New embedding characters": data["new_embedding_characters"],
                     "New embedding requests": data["new_embedding_requests"]})
    st.dataframe(rows, width="stretch", hide_index=True)
    for note in report["notes"]:
        st.caption(note)
    st.info("No winner is predetermined. Compare several chunk sizes and providers. Shared-cache timing is illustrative, not a cold-start benchmark.")
    for method, data in report["methods"].items():
        with st.expander(f"{method}: per-question evidence"):
            st.json(data["questions"])
    st.download_button("Download experiment JSON", json.dumps(public_report(report), indent=2),
                       "chunking-experiment.json", "application/json")
with chunks_tab:
    method = st.selectbox("Chunking method", list(report["methods"]))
    for i, chunk in enumerate(report["methods"][method]["chunks"], 1):
        with st.expander(f"{i}. {chunk['document']} | pages {chunk['pages']} | chars {chunk['start']}–{chunk['end']} | {chunk['reason']}"):
            st.text(chunk["text"])
    with st.expander("Extracted text for your own evidence annotations"):
        for doc in run["documents"]:
            st.subheader(doc.name)
            st.text(doc.text)
with ask_tab:
    question = st.text_input("Question", "Can a probationary employee claim relocation expenses?")
    answer_provider = st.selectbox("Answer provider", ["offline", "gemini", "openai"])
    answer_model = st.text_input("Answer model", value="gemini-flash-latest" if answer_provider == "gemini" else "gpt-4.1-mini",
                                 key=f"answer_model_{answer_provider}")
    st.caption("The answer provider can differ from the embedding provider. Selected source excerpts are sent only when you click below.")
    if st.button("Retrieve and answer with all three methods"):
        if not question.strip() or len(question) > 4000:
            st.error("Enter a question between 1 and 4000 characters.")
        else:
            for method, data in report["methods"].items():
                st.subheader(method)
                try:
                    from rag_lab.models import Chunk
                    chunks = [Chunk(**c) for c in data["chunks"]]
                    hits = retrieve(question, chunks, data["vectors"], run["embedder"], run["config"])
                    context = "\n\n".join(f"[{i}] {h['document']} pages {h['pages']} chars {h['start']}:{h['end']}\n{h['text']}"
                                           for i, h in enumerate(hits, 1))
                    st.write(answer(answer_provider, answer_model, question, context))
                    with st.expander("Actual evidence sent to the answer model"):
                        st.text(context)
                except Exception as exc:
                    st.error(f"Answer failed ({type(exc).__name__}); no result was fabricated.")
with architecture_tab:
    st.code("START → validate → compare(fixed, recursive, semantic) → report → END")
    st.write("This project uses a deterministic LangGraph workflow. Its nodes are not autonomous agents. The desktop project will demonstrate collaborating LLM agents.")
    st.write("Change a chunker in chunking.py, inject another embedding adapter via the Embedder protocol, or replace the experiment passed to build_workflow(). The UI keeps the same contracts.")
    st.write("No vector database is needed for this small corpus. Replace in-memory cosine retrieval when scale requires it.")
    st.json(run["result"]["trace"])

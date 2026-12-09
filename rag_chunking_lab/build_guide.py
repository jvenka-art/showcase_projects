"""Author the separate Word guide with bundled python-docx. No app dependencies."""

from pathlib import Path
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.opc.constants import RELATIONSHIP_TYPE as RT

ROOT = Path(__file__).parent
doc = Document()
section = doc.sections[0]
section.page_width, section.page_height = Inches(8.5), Inches(11)
section.top_margin = section.bottom_margin = Inches(1)
section.left_margin = section.right_margin = Inches(1)
for name, size in [("Normal", 12), ("Title", 18), ("Heading 1", 15), ("Heading 2", 13),
                   ("List Number", 12), ("List Bullet", 12), ("Caption", 10)]:
    style = doc.styles[name]
    style.font.name = "Times New Roman"
    style.font.size = Pt(size)
    style.font.color.rgb = RGBColor(0, 0, 0)
    fonts = style.element.get_or_add_rPr().get_or_add_rFonts()
    for key in list(fonts.attrib):
        fonts.attrib.pop(key)
    for script in ("ascii", "hAnsi", "eastAsia", "cs"):
        fonts.set(qn("w:" + script), "Times New Roman")
    style.paragraph_format.line_spacing = 1.1
    style.paragraph_format.space_after = Pt(6)
for border in doc.styles["Title"].element.xpath("./w:pPr/w:pBdr/w:bottom"):
    border.set(qn("w:val"), "nil")
footer = section.footer.paragraphs[0]
footer.style = doc.styles["Caption"]
footer.add_run("RAG Chunking Lab     ")
field = OxmlElement("w:fldSimple")
field.set(qn("w:instr"), "PAGE")
footer._p.append(field)


def p(text, style=None):
    return doc.add_paragraph(text, style)


def chapter(title):
    doc.add_page_break()
    doc.add_heading(title, 1)


def link(label, url):
    paragraph = doc.add_paragraph()
    hyperlink = OxmlElement("w:hyperlink")
    hyperlink.set(qn("r:id"), paragraph.part.relate_to(url, RT.HYPERLINK, is_external=True))
    run = OxmlElement("w:r")
    text = OxmlElement("w:t")
    text.text = label
    run.append(text)
    hyperlink.append(run)
    paragraph._p.append(hyperlink)


p("RAG Chunking Lab", "Title")
p("Architecture, demonstration and developer guide")
p("9 December 2026 • Project 1 of three Python showcases".replace(" • ", ". "))
doc.add_heading("What you can demonstrate", 1)
p("Show how changing chunk boundaries changes the evidence available to a retrieval-augmented generation (RAG) system. The app extracts two fictional policy PDFs, applies three chunkers, retrieves passages and checks them against five evidence-labelled questions. You can then generate grounded answers using Gemini or OpenAI.")
p("The presenter’s message is: I can change the architecture as requirements evolve, measure the effects, and explain the trade-offs. The code separates PDF extraction, chunking, embeddings, retrieval, orchestration and presentation so these choices can evolve independently.")
doc.add_heading("Agreed scope and current boundaries", 1)
p("The user approved showcase_projects as the destination and batch implementation with review between projects. Python owns the logic. LangGraph coordinates the comparison. No SQLEmbedder application code or AI setting is changed.")
p("This RAG graph is a deterministic workflow, not an autonomous multi-agent system. Project 2 will demonstrate collaborating desktop-control agents and a floating instruction textbox. Project 3 will demonstrate batch and streaming S3-to-Snowflake ingestion. Both remain planned until review of this project.")
p("Semantic chunking is a hypothesis to test, not a guaranteed winner. Research reports context-dependent benefits and costs. Use several settings and real hosted embeddings before drawing quality conclusions.")
link("Research: Is Semantic Chunking Worth the Computational Cost?", "https://aclanthology.org/2025.naacl-findings.114.pdf")

chapter("1. Install and run")
p("Run these commands from the SQLEmbedder repository root in PowerShell. No activation script or execution-policy bypass is needed. Keep this virtual environment separate from the existing application environment.")
for command in ["python -m venv showcase_projects/.venv",
                r".\showcase_projects\.venv\Scripts\python.exe -m pip install -e ./showcase_projects/rag_chunking_lab",
                r".\showcase_projects\.venv\Scripts\python.exe -m streamlit run showcase_projects/rag_chunking_lab/app.py --server.address 127.0.0.1"]:
    p(command)
p("The local address is normally http://127.0.0.1:8501. Stop the server with Ctrl+C in its terminal. Python 3.11 or newer is required; see VERIFICATION.md for the exact tested runtime. requirements-tested.txt records installed versions when dependency installation succeeds.")
doc.add_heading("Provider configuration", 2)
p("Offline mode uses deterministic hashed word counts. It requires no API key and proves pipeline mechanics, not semantic quality. Gemini reads GEMINI_API_KEY or GOOGLE_API_KEY. OpenAI reads OPENAI_API_KEY. Keys must be available to the launched process; restart the terminal or Codex after changing persistent Windows variables. Never put keys in this project or an exported report.")
p("Model IDs are editable. Defaults are gemini-embedding-001 and text-embedding-3-small for embeddings. The answer-model field is independent. A model may be unavailable to your account; choose an accessible ID. Provider errors are reported without a silent offline replacement.")
p("A hosted comparison sends extracted text to the embedding provider. Answer generation sends only retrieved excerpts and the question to the selected answer provider when you click its button. No hosted calls occur merely from opening the UI.")
link("Gemini embedding documentation", "https://aistudio.google.com/docs/embeddings")
link("OpenAI embedding documentation", "https://developers.openai.com/api/docs/guides/embeddings")

chapter("2. Present the demonstration")
steps = [
"Choose Bundled policy PDFs and offline embeddings. Click Run comparison. Identify the five questions and their exact expected quotes in the evaluation panel.",
"Open Inspect chunks. Compare the probationary relocation rule, its written-approval exception and the submission deadline across all three methods. Point out page references and character offsets.",
"Choose Gemini embeddings and run again. Explain that this is the real semantic experiment. Offline word hashing was a mechanical diagnostic. A fresh run replaces the previous results only after success.",
"Change maximum chunk characters from 650 to 350, then to 1000. Export each JSON result. Change one control at a time so you can attribute differences to a specific architectural choice.",
"Change the semantic similarity threshold. A higher threshold usually creates more topic boundaries. Maximum size can still force a split, and the UI records that reason separately.",
"Vary top-k and retrieved text budget. A higher recall can require more context. Explain the trade-off rather than calling the largest context the best architecture.",
"Open Ask the PDFs. Select a hosted answer provider and ask whether probationary employees can claim relocation expenses. Compare answers and expand the actual evidence sent for each method.",
"Finish on Architecture. Show the three graph nodes, then explain where you would substitute a local embedding model, a reranker or a vector database."]
for step in steps:
    p(step, "List Number")
p("Suggested narration: The requirement changed from finding a policy sentence to preserving its exception. I can alter the chunking strategy or retrieval budget without rewriting the UI, and use evidence checks to assess the result.")
p("For a measured benefit example, select Boundary teaching case, Gemini embeddings, 650 maximum characters, threshold 0.80 and top-k 1. In the verified run, fixed retrieved 0 of 2 expected quotes, recursive 1 of 2, and semantic 2 of 2. At threshold 0.65, semantic retrieved 1 of 2. The example is deliberately constructed; the normal five-question corpus tied at full recall for all methods. Results can change with provider updates.")

chapter("3. Understand and modify the architecture")
p("PDF bytes → Document → chunk_document → Embedder → retrieve → evidence metrics → optional answer. The graph is START → validate → compare → report → END. Each layer uses plain Python objects.")
items = [
("models.py", "Document, Chunk, Config, Question and the Embedder protocol. No vendor or UI imports."),
("documents.py", "Extract text and page spans; reject oversized, encrypted or textless PDFs."),
("chunking.py", "Fixed, recursive and semantic boundaries; exact text coverage and size caps."),
("providers.py", "Hosted SDK adapters, offline diagnostics, session cache and answer generation."),
("experiment.py", "Rank passages, apply context limits, score exact evidence and export results."),
("workflow.py", "LangGraph state and three deterministic stages; accepts an injected experiment."),
("app.py", "Streamlit controls, result views, evidence inspection and download actions."),
("tests/test_lab.py", "Boundary, reconstruction, provenance, budget and fixture integration checks.")]
for name, purpose in items:
    paragraph = p("")
    paragraph.add_run(name + ": ").bold = True
    paragraph.add_run(purpose)
p("Source modules are under src/rag_lab except app.py. Data fixtures and annotations live in data. build_fixtures.py recreates the original PDFs; build_guide.py recreates this document using authoring dependencies.")
p("To add a provider, implement identity and embed(texts), returning one finite vector per input. To add a chunker, extend chunk_document and the method registry. To alter orchestration, inject another experiment into build_workflow. Preserve the source-span contract when replacing retrieval.")
link("LangGraph workflows and agents", "https://docs.langchain.com/oss/python/langgraph/workflows-agents")

chapter("4. Interpret results correctly")
p("Fixed splitting cuts exact character windows. Recursive splitting tries paragraph, line, sentence and word separators, then character fallback. Semantic splitting embeds sentence candidates and compares adjacent cosine similarity. It splits when similarity is below the threshold, subject to the minimum length, or when adding the next unit would exceed the maximum.")
p("Layout-mode extraction preserves blank-line paragraph separators and unwraps lines within each paragraph. Reading order and inferred paragraphs remain heuristic. All offsets refer to the canonical displayed text, not raw PDF extraction or geometry.")
p("All three methods use zero overlap, the same maximum character size, provider, top-k and retrieved-text budget. Minimum semantic length is a soft preference: final and forced chunks may be shorter. Chunks concatenate back to exact extracted text. Offsets are Unicode character positions, not PDF coordinates.")
doc.add_heading("What the measurements mean", 2)
p("Evidence recall is the proportion of expected quotes fully covered by retrieved source spans in the expected document. Several contiguous retrieved chunks can jointly cover a quote. The all-evidence rate counts questions for which every expected quote is present.")
p("Mean reciprocal rank (MRR) uses the rank of the first chunk containing any whole expected quote. It can be zero when several chunks jointly supply a quote. These metrics describe retrieval evidence, not answer correctness or a general accuracy percentage.")
p("Truncation is applied before scoring and generation. The context character budget excludes citation labels and prompt overhead. Characters are not tokens. Use model-specific token counting before extending this project to large documents or arbitrary model limits.")
doc.add_heading("Timing and cost limitations", 2)
p("The cache is fresh per run but shared among methods. Later methods may reuse earlier vectors. New embedding characters and requests reflect cache misses; indexing time is therefore order-dependent. Do not present these values as fair cold-start speed or monetary cost comparisons. Exported reports carry these qualifications.")
p("No method is assigned a winner in advance. The small fictional corpus explains mechanisms. General conclusions require larger corpora, independent annotations, parameter sweeps and answer-quality assessment.")

chapter("5. PDFs, annotations and reusable APIs")
p("employee_policy.pdf contains travel, relocation eligibility and exceptions, equipment, remote work and learning rules. support_policy.pdf contains support channels, response targets, refunds and maintenance. Both are original fictional fixtures generated from policies.json; they can be shared with the demo.")
p("boundary_challenge.pdf is a third, deliberately constructed fixture mixing unrelated topics within a paragraph. challenge_questions.json supplies its rule-and-exception labels. run_benchmark.py reproduces comparisons without the UI and saves reports into ignored outputs. See the README for its commands.")
p("questions.json contains five questions with a document filename and exact supporting quotes. For example, the probationary relocation question requires both the normal ineligibility rule and the director-approval exception. These labels are validated against extracted text before scoring.")
p("For your own PDFs, choose Upload PDFs. Free questions work without annotations. For scored evaluation, expand Evaluation questions, paste a JSON list and copy exact evidence strings from Inspect chunks → Extracted text. Empty annotations mean retrieval-only mode, not zero retrieval accuracy.")
p('Annotation shape: [{"text": "Your question", "document": "your-file.pdf", "evidence": ["Exact supporting quote."]}]. Names must be unique. Missing evidence causes an error rather than a fabricated score.')
doc.add_heading("Optional public PDFs", 2)
link("Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks", "https://arxiv.org/pdf/2005.11401")
link("Lost in the Middle: How Language Models Use Long Contexts", "https://arxiv.org/pdf/2307.03172")
p("The catalogue also includes the semantic-chunking study linked on the opening page. Public PDFs are optional links, not bundled copies or scored fixtures. Upload them and annotate evidence yourself. Multi-column papers may expose extraction-order limitations.")
doc.add_heading("Call the library from another Python project", 2)
p("Import Config, Document, Question and benchmark from rag_lab. Instantiate Embeddings from rag_lab.providers, then call benchmark(documents, questions, config, embedder). The returned dictionary includes source chunks, vectors, timings and per-question evidence. public_report removes internal vectors for export. The library needs no running Streamlit server.")

chapter("6. Verify, troubleshoot and extend")
p("Run checks from the repository root:")
p(r".\showcase_projects\.venv\Scripts\python.exe -m unittest discover -s showcase_projects/rag_chunking_lab/tests -v")
p("VERIFICATION.md is the current record. It separates compilation, automated behaviour, actual UI inspection, live provider access and user acceptance. Offline checks cannot verify semantic quality. User acceptance remains pending until you review the app.")
doc.add_heading("Troubleshooting", 2)
for text in [
"Missing module: install this project into its own virtual environment and launch Streamlit with that environment’s Python executable.",
"Missing key: check environment-variable presence without printing the value, then restart the launching process. OPENAI_API_KEY and GEMINI_API_KEY are separate settings.",
"Provider failure: verify the model ID, account access, quota and network. The UI gives the exception type without displaying raw requests or credentials.",
"No extractable text: use an ordinary English text PDF. OCR, encrypted documents, complex table extraction and layout-aware reading order are outside this increment.",
"Controls changed warning: displayed results retain the previous run’s configuration. Run comparison again to apply the new settings.",
"Unexpected retrieval score: inspect exact source text and context truncation. Change one variable at a time. A missing exception can matter more than a high similarity score."]:
    p(text, "List Bullet")
doc.add_heading("Next architecture experiments", 2)
p("Separate boundary and retrieval embedding models; add tokenizer-aware limits; introduce overlapping retrieval context while preserving canonical spans; substitute a local model; add reranking; or persist vectors for a larger corpus. Record settings and compare evidence before accepting a change.")
p("After review, the next project is the reusable desktop-control library with LangGraph agents and a floating communication textbox. The ingestion project follows its review. No desktop actions or cloud infrastructure are created by this RAG project.")

output = ROOT / "docs" / "rag-chunking-guide.docx"
output.parent.mkdir(exist_ok=True)
doc.save(output)
print(output)

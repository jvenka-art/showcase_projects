# Verification — 9 December 2026

This records evidence for project 1 only. The user accepted project 1 on 9 December 2026 ("Project 1 is good"). Earlier pending-review statements below describe the implementation-time checks. Desktop agents are now the next implementation increment; cloud ingestion follows their review.

## Compilation and environment

- Python 3.14.7 on Windows; isolated `showcase_projects/.venv`.
- Source compilation passed. Editable package installation succeeded; `pip check` found no broken requirements.
- Tested package versions are recorded in `requirements-tested.txt`. To reproduce, install that file, then install this project with `pip install -e ./showcase_projects/rag_chunking_lab --no-deps`.
- Main versions: Streamlit 1.68.0, LangGraph 1.3.0, pypdf 6.21.4, google-genai 2.34.0, OpenAI SDK 2.54.0.
- The original SQLEmbedder virtual environment and application source were not changed.

## Automated behaviour checks

Eight unittest checks pass: exact reconstruction across all chunkers (including Unicode, long unbroken text, trailing separators and random text), character bounds, page provenance, controlled semantic topic boundary, truncated-context evidence scoring, evidence across contiguous chunks, invalid annotations/configuration, unique document names, and actual PDF/LangGraph integration.

Streamlit AppTest interactions pass: initial screen, offline comparison, stale-control warning, applying changed controls, offline question retrieval, teaching-case selection and removal of a stale report after invalid input. The initial sandbox run stalled inside Windows socketpair creation; the checks passed with normal local networking permissions. The app does not change any OS execution/security policy.

## Actual UI inspection

The running app was inspected in the browser at `http://127.0.0.1:8501`: architecture controls, offline-mode label, source selection, comparison execution, measured result table and Architecture tab/trace. Screenshots confirmed the initial/result and architecture layouts. AppTest covers additional interactions; it is not a visual review of every expanded chunk or every uploaded PDF.

The server binds only to 127.0.0.1. The command is in the README if the review server is stopped. User acceptance is not implied by this inspection.

## Live Gemini checks

`gemini-embedding-001` returned two vectors of dimension 3072. `gemini-flash-latest` generated a short answer citing its supplied source. The initial `gemini-2.5-flash` answer request returned a provider ClientError; the working alias is now the editable UI default.

The complete regular corpus ran through the real LangGraph pipeline with Gemini embeddings. At max 650, threshold 0.65, top-k 3 and context budget 1950, fixed (6 chunks), recursive (9 chunks) and semantic (7 chunks) each retrieved every annotated evidence quote across five questions.

The deliberately constructed boundary teaching case ran with the same provider, max 650 and top-k 1:

| Threshold | Fixed evidence recall | Recursive evidence recall | Semantic evidence recall |
|---|---|---|---|
| 0.65 | 0/2 | 1/2 | 1/2 |
| 0.80 | 0/2 | 1/2 | 2/2 |

These results verify an explanatory example, not general superiority. Reports with source text hashes, settings and actual evidence are saved in ignored `outputs/`. Provider/model changes can alter outcomes. Cache-dependent indexing times are not presented as fair cold-start timings or dollar costs.

## OpenAI checks

Adapter imports and compilation pass. No live OpenAI request was made because `OPENAI_API_KEY` was not visible in this process. No alternative variable names or credential stores were searched for keys. Configure the environment and choose an accessible model to verify it.

## Word documentation

The separate Word guide is authored with native Word styles and real hyperlinks. The bundled LibreOffice renderer was unavailable. A hidden Word instance exported the guide to PDF without changing execution policies. Every page of the final render is visually inspected for clipping, pagination, typography and source-link labels; internal renders are ignored by source control. The guide separates implemented project 1 from planned projects 2 and 3.

## User acceptance and next review

Pending review of the RAG UI, demonstration controls, boundary example and file responsibilities. Do not start the desktop component until the user verifies this project, as required by AGENTS.md. The floating textbox, planner/observer/action/verifier agents and reusable Windows adapter are recorded proposals for that next project.

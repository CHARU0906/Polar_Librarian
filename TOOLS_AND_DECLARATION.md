# Tools, models, datasets, AI assistants, and pre-event declaration

## Pre-event work (declared per the rules)
This project started from an earlier research prototype, an industrial SOP question-answering assistant
(ingestion, Chroma + BM25 hybrid search, re-ranker, verifier, FastAPI + HTML frontend), built **before** the event.
The verify-then-cite design was evaluated in a paper written before the event: "Does Verifier Size Matter? Separate Answer Verification and Fabricated Answers in a Local Knowledge Assistant with Small Language Models" (manuscript submitted to *Results in Engineering*; authors N. Vijayaraj, S. Sriram, H. Balabommu, G. Choudhary, T. Murugan). Its data and code are in the author's GitHub repository `SOP_ASSISTANT`.
Its README and experiment kit are kept in `archive/`, `eval/` and `analysis/`.

Built **during** the event: Polar Librarian rebrand and UI; Unicode-safe ingestion and table-aware chunking; refusal gate and
threshold calibration; query-alias table; document-diversity step; numbered-passage citations with page + full passage;
Hindi/Tamil/Telugu flow; safety-first mode; library sync endpoint; `build_library.py`; the 26-question polar test set,
ablation / calibration scripts; the polar document library; all documentation.

## Models
| Use | Model | Licence |
|---|---|---|
| Answer + verifier (local) | Llama 3.2 3B / 1B via Ollama | Llama 3.2 Community Licence |
| Embeddings | sentence-transformers `all-MiniLM-L6-v2` | Apache-2.0 |
| Re-ranker | `cross-encoder/ms-marco-MiniLM-L-6-v2` | Apache-2.0 |

## Libraries
PyMuPDF, ChromaDB, rank_bm25, sentence-transformers, Ollama Python client, FastAPI, uvicorn.

## Datasets (public documents; sources in `polar_docs/SOURCES.md`)
Antarctic Treaty 1959; Protocol on Environmental Protection (Madrid Protocol) 1991; Svalbard Treaty 1920;
IAATO visitor guidelines (2 documents); ATCM Resolution 4 (2025) visitor guidelines. No personal data is used.

## AI assistants used
Claude Code (Anthropic) was used as a coding assistant for parts of the implementation, documentation and evaluation scripts.
The team members are responsible for, and must be able to explain, the project.

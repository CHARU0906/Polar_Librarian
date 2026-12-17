# Architecture - Polar Librarian

Everything below runs on one laptop with no internet (after models are downloaded once).

```mermaid
flowchart LR
    A[polar_docs/*.pdf] -->|PyMuPDF: text + tables| B[ingest.py<br/>chunks + page + section]
    B --> C[(Chroma<br/>MiniLM embeddings)]
    B --> D[(BM25 index)]
    Q[Question<br/>EN / HI / TA / TE] -->|detect script, translate to EN| E[aliases.py<br/>Svalbard = Spitsbergen]
    E --> F[Hybrid search<br/>BM25 + dense, RRF]
    C --> F
    D --> F
    F --> G[Cross-encoder re-rank<br/>+ document diversity]
    G --> H{Best score<br/>above threshold?}
    H -- no --> N[Not in the library]
    H -- yes --> I[Ollama local LLM<br/>answer with numbered passages]
    I -->|NOT_IN_LIBRARY| N
    I --> J[Verifier LLM<br/>SUPPORTED / UNSUPPORTED]
    J -->|unsupported| N
    J --> K[Answer + citations<br/>file, page, passage]
    K -->|safety-first: emergency block on top| L[UI / API]
    N --> L
```

## Components
| Stage | File | Notes |
|---|---|---|
| Ingestion | `src/ingest.py` | Unicode-safe; heading-aware chunks; tables become "Header: value" rows |
| Indexes | `src/embed_store.py`, `src/keyword_index.py` | Chroma + BM25 |
| Retrieval | `src/agents/retrieval_agent.py` | Hybrid, rerank, diversity, refusal gate |
| Answering | `src/agents/reasoning_agent.py` | Numbered passages, `NOT_IN_LIBRARY` escape |
| Verification | `src/agents/verification_agent.py` | Second LLM call checks support |
| Citations | `src/agents/citation_agent.py` | One citation per passage: file, page, section, full text |
| Languages | `src/language.py` | Hindi, Tamil, Telugu in and out; fixed refusal text |
| Sync | `src/watcher.py`, `POST /sync` | Index new PDFs dropped in `data/incoming` |
| API / UI | `backend_api/main.py`, `frontend/` | FastAPI + plain HTML |

## Refusal design (three layers)
1. Retrieval gate: best re-ranker score below `SOP_REFUSE_BELOW` (default -2.0) means the LLM is never called.
2. The LLM may itself answer `NOT_IN_LIBRARY`.
3. A verifier call rejects answers not supported by the cited passages.

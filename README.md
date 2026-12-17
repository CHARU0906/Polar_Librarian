# The Polar Librarian — answers with proof, with no internet

An offline-first question-answering assistant for polar field teams. Every answer cites
**document, page, section and the exact passage**, and when the documents do not contain
the answer it says **"Not in the library"** instead of guessing.

The same engine also serves as the **Policy Answer Engine with Proof** (insurance terms,
college regulations, government schemes): point it at a different document folder
(`SOP_DATA_DIR`, `SOP_LIBRARY_NAME`).

## How it works

```
PDF/DOCX/TXT ──> ingest.py  (Unicode kept, tables -> markdown, headings, page tags)
                    ├─> Chroma vectors  (local, sentence-transformers)
                    └─> BM25 keywords   (exact terms: "Article 7", "60°S")
question ──> [Tamil/Hindi/Telugu -> English] ──> hybrid retrieval (top 20, RRF fusion)
          ──> cross-encoder re-rank (top 5) ──> REFUSAL GATE (best score < threshold => "Not in the library", LLM never called)
          ──> local LLM (Ollama) answers with [1][2] citations, or replies NOT_IN_LIBRARY
          ──> separate verifier call (SUPPORTED / PARTIAL / UNSUPPORTED)
          ──> answer + full cited passages (+ emergency block if Safety-first) [-> translated back]
```

Nothing leaves the machine: Ollama for the model, Chroma + BM25 for the index, no CDN/fonts in the UI.

## Run it (offline after the first model download)

**Easiest on Windows:** double-click `Open_Polar_Librarian.bat`. It starts Ollama if needed, builds the index on first run, starts the API and the page, and opens http://localhost:5500.


```powershell
pip install -r requirements.txt
ollama pull llama3.2:3b
python -m src.build_library polar_docs --fresh                  # index the 6 bundled public PDFs (sources: polar_docs\SOURCES.md)
.\run.ps1                                                       # starts API + UI, opens the browser
```
(Or drop files in `data\incoming\` with `python -m src.watcher` running, and press **Sync** in the UI.)
Low on RAM? `$env:SOP_NUM_GPU='0'; $env:SOP_NUM_CTX='2048'` before starting.

Features: citations with full passage, table-aware retrieval (tables are split into row groups that repeat
their caption), **Safety-first** toggle (emergency passages on top), **Tamil / Hindi / Telugu** questions and
answers, **Sync new documents** button for when a file or link appears.

## Two libraries, one engine

| | Polar Librarian | Policy Answer Engine |
|---|---|---|
| Data folder | `data\` | `data_policy\` |
| Index | `python -m src.build_library polar_docs --fresh` | `$env:SOP_DATA_DIR='data_policy'; python -m src.build_library policy_docs --fresh` |
| Start | `.\run.ps1` | `.\run.ps1 -Library policy` |
| Questions | `eval\polar_questions.json` | draft yours: `python -m eval.draft_questions --n 30` |

## Evaluation (the before/after tables)

```powershell
python -m eval.draft_questions --n 30 --out eval\my_questions.json   # drafts questions WITH page ground truth from your docs - review them!
python -m eval.polar_eval --calibrate                                 # choose the refusal threshold from your data
python -m eval.polar_eval --ablation --retrieval-only                 # BM25 / dense / hybrid / rerank / gate, no LLM
python -m eval.polar_eval --ablation                                  # full table incl. answer quality + faithfulness
python -m eval.chunk_ablation --docs polar_docs --sizes 150 300 500   # effect of chunk size
```

`eval/polar_questions.json` holds 26 draft questions (answerable, two-document, and 8 NOT in the library) -
verify the expected keywords against your PDFs. Metrics: page_hit (exact source+page retrieved), retrieval_hit,
multi_doc_hit, answered_ok, faithful (verifier verdict, judged by the same local model family: indicative only),
correct_refusal, false_refusal.

## Measured results (6 public documents, 72 pages, 26 draft questions, retrieval-only)

Library: Antarctic Treaty 1959, Madrid Protocol 1991 (English pages), Svalbard Treaty 1920, two IAATO visitor-guideline
documents and the ATCM visitor-guidelines resolution. Numbers are from `python -m eval.polar_eval --ablation --retrieval-only`.

| configuration | retrieval_hit % | multi_doc_hit % | correct_refusal % | false_refusal % |
|---|---|---|---|---|
| BM25 only | 88.9 | 33.3 | 0 | 0 |
| Dense only | 94.4 | 66.7 | 0 | 0 |
| Hybrid (BM25 + dense) | 88.9 | 33.3 | 0 | 0 |
| Hybrid + re-rank | 77.8 | 0 | 0 | 0 |
| + refusal gate (threshold -2) | 77.8 | 0 | 87.5 | 5.6 |
| + query aliases (Svalbard = Spitsbergen) | 77.8 | 33.3 | 87.5 | 11.1 |

**Full pipeline with the 1B model** (`llama3.2:1b-instruct-q4_K_M`, includes LLM answers and verifier; 26 questions):

| configuration | retrieval_hit % | multi_doc_hit % | correct_refusal % | false_refusal % | answered_ok % | faithful % |
|---|---|---|---|---|---|---|
| full pipeline, 1B model | 83.3 | 66.7 | 87.5 | 11.1 | 77.8 | 81.2 |

Note: the retrieval-only table above was re-run on the final, verified question set (p18 rewritten); the 1B full-pipeline row was run on the earlier wording of that one question, so treat it as approximate.

`faithful` is judged by the same small model, so it is indicative only. The 3B model did not fit in this laptop's RAM.

What it shows: dense-only retrieval was strongest on this small library (94.4%), hybrid matched BM25 (88.9%), so hybrid's value here is unproven; the refusal gate is what produces "not in the library" (0 to 87.5%);
the 1920 treaty says "Spitsbergen", so without the alias table a "Svalbard" question never finds it (multi-doc 0 to 33).
Honest limits: the small re-ranker (MiniLM-L6) *lowered* hit rate on several questions (e.g. it ranks the Madrid Protocol's
own "review after 50 years" clause above the Antarctic Treaty's "thirty years"); try `SOP_RERANK_MODEL`. Answer-quality
and faithfulness rows need the 3B model (not run: it does not fit in this laptop's free RAM). Re-run `--calibrate`
after changing documents or the re-ranker.

### Why the 1B faithfulness number is weak (prior measurement)
The design of the verifier step comes from our pre-event paper (see `TOOLS_AND_DECLARATION.md`), which measured it on the same
laptop (i5-1235U, 16 GB, CPU only). Finding: a 1B verifier barely reduces fabrication (73% to 69%), while a 3B verifier cuts it
to 14% (with 22% false declines); with 3B generator and verifier, fabrication fell 40% to 17% on SQuAD 2.0 at about 2.4x the
response time. So the 81.2% `faithful` figure above (1B judging 1B) should be read as an upper-bound, not as evidence of
faithfulness; the 3B run is the measurement that matters.

## Settings (environment variables)

`SOP_GENERATOR_MODEL` (default llama3.2:3b) · `SOP_EMBED_MODEL` (use a multilingual model + fresh data dir for
direct cross-lingual retrieval) · `SOP_REFUSE_BELOW` · `SOP_RERANK` · `SOP_REFUSAL_GATE` ·
`SOP_USE_VERIFICATION` · `SOP_TABLE_ROWS_PER_CHUNK` · `SOP_NUM_CTX` · `SOP_NUM_GPU` · `SOP_CHUNK_SIZE` · `SOP_DATA_DIR` · `SOP_LIBRARY_NAME`

## More documents

`SUMMARY.md` (one page), `ARCHITECTURE.md` (diagram), `TOOLS_AND_DECLARATION.md`, `DOCUMENTS.md`, `Polar_Librarian_pitch.pptx` (slides).

## Origin

Built on an earlier research prototype (industrial SOP assistant). The paper-era experiment kit,
original README and SQuAD/poison tests are kept in `eval/`, `analysis/` and `archive/`.

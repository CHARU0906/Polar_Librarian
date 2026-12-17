# One-page summary - Polar Librarian (HackNorth, Problem 2.4)

**Problem.** A researcher at a polar station has no signal, but needs a rule, a manual page or a permit answer from treaties and
guidelines, and must not be given a confident guess.

**Solution.** An offline question-answering assistant over a library of 6 public polar documents (72 pages). A local LLM (Ollama)
answers only from retrieved passages, cites file + page + passage for every answer, and says "Not in the library" when the
evidence is missing. Bonuses built: sync new PDFs, Hindi/Tamil/Telugu questions and answers, safety-first mode (emergency passages on top).
Two-country demo: the Antarctic Treaty system (Madrid Protocol, IAATO guidelines) read together with the 1920 Svalbard (Norway) Treaty.

**Results** (26 draft questions; 18 answerable incl. 3 two-document, 8 not in the library; retrieval only, no LLM):

| configuration | retrieval hit % | two-doc hit % | correct refusal % | false refusal % |
|---|---|---|---|---|
| BM25 only | 88.9 | 33.3 | 0 | 0 |
| Dense only | 94.4 | 66.7 | 0 | 0 |
| Hybrid (BM25 + dense) | 94.4 | 66.7 | 0 | 0 |
| Hybrid + re-rank | 83.3 | 33.3 | 0 | 0 |
| + refusal gate | 83.3 | 33.3 | 87.5 | 0 |
| + query aliases | 83.3 | 66.7 | 87.5 | 5.6 |

Lessons: hybrid beats BM25; the refusal gate creates "not in the library" (0 to 87.5 %); aliases fix the Svalbard/Spitsbergen
vocabulary gap; the small re-ranker hurt retrieval, an honest negative result.

**Still missing / honest limits**
- Answer-quality and faithfulness scores with the 3B model were not obtained: the laptop (16 GB, about 2-3 GB free) could not hold the 3B model plus the embedder and re-ranker. See README for any 1B-model run.
- The 26 test questions are our own draft; expected keywords are not yet fully verified against the PDFs.
- Page numbers for the Madrid Protocol refer to the extracted 44-page English file.
- No IMO Polar Code or national station manual yet; two-document demo uses treaties only.
- Multilingual retrieval goes through English translation by a small local model (guarded, fixed refusal text).
- Some documents are third-party hosted copies (see `polar_docs/SOURCES.md`).

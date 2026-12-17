# Documents to put in data\incoming\ (public documents only)

Download these yourself from the official sources (not bundled — check each licence/terms).
Rename files so the names match `expected_sources` in `eval/polar_questions.json`
(substrings: `antarctic_treaty`, `madrid`, `svalbard`).

## Polar Librarian (need 5+; more is better)
1. Antarctic Treaty (1959) — Secretariat of the Antarctic Treaty (ats.aq)  -> `antarctic_treaty_1959.pdf`
2. Protocol on Environmental Protection to the Antarctic Treaty (Madrid, 1991) + annexes -> `madrid_protocol_1991.pdf`
3. Svalbard Treaty (1920) -> `svalbard_treaty_1920.pdf`
4. IMO International Code for Ships Operating in Polar Waters (Polar Code) or a summary -> `polar_code.pdf`
5. IAATO visitor / field guidelines -> `iaato_guidelines.pdf`
6. A national station or field-safety manual (e.g. a national Antarctic programme's field manual) — gives the
   "two documents from two countries" demo, together with the Svalbard Treaty (Norway) or a second country's manual.

## Policy Answer Engine (if you present the 2.1 statement too; 50+ pages total, with tables)
Use a separate `SOP_DATA_DIR` and `SOP_LIBRARY_NAME=Policy Library`: a public health-insurance policy wording,
a university academic-regulations PDF, and a government scheme guideline. Write 30 questions in the same JSON format.

## Hero demo questions
- Two documents: "Compare whether military bases are allowed in Antarctica and on Svalbard."
- Refusal: "What is the fine for littering in Antarctica?" -> "Not in the library".
- Table: ask a question whose answer is a table row; the citation is marked "table".
- Language: ask the same permit question in Tamil / Hindi / Telugu.
- Safety-first: tick the toggle and ask about a cold-injury or distress scenario.

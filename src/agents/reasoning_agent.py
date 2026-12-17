"""
reasoning_agent.py — turns retrieved evidence into a draft answer with the local
LLM. The model may use ONLY the numbered passages and must cite them as [1], [2];
if they do not contain the answer it must reply exactly NOT_IN_LIBRARY.
"""
from src import config
from src import memory
from src import llm_client
from src.agents import retrieval_agent

NOT_IN_LIBRARY_MSG = "Not in the library: none of the documents contain this information."
SENTINEL = "NOT_IN_LIBRARY"

SYSTEM_PROMPT = f"""You are the {config.LIBRARY_NAME} assistant, answering questions for people
who rely on official documents (treaties, rules, manuals, policies).

Rules:
1. Use ONLY the numbered passages given as evidence. Never use outside knowledge.
2. After every fact, cite the passage number in square brackets, e.g. [1] or [2][3].
3. Quote exact figures, article/section numbers and conditions as written. A table
   passage is shown in markdown; read its rows and columns carefully.
4. If the passages do not contain the answer, reply with exactly: {SENTINEL}
   Do not guess, and do not answer a different question than the one asked.
5. If two passages come from different documents, say which document each fact is from.
Be direct and brief."""


def _label(c: dict) -> str:
    m = c["metadata"]
    bits = [f"{m.get('source')}", f"page {m.get('page')}"]
    if m.get("section"):
        bits.append(m["section"])
    return ", ".join(bits)


def _build_prompt(query: str, evidence: dict, history_text: str = "") -> str:
    passages = "\n\n".join(
        f"[{i}] ({_label(c)})\n{c['text']}" for i, c in enumerate(evidence["evidence_chunks"], 1)
    )
    kg_text = "\n".join(f"{s} --{rel}--> {t}" for s, rel, t in evidence["kg_facts"])

    prompt = ""
    if history_text:
        prompt += f"Conversation so far (context only, not evidence):\n{history_text}\n\n"
    prompt += f"Question: {query}\n\nPassages:\n{passages}"
    if kg_text:
        prompt += f"\n\nRelated facts:\n{kg_text}"
    prompt += f"\n\nAnswer using only the passages above, citing [n]. If they do not contain the answer, reply {SENTINEL}."
    return prompt


def reason(query: str, session_id: str = "default", top_k: int = 5, mode: str = "hybrid",
           use_kg: bool | None = None, rerank: bool | None = None, gate: bool | None = None) -> dict:
    evidence = retrieval_agent.retrieve(query, top_k=top_k, mode=mode, use_kg=use_kg,
                                        rerank=rerank, gate=gate)
    history_text = memory.format_history_for_prompt(session_id)

    if not evidence["has_evidence"]:
        memory.add_turn(session_id, query, NOT_IN_LIBRARY_MSG)
        return {"query": query, "answer": NOT_IN_LIBRARY_MSG, "evidence": evidence, "llm_refused": True}

    answer = llm_client.generate(_build_prompt(query, evidence, history_text), system=SYSTEM_PROMPT).strip()

    llm_refused = answer.upper().startswith(SENTINEL) or (SENTINEL in answer.upper() and len(answer) < 80)
    if llm_refused:
        answer = NOT_IN_LIBRARY_MSG
    memory.add_turn(session_id, query, answer)
    return {"query": query, "answer": answer, "evidence": evidence, "llm_refused": llm_refused}

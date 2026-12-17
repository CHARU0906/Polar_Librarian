"""
pipeline.py — single entry point: ask(query) -> verified, cited answer or
"Not in the library".

Extras on top of the agent chain:
  language     : "auto" detects Tamil/Hindi/Telugu...; the question is translated to
                 English for retrieval+verification and the answer translated back.
  safety_first : adds an `emergency` block (top emergency/safety passages found for
                 this question) that the UI shows ABOVE the answer.
"""
from src import config
from src import intent_filter
from src import language as lang_mod
from src.agents import citation_agent

EMERGENCY_HINT = "emergency procedure safety first aid evacuation rescue distress"


def _emergency_block(english_query: str, top_k: int = 2) -> list[dict]:
    from src.agents import retrieval_agent
    ev = retrieval_agent.retrieve(f"{english_query} {EMERGENCY_HINT}", top_k=top_k, use_kg=False, gate=True)
    return citation_agent._format_citations(ev["evidence_chunks"]) if ev["has_evidence"] else []


def ask(query: str, session_id: str = "default", top_k: int = 5, mode: str = "hybrid",
        use_kg: bool | None = None, use_verification: bool | None = None,
        rerank: bool | None = None, gate: bool | None = None,
        language: str = "auto", safety_first: bool = False) -> dict:
    if intent_filter.is_small_talk(query):
        return {
            "query": query,
            "answer": intent_filter.small_talk_response(query),
            "verification": {"verdict": "NO_EVIDENCE", "reason": "Small talk — no retrieval needed."},
            "declined": False, "citations": [], "timing": {},
        }

    lang = lang_mod.detect(query) if language == "auto" else language
    english_q = lang_mod.to_english(query, lang)

    result = citation_agent.cite(english_q, session_id=session_id, top_k=top_k, mode=mode,
                                 use_kg=use_kg, use_verification=use_verification,
                                 rerank=rerank, gate=gate)
    result["query"] = query
    result["language"] = lang
    if lang != "en":
        result["answer_english"] = result["answer"]
        result["answer"] = lang_mod.from_english(result["answer"], lang, declined=result["declined"])
        result["english_query"] = english_q
    if safety_first:
        result["emergency"] = _emergency_block(english_q)
    return result


if __name__ == "__main__":
    from src.agents import citation_agent as ca
    ca.print_full_result(ask("Who may inspect stations in Antarctica?"))

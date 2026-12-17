"""
retrieval_agent.py — first agent in the chain: hybrid retrieval over a wide
candidate pool, cross-encoder re-ranking, and the refusal gate.

Refusal rule: if even the best re-ranked passage scores below config.REFUSE_BELOW,
nothing in the library is relevant, so we return has_evidence=False and the LLM is
never asked (it cannot guess what it is never asked).
"""
import re

from src import config
from src import hybrid_retriever
from src import kg_retriever
from src import aliases

MIN_SCORE_THRESHOLD = 0.005  # fallback weak-RRF cut used only when re-ranking is off


def _diversify(ranked: list[dict], top_k: int) -> list[dict]:
    """Top-k by score, but swap in the best passage of other documents that score close to
    the leader, replacing the weakest passage of an over-represented document."""
    chosen = list(ranked[:top_k])
    best = ranked[0]["rerank_score"]
    floor = max(best - config.DIVERSITY_MARGIN, config.REFUSE_BELOW)
    swaps = 0
    seen = {c["metadata"].get("source") for c in chosen}
    for c in ranked[top_k:]:
        src = c["metadata"].get("source")
        if src in seen or c["rerank_score"] < floor or swaps >= config.DIVERSITY_MAX_SWAPS:
            continue
        counts = {}
        for x in chosen:
            counts[x["metadata"].get("source")] = counts.get(x["metadata"].get("source"), 0) + 1
        victims = [x for x in chosen if counts[x["metadata"].get("source")] > 1]
        if not victims:
            break
        chosen.remove(min(victims, key=lambda x: x["rerank_score"]))
        chosen.append(c)
        seen.add(src)
        swaps += 1
    return sorted(chosen, key=lambda x: x["rerank_score"], reverse=True)


def retrieve(query: str, top_k: int = 5, mode: str = "hybrid", use_kg: bool | None = None,
             rerank: bool | None = None, gate: bool | None = None) -> dict:
    """
    mode:   "hybrid" | "dense" | "bm25"
    use_kg: knowledge-graph facts (off by default, see config.USE_KG)
    rerank: cross-encoder re-ranking (default config.USE_RERANK)
    gate:   apply the refusal threshold (default config.USE_REFUSAL_GATE)
    """
    use_kg = config.USE_KG if use_kg is None else use_kg
    rerank = config.USE_RERANK if rerank is None else rerank
    gate = config.USE_REFUSAL_GATE if gate is None else gate

    query = aliases.expand(query) if config.USE_ALIASES else query
    pool = max(config.RETRIEVE_POOL, top_k) if rerank else top_k
    results = hybrid_retriever.hybrid_search(query, top_k=pool, mode=mode)

    best_score = None
    if rerank and results:
        from src import reranker  # lazy: loads the cross-encoder only when used
        ranked = reranker.rerank(query, results, top_k=len(results))
        best_score = ranked[0]["rerank_score"]
        results = _diversify(ranked, top_k) if config.DIVERSIFY else ranked[:top_k]
        chunks = results
        if gate and best_score < config.REFUSE_BELOW:
            chunks = []
    else:
        chunks = [c for c in results[:top_k] if c["score"] >= MIN_SCORE_THRESHOLD]

    kg_facts = []
    if use_kg and chunks:
        for code in re.findall(r"\b[A-Z]\d{2,4}\b", query):
            kg_facts.extend(kg_retriever.query_related(code))

    return {
        "query": query,
        "evidence_chunks": chunks,
        "kg_facts": kg_facts,
        "has_evidence": len(chunks) > 0,
        "best_rerank_score": best_score,
        "candidates": len(results),
    }


if __name__ == "__main__":
    r = retrieve("Who may inspect stations under the Antarctic Treaty?")
    print(f"has_evidence={r['has_evidence']} best={r['best_rerank_score']}")
    for c in r["evidence_chunks"]:
        m = c["metadata"]
        print(f"  [{m.get('source')} p.{m.get('page')}] {c['text'][:100]}...")

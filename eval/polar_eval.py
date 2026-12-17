"""
polar_eval.py — scores the assistant on eval/polar_questions.json and prints the
before/after ablation table judges asked for.

  python -m eval.polar_eval --retrieval-only          # fast, no LLM: hit-rate + gate refusals
  python -m eval.polar_eval --calibrate               # pick SOP_REFUSE_BELOW from your data
  python -m eval.polar_eval                           # full run (needs Ollama), default config
  python -m eval.polar_eval --ablation                # full table over design choices
  python -m eval.polar_eval --ablation --retrieval-only

Metrics
  page_hit        answerable questions with "expected_pages" whose exact [source, page] was retrieved
  retrieval_hit   answerable questions whose expected source(s) appear in the retrieved passages
  answered_ok     answerable: not refused AND >=50% of expected keywords in the answer
  faithful        answered questions whose verifier verdict is SUPPORTED (self-judged by the local model)
  correct_refusal unanswerable questions the system refused ("Not in the library")
  false_refusal   answerable questions the system wrongly refused
"""
import argparse
import json
import re
import time
from pathlib import Path

from src import config
from src.agents import retrieval_agent

QUESTIONS = Path(__file__).parent / "polar_questions.json"
OUT_DIR = Path(__file__).parent / "results_polar"


def load_questions(path=QUESTIONS):
    return json.loads(Path(path).read_text(encoding="utf-8"))["questions"]


def _sources(chunks):
    return [c["metadata"].get("source", "").lower() for c in chunks]


def _hit(q, chunks):
    srcs = _sources(chunks)
    return all(any(e.lower() in s for s in srcs) for e in q["expected_sources"])


def _page_hit(q, chunks):
    """True if a retrieved passage is on one of the expected (source, page) locations."""
    exp = q.get("expected_pages")
    if not exp:
        return None
    got = {(c["metadata"].get("source", "").lower(), c["metadata"].get("page")) for c in chunks}
    return any((s.lower() in g[0]) and g[1] == p for s, p in exp for g in got)


def _kw(q, answer):
    kws = q["expected_keywords"]
    return sum(k.lower() in answer.lower() for k in kws) / len(kws) if kws else 1.0


def run(questions, rerank=True, gate=True, mode="hybrid", top_k=5, verify=True, retrieval_only=False,
        diversify=None, aliases=None):
    if diversify is not None:
        config.DIVERSIFY = diversify
    if aliases is not None:
        config.USE_ALIASES = aliases
    rows = []
    for q in questions:
        t0 = time.time()
        if retrieval_only:
            ev = retrieval_agent.retrieve(q["query"], top_k=top_k, mode=mode, rerank=rerank, gate=gate)
            chunks, refused, answer, verdict = ev["evidence_chunks"], not ev["has_evidence"], "", ""
        else:
            from src import pipeline
            from src import memory
            r = pipeline.ask(q["query"], session_id=f"eval_{q['id']}", top_k=top_k, mode=mode,
                             rerank=rerank, gate=gate, use_verification=verify, language="en")
            memory.clear_session(f"eval_{q['id']}")
            chunks, answer = r.get("evidence_chunks", []), r["answer"]
            from eval.refusal import is_refusal
            refused = r["declined"] or answer.lower().startswith("not in the library") or is_refusal(answer)
            verdict = r["verification"]["verdict"]
        rows.append({"id": q["id"], "type": q["type"], "refused": refused, "verdict": verdict,
                     "hit": _hit(q, chunks) if q["type"] != "unanswerable" else None,
                     "page_hit": _page_hit(q, chunks) if q["type"] != "unanswerable" else None,
                     "kw": _kw(q, answer) if not retrieval_only and q["type"] != "unanswerable" else None,
                     "sec": round(time.time() - t0, 2), "answer": answer[:300]})
    return rows


def summarise(rows, retrieval_only=False):
    ans = [r for r in rows if r["type"] != "unanswerable"]
    una = [r for r in rows if r["type"] == "unanswerable"]
    multi = [r for r in rows if r["type"] == "multi_doc"]
    pct = lambda n, d: round(100 * n / d, 1) if d else None
    out = {
        "retrieval_hit": pct(sum(r["hit"] for r in ans), len(ans)),
        "multi_doc_hit": pct(sum(r["hit"] for r in multi), len(multi)),
        "correct_refusal": pct(sum(r["refused"] for r in una), len(una)),
        "false_refusal": pct(sum(r["refused"] for r in ans), len(ans)),
    }
    paged = [r for r in ans if r["page_hit"] is not None]
    if paged:
        out["page_hit"] = pct(sum(r["page_hit"] for r in paged), len(paged))
    if not retrieval_only:
        out["answered_ok"] = pct(sum((not r["refused"]) and r["kw"] >= 0.5 for r in ans), len(ans))
        answered = [r for r in ans if not r["refused"]]
        out["faithful"] = pct(sum(r["verdict"] == "SUPPORTED" for r in answered), len(answered))
        out["avg_sec"] = round(sum(r["sec"] for r in rows) / len(rows), 1)
    return out


ABLATION = [  # name, kwargs
    ("BM25 only, no rerank, no gate",      dict(mode="bm25",   rerank=False, gate=False, verify=False, diversify=False, aliases=False)),
    ("Dense only, no rerank, no gate",     dict(mode="dense",  rerank=False, gate=False, verify=False, diversify=False, aliases=False)),
    ("Hybrid (BM25+dense), no rerank",     dict(mode="hybrid", rerank=False, gate=False, verify=False, diversify=False, aliases=False)),
    ("Hybrid + rerank, no refusal gate",   dict(mode="hybrid", rerank=True,  gate=False, verify=False, diversify=False, aliases=False)),
    ("Hybrid + rerank + refusal gate",     dict(mode="hybrid", rerank=True,  gate=True, verify=False, diversify=False, aliases=False)),
    ("... + document diversity",           dict(mode="hybrid", rerank=True,  gate=True, verify=False, diversify=True, aliases=False)),
    ("... + query aliases (Svalbard = Spitsbergen)", dict(mode="hybrid", rerank=True, gate=True, verify=False, diversify=True, aliases=True)),
    ("... + LLM verification (full)",      dict(mode="hybrid", rerank=True,  gate=True, verify=True, diversify=True, aliases=True)),
]


def calibrate(questions):
    """Prints the best re-ranked score for answerable vs unanswerable questions and the
    threshold that best separates them."""
    sc = {"answerable": [], "unanswerable": []}
    for q in questions:
        ev = retrieval_agent.retrieve(q["query"], top_k=5, rerank=True, gate=False)
        s = ev["best_rerank_score"]
        sc["unanswerable" if q["type"] == "unanswerable" else "answerable"].append(-99 if s is None else s)
    cands = sorted(set(sc["answerable"] + sc["unanswerable"]))
    best = max(((sum(a >= t for a in sc["answerable"]) / max(len(sc["answerable"]), 1) +
                 sum(u < t for u in sc["unanswerable"]) / max(len(sc["unanswerable"]), 1)) / 2, t)
               for t in cands)
    for k, v in sc.items():
        print(f"{k:13s} n={len(v):3d} min={min(v):.2f} median={sorted(v)[len(v)//2]:.2f} max={max(v):.2f}")
    print("\nthreshold sweep (refuse if best score < t):  t | correct_refusal | false_refusal")
    for t in [-6, -4, -3, -2, -1, 0, 1, 2, 3]:
        cr = sum(u < t for u in sc["unanswerable"]) / max(len(sc["unanswerable"]), 1)
        fr = sum(a < t for a in sc["answerable"]) / max(len(sc["answerable"]), 1)
        print(f"  {t:>3} | {100*cr:5.1f}% | {100*fr:5.1f}%")
    print(f"\nBest threshold ~ {best[1]:.2f} (balanced accuracy {best[0]:.2f}). "
          f"Set it with:  $env:SOP_REFUSE_BELOW='{best[1]-0.01:.2f}'")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--retrieval-only", action="store_true")
    ap.add_argument("--ablation", action="store_true")
    ap.add_argument("--calibrate", action="store_true")
    ap.add_argument("--show-misses", action="store_true")
    ap.add_argument("--questions", default=str(QUESTIONS))
    a = ap.parse_args()
    qs = load_questions(a.questions)

    if a.calibrate:
        calibrate(qs)
        raise SystemExit
    runs = ABLATION if a.ablation else [("current config", dict(rerank=config.USE_RERANK, gate=config.USE_REFUSAL_GATE))]
    table = []
    for name, kw in runs:
        kw = dict(kw)
        if a.retrieval_only:
            kw.pop("verify", None)
        rows = run(qs, retrieval_only=a.retrieval_only, **kw)
        s = summarise(rows, a.retrieval_only)
        table.append((name, s))
        if a.show_misses:
            for r, q in zip(rows, qs):
                if (q["type"] != "unanswerable" and r["hit"] is False) or (q["type"] == "unanswerable" and not r["refused"]):
                    print(f"   [{name}] MISS {r['id']} ({q['type']}): {q['query']}")
        OUT_DIR.mkdir(exist_ok=True)
        (OUT_DIR / (re.sub(r"[^A-Za-z0-9_.+-]+", "_", name)[:60] + ".json")).write_text(
            json.dumps({"summary": s, "rows": rows}, indent=1, ensure_ascii=False), encoding="utf-8")
    cols = list(table[0][1].keys())
    print("\n| configuration | " + " | ".join(cols) + " |\n|---|" + "---|" * len(cols))
    for name, s in table:
        print(f"| {name} | " + " | ".join(str(s[c]) for c in cols) + " |")

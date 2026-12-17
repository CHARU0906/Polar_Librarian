"""
draft_questions.py — drafts a test set FROM YOUR INDEXED DOCUMENTS so you do not start from a blank page,
and so every question has page-level ground truth.

  python -m eval.draft_questions --n 30 --out eval/my_questions.json

For N sampled passages (spread evenly over the documents, tables included) the local LLM writes one
question answerable only from that passage plus the exact words that answer it. The output also gets
a set of NOT-in-the-library questions. Everything is marked "needs_review": read each question,
fix or delete weak ones (the 1B model writes poor questions; use llama3.2:3b or larger).
"""
import argparse
import json
import random
import re
from pathlib import Path

from src import config, llm_client

PROMPT = """Below is a passage from an official document. Write ONE specific question that can be answered
ONLY from this passage (not a yes/no question, no mention of "the passage"). Then give 1-3 short exact
phrases or numbers copied from the passage that answer it.

Passage:
{text}

Reply in exactly this format:
QUESTION: <question>
KEYWORDS: <phrase 1>; <phrase 2>"""

NOT_IN_LIBRARY = [
    "What is the current price of Brent crude oil?",
    "Who won the most recent FIFA World Cup?",
    "What is the phone number of the company's customer helpline?",
    "How many employees does the organisation have?",
    "What is the recommended brand of laptop for field work?",
    "What will the weather be like next week?",
    "What is the fine for breaking these rules in a foreign country?",
    "Who is the current head of the organisation?",
]


def main(n, out, seed, min_words):
    random.seed(seed)
    per_doc = []
    for f in sorted(config.CHUNKS_DIR.glob("*.json")):
        ch = [c for c in json.loads(f.read_text(encoding="utf-8")) if len(c["text"].split()) >= min_words]
        random.shuffle(ch)
        per_doc.append(ch)
    picked, i = [], 0
    while len(picked) < n and any(per_doc):  # round-robin so every document is covered
        d = per_doc[i % len(per_doc)]
        if d:
            picked.append(d.pop())
        i += 1
    qs = []
    for c in picked:
        raw = llm_client.generate(PROMPT.format(text=c["text"][:1800]), temperature=0.3, max_tokens=120)
        mq = re.search(r"QUESTION:\s*(.+)", raw)
        mk = re.search(r"KEYWORDS:\s*(.+)", raw)
        if not mq:
            continue
        kws = [k.strip() for k in (mk.group(1).split(";") if mk else []) if k.strip()]
        qs.append({"id": f"d{len(qs)+1:02d}", "type": "answerable", "query": mq.group(1).strip(),
                   "expected_sources": [Path(c["source"]).stem.lower()],
                   "expected_pages": [[Path(c["source"]).stem.lower(), c["page"]]],
                   "expected_keywords": kws, "needs_review": True, "is_table": c.get("is_table", False)})
    for q in NOT_IN_LIBRARY:
        qs.append({"id": f"d{len(qs)+1:02d}", "type": "unanswerable", "query": q,
                   "expected_sources": [], "expected_keywords": [], "needs_review": True})
    Path(out).write_text(json.dumps({"_note": "DRAFT — review every question.", "questions": qs},
                                    indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Wrote {len(qs)} questions ({len(qs) - len(NOT_IN_LIBRARY)} answerable) to {out}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=30)
    ap.add_argument("--out", default="eval/my_questions.json")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--min-words", type=int, default=60)
    a = ap.parse_args()
    main(a.n, a.out, a.seed, a.min_words)

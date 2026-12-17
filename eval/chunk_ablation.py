"""
chunk_ablation.py — "what did chunk size do to the scores?" Builds one index per chunk size
and runs the retrieval evaluation on each (separate processes, so settings are clean).

  python -m eval.chunk_ablation --docs data\incoming --questions eval\my_questions.json --sizes 150 300 500
  (add --full to also run the LLM answer-quality eval; needs Ollama)

Indexes go to data_chunk<size>\ (git-ignored). Prints a markdown table.
"""
import argparse
import json
import os
import subprocess
import sys
from pathlib import Path


def sh(args, env):
    return subprocess.run([sys.executable, "-u"] + args, env=env, capture_output=True, text=True,
                          encoding="utf-8", errors="replace")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--docs", required=True)
    ap.add_argument("--questions", default="eval/polar_questions.json")
    ap.add_argument("--sizes", type=int, nargs="+", default=[150, 300, 500])
    ap.add_argument("--full", action="store_true")
    a = ap.parse_args()
    results = []
    for size in a.sizes:
        env = dict(os.environ, SOP_DATA_DIR=f"data_chunk{size}", SOP_CHUNK_SIZE=str(size),
                   SOP_CHUNK_OVERLAP=str(max(size // 6, 10)))
        r = sh(["-m", "src.build_library", a.docs, "--fresh"], env)
        if r.returncode:
            print(r.stderr[-500:]); continue
        cmd = ["-m", "eval.polar_eval", "--questions", a.questions] + ([] if a.full else ["--retrieval-only"])
        r = sh(cmd, env)
        last = [l for l in r.stdout.splitlines() if l.startswith("| current config")]
        hdr = [l for l in r.stdout.splitlines() if l.startswith("| configuration")]
        if last:
            results.append((size, hdr[0], last[0]))
        else:
            print(f"size {size}: no result\n{r.stderr[-400:]}")
    if results:
        print("\n" + results[0][1].replace("configuration", "chunk size (words)"))
        print("|---|" + "---|" * (results[0][1].count("|") - 2))
        for size, _, row in results:
            print(row.replace("current config", str(size)))

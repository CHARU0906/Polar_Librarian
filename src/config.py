"""
config.py — single source of truth for paths and settings.
Every other module imports from here instead of hardcoding values.

Experiment settings can be overridden with environment variables (set them
BEFORE starting Python), so the same code can build and query several index
variants without editing files. With no variables set, the defaults below
reproduce the evaluated system described in the paper.

  SOP_DATA_DIR               data folder (index, chunks, graph, manifest)
  SOP_CHUNK_SIZE             words per chunk                 (default 300)
  SOP_CHUNK_OVERLAP          words shared by adjacent chunks  (default 50)
  SOP_BM25_STRIP_PUNCTUATION 1 = strip punctuation from BM25 token edges
  SOP_GENERATOR_MODEL        Ollama model for answers        (default llama3.2:1b)
  SOP_VERIFIER_MODEL         Ollama model for verification   (default = generator)
  SOP_NUM_CTX                Ollama context length in tokens  (default: Ollama's own)
  SOP_NUM_GPU                Ollama GPU layers; 0 forces CPU  (default: Ollama's own)
  SOP_NUM_PREDICT            maximum tokens per model reply   (default: unlimited)
"""

import os
from pathlib import Path # pathlin is a pythons modern way of working with paths. It is more readable and less error-prone than using os.path.


def _env_flag(name: str, default: bool) -> bool:
    value = os.environ.get(name)
    if value is None:
        return default
    return value.strip().lower() in ("1", "true", "yes", "on")


# --- Root paths ---
BASE_DIR = Path(__file__).parent.parent
DATA_DIR = Path(os.environ.get("SOP_DATA_DIR", BASE_DIR / "data"))
if not DATA_DIR.is_absolute():
    DATA_DIR = BASE_DIR / DATA_DIR

INCOMING_DIR = DATA_DIR / "incoming"       # institutions drop files here
PROCESSED_DIR = DATA_DIR / "processed"     # archived after successful ingestion
CHUNKS_DIR = DATA_DIR / "chunks"           # one JSON per processed file
MANIFEST_PATH = DATA_DIR / "manifest.json" # tracks what's been ingested

# --- Chunking settings ---
CHUNK_SIZE = int(os.environ.get("SOP_CHUNK_SIZE", 300))
CHUNK_OVERLAP = int(os.environ.get("SOP_CHUNK_OVERLAP", 50))

# --- BM25 tokenization ---
# False reproduces the evaluated system: whitespace split, so punctuation
# stays attached and "E205?" does not match "E205". True strips punctuation
# from token edges (measured post hoc in eval/retrieval_tokenizer_check.py).
BM25_STRIP_PUNCTUATION = _env_flag("SOP_BM25_STRIP_PUNCTUATION", False)
# Polar Librarian: tokenise on word characters so "Article 7?" matches "Article 7" and
# non-Latin scripts work. (False reproduces the original whitespace tokenizer.)
BM25_UNICODE_TOKENS = _env_flag("SOP_BM25_UNICODE_TOKENS", True)

# --- Language models (served by Ollama) ---
GENERATOR_MODEL = os.environ.get("SOP_GENERATOR_MODEL", "llama3.2:3b")
VERIFIER_MODEL = os.environ.get("SOP_VERIFIER_MODEL") or None  # None = same as generator
# 4096 tokens fits 5 passages + prompt and keeps RAM use low on a laptop (Ollama's own default
# context can exceed free memory and fail to load the model).
NUM_CTX = int(os.environ.get("SOP_NUM_CTX", 4096))
NUM_GPU = int(os.environ["SOP_NUM_GPU"]) if os.environ.get("SOP_NUM_GPU") else None
# Without a cap a small model can fall into a repetition loop and generate for
# hours (seen with llama3.2:1b: >17,000 tokens for one answer).
NUM_PREDICT = int(os.environ["SOP_NUM_PREDICT"]) if os.environ.get("SOP_NUM_PREDICT") else None

# --- Supported file types ---
SUPPORTED_EXTENSIONS = {".pdf", ".docx", ".txt"}


# --- Polar Librarian additions ---
# Embedding model. Use "paraphrase-multilingual-MiniLM-L12-v2" (or a bge-m3 / e5
# model) to retrieve across Tamil / Hindi / Telugu questions. Changing it needs a
# fresh index (different SOP_DATA_DIR), because vector sizes differ.
EMBED_MODEL = os.environ.get("SOP_EMBED_MODEL", "all-MiniLM-L6-v2")

# Retrieval: fetch a wide candidate pool, then re-rank down to top_k.
RETRIEVE_POOL = int(os.environ.get("SOP_RETRIEVE_POOL", 20))
USE_RERANK = _env_flag("SOP_RERANK", True)
# Cross-encoder used for re-ranking. A larger one (e.g. cross-encoder/ms-marco-MiniLM-L-12-v2 or
# BAAI/bge-reranker-base) may fix near-miss rankings; scores differ, so re-run --calibrate after changing.
RERANK_MODEL = os.environ.get("SOP_RERANK_MODEL", "cross-encoder/ms-marco-MiniLM-L-6-v2")

# Refusal rule: if the best re-ranked passage scores below this cross-encoder
# logit, the answer is "not in the library" and the LLM is never called.
# Tune with `python -m eval.calibrate_threshold`.
USE_REFUSAL_GATE = _env_flag("SOP_REFUSAL_GATE", True)
# default -2.0 from the sweep on the 6-document polar library (87.5% correct refusals, 5.6% false)
REFUSE_BELOW = float(os.environ.get("SOP_REFUSE_BELOW", -2.0))

# Document diversity: after re-ranking, make sure the top results include the best passage of
# any OTHER document that scores within DIVERSITY_MARGIN of the leader. Without it, one
# document can fill all slots and a question that needs two documents loses the second.
DIVERSIFY = _env_flag("SOP_DIVERSIFY", True)
DIVERSITY_MARGIN = float(os.environ.get("SOP_DIVERSITY_MARGIN", 6.0))
DIVERSITY_MAX_SWAPS = int(os.environ.get("SOP_DIVERSITY_MAX_SWAPS", 2))

# Query expansion with aliases (e.g. Svalbard -> Spitsbergen), see src/aliases.py.
USE_ALIASES = _env_flag("SOP_USE_ALIASES", True)

# The knowledge graph was built for industrial fault codes; off by default.
USE_KG = _env_flag("SOP_USE_KG", False)

# Run the separate LLM verification pass (slower, catches unsupported claims).
USE_VERIFICATION = _env_flag("SOP_USE_VERIFICATION", True)

# Library name shown in the UI / prompts ("polar", "policy", ...).
LIBRARY_NAME = os.environ.get("SOP_LIBRARY_NAME", "Polar Library")

# Table rows per chunk (each chunk repeats the table caption).
TABLE_ROWS_PER_CHUNK = int(os.environ.get("SOP_TABLE_ROWS_PER_CHUNK", 6))

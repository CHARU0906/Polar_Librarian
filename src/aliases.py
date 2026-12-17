"""
aliases.py — query expansion for documents that use a different name than the reader.
Example: the 1920 treaty says "Spitsbergen", everybody asks about "Svalbard"; a search for the
modern name alone never finds the treaty.

Add your own pairs in data/aliases.json  ({"modern term": "term used in the documents", ...}).
Matching is case-insensitive on whole words; the alias is APPENDED, the original words stay.
"""
import json
import re

from src import config

DEFAULT_ALIASES = {
    "svalbard": "Spitsbergen",
    "antarctica": "Antarctic",
    "south pole": "Antarctic",
    "norway": "Norway Norwegian",
    "military": "warlike military",
    "nuclear": "nuclear radioactive",
}


def _load() -> dict:
    aliases = dict(DEFAULT_ALIASES)
    p = config.DATA_DIR / "aliases.json"
    if p.exists():
        aliases.update(json.loads(p.read_text(encoding="utf-8")))
    return aliases


def expand(query: str) -> str:
    extra = []
    low = query.lower()
    for term, alias in _load().items():
        if re.search(rf"\b{re.escape(term.lower())}\b", low) and alias.lower() not in low:
            extra.append(alias)
    return f"{query} {' '.join(extra)}" if extra else query

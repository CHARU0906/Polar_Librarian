"""
ingest.py — loads PDF/DOCX/TXT, cleans text (Unicode preserved so Tamil, Hindi,
Telugu etc. survive), extracts tables as markdown, detects section headings,
and splits everything into page-tagged chunks saved as JSON.

Every chunk carries: source file, page number, section heading and whether it
is a table, so an answer can cite "file, page, section" and show the passage.
"""
import json
import re
import unicodedata
from dataclasses import dataclass, asdict
from pathlib import Path

import fitz  # PyMuPDF
from docx import Document as DocxDocument

from src import config


@dataclass
class Chunk:
    chunk_id: str
    source: str
    page: int | None
    text: str
    section: str = ""
    is_table: bool = False


# A heading is a short line like "Article 7", "1.2 Scope", "CHAPTER IV",
# "Section 3", or an ALL-CAPS title.
_HEADING_RE = re.compile(
    r"^(?:(?:article|section|chapter|part|annex|appendix|rule|regulation|clause)\s+[\w.\-]+.*"
    r"|\d+(?:\.\d+)*\.?\s+[A-Z].*"
    r"|[A-Z][A-Z0-9 ,:&/\-]{4,})$",
    re.IGNORECASE,
)


def _looks_like_heading(line: str) -> bool:
    """Short, label-like lines only. Numbered SENTENCES ("1. Antarctica shall be used for
    peaceful purposes only.") are body text, not headings."""
    line = line.strip()
    words = line.split()
    if not (3 <= len(line) <= 80) or len(words) > 10:
        return False
    if line.endswith((".", ",", ";", ":")) and len(words) > 3:
        return False
    return bool(_HEADING_RE.match(line))


def _table_to_markdown(rows: list[list]) -> str:
    rows = [[(c or "").replace("\n", " ").strip() for c in r] for r in rows if r]
    rows = [r for r in rows if any(r)]
    if len(rows) < 2:
        return ""
    width = max(len(r) for r in rows)
    rows = [r + [""] * (width - len(r)) for r in rows]
    md = ["| " + " | ".join(rows[0]) + " |", "|" + "---|" * width]
    md += ["| " + " | ".join(r) + " |" for r in rows[1:]]
    return "\n".join(md)


def _table_to_text(rows: list[list]) -> str:
    """Rows as 'Header: value; Header: value' lines. Far easier for embeddings, the
    re-ranker and a small LLM to read than raw markdown pipes, and each line is a
    self-contained fact (a row never loses its column names)."""
    rows = [[(c or "").replace("\n", " ").strip() for c in r] for r in rows if r]
    rows = [r for r in rows if any(r)]
    if len(rows) < 2:
        return ""
    head, body = rows[0], rows[1:]
    lines = []
    for r in body:
        cells = [f"{head[i] or 'col' + str(i + 1)}: {v}" for i, v in enumerate(r) if v]
        if cells:
            lines.append("; ".join(cells))
    return "\n".join(lines)


def load_pdf(path: Path) -> list[dict]:
    """Returns one dict per page: {page, text, tables:[markdown,...]}."""
    doc = fitz.open(str(path))
    pages = []
    for i, page in enumerate(doc):
        tables_md, table_rects = [], []
        try:
            for t in page.find_tables().tables:
                rows = t.extract()
                md = _table_to_text(rows)
                if md:
                    tables_md.append(md)
                    table_rects.append(fitz.Rect(t.bbox))
        except Exception:
            pass  # table detection is best-effort
        if table_rects:
            # keep only text outside tables (tables are added separately as markdown)
            blocks = page.get_text("blocks")
            text = "\n".join(
                b[4] for b in blocks
                if not any(fitz.Rect(b[:4]).intersects(r) for r in table_rects)
            )
        else:
            text = page.get_text()
        pages.append({"page": i + 1, "text": text, "tables": tables_md})
    doc.close()
    return pages


def load_docx(path: Path) -> list[dict]:
    d = DocxDocument(str(path))
    text = "\n".join(p.text for p in d.paragraphs)
    tables = []
    for t in d.tables:
        md = _table_to_text([[c.text for c in row.cells] for row in t.rows])
        if md:
            tables.append(md)
    return [{"page": 1, "text": text, "tables": tables}]


def load_txt(path: Path) -> list[dict]:
    return [{"page": 1, "text": path.read_text(encoding="utf-8", errors="ignore"), "tables": []}]


def clean_txt(text: str) -> str:
    """Normalises text and removes control/invisible characters, but KEEPS the
    letters of every script (the old version dropped everything non-ASCII)."""
    text = unicodedata.normalize("NFKC", text)
    text = text.replace("­", "")                       # soft hyphen
    text = re.sub(r"-\n(?=[a-z])", "", text)                # join words hyphenated at line end
    return "".join(ch for ch in text if ch == "\n" or unicodedata.category(ch)[0] != "C")


def _flat(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def chunk_words(text: str, source: str, page: int | None, start_idx: int,
                section: str = "", is_table: bool = False) -> list[Chunk]:
    words = text.split()
    chunks, i, idx = [], 0, start_idx
    size, overlap = config.CHUNK_SIZE, config.CHUNK_OVERLAP
    while i < len(words):
        window = words[i:i + size]
        if len(window) < 12 and chunks:
            break  # no tiny trailing chunk, unless it is the only one on the page
        chunks.append(Chunk(f"{source}_{idx:04d}", source, page, " ".join(window), section, is_table))
        idx += 1
        i += size - overlap
    return chunks


def ingest_file(path: Path) -> list[Chunk]:
    suffix = path.suffix.lower()
    loaders = {".pdf": load_pdf, ".docx": load_docx, ".txt": load_txt}
    if suffix not in loaders:
        raise ValueError(f"Unsupported file type: {suffix}")
    pages = loaders[suffix](path)

    all_chunks: list[Chunk] = []
    idx, section = 0, ""
    for pg in pages:
        raw = clean_txt(pg["text"])
        buf: list[str] = []

        def flush():
            nonlocal idx
            body = _flat(" ".join(buf))
            if body:
                cs = chunk_words(body, path.name, pg["page"], idx, section)
                idx += len(cs)
                all_chunks.extend(cs)
            buf.clear()

        for line in raw.splitlines():
            if _looks_like_heading(line):
                # start a new chunk at a heading only if the current one is substantial;
                # otherwise keep accumulating (avoids dozens of tiny fragments)
                if sum(len(x.split()) for x in buf) >= config.CHUNK_SIZE // 3:
                    flush()
                    section = _flat(line)
                elif not buf or not any(x.strip() for x in buf):
                    section = _flat(line)
            buf.append(line)
        flush()

        # caption/context = the last words of body text on this page, so the table chunk
        # knows what it is about (e.g. "approach distances to wildlife are listed below")
        lead = " ".join(_flat(raw).split()[-35:])
        for md in pg["tables"]:
            # Split a table into small groups of rows. Each group repeats the caption so it
            # stays self-explanatory, and a question about one row can match that group
            # strongly instead of being diluted by the whole table.
            caption = f"Table. {section}. {lead}".strip()
            rows = md.split("\n")
            for i in range(0, len(rows), config.TABLE_ROWS_PER_CHUNK):
                group = "\n".join(rows[i:i + config.TABLE_ROWS_PER_CHUNK])
                all_chunks.append(Chunk(f"{path.name}_{idx:04d}", path.name, pg["page"],
                                        f"{caption}\n{group}", section, True))
                idx += 1

    config.CHUNKS_DIR.mkdir(parents=True, exist_ok=True)
    with open(config.CHUNKS_DIR / f"{path.stem}.json", "w", encoding="utf-8") as f:
        json.dump([asdict(c) for c in all_chunks], f, indent=2, ensure_ascii=False)
    return all_chunks


if __name__ == "__main__":
    test_files = list(config.INCOMING_DIR.glob("*"))
    if not test_files:
        print(f"No files in {config.INCOMING_DIR} — drop one in to test.")
    else:
        chunks = ingest_file(test_files[0])
        print(f"Ingested {test_files[0].name}: {len(chunks)} chunks "
              f"({sum(c.is_table for c in chunks)} table chunks)")

"""
build_library.py — index a folder of documents in one command (no watcher needed).

  python -m src.build_library path\to\folder          # index every PDF/DOCX/TXT in it
  python -m src.build_library path\to\folder --fresh  # wipe this library's index first

The library lives in SOP_DATA_DIR (default: data\). Use different SOP_DATA_DIR values for
different libraries (e.g. polar vs policy) or different chunk sizes.
"""
import argparse
import shutil
from pathlib import Path

from src import config, embed_store, keyword_index, manifest_store
from src.ingest import ingest_file


def build(folder: Path, fresh: bool = False) -> list[dict]:
    if fresh:
        for sub in ("vector_store", "chunks", "kg"):
            shutil.rmtree(config.DATA_DIR / sub, ignore_errors=True)
        config.MANIFEST_PATH.unlink(missing_ok=True)
        embed_store.reset_cache()
        keyword_index.reset_cache()
    report = []
    manifest = manifest_store.load_manifest()
    for path in sorted(Path(folder).iterdir()):
        if path.suffix.lower() not in config.SUPPORTED_EXTENSIONS:
            continue
        chunks = ingest_file(path)
        cj = config.CHUNKS_DIR / f"{path.stem}.json"
        embed_store.embed_chunks_file(cj)
        keyword_index.add_chunks_file(cj)
        manifest = manifest_store.mark_processed(path, manifest, status="done")
        report.append({"file": path.name, "chunks": len(chunks),
                       "pages": len({c.page for c in chunks}),
                       "table_chunks": sum(c.is_table for c in chunks)})
        print(f"  {path.name}: {report[-1]['chunks']} chunks, {report[-1]['pages']} pages, "
              f"{report[-1]['table_chunks']} table chunks")
    print(f"Indexed {len(report)} documents into {config.DATA_DIR}")
    return report


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("folder")
    ap.add_argument("--fresh", action="store_true")
    a = ap.parse_args()
    build(Path(a.folder), a.fresh)

#!/usr/bin/env python3
"""Build a vector search index from per-document TF-IDF files."""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Dict, Iterable, List
from urllib.parse import unquote, urlparse


def iter_tfidf_files(input_dir: Path) -> Iterable[Path]:
    for path in sorted(input_dir.iterdir()):
        if path.is_file() and path.suffix == ".txt":
            yield path


def title_from_url(url: str) -> str:
    parsed = urlparse(url)
    slug = parsed.path.rsplit("/", 1)[-1]
    title = unquote(slug).replace("_", " ").strip()
    return title or url


def load_page_metadata(path: Path) -> Dict[str, Dict[str, str]]:
    metadata: Dict[str, Dict[str, str]] = {}
    if not path.exists():
        return metadata

    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip() or "\t" not in line:
            continue
        doc_id, url = line.split("\t", 1)
        url = url.strip()
        metadata[doc_id] = {
            "url": url,
            "title": title_from_url(url),
        }

    return metadata


def parse_tfidf_file(path: Path) -> tuple[Dict[str, float], Dict[str, float]]:
    vector: Dict[str, float] = {}
    idf_values: Dict[str, float] = {}

    for line in path.read_text(encoding="utf-8").splitlines():
        parts = line.split()
        if len(parts) != 3:
            continue

        term, idf_raw, weight_raw = parts
        try:
            idf = float(idf_raw)
            weight = float(weight_raw)
        except ValueError:
            continue

        if idf > 0.0 and term not in idf_values:
            idf_values[term] = idf

        if weight > 0.0:
            vector[term] = weight

    return vector, idf_values


def vector_norm(vector: Dict[str, float]) -> float:
    return math.sqrt(sum(weight * weight for weight in vector.values()))


def main() -> int:
    parser = argparse.ArgumentParser(description="Build a vector index from TF-IDF files")
    parser.add_argument(
        "--input-dir",
        type=str,
        default="tfidf_lemmas_by_page",
        help="Directory with per-document TF-IDF files",
    )
    parser.add_argument(
        "--pages",
        type=str,
        default="index.txt",
        help="Optional page metadata file with lines: <doc_id>\\t<url>",
    )
    parser.add_argument(
        "--output",
        type=str,
        default="vector_index.json",
        help="Output JSON file with vector search index",
    )

    args = parser.parse_args()

    input_dir = Path(args.input_dir)
    if not input_dir.exists() or not input_dir.is_dir():
        print(f"Input directory not found: {input_dir}", file=sys.stderr)
        return 2

    page_metadata = load_page_metadata(Path(args.pages))

    documents: Dict[str, Dict[str, object]] = {}
    idf_by_term: Dict[str, float] = {}
    postings: Dict[str, List[str]] = {}

    files = list(iter_tfidf_files(input_dir))
    for path in files:
        doc_id = path.stem
        vector, doc_idf = parse_tfidf_file(path)
        norm = vector_norm(vector)

        document_entry: Dict[str, object] = {
            "doc_id": doc_id,
            "norm": norm,
            "title": doc_id,
            "url": "",
            "vector": vector,
        }
        if doc_id in page_metadata:
            document_entry.update(page_metadata[doc_id])
        documents[doc_id] = document_entry

        for term, idf in doc_idf.items():
            idf_by_term.setdefault(term, idf)

        for term in vector.keys():
            postings.setdefault(term, []).append(doc_id)

    output_payload = {
        "source_dir": str(input_dir),
        "documents": documents,
        "idf": idf_by_term,
        "postings": postings,
    }

    output_path = Path(args.output)
    output_path.write_text(
        json.dumps(output_payload, ensure_ascii=False, sort_keys=True),
        encoding="utf-8",
    )

    print(f"Docs: {len(documents)}")
    print(f"Terms: {len(idf_by_term)}")
    print(f"Wrote {output_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

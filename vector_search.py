#!/usr/bin/env python3
"""Vector search over a prebuilt TF-IDF index."""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Set

try:
    import pymorphy2  # type: ignore
except Exception:  # pragma: no cover - optional
    pymorphy2 = None

RUS_WORD_RE = re.compile(r"[А-Яа-яЁё]+")

STOPWORDS: Set[str] = {
    "и", "в", "во", "не", "что", "он", "на", "я", "с", "со", "как", "а", "то", "все", "она",
    "так", "его", "но", "да", "ты", "к", "у", "же", "вы", "за", "бы", "по", "только", "ее",
    "мне", "было", "вот", "от", "меня", "еще", "нет", "о", "из", "ему", "теперь", "когда", "даже",
    "ну", "вдруг", "ли", "если", "уже", "или", "ни", "быть", "был", "него", "до", "вас", "нибудь",
    "опять", "уж", "вам", "ведь", "там", "потом", "себя", "ничего", "ей", "может", "они", "тут",
    "где", "есть", "надо", "ней", "для", "мы", "тебя", "их", "чем", "была", "сам", "чтоб", "без",
    "будто", "чего", "раз", "тоже", "себе", "под", "будет", "ж", "тогда", "кто", "этот", "того",
    "потому", "этого", "какой", "совсем", "ним", "здесь", "этом", "один", "почти", "мой", "тем",
    "чтобы", "нее", "сейчас", "были", "куда", "зачем", "всех", "никогда", "можно", "при", "наконец",
    "два", "об", "другой", "хоть", "после", "над", "больше", "тот", "через", "эти", "нас", "про",
    "всего", "них", "какая", "много", "разве", "три", "эту", "моя", "впрочем", "хорошо", "свою",
    "этой", "перед", "иногда", "лучше", "чуть", "том", "нельзя", "такой", "им", "более", "всегда",
    "конечно", "всю", "между",
    "либо", "или", "ни", "не", "да", "нет", "пусть", "пускай", "давай", "будь", "разве", "ли", "же",
    "то", "это", "эти", "эта", "этот", "этого", "этому", "этим", "этой", "этом", "этими", "эту",
}

FILTER_POS = {"CONJ", "PREP", "PRCL", "INTJ", "NUMR"}
MORPH = pymorphy2.MorphAnalyzer() if pymorphy2 else None


def load_vector_index(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def analyze_token(cache: Dict[str, tuple[str, str | None]], token: str) -> tuple[str, str | None]:
    if token in cache:
        return cache[token]

    if MORPH is None:
        cache[token] = (token, None)
        return cache[token]

    parse = MORPH.parse(token)[0]
    lemma = parse.normal_form or token
    pos = parse.tag.POS
    cache[token] = (lemma, pos)
    return cache[token]


def normalize_query(query: str, cache: Dict[str, tuple[str, str | None]]) -> List[str]:
    lemmas: List[str] = []
    for raw in RUS_WORD_RE.findall(query):
        token = raw.lower()
        if len(token) < 2:
            continue
        if token in STOPWORDS:
            continue
        lemma, pos = analyze_token(cache, token)
        if pos in FILTER_POS:
            continue
        lemmas.append(lemma)
    return lemmas


def build_query_vector(query_terms: List[str], idf_by_term: Dict[str, float]) -> Dict[str, float]:
    counts = Counter(term for term in query_terms if term in idf_by_term)
    total_terms = sum(counts.values())
    if total_terms == 0:
        return {}

    vector: Dict[str, float] = {}
    for term, count in counts.items():
        idf = idf_by_term.get(term, 0.0)
        weight = (count / total_terms) * idf
        if weight > 0.0:
            vector[term] = weight

    return vector


def vector_norm(vector: Dict[str, float]) -> float:
    return math.sqrt(sum(weight * weight for weight in vector.values()))


def search(
    query_vector: Dict[str, float],
    documents: Dict[str, dict],
    postings: Dict[str, List[str]],
    top_k: int,
    min_score: float,
) -> List[dict]:
    if not query_vector:
        return []

    candidate_docs: Set[str] = set()
    for term in query_vector.keys():
        candidate_docs.update(postings.get(term, []))

    query_norm = vector_norm(query_vector)
    if query_norm == 0.0:
        return []

    results: List[dict] = []
    for doc_id in candidate_docs:
        doc_info = documents.get(doc_id, {})
        doc_vector = doc_info.get("vector", {})
        doc_norm = float(doc_info.get("norm", 0.0))
        if not isinstance(doc_vector, dict) or doc_norm == 0.0:
            continue

        dot_product = 0.0
        matched_terms: List[str] = []
        for term, weight in query_vector.items():
            doc_weight = doc_vector.get(term, 0.0)
            if doc_weight:
                dot_product += weight * doc_weight
                matched_terms.append(term)

        if dot_product == 0.0:
            continue

        score = dot_product / (query_norm * doc_norm)
        if score < min_score:
            continue

        results.append(
            {
                "doc_id": doc_id,
                "score": score,
                "title": doc_info.get("title", doc_id),
                "url": doc_info.get("url", ""),
                "matched_terms": matched_terms,
            }
        )

    results.sort(key=lambda item: (-item["score"], item["doc_id"]))
    return results[:top_k]


def search_query(
    index_data: dict[str, Any],
    query: str,
    top_k: int = 10,
    min_score: float = 0.0,
) -> dict[str, Any]:
    cache: Dict[str, tuple[str, str | None]] = {}
    query_terms = normalize_query(query, cache)
    if not query_terms:
        return {
            "query_terms": [],
            "query_vector": {},
            "results": [],
            "message": "Empty query after normalization",
        }

    documents = index_data.get("documents", {})
    postings = index_data.get("postings", {})
    raw_idf = index_data.get("idf", {})
    idf_by_term = {term: float(value) for term, value in raw_idf.items()}

    query_vector = build_query_vector(query_terms, idf_by_term)
    if not query_vector:
        return {
            "query_terms": query_terms,
            "query_vector": {},
            "results": [],
            "message": "No query lemmas were found in the index.",
        }

    results = search(
        query_vector=query_vector,
        documents=documents,
        postings=postings,
        top_k=top_k,
        min_score=min_score,
    )
    return {
        "query_terms": query_terms,
        "query_vector": query_vector,
        "results": results,
        "message": "",
    }


def print_results(results: List[dict]) -> None:
    if not results:
        print("No documents matched the query.")
        return

    for rank, item in enumerate(results, start=1):
        print(f"{rank}. score={item['score']:.6f} doc={item['doc_id']} title={item['title']}")
        if item["url"]:
            print(f"   url: {item['url']}")
        if item["matched_terms"]:
            print(f"   matched lemmas: {', '.join(item['matched_terms'])}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Vector search over a prebuilt TF-IDF index")
    parser.add_argument(
        "--index",
        type=str,
        default="vector_index.json",
        help="Path to vector search index JSON",
    )
    parser.add_argument(
        "--query",
        type=str,
        default="",
        help="Query string (if empty, read from stdin)",
    )
    parser.add_argument(
        "--top-k",
        type=int,
        default=10,
        help="How many results to print",
    )
    parser.add_argument(
        "--min-score",
        type=float,
        default=0.0,
        help="Hide results below this cosine similarity",
    )

    args = parser.parse_args()

    index_path = Path(args.index)
    if not index_path.exists():
        print(f"Index file not found: {index_path}", file=sys.stderr)
        return 2

    query = args.query.strip()
    if not query:
        print("Enter query:")
        query = sys.stdin.readline().strip()

    index_data = load_vector_index(index_path)
    payload = search_query(
        index_data=index_data,
        query=query,
        top_k=args.top_k,
        min_score=args.min_score,
    )
    if payload["message"] == "Empty query after normalization":
        print(payload["message"], file=sys.stderr)
        return 1
    if payload["message"] and not payload["results"]:
        print(payload["message"])
        return 0

    print_results(payload["results"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

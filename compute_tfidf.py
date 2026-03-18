#!/usr/bin/env python3
"""Compute TF-IDF for terms and lemmas per document.

Outputs:
- tfidf_terms_by_page/<doc>.txt: <term> <idf> <tf-idf>
- tfidf_lemmas_by_page/<doc>.txt: <lemma> <idf> <tf-idf>
"""

from __future__ import annotations

import argparse
import math
import re
import sys
from collections import Counter, defaultdict
from html.parser import HTMLParser
from pathlib import Path
from typing import Dict, Iterable, List, Set

import pymorphy2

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
    # extra common function words
    "либо", "или", "ни", "не", "да", "нет", "пусть", "пускай", "давай", "будь", "разве", "ли", "же",
    "то", "это", "эти", "эта", "этот", "этого", "этому", "этим", "этой", "этом", "этими", "эту",
}

FILTER_POS = {"CONJ", "PREP", "PRCL", "INTJ", "NUMR"}


class HTMLTextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self._chunks: List[str] = []
        self._skip_depth = 0

    def handle_starttag(self, tag: str, attrs) -> None:
        if tag in {"script", "style", "noscript"}:
            self._skip_depth += 1

    def handle_endtag(self, tag: str) -> None:
        if tag in {"script", "style", "noscript"} and self._skip_depth > 0:
            self._skip_depth -= 1

    def handle_data(self, data: str) -> None:
        if self._skip_depth == 0:
            self._chunks.append(data)

    def get_text(self) -> str:
        return " ".join(self._chunks)


def extract_text(html: str) -> str:
    parser = HTMLTextExtractor()
    parser.feed(html)
    return parser.get_text()


def iter_html_files(input_dir: Path) -> Iterable[Path]:
    for path in sorted(input_dir.iterdir()):
        if path.is_file():
            yield path


def load_terms(path: Path) -> Set[str]:
    return {line.strip() for line in path.read_text(encoding="utf-8").splitlines() if line.strip()}


def load_lemmas(path: Path) -> Set[str]:
    lemmas: Set[str] = set()
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        lemma = line.split()[0]
        if lemma:
            lemmas.add(lemma)
    return lemmas


def analyze_token(morph: pymorphy2.MorphAnalyzer, cache: dict[str, tuple[str, str | None]], token: str) -> tuple[str, str | None]:
    if token in cache:
        return cache[token]
    parse = morph.parse(token)[0]
    lemma = parse.normal_form or token
    pos = parse.tag.POS
    cache[token] = (lemma, pos)
    return lemma, pos


def compute_doc_counts(
    path: Path,
    morph: pymorphy2.MorphAnalyzer,
    cache: dict[str, tuple[str, str | None]],
    terms_vocab: Set[str],
    lemmas_vocab: Set[str],
) -> tuple[Counter[str], Counter[str], int]:
    data = path.read_bytes()
    text = data.decode("utf-8", errors="ignore")
    visible = extract_text(text)

    term_counts: Counter[str] = Counter()
    lemma_counts: Counter[str] = Counter()
    total_terms = 0

    for raw in RUS_WORD_RE.findall(visible):
        token = raw.lower()
        if len(token) < 2:
            continue
        if token in STOPWORDS:
            continue

        lemma, pos = analyze_token(morph, cache, token)
        if pos in FILTER_POS:
            continue

        # term counts
        if token in terms_vocab:
            term_counts[token] += 1
        # lemma counts
        if lemma in lemmas_vocab:
            lemma_counts[lemma] += 1

        total_terms += 1

    return term_counts, lemma_counts, total_terms


def compute_idf(doc_counts: Dict[str, Counter[str]], n_docs: int) -> Dict[str, float]:
    df: Dict[str, int] = defaultdict(int)
    for counts in doc_counts.values():
        for term in counts.keys():
            df[term] += 1
    idf: Dict[str, float] = {}
    for term, freq in df.items():
        if freq == 0:
            idf[term] = 0.0
        else:
            idf[term] = math.log(n_docs / freq)
    return idf


def write_tfidf(
    output_path: Path,
    counts: Counter[str],
    idf: Dict[str, float],
    total_terms: int,
) -> None:
    lines: List[str] = []
    if total_terms == 0:
        output_path.write_text("", encoding="utf-8")
        return

    for term in sorted(counts.keys()):
        tf = counts[term] / total_terms
        idf_value = idf.get(term, 0.0)
        tf_idf = tf * idf_value
        lines.append(f"{term} {idf_value:.6f} {tf_idf:.6f}")

    output_path.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description="Compute TF-IDF per document for terms and lemmas")
    parser.add_argument("--input-dir", type=str, default="dump", help="Directory with HTML files")
    parser.add_argument("--terms", type=str, default="tokens.txt", help="Terms list file")
    parser.add_argument("--lemmas", type=str, default="lemmatized_tokens.txt", help="Lemmas list file")
    parser.add_argument("--out-terms", type=str, default="tfidf_terms_by_page", help="Output dir for term TF-IDF")
    parser.add_argument("--out-lemmas", type=str, default="tfidf_lemmas_by_page", help="Output dir for lemma TF-IDF")

    args = parser.parse_args()

    input_dir = Path(args.input_dir)
    if not input_dir.exists() or not input_dir.is_dir():
        print(f"Input directory not found: {input_dir}", file=sys.stderr)
        return 2

    terms_vocab = load_terms(Path(args.terms))
    lemmas_vocab = load_lemmas(Path(args.lemmas))

    out_terms_dir = Path(args.out_terms)
    out_lemmas_dir = Path(args.out_lemmas)
    out_terms_dir.mkdir(parents=True, exist_ok=True)
    out_lemmas_dir.mkdir(parents=True, exist_ok=True)

    morph = pymorphy2.MorphAnalyzer()
    cache: dict[str, tuple[str, str | None]] = {}

    term_counts_by_doc: Dict[str, Counter[str]] = {}
    lemma_counts_by_doc: Dict[str, Counter[str]] = {}
    total_terms_by_doc: Dict[str, int] = {}

    files = list(iter_html_files(input_dir))
    for path in files:
        doc_id = path.stem
        term_counts, lemma_counts, total_terms = compute_doc_counts(
            path, morph, cache, terms_vocab, lemmas_vocab
        )
        term_counts_by_doc[doc_id] = term_counts
        lemma_counts_by_doc[doc_id] = lemma_counts
        total_terms_by_doc[doc_id] = total_terms

    n_docs = len(files)
    term_idf = compute_idf(term_counts_by_doc, n_docs)
    lemma_idf = compute_idf(lemma_counts_by_doc, n_docs)

    for doc_id in term_counts_by_doc.keys():
        write_tfidf(
            out_terms_dir / f"{doc_id}.txt",
            term_counts_by_doc[doc_id],
            term_idf,
            total_terms_by_doc[doc_id],
        )
        write_tfidf(
            out_lemmas_dir / f"{doc_id}.txt",
            lemma_counts_by_doc[doc_id],
            lemma_idf,
            total_terms_by_doc[doc_id],
        )

    print(f"Docs: {n_docs}")
    print(f"Wrote {out_terms_dir} and {out_lemmas_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

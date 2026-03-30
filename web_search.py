#!/usr/bin/env python3
"""Simple web UI for vector search."""

from __future__ import annotations

import argparse
import html
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

from vector_search import load_vector_index, search_query


def render_page(query: str, payload: dict[str, Any], top_k: int) -> str:
    safe_query = html.escape(query)
    results = payload["results"]
    message = payload["message"]
    query_terms = payload["query_terms"]

    summary = ""
    if query:
        if results:
            summary = (
                f"<p class='summary'>Найдено <strong>{len(results)}</strong> результатов. "
                f"Ранжирование: косинусная близость TF-IDF, показаны топ-{top_k}.</p>"
            )
        else:
            text = html.escape(message or "По запросу ничего не найдено.")
            summary = f"<p class='summary empty'>{text}</p>"

    term_badges = ""
    if query_terms:
        badge_html = "".join(
            f"<span class='badge'>{html.escape(term)}</span>" for term in query_terms
        )
        term_badges = (
            "<div class='query-terms'>"
            "<span class='query-terms-label'>Леммы запроса</span>"
            f"{badge_html}"
            "</div>"
        )

    result_cards = ""
    for rank, item in enumerate(results, start=1):
        matched = "".join(
            f"<span class='badge badge-soft'>{html.escape(term)}</span>"
            for term in item["matched_terms"]
        )
        matched_block = (
            "<div class='matched'>"
            "<span class='matched-label'>Совпавшие леммы</span>"
            f"{matched}"
            "</div>"
            if matched
            else ""
        )

        title = html.escape(str(item["title"]))
        url = html.escape(str(item["url"]))
        doc_id = html.escape(str(item["doc_id"]))
        score = float(item["score"])
        result_cards += f"""
        <article class="result-card">
          <div class="result-rank">{rank:02d}</div>
          <div class="result-body">
            <div class="result-meta">
              <span class="doc-id">doc {doc_id}</span>
              <span class="score">score {score:.6f}</span>
            </div>
            <h2 class="result-title"><a href="{url}" target="_blank" rel="noopener noreferrer">{title}</a></h2>
            <p class="result-url"><a href="{url}" target="_blank" rel="noopener noreferrer">{url}</a></p>
            {matched_block}
          </div>
        </article>
        """

    if not result_cards:
        result_cards = """
        <div class="empty-state">
          <h2>Готово к поиску</h2>
          <p>Введите запрос выше, и интерфейс покажет ранжированные топ-10 результатов.</p>
        </div>
        """

    return f"""<!doctype html>
<html lang="ru">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Vector Search</title>
  <style>
    :root {{
      --bg: #f2ece2;
      --panel: rgba(255, 249, 240, 0.9);
      --panel-strong: #fffdf8;
      --ink: #1f2430;
      --muted: #6f6a63;
      --accent: #b24c2f;
      --accent-deep: #7f2d1c;
      --line: rgba(31, 36, 48, 0.1);
      --shadow: 0 22px 60px rgba(64, 39, 20, 0.14);
      --badge: #efe0d0;
      --badge-soft: #f7efe6;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      min-height: 100vh;
      font-family: "Avenir Next", "Trebuchet MS", "Segoe UI", sans-serif;
      color: var(--ink);
      background:
        radial-gradient(circle at top left, rgba(178, 76, 47, 0.18), transparent 30%),
        radial-gradient(circle at 80% 20%, rgba(127, 45, 28, 0.12), transparent 24%),
        linear-gradient(180deg, #f7f1e8 0%, var(--bg) 55%, #ebe3d6 100%);
    }}
    .shell {{
      max-width: 1040px;
      margin: 0 auto;
      padding: 32px 18px 48px;
    }}
    .hero {{
      background: var(--panel);
      border: 1px solid rgba(255, 255, 255, 0.55);
      border-radius: 28px;
      box-shadow: var(--shadow);
      padding: 28px;
      backdrop-filter: blur(10px);
    }}
    .eyebrow {{
      display: inline-block;
      margin: 0 0 14px;
      letter-spacing: 0.14em;
      text-transform: uppercase;
      font-size: 12px;
      color: var(--accent-deep);
    }}
    h1 {{
      margin: 0;
      font-family: Georgia, "Times New Roman", serif;
      font-size: clamp(34px, 6vw, 58px);
      line-height: 0.95;
      font-weight: 700;
    }}
    .subtitle {{
      max-width: 720px;
      margin: 16px 0 0;
      color: var(--muted);
      font-size: 18px;
      line-height: 1.55;
    }}
    .search-form {{
      margin-top: 26px;
      display: grid;
      grid-template-columns: 1fr auto;
      gap: 14px;
    }}
    .search-input {{
      width: 100%;
      padding: 18px 20px;
      border-radius: 18px;
      border: 1px solid var(--line);
      background: var(--panel-strong);
      font-size: 18px;
      color: var(--ink);
      box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.6);
    }}
    .search-button {{
      padding: 0 24px;
      border: 0;
      border-radius: 18px;
      background: linear-gradient(135deg, var(--accent) 0%, var(--accent-deep) 100%);
      color: #fff9f4;
      font-size: 16px;
      font-weight: 700;
      cursor: pointer;
    }}
    .summary {{
      margin: 18px 0 0;
      color: var(--muted);
    }}
    .summary.empty {{
      color: var(--accent-deep);
    }}
    .query-terms {{
      margin-top: 18px;
      display: flex;
      gap: 10px;
      flex-wrap: wrap;
      align-items: center;
    }}
    .query-terms-label,
    .matched-label {{
      font-size: 13px;
      text-transform: uppercase;
      letter-spacing: 0.08em;
      color: var(--muted);
      margin-right: 4px;
    }}
    .badge {{
      display: inline-flex;
      align-items: center;
      padding: 6px 11px;
      border-radius: 999px;
      background: var(--badge);
      color: var(--accent-deep);
      font-size: 14px;
    }}
    .badge-soft {{
      background: var(--badge-soft);
      color: var(--ink);
    }}
    .results {{
      margin-top: 28px;
      display: grid;
      gap: 16px;
    }}
    .result-card {{
      display: grid;
      grid-template-columns: 72px 1fr;
      gap: 16px;
      padding: 20px;
      border-radius: 24px;
      background: rgba(255, 253, 248, 0.88);
      border: 1px solid rgba(255, 255, 255, 0.65);
      box-shadow: 0 12px 30px rgba(64, 39, 20, 0.08);
    }}
    .result-rank {{
      width: 52px;
      height: 52px;
      border-radius: 16px;
      display: grid;
      place-items: center;
      background: linear-gradient(135deg, #f0d0b7 0%, #efb08f 100%);
      color: var(--accent-deep);
      font-weight: 800;
      font-size: 18px;
    }}
    .result-meta {{
      display: flex;
      gap: 12px;
      flex-wrap: wrap;
      font-size: 13px;
      text-transform: uppercase;
      letter-spacing: 0.08em;
      color: var(--muted);
    }}
    .result-title {{
      margin: 10px 0 8px;
      font-family: Georgia, "Times New Roman", serif;
      font-size: clamp(24px, 3vw, 32px);
      line-height: 1.08;
    }}
    .result-title a,
    .result-url a {{
      color: inherit;
      text-decoration: none;
    }}
    .result-title a:hover,
    .result-url a:hover {{
      text-decoration: underline;
    }}
    .result-url {{
      margin: 0;
      color: var(--muted);
      word-break: break-word;
    }}
    .matched {{
      margin-top: 14px;
      display: flex;
      gap: 10px;
      flex-wrap: wrap;
      align-items: center;
    }}
    .empty-state {{
      padding: 26px;
      border-radius: 24px;
      background: rgba(255, 253, 248, 0.72);
      border: 1px dashed rgba(127, 45, 28, 0.25);
      color: var(--muted);
    }}
    .empty-state h2 {{
      margin: 0 0 10px;
      font-family: Georgia, "Times New Roman", serif;
      color: var(--ink);
    }}
    @media (max-width: 720px) {{
      .search-form {{
        grid-template-columns: 1fr;
      }}
      .search-button {{
        min-height: 56px;
      }}
      .result-card {{
        grid-template-columns: 1fr;
      }}
    }}
  </style>
</head>
<body>
  <main class="shell">
    <section class="hero">
      <p class="eyebrow">Task 6 · Web Search</p>
      <h1>Медицинский векторный поиск</h1>
      <p class="subtitle">Веб-интерфейс к тематическому медицинскому TF-IDF индексу с лемматизацией запроса, косинусным ранжированием и выводом топ-10 наиболее релевантных документов.</p>
      <form class="search-form" method="get" action="/">
        <input class="search-input" type="text" name="q" value="{safe_query}" placeholder="Например: сердце человека, биопсия, симптом никольского" autocomplete="off">
        <button class="search-button" type="submit">Искать</button>
      </form>
      {summary}
      {term_badges}
    </section>
    <section class="results">
      {result_cards}
    </section>
  </main>
</body>
</html>
"""


def make_handler(index_data: dict[str, Any], top_k: int):
    class SearchHandler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802
            parsed = urlparse(self.path)
            if parsed.path != "/":
                self.send_error(HTTPStatus.NOT_FOUND, "Page not found")
                return

            params = parse_qs(parsed.query)
            query = params.get("q", [""])[0].strip()
            payload = {"query_terms": [], "results": [], "message": ""}
            if query:
                payload = search_query(index_data=index_data, query=query, top_k=top_k)

            document = render_page(query=query, payload=payload, top_k=top_k).encode("utf-8")
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(document)))
            self.end_headers()
            self.wfile.write(document)

        def log_message(self, format: str, *args: Any) -> None:
            return

    return SearchHandler


def main() -> int:
    parser = argparse.ArgumentParser(description="Run the vector search web interface")
    parser.add_argument(
        "--index",
        type=str,
        default="vector_index.json",
        help="Path to vector search index JSON",
    )
    parser.add_argument(
        "--host",
        type=str,
        default="127.0.0.1",
        help="Host to bind the HTTP server to",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=8000,
        help="Port to bind the HTTP server to",
    )
    parser.add_argument(
        "--top-k",
        type=int,
        default=10,
        help="How many ranked results to display",
    )

    args = parser.parse_args()

    index_path = Path(args.index)
    if not index_path.exists():
        raise SystemExit(f"Index file not found: {index_path}")

    index_data = load_vector_index(index_path)
    server = ThreadingHTTPServer((args.host, args.port), make_handler(index_data, args.top_k))
    print(f"Web search running on http://{args.host}:{args.port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping web search server")
    finally:
        server.server_close()

    return 0


if __name__ == "__main__":
    raise SystemExit(main())

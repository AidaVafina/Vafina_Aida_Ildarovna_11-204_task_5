#!/usr/bin/env python3
"""Generate a list of URLs for crawling.

Supports:
- medical: themed collection from Russian Wikipedia medical categories
- random: random pages from a selected Wikipedia language edition
"""

from __future__ import annotations

import argparse
import sys
import time
from collections import deque
from typing import Iterable, List
from urllib.parse import quote

import requests

WIKIPEDIA_API = "https://ru.wikipedia.org/w/api.php"

MEDICAL_CATEGORY_CONFIG: list[tuple[str, int]] = [
    ("Категория:Анатомия человека", 30),
    ("Категория:Заболевания", 25),
    ("Категория:Симптомы", 15),
    ("Категория:Медицинская диагностика", 15),
    ("Категория:Медицинские процедуры", 15),
]

MEDICAL_PRIORITY_TITLES = [
    "Анатомия человека",
    "Органы человека",
    "Сердце человека",
    "Лёгкие человека",
    "Почка человека",
    "Гортань",
    "Миокард",
    "Молочная железа",
    "Лимфатическая система",
    "Дыхательная система человека",
    "Нервная система человека",
    "Пищеварительная система человека",
    "Репродуктивная система человека",
    "Медицинская диагностика",
    "Диагноз",
    "Биопсия",
    "Биопсия лёгких",
    "Искусственное дыхание",
    "Симптом",
    "Симптом Никольского",
]

MEDICAL_EXCLUDED_TITLES = {
    "Анатомический манекен",
    "Анатомический театр",
    "Витрувианский человек",
    "Пластическая анатомия",
    "Terminologia Anatomica",
    "Урок анатомии доктора Деймана",
    "Урок анатомии доктора Тульпа",
    "Урок анатомии Фредерика Рюйша (Баккер)",
}


def build_session() -> requests.Session:
    session = requests.Session()
    session.headers.update(
        {
            "User-Agent": "oip-crawler/1.0 (+https://example.com; educational)"
        }
    )
    return session


def get_json(
    session: requests.Session,
    url: str,
    params: dict[str, object],
    timeout: float,
    retries: int,
) -> dict:
    last_exc: Exception | None = None
    for attempt in range(1, retries + 1):
        try:
            resp = session.get(url, params=params, timeout=timeout)
            resp.raise_for_status()
            return resp.json()
        except Exception as exc:
            last_exc = exc
            if attempt < retries:
                time.sleep(1.0)
    raise RuntimeError(f"Request failed: {last_exc}") from last_exc


def fetch_random_titles(lang: str, count: int, delay: float, timeout: float, retries: int) -> List[str]:
    titles: List[str] = []
    remaining = count
    session = build_session()

    # MediaWiki API allows up to 500 random pages per request for bots.
    # We chunk to stay within limits.
    while remaining > 0:
        batch = min(remaining, 500)
        data = get_json(
            session=session,
            url=f"https://{lang}.wikipedia.org/w/api.php",
            params={
                "action": "query",
                "format": "json",
                "list": "random",
                "rnnamespace": 0,
                "rnlimit": batch,
            },
            timeout=timeout,
            retries=retries,
        )
        random_items = data.get("query", {}).get("random", [])
        for item in random_items:
            title = item.get("title")
            if title:
                titles.append(title)
        remaining = count - len(titles)
        if remaining > 0 and delay > 0:
            time.sleep(delay)

    return titles[:count]


def iter_category_members(
    session: requests.Session,
    category: str,
    timeout: float,
    retries: int,
) -> Iterable[dict]:
    cmcontinue: str | None = None

    while True:
        params: dict[str, object] = {
            "action": "query",
            "format": "json",
            "list": "categorymembers",
            "cmtitle": category,
            "cmlimit": 500,
        }
        if cmcontinue:
            params["cmcontinue"] = cmcontinue

        data = get_json(
            session=session,
            url=WIKIPEDIA_API,
            params=params,
            timeout=timeout,
            retries=retries,
        )
        for item in data.get("query", {}).get("categorymembers", []):
            yield item

        cmcontinue = data.get("continue", {}).get("cmcontinue")
        if not cmcontinue:
            break


def collect_titles_from_category(
    session: requests.Session,
    root_category: str,
    target_count: int,
    timeout: float,
    retries: int,
    max_depth: int = 2,
) -> List[str]:
    queue = deque([(root_category, 0)])
    seen_categories: set[str] = set()
    titles: List[str] = []
    seen_titles: set[str] = set()

    while queue and len(titles) < target_count:
        category, depth = queue.popleft()
        if category in seen_categories or depth > max_depth:
            continue
        seen_categories.add(category)

        for item in iter_category_members(session, category, timeout, retries):
            ns = item.get("ns")
            title = item.get("title")
            if not isinstance(title, str):
                continue

            if ns == 0 and title not in seen_titles and title not in MEDICAL_EXCLUDED_TITLES:
                seen_titles.add(title)
                titles.append(title)
                if len(titles) >= target_count:
                    break
            elif ns == 14:
                queue.append((title, depth + 1))

    return titles


def fetch_medical_titles(count: int, delay: float, timeout: float, retries: int) -> List[str]:
    session = build_session()
    titles: List[str] = []
    seen: set[str] = set()

    for title in MEDICAL_PRIORITY_TITLES:
        if title not in seen:
            seen.add(title)
            titles.append(title)
            if len(titles) >= count:
                return titles[:count]

    for root_category, quota in MEDICAL_CATEGORY_CONFIG:
        collected = collect_titles_from_category(
            session=session,
            root_category=root_category,
            target_count=quota,
            timeout=timeout,
            retries=retries,
        )
        for title in collected:
            if title in seen:
                continue
            seen.add(title)
            titles.append(title)
            if len(titles) >= count:
                return titles[:count]
        if delay > 0:
            time.sleep(delay)

    if len(titles) < count:
        for root_category, _quota in MEDICAL_CATEGORY_CONFIG:
            collected = collect_titles_from_category(
                session=session,
                root_category=root_category,
                target_count=count,
                timeout=timeout,
                retries=retries,
                max_depth=3,
            )
            for title in collected:
                if title in seen:
                    continue
                seen.add(title)
                titles.append(title)
                if len(titles) >= count:
                    return titles[:count]

    if len(titles) < count:
        raise RuntimeError(
            f"Failed to collect enough medical pages: got {len(titles)}, need {count}"
        )

    return titles[:count]


def titles_to_urls(lang: str, titles: List[str]) -> List[str]:
    urls: List[str] = []
    for title in titles:
        # Wikipedia titles use spaces; convert to underscores and URL-encode.
        safe_title = quote(title.replace(" ", "_"))
        urls.append(f"https://{lang}.wikipedia.org/wiki/{safe_title}")
    return urls


def main() -> int:
    parser = argparse.ArgumentParser(description="Prepare a list of URLs to crawl")
    parser.add_argument("--count", type=int, default=100, help="How many URLs to generate")
    parser.add_argument("--lang", type=str, default="ru", help="Wikipedia language code")
    parser.add_argument("--output", type=str, default="urls.txt", help="Output file")
    parser.add_argument(
        "--topic",
        type=str,
        default="medical",
        choices=["medical", "random"],
        help="Which collection to generate",
    )
    parser.add_argument(
        "--delay",
        type=float,
        default=0.2,
        help="Delay between API requests (seconds)",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=30.0,
        help="Request timeout (seconds)",
    )
    parser.add_argument(
        "--retries",
        type=int,
        default=3,
        help="Retry failed API requests this many times",
    )

    args = parser.parse_args()

    if args.count <= 0:
        print("--count must be positive", file=sys.stderr)
        return 2

    try:
        if args.topic == "medical":
            titles = fetch_medical_titles(args.count, args.delay, args.timeout, args.retries)
        else:
            titles = fetch_random_titles(args.lang, args.count, args.delay, args.timeout, args.retries)
    except RuntimeError as exc:
        print(str(exc), file=sys.stderr)
        return 1

    urls = titles_to_urls(args.lang, titles)

    with open(args.output, "w", encoding="utf-8") as f:
        for url in urls:
            f.write(url + "\n")

    print(f"Topic: {args.topic}")
    print(f"Wrote {len(urls)} URLs to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

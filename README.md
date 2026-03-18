# Task 3 — Inverted Index and Boolean Search

Реализация 3‑го задания:
1. Построение инвертированного индекса терминов.
2. Булев поиск с операторами `AND`, `OR`, `NOT` и поддержкой скобок.
3. Слова запроса лемматизируются перед поиском.

## Что уже есть в репозитории
- `lemmas_by_page/` — леммы по каждой странице (вход для построения индекса)
- `inverted_index.txt` — готовый инвертированный индекс
- `build_inverted_index.py` — сборка индекса
- `boolean_search.py` — булев поиск

## Запуск (если нужно пересчитать)
Требования:
- Python 3.10+
- `pymorphy2` для лемматизации запроса

Установка зависимостей:
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Построить индекс:
```bash
python build_inverted_index.py --input-dir lemmas_by_page --output inverted_index.txt
```

Булев поиск:
```bash
python boolean_search.py --index inverted_index.txt --query "(Клеопатра AND Цезарь) OR (Антоний AND Цицерон) OR Помпей"
```

Можно запускать без `--query` — тогда строка запроса будет прочитана из stdin.

## Формат инвертированного индекса
`inverted_index.txt` содержит строки вида:
```
<термин>\t<doc1> <doc2> <doc3> ...
```
Где `<doc>` — это идентификатор страницы (имя файла без расширения), например `0001`.

## Проверка без запуска кода
Если преподавателю нужно только посмотреть результат, достаточно открыть:
- `inverted_index.txt`

# Task 4 — TF-IDF по терминам и леммам

## Что делает
- Считает TF и TF‑IDF для каждого термина в каждом документе.
- Считает TF и TF‑IDF для каждой леммы в каждом документе.
- Формат строк в выходных файлах: `<термин> <idf> <tf-idf>`.

## Запуск
```bash
python compute_tfidf.py --input-dir dump --terms tokens.txt --lemmas lemmatized_tokens.txt --out-terms tfidf_terms_by_page --out-lemmas tfidf_lemmas_by_page
```

## Выходные файлы
- `tfidf_terms_by_page/0001.txt` — TF‑IDF для терминов страницы `0001`
- `tfidf_lemmas_by_page/0001.txt` — TF‑IDF для лемм страницы `0001`

## Проверка без запуска кода
Если преподавателю нужно только посмотреть результат:
- `tfidf_terms_by_page/`
- `tfidf_lemmas_by_page/`

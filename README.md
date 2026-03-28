# Task 5 — Векторный поиск по TF-IDF индексу

## Что делает
- Строит единый векторный индекс по файлам `tfidf_lemmas_by_page/`.
- Лемматизирует запрос.
- Считает TF-IDF-вектор запроса.
- Находит наиболее похожие документы по косинусной близости.
- Показывает `doc_id`, score, заголовок страницы и URL.

## Запуск
Собрать векторный индекс:
```bash
python build_vector_index.py --input-dir tfidf_lemmas_by_page --pages index.txt --output vector_index.json
```

Выполнить поиск:
```bash
python vector_search.py --index vector_index.json --query "римская битва карфаген" --top-k 5
```

Можно запускать без `--query` — тогда строка запроса будет прочитана из stdin.

## Выходные файлы
- `vector_index.json` — готовый индекс для векторного поиска
- `vector_search.py` — CLI-поиск по индексу
- `build_vector_index.py` — сборка индекса из `tfidf_lemmas_by_page/`

## Проверка без запуска кода
Если преподавателю нужно только посмотреть результат:
- `vector_search.py`
- `build_vector_index.py`
- `vector_index.json`

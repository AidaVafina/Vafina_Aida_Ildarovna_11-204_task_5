# Medical Search Project

Проект переделан под предметную область медицины. Поисковая система работает по коллекции из 100 медицинских страниц русской Википедии: анатомия человека, заболевания, симптомы, диагностика и медицинские процедуры.

## Что делает
- Генерирует тематический список из 100 медицинских URL.
- Скачивает страницы и строит медицинский корпус документов.
- Лемматизирует тексты и считает TF-IDF.
- Строит векторный индекс документов.
- Выполняет ранжированный поиск по косинусной близости.
- Показывает топ-10 результатов через CLI и WEB интерфейс.

## Текущая коллекция
- `urls.txt` — 100 медицинских URL для тематического корпуса
- `index.txt` — соответствие `doc_id -> URL`
- `vector_index.json` — готовый индекс для поиска

## Пересборка медицинского корпуса
Сгенерировать тематический список URL:
```bash
python prepare_list.py --topic medical --count 100 --output urls.txt
```

Скачать страницы:
```bash
python crawler.py --input urls.txt --output-dir dump --index index.txt --max-pages 100
```

Подготовить токены, леммы и индексы:
```bash
python process_texts.py --input-dir dump --tokens tokens.txt --lemmas lemmatized_tokens.txt --per-page-tokens-dir tokens_by_page --per-page-lemmas-dir lemmas_by_page
python build_inverted_index.py --input-dir lemmas_by_page --output inverted_index.txt
python compute_tfidf.py --input-dir dump --terms tokens.txt --lemmas lemmatized_tokens.txt --out-terms tfidf_terms_by_page --out-lemmas tfidf_lemmas_by_page
python build_vector_index.py --input-dir tfidf_lemmas_by_page --pages index.txt --output vector_index.json
```

## CLI поиск
```bash
python vector_search.py --index vector_index.json --query "сердце человека" --top-k 10
```

Примеры запросов:
- `сердце человека`
- `лёгкие человека`
- `нервная система`
- `симптом никольского`
- `биопсия`
- `медицинская диагностика`

## WEB интерфейс
```bash
python web_search.py --index vector_index.json --host 127.0.0.1 --port 8000 --top-k 10
```

После запуска откройте в браузере:
```text
http://127.0.0.1:8000
```

WEB интерфейс использует тот же ранжированный векторный поиск, что и CLI, и показывает топ-10 медицинских результатов по введённому запросу.

## Основные файлы
- `prepare_list.py` — генерация медицинского списка URL
- `crawler.py` — загрузка страниц
- `process_texts.py` — токенизация и лемматизация
- `compute_tfidf.py` — расчёт TF-IDF
- `build_vector_index.py` — сборка итогового индекса
- `vector_search.py` — ранжированный CLI-поиск
- `web_search.py` — WEB интерфейс

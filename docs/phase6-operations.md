# Phase 6 knowledge services

M6 provides cited search over the real card set. M7 derives candidate niches and trend signals. The current snapshot contains **2,297 cards from three public sources** (Hacker News, crates.io and RubyGems). In Kubernetes both services read the live Postgres card table; the packaged snapshot is the offline fallback. Ingestion calls M6 `/refresh` and M7 `/recompute` after a successful index run.

## Internal API

`POST http://kb:8000/search` accepts `{"query":"map hosting","k":5,"filters":{"source":"hn","niche":null,"date_from":null,"date_to":null}}`. Each result has a real `card_id`, `evidence_id`, quote, source, URL, UTC retrieval time and reranker score. Search uses the existing 512-dimensional ingestion index, BM25, reciprocal-rank fusion and a locally packaged cross encoder. The `kb_version` changes with fetched card data; Redis search keys include it. `GET /stats` reports source/niche coverage and freshness. `/ready` checks that Qdrant has the collection.

`GET http://analyst:8000/niches` lists named clusters; `GET /niches/{id}/trend` reports 12 calendar months including zero months, launches and a trend label; `GET /gaps?niche={id}` returns only recurring explicit requests with at least two evidence IDs. `POST /recompute` reloads cards. The snapshot has no independent mention counts, so `mentions_available=false` and `mentions=0`. It has no explicit complaint pairs meeting the gap rule, so an empty gap list is expected until suitable public evidence is collected. These signals are candidates, not validated market demand.

## Human relevance review

`eval/retrieval/queries.jsonl` and `review_sheet_readable.csv` are **AI-drafted review material**. They do not yet satisfy the rule for 20 hand-written, human-judged queries. Both team members must rewrite the queries in their own words in both files (keeping query text identical), inspect the linked cards, mark every row `yes` or `no` in `your_answer_yes_no`, and add their names in `your_name`. Split the 20 queries roughly 10 per member. The CSV currently has eight search candidates per query; search the snapshot for more relevant cards when needed, and add those as extra CSV rows with their real card IDs and URLs.

After review, run `python -m eval.retrieval.import_review`, inspect `queries.jsonl`, then `python -m eval.retrieval.run --write-baseline`. That computes recall@5, MRR and nDCG@10 for vector, keyword, hybrid and reranked search using in-memory Qdrant. Commit the reviewed queries and measured `baseline.json`. CI then runs `test_gate.py` and fails if recall@5 or MRR drops more than 0.02. Until the reviewed baseline exists, CI emits an explicit warning; **the Phase 6 retrieval quality gate is pending**.

The provisional embeddings are deterministic signed feature hashes, matching the Phase 4 index. They are weaker than a trained semantic model and must be judged against the reviewed query set before claims of retrieval quality are made.

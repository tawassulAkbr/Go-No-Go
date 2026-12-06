# Retrieval link resolution — 2026-12-05

The user clarified that only the 15 `Unclear` link answers in `eval/retrieval/review_sheet.csv` needed correction. All relevance decisions and other review fields were preserved.

Two candidates (`card_51a949cf`, `card_58dbf8f5`) returned HTTP 200 on the first link recheck in this session and are now `Yes` for link availability. They remain `No` for relevance. The other 13 rows are now `No` for link availability: the user reported no usable destination, and earlier and first-session automated checks did not open a usable candidate page. Their notes record that basis. A subsequent rerun from a restricted network returned network errors for all URLs and was discarded as unusable diagnostic evidence. A network failure alone is not proof that a site has permanently disappeared; these answers describe availability in this review, not permanent deletion.

The CSV contains 160 candidates across 20 queries: 141 link `Yes`, 19 link `No`, zero link `Unclear`; relevance remains 26 `Yes` and 134 `No`. Every changed row was compared field by field against the prior commit. Only link status and its note changed.

This does not establish a fully reviewed retrieval baseline. All 160 `query_author` cells are blank, and the two draft reviewer sheets disagree with the main sheet's reviewer assignments on 10 of 20 queries. No independent reviewer confirmation or query authorship was inferred from the link correction. Baseline import remains pending those inputs.

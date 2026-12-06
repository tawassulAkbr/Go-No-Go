# Review-sheet link check — 2026-11-29

The [dated CSV report](link_check_2026-11-29.csv) covers all **160 rows** in `review_sheet.csv` (148 distinct URLs). A GET request followed redirects and read a small part of each response. For crates.io pages, the official registry API was used because its JavaScript pages returned false 404s to the automated client.

| Result | Distinct URLs |
|---|---:|
| Opened by the automated checker | 114 |
| Confirmed through the crates.io registry API | 19 |
| Opened in a separate browser check despite automated 403 | 2 |
| Could not be confirmed as working | 13 |

The two browser-confirmed URLs are `https://collectednotes.com/` and `https://iconduck.com/`. Iconduck redirects to a Magnific icon page, so its content has changed. The 13 remaining URLs should be opened manually before labelling the corresponding result, or replaced with another source/card if unavailable. They are:

| Card ID | URL | Observed issue |
|---|---|---|
| `card_c2e4354e` | `http://hackernewsbooks.com/` | DNS failure; browser fetch also failed |
| `card_eb0fa12d` | `http://hackershelf.com/` | Timeout; browser fetch unavailable |
| `card_22bd0ebe` | `http://imageplay.io/` | HTTP 404 |
| `card_513f12e1` | `http://waybackhn.com/` | DNS failure; browser fetch unavailable |
| `card_53f517e2` | `https://cia-factbook-archive.fly.dev/` | HTTP 403; may be access blocking |
| `card_c638c48e` | `https://hackernews-readings-613604506318.us-west1.run.app/` | HTTP 503 |
| `card_7a7e2e6a` | `https://kerkour.fr/blog/bloom-a-free-and-open-source-google` | DNS failure; browser fetch unavailable |
| `card_1e082241` | `https://libgen.fun/dweb.html` | TLS certificate failure; browser fetch unavailable |
| `card_2568192c` | `https://postgresml.org/` | Redirect loop |
| `card_4175bb55` | `https://remotebase.io/` | DNS failure; browser fetch unavailable |
| `card_00150846` | `https://selfhostedsource.tech/self-hosted/all` | DNS failure; browser fetch unavailable |
| `card_feebbfe8` | `https://skytorrents.in/` | TLS connection failure; browser fetch unavailable |
| `card_03efbdc3` | `https://useguard.com/` | Timeout; browser fetch unavailable |

An HTTP 403, timeout or TLS failure does not prove a site is permanently dead. The link check does not judge whether a working page is relevant to the search query. Human relevance answers in `review_sheet.csv` and `review_sheet.xlsx` were not changed.

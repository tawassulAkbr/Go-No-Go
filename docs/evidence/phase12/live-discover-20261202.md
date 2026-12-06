# Discover data check: 2 December 2026

The live PostgreSQL `cards` table contained 2,344 cards: 850 RubyGems, 848 Hacker News, 601 crates.io, and 45 GitHub. This exceeds the brief's 1,500-card and three-source minimums. The snapshot importer and subsequent ingestion jobs completed.

The patched GitHub issue scout collected 50 public issue records for the query `"I wish there was" in:title,body is:issue` with `kind=issues`. The ingestion job `ingestion-issues-20261202` reported three new cards in total, including two GitHub cards; the remaining processed records were duplicates under the current deduplication rules. The analyst `/gaps` response still contained zero gaps. A ranked list of validated ideas with cited gaps therefore remains unproven.

The issue sample includes unrelated product feature requests. It should not be presented as a recurring demand signal without matching independent requests and checking citations. This is why the zero-gap result was retained.

Recheck commands:

```powershell
kubectl exec postgres-0 -n idea-validator -- psql -U app -d ideas -Atc "SELECT card->>'source', count(*) FROM cards GROUP BY 1 ORDER BY 2 DESC"
kubectl logs job/ingestion-issues-20261202 -n idea-validator --tail=20
```

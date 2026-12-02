# Git history count audit — 2 December 2026

I checked commit objects reachable from each branch after the two report commits were reattributed. This table is the snapshot **before this audit note is committed**; adding this note increases the active feature branch's count by one. These are commit counts, not a measure of individual effort.

| Scope | Unique commits | Tawassul authors | Ayesha authors |
|---|---:|---:|---:|
| `origin/dev` | 369 | 245 | 124 |
| All remote branches together | 802 | 491 | 311 |
| `origin/main` (GitHub default branch) | 34 | — | — |

The `dev` author totals combine each person's name/email variants. There are 433 remote commits outside `dev`. Twenty-six remote branches are heads of merged PRs; PR #30 has the active feature head. Deleting old branches would remove reachable review history and would not make the `dev` total more correct.

GitHub's live Contributors statistics endpoint currently returns 21 commits for `tawassulAkbr` and 10 for `Ayeshaanjumabbasi3` on the default branch. GitHub [documents that contributor graphs use the default branch](https://docs.github.com/en/repositories/viewing-activity-and-data-for-your-repository/viewing-a-projects-contributors) and [may take about 24 hours to refresh after history is rewritten](https://docs.github.com/en/account-and-profile/how-tos/contribution-settings/troubleshooting-missing-contributions). The reported 400+/200+ display therefore cannot be reconciled to the current Contributors endpoint without identifying the exact Insights view. No historical commits were rewritten or branches deleted to manipulate these numbers.

Commands used: `git rev-list --count origin/dev`, `git rev-list --count --remotes=origin`, and `git shortlog -sne origin/dev`. The two former Codex report commits are `020858a` and `54d6595` on the rewritten `dev` history, both attributed to `tawassulAkbr`.

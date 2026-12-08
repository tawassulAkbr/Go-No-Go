# Retrieval commit attribution — 6 December 2026

The project owner confirmed that Ayesha authored these two commits, whose recorded Git identity was wrong:

| Commit | Subject |
|---|---|
| `ea019a40c9fd6046a06ae937162f6a0d94ab2f10` | `fix(retrieval): resolve 15 unclear link judgments` |
| `7605e22a39a567b7aa6b915bf2672297814b4317` | `docs(retrieval): record link resolution and remaining review gap` |

Both objects record `tawassulAkbr <130968158+tawassulAkbr@users.noreply.github.com>` as author and committer. That exact email occurs in only these two commits on `dev`. GitHub's contributors API associates the email with account ID `130968158` and currently counts it as a separate two-commit contributor.

The repository `.mailmap` now maps that exact incorrect identity to `Ayeshaanjumabbasi3 <Ayeshaanjumabbasi3@users.noreply.github.com>`. `git check-mailmap` and `git shortlog -sne` show the corrected local attribution without changing any commit contents, SHAs, or the work of other contributors.

This mapping does **not** change GitHub's contributor graph, which uses the author email stored in each commit. Removing account ID `130968158` from that graph requires rewriting both old commits and their descendants, then force-updating `dev` and `main`. The current repository ruleset forbids non-fast-forward updates on both branches and requires a reviewed PR; a PR cannot replace the old ancestry. No historical rewrite or force push was made in this correction.

# Phase 0–5 acceptance status (2026-11-29)

This record distinguishes observed checks from acceptance that still needs the target environment or human review. It is not a phase sign-off.

| Phase | Observed on Tawassul's PC | Still required for sign-off |
|---|---|---|
| P0 | Windows 11, Docker/Compose daemon and `hello-world` pass. [Raw checker output](workstation-tawassul.md). | Ubuntu WSL2, `gh`, launcher-visible Python 3.12, Node LTS, Helm and k3d on PATH, at least 40 GB free on the repository drive; Ayesha's independent PC output. |
| P1 | Contracts and CI were merged into `dev`; PR #8 had Ayesha's approval and green checks. | Both members' workstation contract checks and review evidence retained with the final report. |
| P2 | Deployment manifests, Jenkinsfile and current authenticated smoke helper exist. A [one-node k3d check](k3d-2026-11-29.md) verified the control plane and M5-only egress policy. | Planned three-node topology, all application pods Ready, Jenkins green and deliberately failed runs, ingress smoke output and full resource measurements. |
| P3 | Verdict container and Kubernetes pod returned HTTP 200 for `/ready`, `/verdict` and `/whatif`; worked-example GO score was 70.5. Gateway and verdict tests: 43 passed. | Human-labelled verdict set, held-out threshold comparison and before/after confusion matrices. No threshold change is justified yet. |
| P4 | Committed snapshot contains 2,297 cards: HN 847, RubyGems 850, crates.io 600. Earlier local database [card counts](../phase4/card-counts.png) exist. | Re-run ingestion and a scout CronJob on the target cluster; record zero duplicate inserts, Postgres/Qdrant counts and enforced M5-only external egress. |
| P5 | UI/gateway code and tests are merged; authenticated ingress smoke now covers registration, profile, market, validation and owned run retrieval. | Run that smoke and a browser journey against the deployed cluster; confirm a completed verdict, login/logout, theme, sidebar, history and comparison with screenshots. |

The full repository test command `pytest -q --import-mode=importlib` produced 145 passed, 4 skipped and 1 failure: the Phase 6 retrieval gate expects `eval/retrieval/baseline.json`, which is not present until human relevance labels are complete. The narrower P0–P5 gateway/verdict command passed 43 tests.

The repository drive had about 5.36 GB free after the one-node k3d and Verdict check versus the P0 requirement of 40 GB; node memory was 81% used with only M11 deployed. There is no running Jenkins container. Installing the full image set and application in this condition risks exhausting the drive or RAM, so full deployment evidence cannot be truthfully produced on this workstation yet. The AI can draft candidate labels but cannot certify them as the two members' human judgments.

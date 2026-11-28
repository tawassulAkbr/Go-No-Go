# Phase 5: Gateway and Web UI

**Owner:** Member 2  
**Goal:** provide the authenticated user interface and API gateway for account setup, project discovery, idea validation, approvals, verdicts, history and comparison.

## Implemented

- React, TypeScript and responsive workspace UI with login, account creation, a visible header sign out action, collapsible desktop navigation and a mobile navigation drawer, profile, Discover, Validate, live progress, approvals, verdict detail, history, comparison, what-if request and claim challenge flows.
- Account creation collects skills and interests. Returning users without skills see a profile setup prompt. Discover ranks snapshot cards against saved skills and interests, and refreshes matches after profile edits. The UI supports a persisted light/dark theme with plain text controls.
- Runtime `/config.js` API address, nginx health/readiness endpoints, and a non-root UI image.
- Gateway JWT authentication, owner scoped endpoints, strict request models, Redis backed shared rate limits, metrics and Redis stream SSE with replay from `Last-Event-ID`.
- Discover and Validate use the committed 2,297 card snapshot (Hacker News, crates.io and RubyGems) and preserve original source links.
- The gateway sends evidence and profile constraints to the real deterministic M11 verdict service. Until a validated scorer is connected, all six dimensions abstain and M11 reports insufficient evidence rather than fabricated scores.
- Profile, idea/version, run and verdict records are persisted through the Phase 4 profile service. What-if requests go to M11. Challenges are retained as queued records; critic review is not connected yet.
- Approval decisions are persisted through M2. In this phase, approval does not start external collection: it searches the existing snapshot and incurs no online collection charge.

## Local development

The UI runs at `http://localhost:5173`; Vite proxies `/api` to the gateway at port `8101`.

```powershell
cd services/ui
npm ci
npm.cmd run dev
```

Run the API services and dependencies from the project instructions before signing in. The gateway requires `JWT_SECRET`, Redis, the Phase 4 profile service and the M11 verdict service. The gateway container includes `data/snapshot/cards.jsonl.gz`.

## Verification

From `services/ui`:

```powershell
npm.cmd test -- --run
npm.cmd run lint
npm.cmd run build
```

From the repository root, run the gateway tests with the project's Python environment:

```powershell
python -m pytest services/gateway/tests -q
```

The committed UI tests cover login, registration, snapshot search and source links, clarified validation with an insufficient-evidence verdict, profile updates, approval, and sign out. Gateway tests cover JWT tampering, authentication, rate limiting, snapshot results, validation rules, SSE events and profile access.

## Deployment requirements

The UI obtains its API base from `API_BASE` at container startup. Create `platform-secrets` with both `POSTGRES_PASSWORD` and a strong, unique `JWT_SECRET` before running `scripts/deploy.sh`. Deployment uses the existing `k3d-idea-validator` context and the regular image build/push steps. Cluster rollout and screenshots are environment sign-off tasks; they are not represented as completed by local tests.

## Remaining service dependencies

Scoring and critic review are not implemented by Phase 5. The UI reports abstention and the queued status honestly. External live web collection is not wired; discovery uses the project's committed snapshot. Production sign-off still requires the cluster smoke test and review of the profile, run, approval and verdict flows in the target environment.

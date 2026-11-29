# Phase 7 validation decisions

The shared LLM client uses only the internal M5 endpoint. Replay cassettes make behavior and integration tests independent of a hosted key. Production mode requires the model key, model name, input and output prices on M5. Each result is validated against a Pydantic output model and records latency, token counts, cost, retries and replay/cache status.

Four scoring groups map to the six engine dimensions. Demand, competition, feasibility and risk each have independent rubric files. Competition receives the competing and differentiation rubrics, while feasibility receives feasibility and learning. Feature counts and gates are calculated in code. The model may cite only supplied evidence. Invalid citations cause a retry and then abstention. M11 remains the sole verdict authority.

M3 stores active and waiting state in Postgres and mirrors it in Redis for SSE and quick reads. Run actions take a distributed Redis lock. The default step limit is 20. Page and token allowances are enforced by M5. M5 reserves worst-case tokens and estimated dollars atomically before model requests. The approval endpoint records each decision and increases only the approved run's allowance. An approval adds one budget block at a time.

The scorer's risk, effort and demand features are conservative heuristics until their corresponding dedicated services mature. Evidence scoring is based on public records, and the skeptic remains a P9 stub. Live model pricing and live internet behavior require configured M5 credentials.

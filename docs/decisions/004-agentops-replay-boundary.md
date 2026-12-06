# Decision 004: replay external calls from recorded run data

## Context

Agent runs call hosted models and mutable services. A replay must not silently
repeat those external calls or invent responses when a cassette is missing.

## Decision

The AgenticOps replay command loads the run's trace, writes LLM response
cassettes, and sets the tools client to consume recorded tool results. Operators
provide the original workflow command after `--` (or through
`AGENTOPS_REPLAY_COMMAND`) so replay remains explicit and can use the workflow's
normal entry point.

```sh
python -m agentops.replay <run_id> -- <workflow-command> <args>
```

The replay command prints the cassette and recorded tool-call counts. Missing
traces or malformed records fail with an error. Replay artifacts are temporary;
the source trace remains unchanged.

## Consequences

Replays are deterministic for recorded calls and avoid live model calls. They
still depend on the caller selecting the correct workflow command and on the
recorded trace containing the request and response data needed by that workflow.

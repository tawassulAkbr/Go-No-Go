"""Nightly, deterministic M11 evaluation on team-supplied labelled cases."""

import json
import os
import sys
import time
from collections.abc import Sequence
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal

import httpx
from pydantic import BaseModel, Field, NonNegativeFloat, NonNegativeInt, PositiveInt

from contracts import DimensionScore, Profile, Verdict
from contracts.common import Dimension


class Evaluation(BaseModel):
    idea_id: str = Field(min_length=1)
    run_id: str = Field(min_length=1)
    version: PositiveInt
    profile: Profile
    scores: list[DimensionScore] = Field(min_length=6, max_length=6)
    independent_sources: NonNegativeInt
    platforms: NonNegativeInt
    estimated_build_hours: NonNegativeFloat
    risk_blocker: str | None = None
    duplicate_product: str | None = None
    accepted_objections: list[Dimension] = Field(default_factory=list)


Label = Literal["GO", "PIVOT", "NO-GO", "INSUFFICIENT_EVIDENCE"]


class Case(BaseModel):
    case_id: str = Field(min_length=1)
    evaluation: Evaluation
    expected_verdict: Label
    required_tools: list[str] = Field(default_factory=lambda: ["verdict"])
    budget_used: dict[str, NonNegativeInt] = Field(default_factory=dict)


def read_cases(path: Path) -> list[Case]:
    if not path.is_file():
        raise ValueError(f"label file is missing: {path}")
    records = [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    if not records:
        raise ValueError("label file contains no evaluation cases")
    ids = [record.get("case_id") for record in records]
    if len(set(ids)) != len(ids):
        raise ValueError("case_id values must be unique")
    return [Case.model_validate(record) for record in records]


def summarize(rows: Sequence[tuple[str, str]]) -> dict:
    if not rows:
        raise ValueError("evaluation contains no cases")
    labels = sorted({label for pair in rows for label in pair})
    confusion: dict[str, dict[str, int]] = {
        label: {prediction: 0 for prediction in labels} for label in labels
    }
    for expected, predicted in rows:
        confusion[expected][predicted] += 1
    return {
        "cases": len(rows),
        "accuracy": sum(expected == predicted for expected, predicted in rows)
        / len(rows),
        "confusion_matrix": confusion,
    }


def _trace_for_run(client: httpx.Client, agentops_url: str, run_id: str) -> list[dict]:
    for _ in range(12):
        response = client.get(f"{agentops_url.rstrip('/')}/runs/{run_id}/trace")
        if response.status_code == 200:
            return response.json()
        if response.status_code != 404:
            response.raise_for_status()
        time.sleep(0.25)
    return []


def _usage_from_trace(records: list[dict]) -> dict[str, int]:
    budget_snapshots = [
        record.get("output", {}).get("budget", {})
        for record in records
        if isinstance(record.get("output"), dict)
    ]
    observed_steps = max(
        (int(item.get("steps", 0)) for item in budget_snapshots), default=0
    )
    pages = sum(
        record.get("agent") == "tools" and "/fetch" in str(record.get("tool", ""))
        for record in records
    )
    tokens = sum(
        int(record.get("tokens_in", 0)) + int(record.get("tokens_out", 0))
        for record in records
    )
    cost_micro = int(
        sum(float(record.get("cost_usd", 0)) for record in records) * 1_000_000
    )
    return {
        "pages": pages,
        "tokens": tokens,
        "cost_micro": cost_micro,
        "steps": observed_steps,
    }


def _budget_check(usage: dict[str, int], budgets: dict) -> bool:
    caps = {
        "pages": budgets["pages_per_run"],
        "tokens": budgets["llm_tokens_per_run"],
        "cost_micro": budgets["cost_micro_per_run"],
        "steps": budgets["steps_per_run"],
    }
    return all(0 <= usage.get(name, cap + 1) <= cap for name, cap in caps.items())


def run(
    case_path: Path,
    baseline_path: Path,
    verdict_url: str,
    max_drop: float,
    behavior_path: Path | None = None,
    results_dir: Path | None = None,
) -> dict:
    cases = read_cases(case_path)
    if not baseline_path.is_file():
        raise ValueError(f"evaluation baseline is missing: {baseline_path}")
    baseline = json.loads(baseline_path.read_text(encoding="utf-8"))
    if not isinstance(baseline.get("accuracy"), (int, float)):
        raise ValueError("baseline.json must contain a numeric accuracy field")

    rows = []
    tools_seen: set[str] = set()
    citations_ok = True
    budgets_ok = True
    budget_path = Path(os.getenv("BUDGETS_PATH", "config/budgets.yaml"))
    budgets = json.loads(budget_path.read_text(encoding="utf-8"))
    agentops_url = os.getenv("AGENTOPS_URL", "http://agentops:8000")
    require_traces = os.getenv("AGENTOPS_URL") is not None
    with httpx.Client(timeout=30) as client:
        for case in cases:
            response = client.post(
                verdict_url,
                json=case.evaluation.model_dump(mode="json"),
                headers={"x-run-id": case.evaluation.run_id},
            )
            response.raise_for_status()
            verdict = Verdict.model_validate(response.json())
            rows.append((case.expected_verdict, verdict.verdict))
            citations_ok = citations_ok and all(
                score.abstained or bool(score.evidence_ids) for score in verdict.scores
            )
            records = (
                _trace_for_run(client, agentops_url, case.evaluation.run_id)
                if require_traces
                else []
            )
            tools = {str(record.get("tool", "")) for record in records}
            observed = tools | {str(record.get("agent", "")) for record in records}
            tools_seen.update(observed)
            if require_traces:
                budgets_ok = (
                    budgets_ok
                    and bool(records)
                    and _budget_check(_usage_from_trace(records), budgets)
                )
            elif case.budget_used:
                budgets_ok = budgets_ok and _budget_check(case.budget_used, budgets)
            else:
                budgets_ok = False
            if case.required_tools:
                tools_ok_for_case = set(case.required_tools).issubset(observed)
                tools_seen.update(
                    {"__missing_required_tool__"} if not tools_ok_for_case else set()
                )

    if require_traces:
        tools_ok = (
            "verdict" in tools_seen and "__missing_required_tool__" not in tools_seen
        )
    else:
        tools_ok = False

    try:
        from .behaviors import run_behavior_checks
    except ImportError:
        from behaviors import run_behavior_checks

    if behavior_path is None:
        behavior_path = Path(
            os.getenv("EVAL_BEHAVIORS", "eval/fixtures/behaviors.jsonl")
        )
    behavior_checks = run_behavior_checks(
        behavior_path,
        verdict_url,
        os.getenv("CRITIC_URL", "http://critic:8000"),
        budgets,
    )
    behavior_checks.update(
        tools_used=tools_ok,
        evidence_cited=citations_ok,
        budget_kept=budgets_ok,
    )
    behavior_checks["passed"] = all(
        value for value in behavior_checks.values() if isinstance(value, bool)
    )

    result = summarize(rows)
    result["baseline_accuracy"] = baseline["accuracy"]
    result["max_accuracy_drop"] = max_drop
    result["baseline_passed"] = result["accuracy"] >= baseline["accuracy"] - max_drop
    result["behavior_checks"] = behavior_checks
    result["behavior_checks_passed"] = behavior_checks["passed"]
    registry_path = Path(os.getenv("PROMPT_REGISTRY", "config/prompt_registry.json"))
    if registry_path.is_file():
        registry = json.loads(registry_path.read_text(encoding="utf-8"))
        result["registry_versions"] = {
            item["path"]: item["version"] for item in registry.get("artifacts", [])
        }
    destination = results_dir or Path(os.getenv("EVAL_RESULTS_DIR", "eval/results"))
    destination.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    result_path = destination / f"{stamp}.json"
    result_path.write_text(
        json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    result["result_path"] = str(result_path)
    print(json.dumps(result, sort_keys=True))
    if not result["baseline_passed"] or not result["behavior_checks_passed"]:
        raise ValueError(
            "nightly verdict accuracy regressed or a behavior check failed"
        )
    return result


def main() -> None:
    try:
        labels_path = Path(os.getenv("EVAL_CASES", "/data/labelled.jsonl"))
        baseline_path = Path(os.getenv("EVAL_BASELINE", "/data/baseline.json"))
        if not labels_path.is_file() and not baseline_path.is_file():
            fixture_root = Path(os.getenv("EVAL_FIXTURES", "eval/fixtures"))
            labels_path = fixture_root / "labelled.jsonl"
            baseline_path = fixture_root / "baseline.json"
        elif not labels_path.is_file() or not baseline_path.is_file():
            raise ValueError(
                "provide both reviewed labels and baseline, or neither to use deterministic fixtures"
            )
        run(
            labels_path,
            baseline_path,
            os.getenv("VERDICT_URL", "http://verdict:8000/verdict"),
            float(os.getenv("EVAL_MAX_ACCURACY_DROP", "0.02")),
            Path(os.getenv("EVAL_BEHAVIORS", "eval/fixtures/behaviors.jsonl")),
        )
    except (OSError, ValueError, httpx.HTTPError) as exc:
        print(f"evaluation failed: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc


if __name__ == "__main__":
    main()

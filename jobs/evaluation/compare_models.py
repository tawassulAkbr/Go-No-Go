"""Compare the base, fine-tuned and hosted scorers on checked JSONL examples."""

import argparse
import asyncio
import hashlib
import json
import os
import statistics
import time
from pathlib import Path
from typing import Any

import httpx
from pydantic import ValidationError

from llm import LLMClient
from llm.scoring import Rating

ROOT = Path(__file__).resolve().parents[2]


def scoring_messages(example: dict[str, Any]) -> list[dict[str, str]]:
    """Attach the versioned rubric used when the human label was prepared."""
    system = example["messages"][0]["content"]
    dimension = example["dimension"]
    rubric_version = system.rsplit("@", 1)[-1].split(".", 1)[0]
    if "Rubric:\n" not in system:
        rubric = (ROOT / "rubrics" / f"{dimension}@{rubric_version}.yaml").read_text(
            encoding="utf-8"
        )
        system += "\nRubric:\n" + rubric
    return [
        {"role": "system", "content": system},
        example["messages"][1],
    ]


async def local_call(
    url: str, model: str, messages: list[dict[str, str]]
) -> tuple[str, float]:
    start = time.perf_counter()
    async with httpx.AsyncClient(timeout=60) as client:
        response = await client.post(
            url.rstrip("/") + "/api/chat",
            json={
                "model": model,
                "messages": messages[:2],
                "stream": False,
                "format": "json",
                "options": {"temperature": 0},
            },
        )
        response.raise_for_status()
        content = response.json()["message"]["content"]
    return content, (time.perf_counter() - start) * 1000


async def hosted_call(
    messages: list[dict[str, str]], run_id: str
) -> tuple[str, float, float, str]:
    client = LLMClient(run_id)
    start = time.perf_counter()
    content = ""
    try:
        result = await client.chat(messages[:2], Rating)
        content = result.model_dump_json()
    except ValidationError:
        # A returned but malformed hosted response counts as invalid JSON.
        pass
    elapsed = (time.perf_counter() - start) * 1000
    return content, elapsed, float(client.metrics["cost"]), client.model


def rating(content: str) -> dict[str, Any]:
    result = Rating.model_validate_json(content)
    return result.model_dump()


def summarize(
    rows: list[dict[str, Any]], predictions: list[dict[str, Any]]
) -> dict[str, Any]:
    valid = [row for row in predictions if row["valid"]]
    errors = [abs(row["prediction"]["score"] - row["gold_score"]) for row in valid]
    cited = [item for row in valid for item in row["prediction"]["evidence_ids"]]
    true_ids = [
        item
        for row in valid
        for item in row["prediction"]["evidence_ids"]
        if item in row["allowed_evidence_ids"]
    ]
    return {
        "examples": len(rows),
        "valid_json_rate": len(valid) / len(rows) if rows else 0,
        "mae_vs_human": statistics.mean(errors) if errors else None,
        "share_within_1_point": sum(error <= 1 for error in errors) / len(rows)
        if rows
        else 0,
        "share_real_evidence_ids": len(true_ids) / len(cited) if cited else 0,
        "mean_latency_ms": statistics.mean(row["latency_ms"] for row in predictions)
        if predictions
        else 0,
        "cost_per_score_usd": sum(row["cost_usd"] for row in predictions) / len(rows)
        if rows
        else 0,
        "valid_examples": len(valid),
    }


async def compare(
    test_path: Path, output: Path, failure_note: str | None
) -> dict[str, Any]:
    checked_file = test_path.read_bytes()
    examples = [
        json.loads(line)
        for line in checked_file.decode("utf-8").splitlines()
        if line.strip()
    ]
    examples = [row for row in examples if row.get("checked") is True]
    if len(examples) < 60:
        raise ValueError(
            f"comparison requires at least 60 checked test rows; found {len(examples)}"
        )
    if {row.get("checked_by") for row in examples} != {"m1", "m2"}:
        raise ValueError("comparison requires checked examples from both members")
    keys = [(row.get("idea_id"), row.get("dimension")) for row in examples]
    if len(set(keys)) != len(keys):
        raise ValueError("comparison contains duplicate idea/dimension rows")
    if os.getenv("LLM_MODE") == "replay":
        raise ValueError("measured hosted comparison requires live M5 calls")
    prepared = []
    for example in examples:
        messages = scoring_messages(example)
        gold = Rating.model_validate_json(
            example["messages"][2]["content"]
        ).model_dump()
        if gold["score"] != example["score"]:
            raise ValueError("human score differs from the checked chat label")
        allowed = set(example["available_evidence_ids"])
        if not set(gold["evidence_ids"]) <= allowed:
            raise ValueError(
                f"unknown evidence in human label for {example['idea_id']}"
            )
        prepared.append((example, messages, gold, allowed))
    model_rows: dict[str, list[dict[str, Any]]] = {
        name: [] for name in ("base", "fine_tuned", "hosted")
    }
    base_model = os.getenv("BASE_SCORER_MODEL", "qwen2.5:1.5b-instruct")
    tuned_model = os.getenv("TUNED_SCORER_MODEL", "phase8-scorer")
    base_url = os.environ["BASE_SCORER_URL"]
    tuned_url = os.environ["TUNED_SCORER_URL"]
    for index, (example, messages, gold, allowed) in enumerate(prepared):
        for name, call in (
            (
                "base",
                lambda: local_call(
                    base_url,
                    base_model,
                    messages,
                ),
            ),
            (
                "fine_tuned",
                lambda: local_call(
                    tuned_url,
                    tuned_model,
                    messages,
                ),
            ),
        ):
            raw, latency = await call()
            model_rows[name].append(_record(example, gold, allowed, raw, latency, 0.0))
        raw, latency, cost, hosted_model = await hosted_call(
            messages, f"phase8-eval-{index}"
        )
        model_rows["hosted"].append(_record(example, gold, allowed, raw, latency, cost))

        model_rows["hosted"][-1]["model"] = hosted_model

    metrics = {name: summarize(examples, values) for name, values in model_rows.items()}
    regressions = []
    for index, example in enumerate(examples):
        b, t = model_rows["base"][index], model_rows["fine_tuned"][index]
        if (
            b["valid"]
            and t["valid"]
            and abs(t["prediction"]["score"] - t["gold_score"])
            >= abs(b["prediction"]["score"] - b["gold_score"])
        ):
            regressions.append(
                {
                    "idea_id": example["idea_id"],
                    "dimension": example["dimension"],
                    "human_score": t["gold_score"],
                    "base_score": b["prediction"]["score"],
                    "fine_tuned_score": t["prediction"]["score"],
                }
            )
    result = {
        "status": "measured",
        "evaluation_set": str(test_path),
        "evaluation_set_sha256": hashlib.sha256(checked_file).hexdigest(),
        "local_model_tags": {"base": base_model, "fine_tuned": tuned_model},
        "predictions": model_rows,
        "checked_examples": len(examples),
        "metrics": metrics,
        "fine_tuning_not_helpful_example": regressions[0] if regressions else None,
        "fine_tuning_not_helpful_explanation": failure_note if regressions else None,
        "cost_note": "Local model cost is direct API spend only (zero); electricity and hardware amortization are excluded.",
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    write_markdown(output.with_suffix(".md"), result)
    return result


def _record(example, gold, allowed, content, latency, cost):
    record = {
        "idea_id": example["idea_id"],
        "dimension": example["dimension"],
        "gold_score": gold["score"],
        "allowed_evidence_ids": sorted(allowed),
        "latency_ms": latency,
        "cost_usd": cost,
        "valid": False,
        "prediction": None,
    }
    try:
        record["prediction"] = rating(content)
        record["valid"] = True
    except (ValidationError, ValueError, json.JSONDecodeError):
        pass
    return record


def write_markdown(path: Path, result: dict[str, Any]) -> None:
    metrics = result["metrics"]
    columns = (
        "Model",
        "MAE ↓",
        "Within 1 point",
        "Valid JSON",
        "Real evidence IDs",
        "Latency ms",
        "Cost / score USD",
    )
    lines = [
        "# Scorer comparison",
        "",
        "| " + " | ".join(columns) + " |",
        "|" + "|".join(["---"] * len(columns)) + "|",
    ]
    for key, title in (
        ("base", "Base model"),
        ("fine_tuned", "Fine-tuned"),
        ("hosted", "Hosted"),
    ):
        value = metrics[key]
        cells = [
            title,
            _number(value["mae_vs_human"]),
            _percent(value["share_within_1_point"]),
            _percent(value["valid_json_rate"]),
            _percent(value["share_real_evidence_ids"]),
            f"{value['mean_latency_ms']:.1f}",
            f"{value['cost_per_score_usd']:.6f}",
        ]
        lines.append("| " + " | ".join(cells) + " |")
    lines += [
        "",
        f"Checked examples: {result['checked_examples']}.",
        "",
        result["cost_note"],
        "",
    ]
    example = result["fine_tuning_not_helpful_example"]
    if example:
        lines += [
            "## Example where fine-tuning did not help",
            "",
            f"Idea `{example['idea_id']}`, dimension `{example['dimension']}`: human {example['human_score']}, base {example['base_score']}, fine-tuned {example['fine_tuned_score']}.",
            "",
            result["fine_tuning_not_helpful_explanation"]
            or "Team interpretation pending.",
            "",
        ]
    else:
        lines += [
            "## Example where fine-tuning did not help",
            "",
            "No pair of schema-valid base and tuned scores met the non-improvement criterion in this run.",
            "",
        ]
    path.write_text("\n".join(lines), encoding="utf-8")


def _number(value):
    return "—" if value is None else f"{value:.3f}"


def _percent(value):
    return f"{value * 100:.1f}%"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--test", type=Path, default=Path("jobs/finetune/data/test.jsonl")
    )
    parser.add_argument(
        "--output", type=Path, default=Path("eval/results/model_comparison.json")
    )
    parser.add_argument(
        "--failure-note",
        help="Measured explanation for the selected example where tuning did not improve",
    )
    args = parser.parse_args()
    result = asyncio.run(compare(args.test, args.output, args.failure_note))
    print(json.dumps(result["metrics"], indent=2))


if __name__ == "__main__":
    main()

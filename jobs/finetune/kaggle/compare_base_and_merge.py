"""Evaluate base Qwen2.5-1.5B-Instruct on the 60 checked test rows and merge the balanced adapter."""

from __future__ import annotations

import hashlib
import json
import statistics
import subprocess
import sys
import time
from collections import Counter
from pathlib import Path

ROOT = Path("/kaggle/input")
OUT = Path("/kaggle/working/artifacts")
BASE_MODEL = "Qwen/Qwen2.5-1.5B-Instruct"


def find_one(filename: str, source: str) -> Path:
    matches = [path for path in ROOT.rglob(filename) if source in str(path) and path.is_file()]
    if len(matches) != 1:
        raise ValueError(f"Expected one {filename} from {source}: {matches}")
    return matches[0]


def parse_rating(raw: str) -> dict | None:
    try:
        rating = json.loads(raw)
    except json.JSONDecodeError:
        return None
    if not isinstance(rating, dict) or set(rating) != {"score", "confidence", "evidence_ids", "reason"}:
        return None
    score = rating["score"]
    confidence = rating["confidence"]
    if not isinstance(score, (int, float)) or isinstance(score, bool) or not 0 <= score <= 5:
        return None
    if not isinstance(confidence, (int, float)) or isinstance(confidence, bool) or not 0 <= confidence <= 1:
        return None
    if not isinstance(rating["evidence_ids"], list) or not rating["evidence_ids"]:
        return None
    if not all(isinstance(item, str) and item for item in rating["evidence_ids"]):
        return None
    if not isinstance(rating["reason"], str) or not rating["reason"].strip():
        return None
    return rating


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> None:
    subprocess.run(
        [
            sys.executable,
            "-m",
            "pip",
            "install",
            "-q",
            "transformers>=4.46,<5",
            "peft>=0.13,<1",
            "accelerate>=1,<2",
            "safetensors",
            "sentencepiece",
        ],
        check=True,
    )
    subprocess.run([sys.executable, "-m", "pip", "uninstall", "-y", "torchao"], check=True)
    import torch
    from peft import PeftModel
    from transformers import AutoModelForCausalLM, AutoTokenizer

    if not torch.cuda.is_available():
        raise RuntimeError("Select a Kaggle GPU accelerator")

    test = find_one("test.jsonl", "gono-go-finetune")
    examples = [json.loads(line) for line in test.read_text().splitlines() if line.strip()]
    if len(examples) != 60 or not all(row.get("checked") is True for row in examples):
        raise ValueError("Expected 60 checked test examples")

    tokenizer = AutoTokenizer.from_pretrained(BASE_MODEL)
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token
    base = AutoModelForCausalLM.from_pretrained(BASE_MODEL, torch_dtype=torch.float16, device_map="auto")
    base.eval()

    rows = []
    for index, example in enumerate(examples, 1):
        prompt = tokenizer.apply_chat_template(
            example["messages"][:2],
            tokenize=True,
            add_generation_prompt=True,
            return_tensors="pt",
        ).to(base.device)
        started = time.perf_counter()
        with torch.inference_mode():
            generated = base.generate(
                prompt,
                max_new_tokens=160,
                do_sample=False,
                pad_token_id=tokenizer.eos_token_id,
            )
        torch.cuda.synchronize()
        latency = (time.perf_counter() - started) * 1000
        raw = tokenizer.decode(generated[0, prompt.shape[-1] :], skip_special_tokens=True).strip()
        prediction = parse_rating(raw)
        rows.append(
            {
                "idea_id": example["idea_id"],
                "dimension": example["dimension"],
                "gold_score": example["score"],
                "allowed_evidence_ids": example["available_evidence_ids"],
                "latency_ms": round(latency, 1),
                "raw": raw,
                "prediction": prediction,
            }
        )
        if index % 10 == 0:
            print(f"base: {index}/60", flush=True)

    valid = [row for row in rows if row["prediction"] is not None]
    errors = [abs(row["prediction"]["score"] - row["gold_score"]) for row in valid]
    citations = [
        (item, set(row["allowed_evidence_ids"]))
        for row in valid
        for item in row["prediction"]["evidence_ids"]
    ]
    ones = [row for row in rows if row["gold_score"] == 1]
    report = {
        "status": "measured_base_model",
        "model": BASE_MODEL,
        "scope": "Same 60 checked thin-evidence test rows as balanced adapter; gold scores 1-2 only",
        "examples": len(rows),
        "valid_examples": len(valid),
        "valid_json_rate": len(valid) / len(rows),
        "mae_vs_human_on_valid": statistics.mean(errors) if errors else None,
        "exact_match_rate_all": sum(error == 0 for error in errors) / len(rows),
        "share_within_1_point_all": sum(error <= 1 for error in errors) / len(rows),
        "share_real_evidence_ids": (
            sum(item in allowed for item, allowed in citations) / len(citations)
            if citations
            else 0
        ),
        "gold_score_1_count": len(ones),
        "score_1_recall": (
            sum(row["prediction"] is not None and row["prediction"]["score"] == 1 for row in ones)
            / len(ones)
            if ones
            else None
        ),
        "predicted_score_counts": dict(Counter(str(row["prediction"]["score"]) for row in valid)),
        "mean_latency_ms": statistics.mean(row["latency_ms"] for row in rows),
    }
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "base_comparison.json").write_text(json.dumps(report, indent=2) + "\n")
    (OUT / "base_predictions.json").write_text(json.dumps(rows) + "\n")
    print("BASE_REPORT:", json.dumps(report), flush=True)

    # Merge balanced adapter for GGUF conversion
    adapter = find_one("adapter_config.json", "go-no-go-qwen-training-balanced/artifacts/adapter").parent
    merged_dir = OUT / "merged_model"
    merged = PeftModel.from_pretrained(base, adapter).merge_and_unload()
    merged.save_pretrained(merged_dir, safe_serialization=True)
    tokenizer.save_pretrained(merged_dir)
    print(f"Merged model saved to {merged_dir}", flush=True)


if __name__ == "__main__":
    main()

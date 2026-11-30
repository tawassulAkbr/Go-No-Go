"""QLoRA training entry point for Colab/Kaggle GPU runtimes.

The script intentionally refuses to run on CPU and never downloads data or
model weights from the serving cluster. Upload the prepared JSONL files first.
"""

from __future__ import annotations

import argparse
import json
import random
from pathlib import Path


def train(data_dir: Path, settings_path: Path, output_dir: Path) -> None:
    try:
        import torch
        from datasets import load_dataset
        from peft import LoraConfig, get_peft_model, prepare_model_for_kbit_training
        from transformers import (
            AutoModelForCausalLM,
            AutoTokenizer,
            BitsAndBytesConfig,
            DataCollatorForSeq2Seq,
            EarlyStoppingCallback,
            Trainer,
            TrainingArguments,
        )
    except ImportError as exc:
        raise SystemExit(
            "Install jobs/finetune/requirements-train.txt in Colab/Kaggle first"
        ) from exc
    settings = json.loads(settings_path.read_text(encoding="utf-8"))
    if not torch.cuda.is_available():
        raise SystemExit("QLoRA training requires a Colab/Kaggle GPU runtime")
    train_file, validation_file = data_dir / "train.jsonl", data_dir / "validation.jsonl"
    if not train_file.exists() or not validation_file.exists():
        raise SystemExit(
            "Run prepare_dataset.py and upload train.jsonl/validation.jsonl first"
        )
    random.seed(settings["seed"])
    torch.manual_seed(settings["seed"])
    dataset = load_dataset(
        "json", data_files={"train": str(train_file), "eval": str(validation_file)}
    )
    tokenizer = AutoTokenizer.from_pretrained(settings["base_model"])
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token

    def render(row):
        prefix = tokenizer.apply_chat_template(
            row["messages"][:2], tokenize=True, add_generation_prompt=True
        )
        full = tokenizer.apply_chat_template(
            row["messages"], tokenize=True, add_generation_prompt=False
        )
        if full[: len(prefix)] != prefix:
            raise ValueError(
                "Model chat template does not preserve the assistant prompt prefix"
            )
        limit = settings["max_sequence_length"]
        ids = full[:limit]
        prefix_length = min(len(prefix), len(ids))
        labels = [-100] * prefix_length + ids[prefix_length:]
        if not any(label != -100 for label in labels):
            raise ValueError("Sequence limit removed the entire assistant response")
        return {"input_ids": ids, "attention_mask": [1] * len(ids), "labels": labels}

    tokenized = dataset.map(render, remove_columns=dataset["train"].column_names)
    quant = BitsAndBytesConfig(
        load_in_4bit=True,
        bnb_4bit_quant_type="nf4",
        bnb_4bit_use_double_quant=True,
        bnb_4bit_compute_dtype=torch.bfloat16
        if torch.cuda.is_bf16_supported()
        else torch.float16,
    )
    model = AutoModelForCausalLM.from_pretrained(
        settings["base_model"],
        quantization_config=quant,
        device_map="auto",
    )
    model = prepare_model_for_kbit_training(model)
    model.config.use_cache = False
    model.enable_input_require_grads()
    model = get_peft_model(
        model,
        LoraConfig(
            r=settings["lora_rank"],
            lora_alpha=settings["lora_alpha"],
            lora_dropout=settings["lora_dropout"],
            target_modules=[
                "q_proj",
                "k_proj",
                "v_proj",
                "o_proj",
                "gate_proj",
                "up_proj",
                "down_proj",
            ],
            task_type="CAUSAL_LM",
        ),
    )
    output_dir.mkdir(parents=True, exist_ok=True)
    args = TrainingArguments(
        output_dir=str(output_dir / "checkpoints"),
        learning_rate=settings["learning_rate"],
        num_train_epochs=settings["epochs"],
        per_device_train_batch_size=settings["per_device_batch_size"],
        per_device_eval_batch_size=settings["per_device_batch_size"],
        gradient_accumulation_steps=settings["gradient_accumulation_steps"],
        eval_strategy="epoch",
        save_strategy="epoch",
        logging_strategy="steps",
        logging_steps=10,
        load_best_model_at_end=True,
        metric_for_best_model="eval_loss",
        greater_is_better=False,
        save_total_limit=2,
        fp16=not torch.cuda.is_bf16_supported(),
        bf16=torch.cuda.is_bf16_supported(),
        report_to="none",
        seed=settings["seed"],
    )
    trainer = Trainer(
        model=model,
        args=args,
        train_dataset=tokenized["train"],
        eval_dataset=tokenized["eval"],
        data_collator=DataCollatorForSeq2Seq(
            tokenizer=tokenizer, padding=True, label_pad_token_id=-100
        ),
        callbacks=[
            EarlyStoppingCallback(
                early_stopping_patience=settings["early_stopping_patience"]
            )
        ],
    )
    trainer.train()
    trainer.save_model(str(output_dir / "adapter"))
    tokenizer.save_pretrained(str(output_dir / "adapter"))
    metrics = trainer.evaluate()
    (output_dir / "training_metrics.json").write_text(
        json.dumps(metrics, indent=2) + "\n"
    )
    (output_dir / "training_curve.json").write_text(
        json.dumps(trainer.state.log_history, indent=2) + "\n"
    )
    import matplotlib.pyplot as plt

    history = trainer.state.log_history
    train_points = [
        (entry["step"], entry["loss"]) for entry in history if "loss" in entry
    ]
    eval_points = [
        (entry["step"], entry["eval_loss"]) for entry in history if "eval_loss" in entry
    ]
    figure, axis = plt.subplots()
    if train_points:
        axis.plot(*zip(*train_points), label="train loss")
    if eval_points:
        axis.plot(*zip(*eval_points), label="validation loss", marker="o")
    axis.set(xlabel="Training step", ylabel="Loss", title="QLoRA training curve")
    axis.legend()
    figure.savefig(output_dir / "training_curve.png", dpi=150, bbox_inches="tight")
    plt.close(figure)
    actual = {
        **settings,
        "eval_metrics": metrics,
        "training_steps": trainer.state.global_step,
    }
    (output_dir / "settings.json").write_text(json.dumps(actual, indent=2) + "\n")
    print(
        "Adapter saved. Merge and export GGUF using the steps in MODEL.md; do not commit weights."
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=Path("jobs/finetune/data"))
    parser.add_argument(
        "--settings", type=Path, default=Path("jobs/finetune/settings.json")
    )
    parser.add_argument("--output", type=Path, default=Path("jobs/finetune/artifacts"))
    args = parser.parse_args()
    train(args.data, args.settings, args.output)


if __name__ == "__main__":
    main()

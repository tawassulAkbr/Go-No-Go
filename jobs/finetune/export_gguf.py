"""Merge the saved LoRA adapter and quantize it for llama.cpp CPU serving."""

import argparse
import subprocess
import sys
from pathlib import Path

from transformers import AutoModelForCausalLM, AutoTokenizer
from peft import PeftModel


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-model", required=True)
    parser.add_argument("--adapter", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=Path("model-export"))
    parser.add_argument(
        "--llama-cpp", type=Path, required=True, help="path to the llama.cpp checkout"
    )
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    base = AutoModelForCausalLM.from_pretrained(
        args.base_model, torch_dtype="auto", device_map="cpu"
    )
    tuned = PeftModel.from_pretrained(base, args.adapter).merge_and_unload()
    merged = args.output / "merged"
    tuned.save_pretrained(merged, safe_serialization=True)
    AutoTokenizer.from_pretrained(args.adapter).save_pretrained(merged)
    f16 = args.output / "model-f16.gguf"
    final = args.output / "model.gguf"
    subprocess.run(
        [
            sys.executable,
            str(args.llama_cpp / "convert_hf_to_gguf.py"),
            str(merged),
            "--outfile",
            str(f16),
            "--outtype",
            "f16",
        ],
        check=True,
    )
    subprocess.run(
        [
            str(args.llama_cpp / "build/bin/llama-quantize"),
            str(f16),
            str(final),
            "Q4_K_M",
        ],
        check=True,
    )
    f16.unlink()
    print(f"Quantized model: {final}")


if __name__ == "__main__":
    main()

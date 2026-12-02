"""Summarize kubectl top --containers samples from the Phase 10 measurement."""

import argparse
import json
import statistics
from collections import defaultdict
from pathlib import Path


def cpu_millicores(value: str) -> float:
    return float(value[:-1]) if value.endswith("m") else float(value) * 1000


def memory_mib(value: str) -> float:
    suffixes = {"Ki": 1 / 1024, "Mi": 1, "Gi": 1024}
    for suffix, factor in suffixes.items():
        if value.endswith(suffix):
            return float(value[: -len(suffix)]) * factor
    raise ValueError(f"Unknown memory unit: {value}")


def summarize(path: Path) -> dict:
    rows: dict[str, dict[str, list[float]]] = defaultdict(
        lambda: {"cpu_m": [], "memory_mib": []}
    )
    samples = 0
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        if line.startswith("# sample="):
            samples += 1
            continue
        columns = line.split()
        if len(columns) < 4 or line.startswith("#"):
            continue
        _pod, container, cpu, memory = columns[:4]
        rows[container]["cpu_m"].append(cpu_millicores(cpu))
        rows[container]["memory_mib"].append(memory_mib(memory))
    return {
        "samples": samples,
        "containers": {
            name: {
                "observations": len(values["cpu_m"]),
                "cpu_m_median": round(statistics.median(values["cpu_m"]), 1),
                "cpu_m_peak": round(max(values["cpu_m"]), 1),
                "memory_mib_median": round(statistics.median(values["memory_mib"]), 1),
                "memory_mib_peak": round(max(values["memory_mib"]), 1),
            }
            for name, values in sorted(rows.items())
        },
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("input", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = json.dumps(summarize(args.input), indent=2) + "\n"
    if args.output:
        args.output.write_text(result, encoding="utf-8")
    else:
        print(result, end="")

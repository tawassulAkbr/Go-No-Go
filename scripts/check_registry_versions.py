#!/usr/bin/env python3
"""Validate prompt/rubric hashes and require evaluation for new versions."""

import argparse
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
VERSION = re.compile(r"(?:@|_)(v[1-9][0-9]*)$")


def versioned_artifacts(root: Path) -> dict[str, tuple[str, str]]:
    paths = set((root / "rubrics").glob("*"))
    paths.update((root / "prompts").glob("*"))
    for directory in (root / "services").glob("*"):
        paths.update((directory / "prompts").glob("*"))
    artifacts = {}
    for path in sorted(p for p in paths if p.is_file() and p.name != ".gitkeep"):
        match = VERSION.search(path.stem)
        if not match:
            raise ValueError(
                f"version missing from prompt/rubric filename: {path.relative_to(root)}"
            )
        rel = path.relative_to(root).as_posix()
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        artifacts[rel] = (match.group(1), digest)
    return artifacts


def registry_payload(artifacts: dict[str, tuple[str, str]]) -> dict[str, Any]:
    return {
        "schema_version": 1,
        "artifacts": [
            {"path": path, "version": version, "sha256": digest}
            for path, (version, digest) in sorted(artifacts.items())
        ],
    }


def _base_registry(root: Path, base_ref: str) -> dict[str, tuple[str, str]]:
    raw = subprocess.run(
        ["git", "show", f"{base_ref}:config/prompt_registry.json"],
        cwd=root,
        check=False,
        capture_output=True,
        text=True,
    )
    if raw.returncode:
        return {}
    payload = json.loads(raw.stdout)
    return {
        item["path"]: (item["version"], item["sha256"])
        for item in payload.get("artifacts", [])
    }


def _has_eval_result(root: Path, path: str, version: str) -> bool:
    for result_path in (root / "eval/results").glob("*.json"):
        try:
            result = json.loads(result_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if (
            result.get("behavior_checks_passed") is True
            and result.get("registry_versions", {}).get(path) == version
        ):
            return True
    return False


def validate(root: Path = ROOT, base_ref: str | None = None) -> list[str]:
    artifacts = versioned_artifacts(root)
    registry_path = root / "config/prompt_registry.json"
    errors = []
    try:
        stored = json.loads(registry_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return [f"prompt registry is missing or invalid: {exc}"]
    if stored != registry_payload(artifacts):
        errors.append(
            "prompt registry versions or SHA-256 hashes do not match the artifact files"
        )

    if base_ref:
        previous = _base_registry(root, base_ref)
        old_by_stem = {}
        for path, (version, digest) in previous.items():
            old_by_stem[path.rsplit("/", 1)[-1].replace(version, "")] = (
                path,
                version,
                digest,
            )
        for path, (version, digest) in artifacts.items():
            if path in previous and previous[path][1] != digest:
                errors.append(
                    f"versioned artifact changed in place: {path}; create a new versioned file"
                )
                continue
            if (
                path not in previous
                and path.rsplit("/", 1)[-1].replace(version, "") in old_by_stem
            ):
                if not _has_eval_result(root, path, version):
                    errors.append(
                        f"new version {path} requires a passing evaluation result in eval/results"
                    )
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--base-ref", help="Git ref used to detect in-place edits and new versions"
    )
    parser.add_argument(
        "--write", action="store_true", help="Regenerate config/prompt_registry.json"
    )
    args = parser.parse_args()
    if args.write:
        payload = registry_payload(versioned_artifacts(ROOT))
        (ROOT / "config/prompt_registry.json").write_text(
            json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
        return 0
    errors = validate(ROOT, args.base_ref)
    if errors:
        for error in errors:
            print(f"registry check: {error}", file=sys.stderr)
        return 1
    print(
        f"Validated {len(versioned_artifacts(ROOT))} versioned prompt/rubric artifacts."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

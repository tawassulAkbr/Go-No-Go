import json
import zipfile

import pytest

from jobs.finetune.kaggle.package_dataset import package
from jobs.finetune.prepare_dataset import prepare
from jobs.finetune.tests.test_prepare_dataset import make_rows


def test_package_contains_only_validated_split(tmp_path):
    annotations = tmp_path / "annotations.jsonl"
    annotations.write_text(
        "".join(json.dumps(row) + "\n" for row in make_rows()), encoding="utf-8"
    )
    ids = tmp_path / "ids.txt"
    ids.write_text("p12_reserved\n", encoding="utf-8")
    labels = tmp_path / "labelled.jsonl"
    labels.write_text(
        json.dumps(
            {"evaluation": {"idea_id": "p12_reserved"}, "expected_verdict": "GO"}
        )
        + "\n",
        encoding="utf-8",
    )
    data = tmp_path / "data"
    prepare(annotations, ids, data)
    output = tmp_path / "upload.zip"

    result = package(data, ids, labels, output)

    assert result["train_examples"] >= 300
    with zipfile.ZipFile(output) as archive:
        assert set(archive.namelist()) == {"train.jsonl", "test.jsonl", "manifest.json"}

    manifest_path = data / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["counts"]["test_examples"] += 1
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    output.unlink()
    with pytest.raises(ValueError, match="row counts differ"):
        package(data, ids, labels, output)
    assert not output.exists()

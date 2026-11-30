import json

import pytest

from jobs.finetune.prepare_dataset import DIMENSIONS, prepare


def make_rows(count=450):
    rows = []
    for index in range(count):
        dimension = DIMENSIONS[index % len(DIMENSIONS)]
        score = (index // len(DIMENSIONS)) % 6
        checked = index < 60
        evidence_id = f"card_{index}#c0"
        evidence = [{"evidence_id": evidence_id, "quote": "A source quote."}]
        if index == 0:
            evidence.append(
                {
                    "evidence_id": "card_contrary#c1",
                    "quote": "A checked source contradicts the first report.",
                }
            )
        rows.append(
            {
                "idea_id": f"idea_{index}",
                "dimension": dimension,
                "idea": f"Idea number {index}",
                "evidence": evidence,
                "case_type": "contradictory" if index == 0 else "thin_evidence",
                "score": score,
                "confidence": 0.8,
                "evidence_ids": [evidence_id],
                "reason": "Reasoned from the cited source.",
                "checked": checked,
                "checked_by": ("m1" if index % 2 == 0 else "m2") if checked else None,
                "rubric_version": "v1",
            }
        )
    return rows


def test_dataset_split_is_by_idea_and_checked_rows_are_test_only(tmp_path):
    annotations = tmp_path / "annotations.jsonl"
    annotations.write_text("".join(json.dumps(row) + "\n" for row in make_rows()))
    labelled_ids = tmp_path / "ids.txt"
    labelled_ids.write_text("p12_reserved\nidea_300\n")
    manifest = prepare(annotations, labelled_ids, tmp_path / "out")
    assert len(manifest["train_idea_ids"]) >= 300
    assert not set(manifest["train_idea_ids"]) & set(manifest["test_idea_ids"])
    validation = set(manifest["validation_idea_ids"])
    assert validation
    assert validation.isdisjoint(manifest["test_idea_ids"] + manifest["train_idea_ids"])
    assert manifest["counts"]["validation_examples"] == len(
        (tmp_path / "out/validation.jsonl").read_text().splitlines()
    )
    assert len(manifest["counts"]["hand_checked_evaluation_ideas"]) == 60
    assert "idea_300" not in manifest["train_idea_ids"] + manifest["test_idea_ids"]
    train = [
        json.loads(line)
        for line in (tmp_path / "out/train.jsonl").read_text().splitlines()
    ]
    assert all(not row["checked"] for row in train)


def test_missing_p12_ids_blocks_data_build(tmp_path):
    annotations = tmp_path / "annotations.jsonl"
    annotations.write_text("{}\n")
    with pytest.raises(ValueError, match="P12 labelled idea id list is missing"):
        prepare(annotations, tmp_path / "missing.txt", tmp_path / "out")

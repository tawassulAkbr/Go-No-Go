# Kaggle fine-tuning dataset

This directory will contain `train.jsonl`, `test.jsonl`, and `manifest.json`
after the team completes the human review and runs:

```bash
python3 jobs/finetune/prepare_dataset.py
python3 scripts/check_leakage.py
python3 jobs/finetune/kaggle/package_dataset.py
```

The package command creates `jobs/finetune/kaggle/upload.zip`. Extract it and
upload its three files at the root of a private Kaggle Dataset named
`gono-go-finetune`. The command refuses to package incomplete or inconsistent
data. Do not use synthetic labels to bypass the review gates.

Current prerequisites are described in [the workflow](../README.md).

# Ordinary Kaggle GPU run

The notebook in this folder runs on an ordinary Kaggle account with the
`NvidiaTeslaT4` accelerator. It downloads this public repository and reads the
prepared training split from a Kaggle Dataset. It does not create labels or
claim that unreviewed AI drafts were hand-checked.

1. Complete the two independent Phase 12 review sheets and the 60 genuinely
   checked fine-tuning annotations. Locally run `prepare_dataset.py` and
   `scripts/check_leakage.py`. The split must contain at least 300 training
   examples and its manifest must record at least 60 hand-checked test examples.
2. Run `python3 jobs/finetune/kaggle/package_dataset.py`, extract
   `jobs/finetune/kaggle/upload.zip`, and upload its three files at the root of
   a private Kaggle Dataset named
   `gono-go-finetune` (or adjust the dataset path in the notebook). The ZIP is
   created only after the split and Phase 12 labels pass validation. Keep
   student review provenance private.
3. Import `train.ipynb` into a Kaggle Notebook, attach that Dataset, choose
   Settings → Accelerator → GPU T4 ×2, and enable internet for the base-model
   download. Run all cells. The notebook stops before training if the dataset
   or required review counts are absent.
4. Download `artifacts/adapter`, `training_curve.json`, `training_curve.png`,
   `training_metrics.json`, and `settings.json` from Kaggle output. Merge and
   export the GGUF using the repository's `export_gguf.py`. Compute the SHA-256
   of the actual GGUF, publish it outside Git, and record its release URL and
   checksum in `MODEL.md`.

The Kaggle CLI can also upload and run a notebook using `kaggle kernels push`
once the account is authenticated and a kernel metadata file is prepared.
Never put an API token or model weights in Git. An API token alone cannot
replace the required reviewed dataset.

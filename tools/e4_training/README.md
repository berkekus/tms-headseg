# E4 training: tissues + cortical regions (Dataset004)

Proposal "Yol 2" from [EXP-011](../../knowledge/experiments/region-volume-labels.md): one nnU-Net model predicts the five tissues **and** the 34 DK40 cortical regions, so region coloring no longer needs charm. Not decided as a replacement for E2; this is a preliminary training run.

## What is fixed

- **Archive:** `handoff_e4.zip` (1.18 GB), SHA-256 `d7c2148946a81cd112b5d94f8a71da0439b1ed7bc5530c40f70c0eb90fee3a61`. It was built by `build_e4_package.py` from E2's images and `region_labels_v4_20261205` and is kept outside Git (`tms-data/handoff_e4_20261206/`).
- **Data:** the 83 E2 subjects with E2's fixed split (67 train, 16 validation). Images are E2's, unchanged. No test or calibration subject.
- **Labels:**

  | Values | Meaning |
  | --- | --- |
  | 0–3 | background, skin, skull, CSF |
  | 4 | other gray matter (cerebellum, deep gray matter, brainstem, medial wall) |
  | 5 | white matter |
  | 6–39 | the 34 DK40 cortical regions, **without hemisphere** |
  | 40 | **ignore**: gray matter charm's surfaces did not reach (4–8 mL per subject) |

  nnU-Net mirrors left and right in training, so the hemisphere is assigned after prediction from the midline.
- **Setup:** same as E2/E3. Python 3.11, nnU-Net 2.8.1, torch 2.6.0+cu124, the E2 plan (1 mm, patch 160×128×112, batch 2) with only the dataset name changed, seed 42, 100 epochs, random initialization, a required five-epoch pilot. All switches start off.

The notebook checks the archive hash, the split, the label range, the per-subject region/ignore volumes in the manifest, a lossless RAS copy and its decoded-value hash. The same checks passed locally when the package was built (source axes RAS 54 / PSR 29; RAS copy 83/83).

## Run

1. Upload `handoff_e4.zip` and `handoff_e4.zip.sha256` to `My Drive/TMS_E4/`.
2. In Colab, **File → Upload notebook** → [E4_Colab.ipynb](E4_Colab.ipynb); choose an NVIDIA L4 or A100.
3. Run sections 1–3. Look at the preview (regions in color, ignore in magenta), then in a new cell run `ACKNOWLEDGE_E4_DATA = True` and section 4.
4. `RUN_5_EPOCH_PILOT = True` → section 5. Wait for 5 epochs and the 16-case validation.
5. `RUN_5_EPOCH_PILOT = False`, `RUN_100_EPOCH_PRELIMINARY = True`, optionally `RELEASE_RUNTIME_WHEN_DONE = True` → section 7. After an interruption, keep the experiment ID and set `RESUME_PRELIMINARY = True`.

Results: `My Drive/TMS_E4/runs/E4_Dataset004_001/`. `validation_subgroups.json` gives, for IXI and MultiAxial, tissue Dice, other gray matter Dice, mean region Dice and the lowest region.

### Local GPU instead of Colab

`run_e4_local.py` runs the same checks and training with the nnU-Net environment's python on a Windows GPU:

```powershell
<venv>\Scripts\python.exe -P tools\e4_training\run_e4_local.py prepare --archive <tms-data>\handoff_e4_20261206\handoff_e4.zip --root <tms-data>\nnunet_e4
<venv>\Scripts\python.exe -P tools\e4_training\run_e4_local.py train --root <tms-data>\nnunet_e4 --stage pilot
<venv>\Scripts\python.exe -P tools\e4_training\run_e4_local.py train --root <tms-data>\nnunet_e4 --stage main
```

It uses 3 augmentation workers and one validation export process, which fit 16 GB RAM. `--resume` continues an interrupted run; `--validate-only` reruns only the final validation of a finished run. On a 12 GB GPU, close other GPU-heavy applications: when GPU memory is full, epochs slow down 3–4×. The 2026-12-06 run (RTX 4070) took about 4.6 hours; results are in [EXP-011](../../knowledge/experiments/region-volume-labels.md).

## Limits

- References are charm-derived (E2 tissues, charm surface regions), so Dice measures agreement with charm, not anatomical truth.
- In MultiAxial stroke cases charm's left cortex is thin; the labels keep that (EXP-011).
- Inference in Workbench, the left/right split and the region coloring of E4 output are not built yet.

## Rebuild and tests

```powershell
python tools\e4_training\build_e4_package.py --e2 <tms-data>\e2_full_20261105\nnUNet_raw\Dataset002_E2Charm `
  --labels <tms-data>\region_labels_v4_20261205 --out <new folder>
python tools\e4_training\build_e4_notebook.py
cd tools\e4_training; python -m unittest -v
```

Rebuilding the package writes a new contract; rebuild the notebook afterwards so its embedded contract matches.

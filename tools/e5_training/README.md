# E5: E4 fine-tuned to DKT31 regions (Dataset005)

Implements [D-006](../../knowledge/decisions/006-e4-dkt31-regions.md): E4's cortical map moves from DK40 (34 regions) to DKT31 (31 regions), and the model is fine-tuned on Mindboggle-101's manually edited labels. The plan and results are in [EXP-013](../../knowledge/experiments/e5-dkt31-finetune.md). E4 stays in use until E5 passes the switch thresholds.

## Labels

| Values | Meaning |
| --- | --- |
| 0–5 | background, skin, skull, CSF, other gray matter, white matter (as E4) |
| 6–36 | the 31 DKT31 cortical regions, without hemisphere, in E4's order |
| 37 | ignore (training only) |

- **Mindboggle subjects** ([e5_labels.py](e5_labels.py)): tissues from E4's own prediction on the subject, so the gray-matter convention stays charm's. Each voxel E4 calls cortex takes the manual DKT31 region of the nearest manually labeled voxel within 3 mm; farther cortex is ignore. Voxels E4 calls other gray matter but the manual labels call cortex are ignore.
- **E4's 83 charm subjects**: their DK40 labels with the banks of the superior temporal sulcus, frontal pole and temporal pole given to the nearest remaining region ([dkt.py](../brain_regions/dkt.py)).

## Split (two folds of one dataset)

| Fold | Training | Validation (tuning) |
| --- | --- | --- |
| 0 "manual" | Mindboggle MMRR-21, NKI-RS-22, Extra-18 (59; NKI-RS-22-3 and -14 left out, they are NKI-TRT-20 people) | NKI-TRT-20 (20) |
| 1 "mixed" | fold 0 + E4's 67 charm training subjects | NKI-TRT-20 + E4's 16 validation subjects |

OASIS-TRT-20 is the test cohort: no script here reads it for training or tuning.

## Run

Data preparation (steps 1–2) runs locally because the Mindboggle volumes and E4 stay on this machine. Training runs on **Colab** by default; the local commands (steps 3–4) remain as an alternative.

### Colab (default for training)

```powershell
# After steps 1-2: archive = Dataset005 (RAS) + two-fold split + manifest + E4's checkpoint_final.pth
python tools\e5_training\build_e5_package.py --raw <tms-data>\nnunet_e5\nnUNet_raw `
  --e4-checkpoint <tms-data>\nnunet_e4\nnUNet_results\Dataset004_E4Regions\nnUNetTrainer_E4Preliminary__nnUNetPlans__3d_fullres\fold_0\checkpoint_final.pth `
  --out <tms-data>\handoff_e5
# Writes e5_contract.json and e5_plans.json here; then the notebook embeds them
python tools\e5_training\build_e5_notebook.py
```

1. Upload `handoff_e5.zip` and `handoff_e5.zip.sha256` to `My Drive/TMS_E5/`.
2. Open [E5_Colab.ipynb](E5_Colab.ipynb) in Colab, choose an L4 (or A100) GPU, then *Runtime → Run all* and allow Drive access. No settings to change.

Run all does setup, archive check, preview, preprocessing, the five-epoch pilots of fold 0 and 1, then the 100-epoch runs of fold 0 and 1, all starting from E4's weights. Finished steps are skipped and interrupted runs continue from their own checkpoint, so after a disconnect Run all is simply started again. At the end it releases the GPU runtime; results stay in `My Drive/TMS_E5/runs/<EXPERIMENT_ID>/`.

The notebook embeds `e5_thresholds.json`: while its state is not `accepted`, Run all stops after the pilots. Rebuild the notebook after the thresholds are accepted. The archive is data only (images, labels, split, manifest, E4 weights); every helper the notebook runs is embedded and hashed in it.

### Local

```powershell
# 1. E4 tissues for the Mindboggle subjects (about 40 s each on the RTX 4070)
python tools\e5_training\build_e5_dataset.py e4 --volumes <mb>\volumes --model <E4 model folder> `
  --python <venv>\Scripts\python.exe --out <mb>\e4_runs
# 2. Dataset005 in RAS, split and manifest
python tools\e5_training\build_e5_dataset.py build --volumes <mb>\volumes --e4-runs <mb>\e4_runs `
  --e4-raw <tms-data>\nnunet_e4\nnUNet_raw\Dataset004_E4Regions --out <tms-data>\nnunet_e5\nnUNet_raw
# 3. Fingerprint, plan (E4's), preprocessing, split, trainer
<venv>\Scripts\python.exe -P tools\e5_training\run_e5_local.py prepare --root <tms-data>\nnunet_e5
# 4. Per fold: five-epoch pilot, then 100 epochs from E4's weights
<venv>\Scripts\python.exe -P tools\e5_training\run_e5_local.py train --root <tms-data>\nnunet_e5 --e4-root <tms-data>\nnunet_e4 --fold 0 --stage pilot
<venv>\Scripts\python.exe -P tools\e5_training\run_e5_local.py train --root <tms-data>\nnunet_e5 --e4-root <tms-data>\nnunet_e4 --fold 0 --stage main
# 5. Tuning (local, after downloading each fold's checkpoint from Drive or after local training):
#    predict NKI-TRT-20 with each fold and score; the better fold is chosen here only
<venv>\Scripts\python.exe -P tools\e5_training\predict_e5.py --model <E5 model folder> --fold 0 --volumes <mb>\volumes\NKI-TRT-20_volumes --out <runs>
python tools\brain_regions\mindboggle_score.py <mb>\volumes\NKI-TRT-20_volumes <runs> <scores.json>
```

The 100-epoch run refuses to start until `e5_thresholds.json` exists with `"state": "accepted"`: the switch thresholds are fixed before training (the team's rule). The OASIS-TRT-20 test is run once, for the chosen fold, and compared with E4 scored by `mindboggle_score.py --merge-dk-only`.

## Tests

```powershell
cd tools\e5_training; python -m unittest -v
cd tools\brain_regions; python -m unittest test_dkt -v
```

## Limits

- Tissue labels of the Mindboggle subjects are E4's predictions (charm-like), not manual.
- Mindboggle subjects are healthy adults; stroke patients are not tested here.
- `demo.py` and MRI Workbench still expect E4's 34 regions; E5 needs a change there (Mert's and İlayda's code) if it passes.

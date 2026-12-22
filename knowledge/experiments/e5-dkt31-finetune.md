---
type: Experiment
title: 'EXP-013: E5, E4 Fine-Tuned to DKT31 on Mindboggle Manual Labels'
description: Fine-tuning E4 to DKT31 regions on Mindboggle-101; both folds trained, fold 1 chosen, tested once on OASIS-TRT-20 and met all five accepted switch thresholds.
status: draft
generated:
  by: claude/opus-5.5
  at: '2026-12-14T23:00:00+03:00'
experiment_id: EXP-013
experiment_state: completed_thresholds_met
sources:
- id: decision
  resource: ../decisions/006-e4-dkt31-regions.md
  title: D-006, E4 regions move to DKT31
- id: tools
  resource: ../../tools/e5_training/README.md
  title: tools/e5_training
- id: exp011
  resource: region-volume-labels.md
  title: EXP-011, E4 and its Mindboggle pilot
---

# EXP-013: E5, E4 Fine-Tuned to DKT31 on Mindboggle Manual Labels

Experiment state: **completed, thresholds met** (planned 2026-12-14, test run 2026-12-22; K1, branch `feat/k1-region-labels`). Implements [D-006](../decisions/006-e4-dkt31-regions.md). Fold 1 met all five accepted switch thresholds on the single OASIS-TRT-20 test; see [Results](#results). Nothing has been switched in Workbench or `demo.py` yet.

## Question

Does fine-tuning E4 on manually edited DKT31 labels make its cortical regions agree better with manual anatomy, without losing tissue quality?

## Design

- **Labels** ([tools/e5_training](../../tools/e5_training/README.md)): 0–5 tissues, 6–36 the 31 DKT31 regions without hemisphere, 37 ignore. Mindboggle subjects: tissues from E4's prediction, regions from the nearest manual label within 3 mm. E4's 83 charm subjects: DK40 labels converted to DKT31 (the three DK-only regions go to the nearest remaining region).
- **Folds**: 0 "manual" trains on 59 Mindboggle subjects (MMRR-21, NKI-RS-22 without the two NKI-TRT-20 people, Extra-18), 1 "mixed" adds E4's 67 charm training subjects. Both validate on NKI-TRT-20 (fold 1 also on E4's 16 validation subjects).
- **Training**: E4's plan and weights (output heads re-initialized), 100 epochs, seed 42, after a five-epoch pilot per fold. Runs on Colab (user direction, 2026-12-14) from `handoff_e5.zip` (Dataset005 + split + manifest + E4's checkpoint) with `E5_Colab.ipynb`; the same pinned environment as E2–E4. A local runner exists as an alternative.
- **Choice and test**: planned as the fold with the higher NKI-TRT-20 region agreement; only that fold is run once on OASIS-TRT-20 and compared with E4. In the event the plan was not followed to the letter: fold 0 had the higher NKI-TRT-20 agreement but could not meet the tissue threshold, so K1 chose fold 1 (see [Results](#results)).

## Baseline (measured 2026-12-14)

E4 on OASIS-TRT-20 (20 subjects, external), scored with `tools/brain_regions/mindboggle_score.py`. "Merged" gives the voxels of DK40's three extra regions to their nearest DKT31 region first, so E4 is scored on the same 31 regions as E5.

| E4 scoring | Region Dice | Region agreement | Precentral Dice | Side |
| --- | --- | --- | --- | --- |
| DK40 as predicted | 0.693 | 80.1% | 0.805 | 99.4% |
| Merged to DKT31 (baseline) | 0.693 | 81.2% | 0.805 | 99.4% |

The DK40 row reproduces the 2026-12-07 pilot ([EXP-011](region-volume-labels.md)).

## Switch thresholds (accepted 2026-12-18)

Proposed by K1 in `tools/e5_training/e5_thresholds.json`; accepted by the team on 2026-12-18 (reported by K1 in chat), after the five-epoch pilots and before any 100-epoch run, as the team's rule requires. They decide after the single OASIS-TRT-20 test whether E5 replaces E4; they do not stop training. If E5 misses any of them, E4 stays.

| Measure (OASIS-TRT-20 unless noted) | E4 baseline | E5 must reach |
| --- | --- | --- |
| Region agreement | 81.2% | ≥ 83.2% |
| Precentral Dice | 0.805 | ≥ 0.80 |
| Side | 99.4% | ≥ 99.0% |
| Tissue mean Dice, E4's 16 charm validation subjects | 0.907 | ≥ 0.902 |
| Subjects with higher region agreement than E4 | — | ≥ 15 of 20 |

## Status

- Mindboggle MMRR-21, NKI-RS-22, NKI-TRT-20 and Extra-18 volumes downloaded to `tms-data/mindboggle_20261214/` (outside Git).
- E4 tissue runs for the 79 training and tuning subjects: done.
- Dataset005 built 2026-12-14: 162 cases in RAS; fold 0 59 train / 20 validation, fold 1 126 / 36.
- Local preprocessing and a local fold-0 five-epoch pilot (RTX 4070, started before the Colab direction): done 2026-12-15. E4's weights loaded (all blocks except the output heads); losses finite (train 0.74 → 0.18, val 0.39 → 0.14); final validation complete on the 20 NKI-TRT-20 subjects, foreground mean Dice 0.134. Last-epoch pseudo Dice: tissues 0.86–0.95, regions ≈ 0 (heads start from scratch; E4's random-start pilot also had regions at 0 and tissues at 0.18–0.88 after five epochs). Epoch time 155–287 s locally. A technical check only, not a result.
- Colab package built 2026-12-15: `tms-data/handoff_e5/handoff_e5.zip` (2.31 GB, SHA-256 `2e54af00…8da4`), passed extraction by hash and the audit (162 RAS cases; Mindboggle 79, IXI 29, MultiAxial 54; E4 checkpoint included). `E5_Colab.ipynb` generated; thresholds embedded as `proposed`, so it stops before the 100-epoch run. Not yet uploaded or run on Colab.
- Colab pilots, experiment `E5_Dataset005_001` (results downloaded 2026-12-18 to `tms-data/e5_colab_pilots_20261218/`): a first L4 session on 2026-12-14 stopped at the plan-hash check (Windows line endings in `e5_plans.json`, fixed); the 2026-12-16 session ran on an NVIDIA A100-SXM4-40GB. Archive, split, plans, trainer and E4 checkpoint hashes match the reviewed package; `test_accessed: false`. Both five-epoch pilots loaded E4's weights and finished with complete validation:

  | Fold | Run time | Epoch times (s) | Train loss | Val loss | Mean validation Dice | Last pseudo Dice |
  | --- | --- | --- | --- | --- | --- | --- |
  | 0 (manual) | 27.8 min | 274–320 | 0.73 → 0.23 | 0.35 → 0.19 | 0.133 (20 NKI-TRT-20) | tissues 0.85–0.96, regions ≈ 0 |
  | 1 (mixed) | 29.8 min | 275–314 | 0.78 → 0.30 | 0.38 → 0.22 | 0.128 (36) | tissues 0.83–0.93, regions ≈ 0 |

  Technical checks only, as for the local pilot. On this A100 session an epoch took about 295 s, slower than the local RTX 4070 (E4 median 154 s) and E2's A100 session (72–93 s); the cause was not investigated. At that speed one 100-epoch fold takes about 8 h.
- `E5_Colab.ipynb` rebuilt 2026-12-18 with the accepted thresholds; its embedded helper, trainer, plan and contract hashes match the recorded `E5_Dataset005_001` experiment, so the same experiment continued (pilots skipped).
- 100-epoch training finished on Colab (2026-12-18 to 2026-12-20; results downloaded to `tms-data/e5_trained/`, outside Git). Fold 0 was interrupted once by a Colab disconnect after epoch 32 and resumed from its own checkpoint at epoch 33 (33 + 67 logged epochs, none repeated); fold 1 ran in one session (100 epochs). Both final checkpoints loaded for inference with the frozen plan (SHA-256 of `checkpoint_final.pth`: fold 0 `8E9F0ECB…3754`, fold 1 `99D9878C…483C`).
- Tuning on NKI-TRT-20 ran on Colab (T4, 2026-12-21, `E5_Tuning_Colab.ipynb`, experiment `E5_Dataset005_tuning_001`); the 16-subject tissue check and the OASIS-TRT-20 test ran locally on 2026-12-22.

## Results

All numbers are measured; scripts are in [tools/e5_training](../../tools/e5_training/README.md), outputs outside Git (`tms-data/e5_trained/`, `e5_tuning_results_20261222/`, `e5_tissue_check_20261222/`, `e5_oasis_test_fold1_20261222/`).

**nnU-Net validation (hemisphere-free, NKI-TRT-20, 20 subjects, not trained on by either fold).** Foreground mean Dice 0.876 (fold 0) and 0.851 (fold 1; 36 validation subjects); mean region Dice on NKI-TRT-20 0.861 and 0.852; lowest region parsorbitalis (0.779, 0.736). Fold 1 on its E4 validation subjects: IXI (6) region Dice 0.817, MultiAxial (10) 0.816.

**Tuning on NKI-TRT-20 (sides restored from the midline, `predict_e5.py` + `mindboggle_score.py`, 20 subjects).**

| Measure | Fold 0 | Fold 1 |
| --- | --- | --- |
| Region agreement | 89.1% | 88.2% |
| Precentral Dice | 0.823 | 0.817 |
| Side | 99.65% | 99.64% |
| Mean region Dice | 0.770 | 0.761 |

Fold 0 had higher region agreement in 19 of 20 subjects (mean difference +0.009).

**Tissue check, E4's 16 charm validation subjects** (`tissue_check_e5.py`; regions merged into gray matter, ignore counted as gray matter, as for E4's 0.907). The method reproduces E4's per-tissue numbers closely.

| Tissue Dice | E4 | Fold 0 | Fold 1 |
| --- | --- | --- | --- |
| Skin / skull / CSF | 0.908 / 0.874 / 0.880 | 0.887 / 0.851 / 0.854 | 0.912 / 0.878 / 0.878 |
| Gray / white matter | 0.924 / 0.948 | 0.906 / 0.931 | 0.923 / 0.948 |
| Five-tissue mean | 0.907 | **0.886** | **0.908** |

Fold 0 trained on Mindboggle only and never saw charm-labeled data; its tissue mean is below the 0.902 threshold whatever the OASIS result, so it cannot pass the accepted rule.

**Fold choice (K1, 2026-12-22).** Fold 1, although fold 0 was ahead on NKI-TRT-20 region agreement: the plan's written rule (higher NKI-TRT-20 agreement) was set aside because fold 0 fails a threshold fixed before training. The tissue measure used the 16 E4 validation subjects, not the test cohort. Fold 0 was never run on OASIS-TRT-20.

**Test, OASIS-TRT-20, fold 1, run once (2026-12-22, 20 subjects, E4 scored with `--merge-dk-only`).**

| Measure | E4 baseline | E5 fold 1 | Threshold | Met |
| --- | --- | --- | --- | --- |
| Region agreement | 81.2% | **88.0%** | ≥ 83.2% | yes |
| Precentral Dice | 0.805 | **0.828** | ≥ 0.80 | yes |
| Side | 99.4% | **99.4%** | ≥ 99.0% | yes |
| Tissue mean Dice, 16 charm validation subjects | 0.907 | **0.908** | ≥ 0.902 | yes |
| Subjects above E4's region agreement | — | **20 of 20** (+0.053 to +0.087, mean +0.068) | ≥ 15 | yes |

Other measures: mean region Dice 0.760 (E4 0.693), cortex Dice 0.881 (E4 0.877), coverage 99.9%. By the accepted rule E5 fold 1 replaces E4 as the region model; the switch in Workbench and `demo.py` and the model freeze are still team decisions (Mert, İlayda), and no anatomical or clinical check has been made beyond agreement with Mindboggle's manual labels.

## Limits

- Mindboggle tissue labels are E4 predictions, not manual.
- Healthy adults only; stroke cases are not covered.
- Region agreement counts a voxel as covered only if a predicted region lies within 3 mm.
- The tissue threshold was measured on the 16 subjects of E4's validation set, which fold 1 also uses as validation; they are held out of training for both folds but are not an external cohort.
- Fold 0's missed tissue threshold means the written fold-choice rule was not applied; the deviation was K1's decision after seeing the tissue check, not a pre-registered rule.

[Experiments](index.md) · [Current state](../current.md)

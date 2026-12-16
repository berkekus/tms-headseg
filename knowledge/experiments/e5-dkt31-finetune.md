---
type: Experiment
title: 'EXP-013: E5, E4 Fine-Tuned to DKT31 on Mindboggle Manual Labels'
description: Plan, fixed baseline and proposed switch thresholds for fine-tuning E4 to DKT31 regions on Mindboggle-101; no training has run yet.
status: draft
generated:
  by: claude/opus-5.5
  at: '2026-12-14T23:00:00+03:00'
experiment_id: EXP-013
experiment_state: planned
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

Experiment state: **planned** (2026-12-14, K1 desktop, branch `feat/k1-region-labels`). Implements [D-006](../decisions/006-e4-dkt31-regions.md). No E5 training has run.

## Question

Does fine-tuning E4 on manually edited DKT31 labels make its cortical regions agree better with manual anatomy, without losing tissue quality?

## Design

- **Labels** ([tools/e5_training](../../tools/e5_training/README.md)): 0–5 tissues, 6–36 the 31 DKT31 regions without hemisphere, 37 ignore. Mindboggle subjects: tissues from E4's prediction, regions from the nearest manual label within 3 mm. E4's 83 charm subjects: DK40 labels converted to DKT31 (the three DK-only regions go to the nearest remaining region).
- **Folds**: 0 "manual" trains on 59 Mindboggle subjects (MMRR-21, NKI-RS-22 without the two NKI-TRT-20 people, Extra-18), 1 "mixed" adds E4's 67 charm training subjects. Both validate on NKI-TRT-20 (fold 1 also on E4's 16 validation subjects).
- **Training**: E4's plan and weights (output heads re-initialized), 100 epochs, seed 42, after a five-epoch pilot per fold. Runs on Colab (user direction, 2026-12-14) from `handoff_e5.zip` (Dataset005 + split + manifest + E4's checkpoint) with `E5_Colab.ipynb`; the same pinned environment as E2–E4. A local runner exists as an alternative.
- **Choice and test**: the fold with the higher NKI-TRT-20 region agreement is chosen; only that fold is run once on OASIS-TRT-20 and compared with E4.

## Baseline (measured 2026-12-14)

E4 on OASIS-TRT-20 (20 subjects, external), scored with `tools/brain_regions/mindboggle_score.py`. "Merged" gives the voxels of DK40's three extra regions to their nearest DKT31 region first, so E4 is scored on the same 31 regions as E5.

| E4 scoring | Region Dice | Region agreement | Precentral Dice | Side |
| --- | --- | --- | --- | --- |
| DK40 as predicted | 0.693 | 80.1% | 0.805 | 99.4% |
| Merged to DKT31 (baseline) | 0.693 | 81.2% | 0.805 | 99.4% |

The DK40 row reproduces the 2026-12-07 pilot ([EXP-011](region-volume-labels.md)).

## Switch thresholds (proposed, not accepted)

Proposed by K1 in `tools/e5_training/e5_thresholds.json`. Per the team's rule they are fixed before training; the 100-epoch run refuses to start until the file says `accepted`.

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
- 100-epoch training, tuning and test: not started; training waits for accepted thresholds.

## Limits

- Mindboggle tissue labels are E4 predictions, not manual.
- Healthy adults only; stroke cases are not covered.
- Region agreement counts a voxel as covered only if a predicted region lies within 3 mm.

[Experiments](index.md) · [Current state](../current.md)

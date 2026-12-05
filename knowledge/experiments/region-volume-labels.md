---
type: Experiment
title: 'EXP-011: Region Volume Labels from charm Surfaces (Feasibility)'
description: DK40 regions transferred from charm's cortical surfaces to gray-matter voxels on four E2 training subjects in 5–7 s each; regions are compact, but charm's left cortex is thin in MultiAxial stroke cases.
status: draft
generated:
  by: claude/opus-5.5
  at: '2026-12-05T12:00:00+03:00'
experiment_id: EXP-011
experiment_state: completed_feasibility
sources:
- id: tool
  resource: ../../tools/brain_regions/volume_labels.py
  title: tools/brain_regions/volume_labels.py
- id: regions
  resource: ../../tools/brain_regions/README.md
  title: tools/brain_regions, surface regions
- id: datasets
  resource: ../references/datasets.md
  title: MultiAxial (D01) facts, including the left-hemisphere stroke cohort
---

# EXP-011: Region Volume Labels from charm Surfaces (Feasibility)

Experiment state: **feasibility completed** (2026-12-05, K1 desktop, branch `feat/k1-region-labels`). This is the first step of the proposal to predict brain regions with our own model ("Yol 2"); training is not decided.

## Question

Can charm's surface-based atlas regions be turned into clean volume labels that a segmentation model could learn?

## Method

`volume_labels.py` gives each charm gray-matter voxel (`final_tissues` = 2) the DK40 code of the nearest point on the white, central or pial surface of either hemisphere. The three surfaces share one vertex order, so `regions.py`'s per-vertex labels apply to all of them. Voxels more than 3 mm from every surface point, or nearest an unlabeled vertex (medial wall), become "other gray matter". Codes: 1 other gray matter, 1001+ left, 2001+ right.

Subjects: E2 training subjects only (GU008, IXI028, NC013, then GU016). No validation, calibration or test subject was used. Outputs are outside Git in `tms-data/region_labels_feasibility_20261205/`.

## Results

| Subject | Time | Regions | Cortical share of gray matter | Median largest connected part | Left / right precentral |
| --- | --- | --- | --- | --- | --- |
| GU008 | 7 s | 68 | 72.8% | 100% | 7.4 / 13.6 mL |
| IXI028 | 5 s | 68 | 71.7% | 100% | 11.1 / 11.7 mL |
| NC013 | 5 s | 68 | 74.2% | 100% | 6.5 / 14.7 mL |
| GU016 | 7 s | 68 | 70.5% | 100% | not tabulated |

- Regions follow the cortical ribbon in the slice figures and are compact: the worst region (GU008 left supramarginal) keeps 81% in its largest part; all others keep at least 96%.
- The remaining ~28% of gray matter is cerebellum, deep gray matter and medial wall.

**Left-hemisphere deficit in MultiAxial.** The small left precentral regions come from charm's surfaces, not from the transfer. On charm's own surfaces, the median pial–white distance is lower on the left in all 18 local MultiAxial runs (by more than 0.4 mm in 13; up to 1.74 mm in GU016), but within ±0.1 mm in the IXI, SynthRAD2023 and Ernie runs (34 runs). In seven MultiAxial subjects, charm's left/right gray-matter volume ratio was 0.68–0.96, while the MultiAxial reference labels gave 0.96–1.26. GU016's slices show a large abnormal left-hemisphere region where charm's cortex is mostly missing. MultiAxial's clinical subjects are chronic aphasia stroke patients with predominantly left-hemispheric lesions ([datasets](../references/datasets.md)), so lesion-related surface failure is the likely cause. This is an interpretation, not a lesion-by-lesion check.

**E2 inherits the deficit (same day, E2 validation).** On the ten MultiAxial validation subjects, the left/right gray-matter volume ratio (split at the median x of the brain) was 1.05 in the MultiAxial reference, 0.94 in charm's labels and 0.93 in E2's predictions; E1, trained on the reference labels, gave 1.01. On the six IXI validation subjects charm and E2 were symmetric (0.98–1.04). Against the reference, gray-matter Dice was lower on the left than on the right for charm (0.755 / 0.806) and E2 (0.762 / 0.814), and less so for E1 (0.844 / 0.883). E1's higher Dice partly reflects training on the reference; the volume ratio is the more neutral sign. The worst case was GU033 (ratio 0.80 charm, 0.83 E2, 0.98 E1, 1.07 reference). E2's overall validation Dice of 0.914 is scored against charm labels and cannot show this.

## Implications (proposals, not decisions)

- Generating labels is cheap: all 83 E2 subjects would take about 10 minutes once their charm surfaces are available.
- Region labels in stroke-affected MultiAxial hemispheres are unreliable. A region model could mark such voxels as ignored during training (as E3 does with label 6), or train regions mainly on IXI.
- E2 learned the left-sided deficit from charm. For a later E2/E3 revision, the MultiAxial training labels could take brain tissues (gray matter, white matter, CSF) from the semi-manual MultiAxial reference and head tissues from charm, or ignore voxels near lesions.
- Lesioned cortex is also the expected hard case for hospital stroke-rehabilitation patients.

## Checks

Four synthetic tests in `tools/brain_regions/test_volume_labels.py` cover nearest-point codes, the distance limit (inclusive), world coordinates from the affine and the connected-part summary; all 12 brain-region tests pass.

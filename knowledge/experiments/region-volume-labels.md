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

## Training labels (same day)

`tools/nnunet_prep/prepare_regions.py` builds tissue + region labels for E2 train/validation subjects: E2 tissues, the 34 DK40 cortical regions without hemisphere (labels 6–39; nnU-Net mirrors left and right), 4 = other gray matter (cerebellum, deep gray matter, brainstem by charm's `labeling.nii.gz`), and 40 = ignore for gray matter that the surfaces do not reach. Version 2 (`tms-data/region_labels_v2_20261205/`): 32 subjects (27 train, 5 validation), 4–7 s each, all 34 regions in every subject, 4–8 mL ignore. The laptop's 27 MultiAxial charm folders had been deleted locally but survived in the Drive backup `out.zip` (17.2 GB, 2026-11-05); their surfaces, `labeling.nii.gz` and T1 were extracted to `tms-data/charm_laptop_MA/m2m_from_out_zip/`. Version 3 (`tms-data/region_labels_v3_20261205/`, same rules): **59 subjects** (48 train, 11 validation; 45 MultiAxial, 14 IXI), all 34 regions in each, 4–8 mL ignore. The remaining 24 (15 IXI, 9 MultiAxial) were run by K2 on macOS; K2 sent their surfaces, `labeling.nii.gz` and T1 (`K2_CHARM_surfaces_labeling_T1_24cases_20261205.zip`: 24/24 complete, 14 surface files each, no other entries), extracted to `tms-data/charm_K2/m2m_from_k2_zip/`. **Version 4 (`tms-data/region_labels_v4_20261205/`) covers all 83 E2 subjects** (67 train, 16 validation; 54 MultiAxial, 29 IXI): all 34 regions in each, 4–8 mL ignore, no grid mismatch between charm's labeling and E2's labels.

**E4 training package (2026-12-06).** `tools/e4_training/build_e4_package.py` packed E2's images and the version 4 labels as `Dataset004_E4Regions` (`handoff_e4.zip`, 1.18 GB, SHA-256 `d7c21489…3a61`, outside Git) with E2's 67/16 split. The notebook's checks (hash, split, labels 0–40, manifest volumes, lossless RAS copy) passed locally: source axes RAS 54 / PSR 29, RAS copy 83/83. `E4_Colab.ipynb` is generated from the E2 workflow like E3's.

**E4 preliminary training (2026-12-06, local).** Colab did not allocate an L4 or A100, so `tools/e4_training/run_e4_local.py` ran the notebook's checks and training on the K1 desktop (RTX 4070 12 GB, 16 GB RAM): 3 augmentation workers, one validation export process. With nnU-Net's default parallel export, the pilot's validation ran out of RAM (2.95 GB per case for 40 float64 class maps), so validation was rerun alone. Epochs took 142–171 s; two epochs took 466 and 690 s while other applications filled GPU memory and part of the model spilled to system memory, and speed returned after they were closed. The 100-epoch run took 15:56–20:31. Validation on the 16 E2 validation subjects, against the charm-derived labels:

| Group | Skin | Skull | CSF | White matter | Other gray matter | Mean of 34 regions | Lowest region |
| --- | --- | --- | --- | --- | --- | --- | --- |
| IXI (6) | 0.918 | 0.866 | 0.862 | 0.955 | 0.928 | 0.810 | entorhinal 0.688 |
| MultiAxial (10) | 0.903 | 0.879 | 0.894 | 0.945 | 0.915 | 0.805 | entorhinal 0.660 |

Merging labels 4 and 6–39 into gray matter (ignore 40 counted as gray matter in the reference), the five-tissue mean Dice was 0.907 against E2's 0.914 on the same 16 cases (E4/E2: skin 0.908/0.913, skull 0.874/0.886, CSF 0.880/0.889, gray matter 0.924/0.930, white matter 0.948/0.952). E4 therefore gives regions without charm at a small tissue cost. The region references are charm surface labels, including the MultiAxial left deficit; no anatomical check has been made. Results are outside Git in `tms-data/nnunet_e4/`.

**Left/right assignment (same day, 16 validation subjects).** The true side of each reference region voxel was taken from the nearest charm surface vertex. A plane at the median x of E4's predicted brain, perpendicular to the image x axis, put 96.5% of region voxels on the correct side (IXI 98.1%, MultiAxial 95.5%; worst 92.6%), because heads are tilted by a few degrees. With that split, mean Dice over the 68 sided regions was 0.785 (left) / 0.782 (right) in IXI and 0.712 / 0.752 in MultiAxial, against 0.81 without sides; medial regions (cingulate, cuneus, medial orbitofrontal) were worst. A plane fitted to the mirror symmetry of E4's predicted brain (yaw and roll within ±5.2°) put **99.56%** on the correct side (worst 99.01%), close to the best linear separator fitted to the truth (99.64%); its 68-region Dice was not recomputed. Slices of GU033, NYU005 and IXI148 showed E4's regions following the reference closely, with side errors along the midline and region-boundary differences elsewhere; in GU033's lesioned left hemisphere E4, like the reference, left the missing cortex unlabeled. Scripts were one-off; outputs are in `tms-data/e4_hemi_check_20261206/`.

**Anatomical accuracy (proposed, deferred by the user on 2026-12-06).** All scores above measure agreement with charm. Options considered: (1) an external test on manually edited labels, Mindboggle-101 ([D21](../references/datasets.md)): run E4 and charm, score the 31 regions DKT31 shares with DK40 per hemisphere; its labels were edited from FreeSurfer starting labels, and DKT redraws some DK boundaries; (2) agreement with FreeSurfer recon-all, which is independent of charm but not ground truth; (3) a physician's visual rating of key boundaries such as the precentral gyrus and central sulcus; (4) whether Brainsight motor hotspots fall in E4's precentral region, which needs hospital data and ethics/KVKK approval. Option 1 was preferred; the user chose to build charm-free region coloring in Workbench first and maybe return to the test afterwards.

**Mindboggle pilot, E4 (measured 2026-12-07, K1 desktop).** With the user's go-ahead after the Workbench work, K1 downloaded OASIS-TRT-20 volumes (OSF `tyvhs`, 408,405,203 bytes, SHA-256 `fc710839…bfce66`) to `tms-data/mindboggle_20261207/`. The set has 20 OASIS-1 subjects, none in E4's training or validation data. All T1s are 1 mm, mm units and on the same grid as their labels. E4 ran on each original-space `t1weighted.nii.gz` through `demo.py predict --experiment E4 --device cuda` (TTA on) in 21–78 s, with all 20 exits 0. A scratch script scored E4 against `labels.DKT31.manual.nii.gz` on the 31 regions DKT31 shares with DK40, per hemisphere. E4's side came from the symmetry plane; the manual left labels lay at −x in every subject.

| Measure (20 subjects) | Mean | Lowest subject |
| --- | --- | --- |
| Region Dice, 62 regions | 0.693 | 0.671 |
| Cortex Dice (all region voxels, ignoring the region) | 0.877 | 0.859 |
| Region agreement: nearest E4 region voxel (within 3 mm) has the manual region and side | 80.1% | 77.9% |
| … excluding manual voxels whose nearest E4 region is bankssts, frontal pole or temporal pole (2.3%) | 82.0% | 79.9% |
| Side correct | 99.40% | 98.65% |
| Manual cortex voxels with an E4 region voxel within 3 mm | 99.84% | 99.62% |

Highest region Dice: precentral 0.80 on both sides (88.7% agreement), superior parietal and precuneus 0.77–0.78. Middle frontal (the DLPFC approximation): caudal 0.77/0.75 and rostral 0.68/0.66 (left/right). Lowest: pars orbitalis 0.49, entorhinal 0.55, parahippocampal 0.60, fusiform and cuneus 0.62. Mean Dice is 0.686 on the left and 0.701 on the right.

How to read this:
- The manual labels follow the DKT protocol, which moves some DK boundaries. Part of the gap to the 0.81 validation score therefore comes from the protocols, not from E4.
- The cortex Dice shows that gray-matter thickness differences also lower region Dice. The agreement measure does not depend on thickness.
- charm on the same subjects separates E4's own error from charm's (its teacher).

**charm on the same Mindboggle subjects (measured 2026-12-07).** charm 4.6 ran T1-only on OASIS-TRT-20-1 to -3: one at a time, math-library threads limited to 1, 41–46 min each, exit 0. Its DK40 surface regions went to voxels with `volume_labels.py` and were scored with the same script.

| Same 3 subjects | charm | E4 |
| --- | --- | --- |
| Region Dice, 62 regions | 0.695 | 0.692 |
| Cortex Dice | 0.891 | 0.876 |
| Region agreement | 80.5% | 80.2% |
| Side correct | 99.79% | 99.54% |
| Precentral / postcentral | 0.82 / 0.77 | 0.79 / 0.74 |
| Caudal / rostral middle frontal | 0.78 / 0.68 | 0.75 / 0.68 |
| Entorhinal / pars orbitalis | 0.52 / 0.41 | 0.59 / 0.41 |

Against manual labels, E4 matches its teacher: overall within 0.003 Dice. It is 0.03 lower on the motor and middle frontal regions and higher on entorhinal. The roughly 0.69 ceiling therefore comes from charm's labels and the DK–DKT protocol difference, not from E4's training. More training on charm labels is unlikely to help; manual labels would be needed. A team note proposing DKT31 and Mindboggle fine-tuning was drafted on 2026-12-07; no decision has been made. With three subjects this comparison is a pilot.

Three attempts to correct the MultiAxial left-hemisphere deficit in the labels did not isolate it:

| Attempt | Result |
| --- | --- |
| Replace MultiAxial brain tissues with the reference (version 1) | Left/right ratio 0.95 → 1.09, but a median 285 mL changed per subject: mostly the reference's different gray-matter convention, which would give the model two conventions |
| Ignore thick charm–reference disagreements | 66–205 mL ignored per subject in both hemispheres; the disagreement is widespread, not lesion-bound |
| Ignore disagreements within 10 mm of thick dark reference CSF | The "lesion" mask took 121–473 mL, including ventricles and atrophy-widened sulci, so most disagreement still qualified |

A correction needs lesion masks, which MultiAxial does not release. Version 2 therefore keeps E2's tissues and the deficit; the deficit stays a known limitation.

## Implications (proposals, not decisions)

- Generating labels is cheap: all 83 E2 subjects would take about 10 minutes once their charm surfaces are available.
- Region labels in stroke-affected MultiAxial hemispheres are unreliable. A region model could mark such voxels as ignored during training (as E3 does with label 6), or train regions mainly on IXI.
- E2 learned the left-sided deficit from charm. For a later E2/E3 revision, the MultiAxial training labels could take brain tissues (gray matter, white matter, CSF) from the semi-manual MultiAxial reference and head tissues from charm, or ignore voxels near lesions.
- Lesioned cortex is also the expected hard case for hospital stroke-rehabilitation patients.

## Checks

Four synthetic tests in `tools/brain_regions/test_volume_labels.py` cover nearest-point codes, the distance limit (inclusive), world coordinates from the affine and the connected-part summary; all 12 brain-region tests pass.

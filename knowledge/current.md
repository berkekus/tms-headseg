---
type: Project State
title: Current State
description: Start here for confirmed direction, evidence gaps, and the next useful action.
status: draft
generated:
  by: codex/gpt-6
  at: '2026-10-23T10:06:38+03:00'
sources:
- id: session
  resource: references/session-observations.md
  title: User direction and local observations
- id: proposal
  resource: references/proposal-form.md
  title: Current five-page project proposal
- id: revised
  resource: references/module-a-roadmap-revised.md
  title: Revised seventeen-page roadmap
- id: team
  resource: references/module-a-roadmap-team-update.md
  title: Latest nineteen-page roadmap and expanded team proposal
---

# Current State

## Study guide - 2026-12-24

The [study guide](references/anatomical-localization-studies.md) offers two clinical research examples and [three anatomy examples](experiments/workbench-atlas-ui.md#five-examples-in-one-list). The E5 guide in [Standard 0.3.2](experiments/workbench-atlas-ui.md#standard-032-publication) uses predicted DKT31 parcels and accepts manual points only. The [MNI152 exercise](experiments/workbench-atlas-ui.md) compares manual picks with atlas-specific geometric references on DK40 and a2009s. Physician views retain confirmed reviews and notes separately for each atlas. No indication or clinical target is approved.

## Workbench atlas review — 2026-12-15

The local MNI152 demo supports DK40 and a2009s. Both workspaces now separate tissue, surface and region controls from camera reset. [EXP-012](experiments/workbench-atlas-ui.md) records 132 passing tests and native Windows checks. Anatomy review now links points to MRI slices, compares mesh area by atlas name and reopens compatible v3 JSON. The PDF can include the visible 3D rendering. Functional analysis remains separate. Physical touchpad and cross-platform review remain open.

## E4 cortical regions and DKT31 — 2026-12-06/14

**Trained (measured, validation only).** E4 (`Dataset004_E4Regions`: five tissues plus 34 DK40 regions without hemisphere) completed 100 epochs on the K1 desktop GPU. On the fixed 16 validation subjects, the mean region Dice is 0.810 for IXI and 0.805 for MultiAxial; entorhinal is the lowest region. Merged tissue Dice is 0.907, against 0.914 for E2. The test hold-out is still closed. [EXP-011](experiments/region-volume-labels.md).

**Left/right.** The side comes from a mirror-symmetry plane fitted to each prediction. It agreed with charm's surfaces for 99.56% of region voxels; a plane along the image x axis agreed for 96.5%. [EXP-011](experiments/region-volume-labels.md).

**Workbench (Technical Team only).** E4 is in the Technical model list and shows its regions in **3D view → Brain regions → DK40** without charm ([volume_regions](../tools/brain_regions/README.md#without-charm-regions-from-an-e4-prediction), [INFERENCE.md](../tools/mri_prototype/INFERENCE.md)). E3 and E4 cannot be saved as a physician setup. The automated suites pass (123 Workbench, 22 brain-region, 8 E4 inference). On the non-training Ernie T1, 84–85% of colored vertices match charm's own DK40 regions. That compares two methods; it is not an anatomical validation. An on-screen manual click-through has not been done. The user opened a PR from `feat/k1-region-labels`; team review is pending.

**Anatomical accuracy (proposed, deferred).** Mindboggle-101 (CC BY 4.0; manually edited DKT31 labels, 31 of the 34 DK40 regions) is the candidate reference ([D21](references/datasets.md)). The user deferred the test on 2026-12-06 and agreed to the pilot on 2026-12-07. On the 20 OASIS-TRT-20 subjects, E4 reached a mean region Dice of 0.693 (precentral 0.80), 80.1% nearest-region agreement and 99.4% correct side; on 3 of them charm scored the same (0.695 against E4's 0.692), so the ceiling is the charm labels and the DK–DKT difference. Whether that is good enough for physicians is a team decision.

**Decided 2026-12-14: DKT31.** The team accepted moving E4's regions to DKT31 and fine-tuning on Mindboggle's manual labels ([D-006](decisions/006-e4-dkt31-regions.md)). The successor is E5 ([EXP-013](experiments/e5-dkt31-finetune.md), [tools/e5_training](../tools/e5_training/README.md)); E4 stays in use until E5 passes the switch thresholds. E4's fair DKT31 baseline on OASIS-TRT-20 is 81.2% region agreement (Dice 0.693, precentral 0.805, side 99.4%).

**E5 result (measured 2026-12-22).** Both 100-epoch folds trained on Colab. K1 chose fold 1 (fold 0 had higher NKI-TRT-20 region agreement but missed the tissue threshold, 0.886 against 0.902). Fold 1, run once on OASIS-TRT-20, met all five accepted switch thresholds: region agreement 88.0% (E4 81.2%, needed 83.2%), precentral Dice 0.828, side 99.4%, tissue Dice 0.908 on E4's 16 validation subjects, 20 of 20 subjects above E4 ([EXP-013](experiments/e5-dkt31-finetune.md)). By the accepted rule E5 replaces E4 as the region model.

**Workbench.** The source viewer and development tool support [live English and Turkish switching](../tools/mri_prototype/README.md#language). Current source opens [local studies](../tools/mri_prototype/README.md#local-studies) without accounts. Standard 0.2.1 introduced [update notifications, verified downloads and user-approved restarts](../packaging/standard/README.md#update-notifications). Users of 0.2.0 and development builds should install the latest release manually. The [Standard installer](../packaging/standard/README.md) bundles E5 and its CPU runtime. The [0.2.0 release](https://github.com/berkekus/tms-headseg/releases/tag/workbench-standard-v0.2.0) includes Apple Silicon and Windows x64 installers. Automated startup and model loading passed on each platform. Human acceptance remains open. Both [Standard 0.3.0 installer checks](experiments/workbench-atlas-ui.md#standard-030-installer-checks) passed. [Standard 0.3.1](https://github.com/berkekus/tms-headseg/releases/tag/workbench-standard-v0.3.1) fixes the in-app download redirect. Users of 0.2.1 and 0.3.0 must install the hotfix manually. **Build 3D model** uses E5 fold 1. Only the development tool launches CHARM. The [E5 CPU memory check](experiments/workbench-atlas-ui.md#e5-cpu-memory-check) measured 5.94 GiB peak worker RSS on one Mac scan. Launch [technical.py](../tools/mri_prototype/technical.py) from source to test models. The local GU011 run and DKT31 viewer checks are recorded in [EXP-012](experiments/workbench-atlas-ui.md#e5-desktop-integration-check--2026-12-22). E4 remains available for technical comparisons. Model freeze and anatomical testing for physician use remain open.

## Functional map intake — 2026-12-09

Technical Workbench can inspect a supplied 3D activation or connectivity map on its paired T1 grid. Synthetic verification covered left/right orientation, signed colors, threshold, opacity, and rejection of invalid inputs. The initial hospital handoff needs the matching T1 and either a documented processed map or a description of the available raw acquisition and protocol. Registration, functional target selection, and clinical evaluation remain separate. [Workflow](../tools/mri_prototype/README.md#inspect-a-processed-functional-map).

## Current-interface demo video - 2026-11-20

**Latest delivery (version 6):** resumed the interrupted local export using the existing Physician scenario. The completed MP4 is 111.68 seconds, 1440 x 960 / 60 fps, 35,175,787 bytes; all 6,701 frames decoded and exact saved-view restoration passed. Saved the replacement successfully. Same-MRI prior E2 replay, no new inference; primary captions Turkish with two English progress detail captions. User acceptance remains pending. [Resume evidence](experiments/workbench-demo-video-20261120.md#resumed-interrupted-export-and-delivered-version-6).

**Latest requested revision—Build-to-result flow (Library version 5):** the Physician opens a new MRI, clicks **Build 3D view**, sees time-compressed E2 progress, and reviews the matching completed result in that same study. Turkish progress captions are finalized. The progress values and 2:27 elapsed time come from a previously completed E2 run on the exact same Ernie MRI; no new inference was started. The E2 result is not opened through **Open saved study**. The video is **111.68 seconds, 1440 x 960 / 60 fps**; all **6,701 frames decoded**, and exact saved-view restoration passed. The later saved-study scene is only for opening the atlas-compatible MNI152 example. The app output guard and existing source remain unchanged. [Production record and provenance](experiments/workbench-demo-video-20261120.md).

The preceding accepted flow used the same registration, MRI, 3D controls, Brain regions and save/resume sequence, with slower cursor travel (0.55 s) and 3D drags (15% longer). Its version 3 lasted 112.03 seconds and all 6,722 frames decoded. [Prior revision evidence](experiments/workbench-demo-video-20261120.md#accepted-flow-slower-mouse-revision).

The user rejected the initial promotional edit and requested a click walkthrough under two minutes, emphasizing 3D settings and colored Brain regions. Replaced it with a **73.75-second 1080p Turkish-captioned silent walkthrough**, showing an instructional cursor, actual widget actions, 3D controls and surface-setting comparisons. Brain regions explicitly switches from E2 to the existing atlas-compatible MNI152 model: DK40/a2009s coloring, region identification/visibility and M1/DLPFC highlighting are shown. All 885 video frames decoded successfully. No application-source change, new inference, training or E3 rehearsal occurred. The replacement was saved; user acceptance is pending. [Production and verification](experiments/workbench-demo-video-20261120.md).

## Surface display defaults — 2026-11-19

At the user's request, both workspaces now default to **1-voxel surface detail / 0.50 smoothing**, including results reopened without a saved view. Manual overrides and saved custom views remain supported. All 116 GUI tests and the existing native E2-result 3D check passed; source hashes were unchanged. No new inference or resumed E3 test was run. The existing user session remains open on its loaded code; reopen the app to use the update. [Evidence](experiments/workbench-surface-defaults.md).

## E3 technical option — later on 2026-11-19

The user subsequently supplied the E3 run. Its epoch-100 checkpoint and fixed sixteen-case summary passed local audit. Technical-only E3 inference is implemented with 114 GUI and 28 inference/report tests passing; Physician remains E2. **Native E3 verification is incomplete:** the user stopped the separate first-tile-stalled rehearsal. Its processes were terminated without interrupting the Physician E2 run, which completed. Do not resume E3 testing without further user direction. [Audit and disposition](experiments/e3-technical-inference.md).

## Local demo setup — 2026-11-19

The user requested the latest checkout before the November 20 demo. Local main is now `d6d6c85`, with pre-existing work preserved. The ignored workstation configuration selects **E2**, CPU and no TTA. All 110 Workbench tests passed; a real GU011 E2 run completed and opened automatically in native 3D in 140.3 s. The normal app is open at workspace selection; first local account creation/sign-in remains with the user. **E3 is not supported by the current inference selector/CLI**, and no E3 checkpoint was found in the inspected local model directories. See the [rehearsal evidence and remaining E3 work](experiments/workbench-demo-rehearsal-20261119.md). Older entries below retain their original observation dates.

Last substantive update: 2026-11-03. Project stage: preliminary E1 validation and baseline exploration.

## Confirmed direction

- This knowledge base is entirely in English and lives beside the project in Git.
- Outputs and acceptance criteria are independent of any particular downstream application.
- Module A is the current implementation focus. Optional targeting work does not determine its completion.
- Preserve source claims, proposals, decisions, and measured results as distinct records.
- The user confirms a four-person team; member names, capacities, and final responsibilities are not yet recorded.
- The user now identifies model training as their workstream and requested E1 preparation from the supplied K2 handoff; this does not assign the remaining team roles.

The first two choices come directly from the user; document review is not implied.[^session]

## Evidence available

- Five project PDF artifacts have been inspected and fingerprinted in the [source catalog](references/source-catalog.md), including the latest nineteen-page `tms-modul-a (1).pdf` (SRC-006).
- The current proposal is five pages and requires one local application, a documented local API, local inference/data handling, and interactive inspection. The coding roadmap primarily describes a CLI; UI/API and local-dataflow work remain to schedule.[^proposal]
- The revised roadmap clarifies coordinates, validation splits, class-specific cleanup, face coverage, numerical targets, and benchmark failures. These are source-level improvements, not approved thresholds or validated implementations. Remaining contradictions are recorded in the [alignment review](reviews/roadmap-alignment.md).[^revised]
- SRC-006 changes section 9.2: expanded roles, weekly work, interfaces, backups, and coordination rules. Surrounding extracted text matches SRC-005. The [team plan](team.md) captures the update as proposed/unassigned; UI/API ownership and workload balance remain open.[^team]
- A local SimNIBS 4.6 installation and public Ernie inputs have been inspected. Earlier T1-plus-T2 trials stalled with OpenBLAS errors; a child-thread-limited retry completed on 2026-11-02 with new mesh, labels, and report.[^session]
- A shared Qt desktop [CHARM launcher prototype](../tools/charm_gui/README.md) now targets macOS and Windows with input selection, fresh-job execution, live logs, cancellation, and result-opening controls. The macOS ARM64 app bundle built and passed a native startup check; installed CHARM help also exited successfully. The Windows process path passed its stand-in tests on 2026-11-02 after a job-creation fix, and its runner completed [EXP-001](experiments/ernie-baseline.md) on 2026-11-03; the Windows package and manual build workflow have not run.[^session]
- The [MRI Workbench prototype](../tools/mri_prototype/README.md) inspects MRI, opens SimNIBS folders, verified project exports, and E1 predictions, shows surfaces in 3D, and exports a model. On 2026-11-02 its checks and native 3D check passed on Windows with real Ernie data. It is a prototype, not the final application.
- K3 code in [`tools/headmodel`](../tools/headmodel/README.md) covers the [coordinate contract](concepts/coordinates.md), lossless reorientation, cleanup, surfaces, and generic export. [EXP-005](experiments/ernie-surface-export.md) ran it on one supplied real head; it shows alignment with the supplied mesh, not anatomical accuracy. The contract and D-004 are proposed, not accepted.
- [EXP-001](experiments/ernie-baseline.md) completed on 2026-11-03: a fresh SimNIBS 4.6 charm reconstruction of the Ernie T1 on the K3 Windows machine in 1 h 16 min, with outputs on the input grid. Running the K3 surface pipeline on those labels found that open airways entered the head surface; sealing narrow openings fixed it on this subject ([EXP-006](experiments/ernie-fresh-charm-surfaces.md)).
- No final Module A application or accepted model/test performance has been established. A preliminary E1 model now has a completed 100-epoch run and fixed ten-case validation result in [EXP-003](experiments/e1-preparation.md); label and geometry limitations remain. The completed CHARM run is separate reference-tool evidence.[^session]
- [EXP-002](experiments/ernie-thread-limits.md) records the stopped October 30 attempt and the completed November 2 T1-plus-T2 retry. CHARM reported 40:17 runtime and finished at 14:36:57 +03:00; expected outputs are present and the label volume reads. Neither prior OpenBLAS memory error nor thread-limit warning recurred; numerical runtime warnings remain. Anatomical quality and generic export geometry still need review. Nineteen launcher checks passed and one native Windows check was skipped.

- The fetched team records now document the MultiAxial and IXI audits, a completed IXI045 CHARM pilot, and the same preliminary E1 result in [the team experiment record](experiments/e1-multiaxial-100ep.md). The [updated preparation tool](../tools/nnunet_prep/README.md) writes explicit millimetre units and coded transforms in new copies and preserves original sheared NYU affines. These new preparation records do not retroactively change the original handoff bytes used for our training/demo. CT-paired skull datasets D14/D15 still require staging/upload; the literature/specification sources are cataloged.[^data]

## Next useful action

The user supplied the [actual E3 handoff](experiments/e3-data-handoff-review.md) on
2026-11-06. Dataset003_E3Face contains 90 training entries (67 people, including 23
byte-identical IXI duplicates) and the same 16 validation subjects as E2. Training
adds `ignore: 6` on boundary-connected zero-valued image regions. Archive integrity,
all pair grids/labels, ignore masks and copy identities passed; all 16 validation
references reproduce the recorded E2 counts. The ZIP and SHA can be uploaded to
Drive. The [revised Dataset003 notebook](experiments/e3-dataset003-training.md) is now
prepared with ignore-label support and standard uniform sampling over the already
weighted entries. All 106 RAS entries passed audit; real GU002/IXI037 preprocessing,
ignore-loss/CPU training checks and 15 E3 + 16 E2 tests passed. The earlier
[sampler-only proposal](experiments/e3-face-weighted-training.md) remains superseded.
Next finish the two Drive uploads, open the revised notebook in Colab and complete
the required GPU pilot before enabling 100 epochs. No E3 training has run;
Workbench E3 import is also pending.

Workbench now offers Auto and explicit 4/2/1-voxel surface detail plus Slicer-style display smoothing for E1/E2 predictions. Native sub-10159 testing verified the 3,487,226-triangle 1-voxel view and smoothing factor 0.50, preserving the camera and input hashes. See the [display-detail evidence](experiments/e2-handoff-review.md#adjustable-desktop-surface-detail) and [smoothing evidence](experiments/e2-handoff-review.md#slicer-style-surface-smoothing).

The [E2 model review and Workbench integration](experiments/e2-handoff-review.md) verified the supplied final checkpoint, epoch 100 and 16 readable validation predictions. Workbench now offers E1/E2 selection. Real E2 CPU inference on GU011 completed in about 206 seconds plus report/viewer work and opened in native 3D. Against the same reconstructed E2 reference, retained E1 and fresh E2 CPU outputs score 0.8161 / 0.9155. This is one validation case's agreement with the E2 labels. The original E2 cohort score is 0.91402824 on 16 cases. Windows execution and independent anatomical comparison remain pending. Earlier E2-pending entries below describe preparation history.

The [MultiAxial K2 batch](experiments/multiaxial-k2-preflight.md) verified all six archive checksums and launched nine T1-only CHARM runs sequentially on 2026-11-04 (eight training, GU011 validation). Workbench monitors live records and logs. GU011 started, with eight cases pending at the launch check. Completion, label QC and E2 training remain pending.

K2's [IXI preparation and pilot](experiments/ixi-k2-preflight.md) passed execution checks on 2026-11-03: ten package and thirty input checksums passed; the authorized IXI037 run finished at 15:49:18 +03:00 in 32:52 (batch 33.0 minutes), exit 0, with readable labels and verified input/output/delivery checksums. Anatomical QC remains pending. The user authorized a [batch page](../tools/mri_prototype/BATCH.md) under **02 CHARM processing → IXI batch**; it reuses the training-only CLI for checks, sequential start/resume and logs, while external monitoring is read-only. New batch executions use an output-folder lock and atomic running/terminal records. Native macOS monitoring shows 1/15 completed; the other 14 remain unstarted until pilot QC and an explicit start. Windows batch GUI execution remains unverified.

The local Workbench now has **04 E1 segmentation**, launching the existing prediction CLI from MRI and automatically opening successful new output in 2D/3D. The user approved continuing after the K3 merge review; export and geometry changes from `0fc3b2d` are retained. Real native CPU inference completed both before and after the merge, with automatic new-result 3D opening and unchanged MRI/model hashes. The merged-code GU011 run took about 9 minutes including GUI/report work. Current suites pass 52 prototype, 78 geometry, 37 E1 and 20 CHARM checks (one Windows skip). See the [inference guide](../tools/mri_prototype/INFERENCE.md) and [EXP-003](experiments/e1-preparation.md). The user approved committing and pushing this verified connection.

E1 source, clean notebooks and dependencies are collected under `tools/e1_training/`; teammates should use the [model handoff guide](../tools/e1_training/HANDOFF.md) and retain the whole Drive model folder. The initial source handoff was committed locally, then pushed on explicit request; the user has now also authorized the verified inference connection. Data, checkpoints and generated reports remain outside Git.

The [MRI Workbench](../tools/mri_prototype/README.md) now also opens paired MRI/E1 predictions as slice overlays and native 3D tissue surfaces, alongside existing SimNIBS model import. GU011 native rotation, tissue controls, linked MRI planes and reopening passed; 29 prototype checks passed. Unknown original MRI units require an explicit display-only assumption and remain marked unverified. Desktop nnU-Net inference has since been connected locally; the latest verification is summarized above. The earlier source sync/review found that connection missing; the user subsequently approved this display extension. The user subsequently reported a successful manual 3D trial and requested committing and pushing this extension; the earlier three commits had already been pushed through `ab89d23`. Detailed evidence is in [EXP-003](experiments/e1-preparation.md).

The user also approved a 3D display extension. The updated [demo notebook](../tools/e1_training/E1_Demo.ipynb) now generates rotatable tissue surfaces with visibility/opacity controls, presets and camera reset, followed by the existing 2D comparisons. Recorded GU011 geometry contains all five tissues (348,104 display triangles at a 3-voxel sampling step); scores and source labels are unchanged. The HTML bundles its JavaScript for offline viewing. Thirty-seven tests pass, including geometry and Node-based control logic, and a static gray-matter preview was inspected. Interactive browser/WebGL/Colab behavior still needs rehearsal. Reload the new notebook and run its environment cell; old uploaded notebooks do not update automatically. No SimNIBS/FEM volume-mesh adaptation has been performed.

The user approved a Friday E1 demonstration while waiting for E2 data. The [demo notebook and guide](../tools/e1_training/DEMO.md) now support saved-result presentation and explicitly enabled new inference, with offline HTML/PNG/JSON outputs. Actual local CPU inference of GU011 completed with the trained final checkpoint: 2.06 seconds to load and 561.18 seconds for preprocessing/prediction/export with TTA off; case macro-Dice 0.810074. The original cohort score is unchanged. Recorded reports need no GPU. Rehearse the new notebook in Colab before relying on live GPU inference; that path has not been executed. Do not start another training run for the demonstration. Team handoff uses the whole `E1_L4_001` folder plus the demo tools/custom trainer; optional five-epoch pilot folders remain separate. Detailed evidence is in [EXP-003](experiments/e1-preparation.md).

The separate L4 100-epoch preliminary E1 model (`E1_L4_001`) completed after checkpoint recovery. The user's final console log shows resumed epochs 14–99, `Training done.`, all ten fixed validation predictions, `Validation complete`, foreground mean Dice **0.8715520701436821**, and successful subprocess completion in 237.4 minutes for that resumed invocation. [EXP-003](experiments/e1-preparation.md) preserves the full evidence and earlier GPU comparisons. The optional completion cell reached its success/release-request branch; actual runtime release and stopped billing are unverified. If a runtime is still allocated, release it after confirming outputs. The supplied validation JSON now matches the fixed ten-case split and its Dice arithmetic checks out. Per-class mean Dice: skin 0.9550, skull 0.8479, CSF 0.7950, gray matter 0.8632, white matter 0.8966. GU011 has the lowest case macro-Dice (0.8103), with gray matter 0.7501 and CSF 0.7283. The supplied GU011 prediction now matches the original voxel grid and all JSON voxel counts/Dice exactly. Limited orthogonal/axial overlays show tissue-boundary and fine-structure differences; relative to the provisional reference, CSF label volume is 12.69% lower, gray matter 11.75% lower, and skull 9.88% higher. The prediction declares millimetres but original spatial units remain unknown. Next inspect additional validation cases and label provenance/anatomy before attributing these differences solely to training length or choosing a longer run. Preserve the whole trainer output folder with its custom trainer/environment information for inference. The final checkpoint has now been downloaded, archive-checked, deserialized, and used in real CPU inference; it confirms epoch 100 and fold 0. Original label semantics, anatomical quality, spatial units, affine provenance, and missing defacing masks remain unresolved; this is a provisional validation result, not held-out test success or accepted E1/Module A completion. No further long training is scheduled.

Review the report, MRI tissue boundaries, and new mesh from [EXP-002](experiments/ernie-thread-limits.md); record geometry and anatomical findings separately from execution success. The [T1-only baseline](experiments/ernie-baseline.md) completed on Windows on 2026-11-03.

For K3 (2026-11-03): charm blood now maps to CSF in `tools/headmodel/labels.py`. `tools/headmodel/model_io.py` puts training pairs and inference inputs into RAS order and returns model labels to the source grid; the real Ernie files round-tripped exactly. The Workbench exports E1 predictions whose units are stated, and the 8 mm seal held on a second head ([EXP-007](experiments/mni152-envelope-seal.md)). Still open: E1 inference passes PSR scans such as IXI and Ernie to the RAS-trained model as stored, with unmeasured effect ([D-004](decisions/004-reversible-preprocessing-proposal.md) proposes one comparison); K1 should run `model_io.py prepare` on IXI pairs before E2; export a real E1 prediction; open an export in 3D Slicer (not installed on the K3 machine); face coverage (Q-16) waits for K1's references; and the team still has to review the [coordinate contract](concepts/coordinates.md), D-003, D-004, and the label mapping.

## Decisions and unresolved work

- [Accepted project direction](decisions/index.md): repository knowledge and downstream independence.
- [Open questions](questions.md): interaction scope, data, geometry, metrics, compute, ownership, and dates.
- [Team workstreams](team.md): four-person role proposal and handoffs; source assignment cells are empty.
- [Latest alignment review](reviews/roadmap-alignment.md): source-level corrections and remaining issues; the [earlier review](reviews/roadmap-review.md) preserves SRC-004 history.
- [Requirements](scope.md) and [acceptance definitions](acceptance.md): source-backed intentions, with provisional targets explicitly marked.

## Reading budget

Read this page and [the map](index.md), then the notes relevant to the task. No full-vault loading or chronological chat dumps are needed. Update this page when the next action, confirmed direction, or evidence changes; preserve experiment details in the experiment note.

[^session]: See the session observation record for the evidence and its limits. [Open source](references/session-observations.md).
[^proposal]: Current proposal, pp. 1, 3, and 5; see its source note and checksum. [Open source](references/proposal-form.md).
[^revised]: Revised roadmap, pp. 2–5, 8–14, and 17. [Open source](references/module-a-roadmap-revised.md).
[^team]: Latest roadmap, section 9.2, pp. 16–18; source comparison and fingerprint are in its reference note. [Open source](references/module-a-roadmap-team-update.md).
[^data]: [Data inventory](references/datasets.md), [Drive archive](references/team-drive.md), and [source catalog](references/source-catalog.md) entries SRC-007–SRC-012, recorded 2026-11-02.

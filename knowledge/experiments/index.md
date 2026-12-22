# Experiment Register

- [EXP-013: E5, E4 Fine-Tuned to DKT31](e5-dkt31-finetune.md) — completed, thresholds met (D-006). Fold 1 on OASIS-TRT-20 (run once, 2026-12-22): 88.0% region agreement against E4's 81.2%, precentral Dice 0.828, side 99.4%, tissue 0.908, 20 of 20 subjects improved. Workbench and `demo.py` not switched yet.
- [EXP-012: Workbench atlas example and 3D controls](workbench-atlas-ui.md) — MNI152 atlas files, synthetic UI tests and native interaction checks on Windows.

- [EXP-011: Region Volume Labels from charm Surfaces](region-volume-labels.md) — feasibility completed on four E2 training subjects: DK40 regions moved to gray-matter voxels in 5–7 s each, 68 compact regions. charm's left cortex is thin in all 18 local MultiAxial (stroke) runs, so those region labels are unreliable. Training is not decided.

- [Current Interface Demo Video](workbench-demo-video-20261120.md) - latest Physician revision clicks Build 3D view, replays progress from a prior completed same-MRI E2 run, and opens that result in the active study; the 2:27 wait is explicitly compressed. Version 5 with finalized Turkish captions lasts 111.68 seconds at 1440 x 960 / 60 fps; all 6,701 frames decoded and saved-view restoration passed. No new inference or training.

- [Workbench Surface Display Defaults](workbench-surface-defaults.md) — both roles default to 1 voxel / smoothing 0.50; 116 tests and native existing-E2 3D rendering/reopening passed, without new inference. Saved custom views remain intact.

- [E3 Technical Team Inference](e3-technical-inference.md) — downloaded model audited; 114 GUI and 28 inference/report tests pass. Native rehearsal stopped at user request after a first-tile wait; no native E3 success claimed. Physician stays E2.

- [Workbench Update and E2 Demo Rehearsal](workbench-demo-rehearsal-20261119.md) — main updated to d6d6c85; 110 tests and real native E2 CPU inference/automatic 3D opening passed in 140.3 s. Local demo configuration selects E2; E3 inference is not integrated and no local E3 checkpoint was found.

- [EXP-010: CT Skull Reference Pilot](ct-skull-pilot.md) — pilot completed on three SynthRAD2023 cases. In the calvaria, E2 and charm score equally against CT bone (Dice 0.813–0.834); both draw the skull 11–27% thinner than CT. The next steps are proposals, not decisions.

- [Dataset003 E3 Training and Validation](e3-dataset003-training.md) — supplied log confirms 100 epochs and all 16 validation cases completed in 230.8 min; final raw Dice 0.90690635 (E2 0.91402824). Artifact audit and face evaluation pending.

- [Actual E3 Dataset003 Handoff Review](e3-data-handoff-review.md) — technical checks passed on 106 pairs; 90 training entries / 16 validation, ignore 6 and 23 IXI duplicates. ZIP/SHA ready for Drive; revised training preparation linked above.
- [E3 Face-Preserved Case Weighting](e3-face-weighted-training.md) — earlier E2-based sampling-only preparation, superseded by the actual Dataset003 handoff. Its notebook must not be used for the supplied E3 package.

- [K4 E2 CPU Timing Baseline](k4-inference-timing.md) — K4-TIME-001, completed: 3/3 E2 CPU Ernie runs passed; median prediction/restore 128.628 s and desktop total 158.623 s. Source hashes preserved; one-case timing, not accuracy or model comparison.

- [E2 Model Handoff and Workbench Integration](e2-handoff-review.md) — E2 selects and loads in Workbench; real GU011 CPU inference and native 3D display passed. Same-reference E1/E2 Dice 0.8161/0.9155 on one validation case.

[Project map](../index.md) · [Current state](../current.md)

Concurrent records retain their original IDs: the two EXP-002 notes describe distinct IXI and Ernie runs; the EXP-003 notes describe the same E1 model, with team-summary and local preparation/demo evidence respectively. Use the linked note title to distinguish them.

- [EXP-009: E2 Labels Through charm Meshing (Hybrid), NC023](hybrid-charm-mesh.md) — EXP-009 — completed_one_case. `charm --mesh` on E2 labels built a SimNIBS mesh in 11.2 min (charm alone 46 min); against the MultiAxial reference it beat charm's own mesh in every tissue (GM 0.839 vs 0.825). charm's step mainly adds a smooth skin; our own surfaces show 1 mm terraces.
- [EXP-008: E2 Preliminary nnU-Net on charm Labels](e2-preliminary-training.md) — EXP-008 — completed_validation_only. 100-epoch E2 on Dataset002_E2Charm (67/16, RAS copy): mean validation Dice 0.9140 against charm labels; L4 then A100 sessions.
- [MultiAxial K2 CHARM Preflight and Launch](multiaxial-k2-preflight.md) — nine T1-only cases passed preflight; GU011 started and Workbench displays live logs.
- [IXI K2 Batch Preparation and Preflight](ixi-k2-preflight.md) — completed_execution_qc_pending. IXI037 finished in 32:52 (batch 33.0 min), exit 0; input/output/delivery hashes passed. Native batch monitoring shows 1/15 completed. Anatomical QC and the other 14 runs remain pending.
- [EXP-007: Envelope Seal on a Second Head (SimNIBS MNI152 Example)](mni152-envelope-seal.md) — EXP-007 — completed. The 8 mm seal filled 123.5 mL of internal air and left the outer skin in place; the surface lay 0.24 mm from charm's skin on average.
- [EXP-006: Surfaces from Fresh charm 4.6 Labels](ernie-fresh-charm-surfaces.md) — EXP-006 — completed. Open airways entered the head surface; an 8 mm seal brought it to a 0.29 mm mean from SimNIBS 4.6's skin.
- [EXP-001: Ernie T1 Baseline](ernie-baseline.md) — EXP-001 — completed. Fresh SimNIBS 4.6 charm run on the Ernie T1 in 1 h 16 min, 10.1 GB peak memory, outputs on the input grid.
- [EXP-005: Surfaces and Export from Supplied Ernie Labels](ernie-surface-export.md) — EXP-005 — completed. Cleanup, surfaces, export, and verification on one real head, measured against the supplied mesh.
- [EXP-003: E1 Preliminary nnU-Net, 100 Epochs](e1-multiaxial-100ep.md) — EXP-003 — run_validation_only. Validation mean Dice 0.872 (10 subjects, fixed split verified); preliminary, test set unused.
- [EXP-002: charm Pilot on IXI Subjects](charm-ixi-pilot.md) — EXP-002 — partially_run. One of three subjects completed (≈66 min, SimNIBS 4.6.0, labels visually plausible); two pending.
- [EXP-002: Ernie OpenBLAS Thread-Limit Retry](ernie-thread-limits.md) — EXP-002 — completed execution. November 2 T1-plus-T2 run finished in 40:17 with new mesh, labels, and report; anatomical quality remains unreviewed. Earlier stopped attempts are preserved.
- [EXP-003: E1 MultiAxial Training Preparation](e1-preparation.md) — EXP-003 — preliminary experiment execution completed. The L4 100-epoch model resumed from checkpoints and completed fixed ten-case full-volume validation: mean Dice 0.87155 against provisional labels; final resumed invocation 237.4 minutes. T4/A100 pilots and earlier failures retained. Validation JSON arithmetic and fixed split checked; CSF mean Dice 0.7950 is lowest, GU011 case macro-Dice 0.8103 is lowest. GU011 prediction grid/counts checked and limited overlays inspected; reference-relative CSF/gray-matter volume deficits recorded. Broader anatomical review, held-out test evaluation and E1 acceptance remain pending; the final checkpoint is now independently loaded and used for real GU011 CPU inference, and a presentation notebook/offline report now includes bounded 3D display surfaces and tissue controls (37 tests pass; browser/Colab rehearsal pending); runtime release was requested but not verified.

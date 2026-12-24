---
type: Experiment
title: Workbench atlas example and 3D controls
description: Local MNI152 atlas preparation, Qt input regressions and native 3D interaction checks.
status: completed
experiment_id: EXP-012
experiment_state: completed
sources:
- id: mapping
  resource: ../../tools/brain_regions/README.md
  title: Atlas mapping and limitations
- id: workbench
  resource: ../../tools/mri_prototype/README.md
  title: Workbench interaction guide
---

# EXP-012 — Workbench atlas example and 3D controls

## Question and inputs

On 2026-12-15 the user requested an atlas example, clearer region selection, separate camera and layer controls, and fewer accidental edits during scrolling. The check used one existing public SimNIBS MNI152 example and synthetic UI fixtures. There was no cohort split, training, new inference or patient study.

On the Windows workstation the source was `~/Downloads/simnibs4_examples/m2m_MNI152`. A new demonstration folder, `C:/Projects/tms-demo/00_ATLASLI_MR_MNI152_DK40_a2009s`, contains copies of the T1, tissue labels, lookup table, mesh and GIFTI surfaces. Source and copy SHA-256 digests matched. The primary input digests were

| File | SHA-256 |
| --- | --- |
| T1.nii.gz | `5807425aa5ac6ce1f0800cc139d109b864ec117b53d5007a87c373e883f4d033` |
| final_tissues.nii.gz | `ab57953a016e92fb02870c558c791f55ded43b8185fcc7e503c1145b9a9ef000` |
| MNI152.msh | `0f00843e7ec858b5bdb94904f25c57ffc811bf2a3546e73d577cec09fd5e0f35` |

## Checks and results

Environment used Python 3.13.6, PySide6 6.12.0, VTK 9.7.2 and NiBabel 5.4.2. Commands below use the Workbench interpreter from `tools/mri_prototype`. Test temporary directories were outside Git.

1. **Atlas preparation.** The standard model loader opened nine surfaces and a 182 × 238 × 282 display grid. [The mapper](../../tools/brain_regions/regions.py) supplied 68 DK40 and 148 a2009s regions through `subject_regions(folder, atlas)`. For each hemisphere, the separate local `atlas/*.label.gii` files use index plus one for known vertices and zero for unknown vertices. Reopening verified all four label arrays and table sizes. Workbench derives display labels from the matching pial and registered sphere files. The T1 alone does not carry the atlas.
2. **Offscreen controls.** An initial run exposed a test indentation error. A focused rerun caught a change in tab height when the duplicate footer was hidden. After correcting the test and retaining footer space, `python -B -m unittest discover -p "test_*.py"` passed all 129 tests (exit 0). Checks include wheel routing, tap and keyboard adjustment, small pointer movements, drag cancellation, search, hidden regions and E4 region restoration after changing surface detail.
3. **Native Physician run.** A temporary store and synthetic account opened the example through the existing head model route. A Qt-driven list click selected left precentral and started a short highlight. The display colors changed and returned exactly after clearing. A canvas click located right rostral middle frontal in the list. Dragging changed the camera without selecting a region, and camera reset preserved tissue settings. After changing to a2009s and hiding a region, saving and reopening reproduced the full view state (exit 0). Local screenshots are under `outputs/atlas-ui/` and excluded from Git.
4. **Native renderer.** `python -B check_3d.py C:/Projects/tms-demo/00_ATLASLI_MR_MNI152_DK40_a2009s` passed plane texture registration, geometry, rotation, camera reset and repaint, tissue visibility and opacity, linked slices and reopening (exit 0).

## Follow-up interaction checks

The expanded suite passed 130 tests after the sign-in test accounted for the existing retry timer. It checks success and error message roles, hemisphere filtering and isolation.

On the same demo, a native Physician run exercised focus, dimming, isolation, full screen, the dark 3D panel, picking and saved-view reopening. An initial script inspected the old scalar buffer after replacing the actors. Reading the current display buffer verified color restoration. The native 3D check also passed with a 60 by 25 logical pixel drag that changed the camera position while preserving its up vector and restoring depth peeling. These checks used Qt events.

Sliders coalesce intermediate values with a 40 ms timer and commit on release. Individual slice changes rebuild only the corresponding visible plane. Opacity drags and camera rotation temporarily use simpler transparency. No frame-time or latency measurements were taken.

## Shared controls and manual region demo

A subsequent run passed 132 tests, including a simulated account-button release just beyond its edge, sign-in window controls and separate preview and confirmation states. Native Windows checks covered the dark account form, a technical warning banner and Physician review. A Qt-driven MNI152 canvas pick was confirmed, exported to a temporary JSON file and checked for matching side. Changing the atlas disabled demo export. Full screen returned to the prior window state. No physical touchpad or comparative speed measurement was used.

The [manual selection demo](../../tools/mri_prototype/README.md#anatomy-review) is an interface exploration requested for Module B. It uses existing labels and keeps confirmation separate from visibility. It does not establish a downstream data contract or validate a functional region, coordinate or treatment decision.

## Full-screen follow-up

Visibility changes now reuse full-surface normals and update polygon connectivity only for changed hemispheres. Full screen retains the Qt framebuffer and uses immediate highlights and focus. The error banner centers its text with the icon. Fourteen focused tests passed. In a native full-screen MNI152 run, Qt toggled a left checkbox off and on, verified the left polygon count and unchanged right cell array, and clicked the canvas after each toggle. The captured window showed the atlas. This cannot exclude transient black frames on other graphics configurations.

## Atlas switching and manual anatomy review

Atlas choices are inline. The loader prepares CPU surface geometry and spatial indices before the UI replaces the visible actors. In a native Physician run, Qt clicked DK40 and a2009s in full screen. The first load preserved canvas dimensions and the captured views displayed both atlases. The run added a surface point, a note and a region mean, checked exported JSON and a PDF signature, and verified that switching atlas cleared the entries. A focused suite of 19 checks passed, including a synthetic 5 mm separation and note escaping. These checks do not rule out a transient display issue on other graphics configurations.

The [review workflow](../../tools/mri_prototype/README.md#anatomy-review) now exports a v2 list of model-space observations. Entries are transient. No functional data were used.

## Guided Anatomy review

The interface now names this workflow Anatomy review. It separates choosing, confirming and reviewing entries. A native Physician run with the MNI152 example exercised light and dark layouts, atlas switching and report generation. The rendered sample PDF contained a surface click and a vertex mean, separate RAS columns, a distance and three coordinate projections. Projections are shown only when space permits. They do not represent MRI slices. The 18 focused region and E4 tests passed, including step progression and multi-page export with long notes.

## 2026-12-16 anatomy review checks

The [review guide](../../tools/mri_prototype/README.md#anatomy-review) describes linked MRI markers, vertex-weighted region areas, comparisons, history and model-bound JSON. The v3 workflow supersedes the earlier v2 demonstration. Geometry compatibility is separate from identity verification.

The focused region, E4, prototype and Physician resume tests passed. Synthetic checks covered anisotropic display voxels, flipped rows, out-of-grid points, fractional triangle area, opposite-side matching, undo and rejected model or position mismatches. A native Windows Physician run on the MNI152 DK40 example added two points, toggled projected lines, exercised undo and redo, checked all three linked slice markers, exported PDF and JSON, cleared entries and reopened the JSON. Local examples are in outputs/atlas-ui. The line is a display projection of a straight segment. Neither its placement nor the area estimate establishes clinical performance.

## 2026-12-16 study guide

The [reading note](../references/anatomical-localization-studies.md) distinguishes research anatomy from the example rule. On the local MNI152 DK40 model, the [guide](../../tools/mri_prototype/study_guide.py) computes the mean of all vertices in the specific parcel, then selects its nearest member by Euclidean distance (first index on ties). Right parstriangularis had 2,143 vertices and selected zero-based index 116778 at model RAS (49.89, 37.12, 9.79) mm. Left rostralmiddlefrontal had 6,599 vertices and selected index 111105 at (-35.86, 48.63, 15.73) mm. These points depend on sampling density. Neither was prescribed by a publication.

The focused command `python -B -m unittest test_regions_view test_e4_regions test_workspace.WorkspaceTests.test_one_mri_prediction_save_and_resume` passed 24 tests. A native Qt Physician run on the same template exercised each study, a simulated click offset from the projected point, reveal, transfer of the manual mark, camera restoration and absence of automatic review entries. Images at 1300 by 850 and 1100 by 740 logical pixels were saved under outputs/atlas-ui. No human rater data or treatment outcomes were collected.

## Guided handoff to Anatomy review

The revised flow loads DK40 on example selection when no atlas is open. A matching manual pick is required for **Add to Anatomy review**. The optional geometric comparison is never added. The example label records context, without asserting a diagnosis. A native MNI152 run checked single addition, all three MRI markers, JSON round trip and switching to the other example. The focused suite passed 24 tests, including rejection of an outside-region click in the guide. Independent free selection remains available in Anatomy review.

## Limits

These checks establish software behavior on this Windows setup. Physical touchpad hardware, macOS behavior, clinical use, atlas accuracy and human usability acceptance were not tested. Display labels retain their original atlas names in tooltips. Highlights are temporary and do not change saved geometry or labels. See [Explore an atlas](../../tools/mri_prototype/README.md#explore-an-atlas).

### Two atlas references and saved reviews (2026-12-16)

The local MNI152 a2009s surface and source grid gave a review key of `84ba98decde4e2d9b07c4a285f426ac41eb9270511990fc2f1eb82697b527411`. The same nearest-to-mean rule gave right G_front_inf-Triangul (label 14, vertex 118279, model RAS 58.39, 33.66, 8.62 mm) and left G_front_middle (label 15, vertex 49688, model RAS -37.44, 33.11, 38.01 mm). These are software demonstration choices. The second parcel spans more than the rostral region used in DK40. A distance to either atlas reference does not measure clinical accuracy.

A native Windows run with a temporary Physician account added two a2009s points and one DK40 point. It checked saving the first note, editing it, saving the whole view and reopening both from the study and directly from the same folder. Switching back to DK40 recovered its separate note. The v3 JSON round trip matched the entries. The rendered PDF separated straight-line distances to the preceding entry from those to each guided point's atlas reference. An unrestricted point has no study reference. These checks used the local template and synthetic notes.

## E5 desktop integration check — 2026-12-22

The user requested fold 1 final weights for both roles. The local checkpoint SHA-256 was `99d9878cc5242efe23098fcdfb3a352ac2a94834642f5681145d7b7c2907483c`. Its embedded plans and dataset supplied the model metadata. The loader confirmed Dataset005_E5DKT, nnUNetTrainer_E5FineTune, fold 1, epoch 100, 37 heads and the DKT31 mapping. See [desktop instructions](../../tools/mri_prototype/INFERENCE.md#e5-for-both-workspaces).

On macOS arm64 the multiprocessing manager could not bind its socket. Sequential nnU-Net inference completed on GU011 using CPU without mirroring. The local GU011_seq status recorded 13.24 seconds for loading and 180.96 seconds for prediction. Both outputs matched the source affine and 176 × 250 × 250 shape. All labels 0–36 appeared and mapping 6–36 to gray matter reproduced the tissue image exactly. The offscreen viewer listed 62 entries after estimating sides and emitted DKT31 / E5_prediction in the manual selection record. This checks integration only. No anatomical accuracy, clinical suitability or superiority over E4 was evaluated.

The local settings selected E5 for both roles in fresh sessions. Physician MRI input started empty. The offscreen Workbench suite passed 135 tests, the atlas suite 22 and the selected inference suites 37. Native interactive rendering and the separate trial installer were outside this check.

## Standard installer — 2026-12-22

The requested [Standard installation](../../packaging/standard/README.md) includes E5 fold 1 and an isolated CPU worker. In a clean worktree, the packaged worker generated a report and predictions on a synthetic 96³ volume. The Apple Silicon 0.2.0 image passed hdiutil verification, ad hoc signature verification, an isolated E5 network load and offscreen application startup from a read-only mount. The Workbench suite passed 146 tests including fresh accounts and relocated paths. The synthetic prediction was run before mounting. The mounted startup and model checks were separate. Windows x64 package resolution succeeded. This does not establish Windows installation, user acceptance, clinical performance or public distribution readiness.

The Windows packaging input was reconstructed locally from the Apple Silicon DMG using 7-Zip. The extracted dataset, plans and fold 1 final checkpoint matched the original archive by SHA-256. This removes the separate model download from the release plan. Installer access includes access to the weights.

### Standard 0.2.0 preview

The [published preview](https://github.com/berkekus/tms-headseg/releases/tag/workbench-standard-v0.2.0) includes the Apple Silicon DMG and Windows x64 EXE with separate checksums. The first Windows run failed when reading source files as CP1252. After [explicit UTF-8 staging](https://github.com/berkekus/tms-headseg/commit/bfb547c195de8b2834d4409138fdcf30ed9e5d5f), [run 51151447074](https://github.com/berkekus/tms-headseg/actions/runs/51151447074) installed the EXE on a Windows runner, loaded E5 fold 1, ran the offscreen app check and uninstalled it. The Windows build includes that fix after the Mac release tag. Both uploaded installer hashes matched the local copies. The Mac build uses an ad hoc signature without notarization. The Windows installer is unsigned. No human walkthrough, Windows prediction or clinical evaluation is recorded here.

### Standard update checks

The existing 0.2.0 release retained its tag, timestamps and four assets when promoted to Latest. A local offscreen Qt check simulating 0.1.9 received HTTP 200 from GitHub and displayed the 0.2.0 download, release notes and reminder actions. Synthetic release tests cover Windows and macOS filenames, numeric versions, unavailable assets, rejected foreign URLs, opt-out and reminder behavior. Both roles were rendered at 1100 × 740 on macOS. No installed 0.2.0 binary was modified.

The local 0.2.1 build passed 151 Workbench tests. The Apple Silicon DMG passed image and signature verification. Its mounted copy loaded E5 and passed the offscreen startup check, including agreement between the installed and requested versions. Windows installer execution for 0.2.1 remains unverified.

### In-app installer checks

The 0.2.2 branch passed 157 Workbench tests on macOS. A local Qt test used an actual 726,102,528-byte DMG with a release signature, streamed over loopback into the Physician update control. It reported progress and reached the restart action. A separate test exercised the installer helper against a temporary 0.2.1 app. The launcher was directed to open a separate instance in smoke-test mode. The replacement reported 0.2.2, passed code signature verification and logged successful bundle checks. The mounted build also loaded E5 fold 1. These tests did not update the user's active application or publish a new release.

[Windows run 51179561876](https://github.com/berkekus/tms-headseg/actions/runs/51179561876) passed 11 update tests and built the x64 installer. The runner installed 0.2.2, checked startup and E5, repeated the same installation with the restart flag, observed a new Workbench process in the installation folder and repeated the startup and E5 checks. The Windows test did not upgrade from a different version. No automatic installation from a public GitHub release has been tested.

### Remembered sign-in

The local 0.2.3 branch passed 163 Workbench tests on macOS. Disposable profiles tested reopening, explicit and cancelled sign-out, fixed expiration, changed credentials and roles, a locked vault and an unchecked sign-in. A separate native Keychain test saved, restored and removed a random token for a temporary profile. The Apple Silicon app passed signature, E5 loading and startup checks including construction of the bundled Keychain backend. Windows Credential Manager and human testing of this build remain unverified.

## Standard release numbering

The public successor to 0.2.0 is 0.2.1. Earlier checks refer to internal builds numbered 0.2.1 through 0.2.3. The release combines all three feature sets through 20f2c0e. Internal testers must install the public build manually because the updater compares numeric versions.

## Study viewer packaging

The new source launcher opens a study without authentication. The study library belongs to the OS profile. It starts in a separate database to avoid combining earlier users’ records. The [source-only development tool](../../tools/mri_prototype/technical.py) retains model comparison, functional overlays and batch processing. Standard selects bundled E5 even when development settings specify another model.

On macOS, 155 Workbench tests passed. A stand-in inference process exercised the study workflow through result display. Both source entry points passed offscreen startup. Staged Trial and Standard checks and the frozen macOS Standard viewer and its .app bundle passed offscreen checks for the study window and absence of development modules. These checks do not establish E5 prediction quality, native rendering, installer operation or Windows execution.

## Turkish interface

Both windows expose the language menu beside Open. Switching updates the existing widgets and preserves the underlying study. A synthetic NIfTI check caught a separate issue where the home page stayed visible after loading. The viewer now selects the slice page when opening a study.

On macOS, 160 Workbench tests passed and the CHARM launcher suite had 20 passes and one skip. Offscreen checks covered switching with an open MRI, contrast and slice position, dialog actions, atlas search, notes, model controls and preference persistence. The frozen Standard app passed the bundle smoke test with Turkish resources. These checks exclude native GPU rendering, Windows and installation. No release was published.

## Study viewer model creation

The study viewer opens without initializing the CHARM launcher. **Build 3D model** uses the configured segmentation model, which is E5 in Standard. Existing head models remain readable. Single-scan and batch CHARM execution belong to the source-only technical tool. Saved prediction metadata retains the model version.

The 160 Workbench tests passed on macOS, including the technical launcher test with a stand-in process. With a synthetic T1 and the local E5 configuration, the Turkish button prepared a validated E5 prediction command. This check intercepted process startup and did not run inference.

## Segmentation progress

The study viewer displays elapsed time, completed tiles and a percentage during prediction. Preparation and saving have no measured fraction. Sequential E5 logs use a device line before the prediction bar. Replaying a local log through the offscreen viewer showed 37% for 10 of 27 tiles. The 161 Workbench tests passed, including language switching and cancellation. The recorded prediction itself stopped after 12 tiles. macOS reported a low-swap termination on this machine.

## E5 CPU memory check

On this Apple Silicon Mac, torch 2.6.0 selected Slow3d without oneDNN. For the full-resolution decoder convolution, a dense float32 patch buffer would take about 14.8 GiB (64 × 27 × 160 × 128 × 112 × 4 bytes). [E5 inference](../../tools/e1_training/demo.py) now slices large stride-one convolutions along depth, including adjacent planes. The target for that buffer is 512 MiB per call. The network normalizes each complete tile. No weights, tile coordinates or preprocessing settings changed.

A controlled single-layer check used separate Python processes with four threads, seed 37, float32 input (1, 64, 32, 128, 112), and 32 output channels with kernel 3 and padding 1. Peak resident memory fell from 3.30 to 1.18 GiB. SHA-256 of the two output tensors matched.

A full local rerun used the same T1 as the successful earlier run, fold 1, CPU, four threads and no mirroring. The 27-tile run completed in 124.5 s including startup and reporting. Reported prediction time was 106.7 s versus 249.2 s previously. The new worker peaked at 5.94 GiB (macOS child ru_maxrss). The earlier Activity Monitor reading of 17.94 GB is a snapshot using a different metric. There is no comparable full-run baseline peak. Tissue labels, regional labels and model-space predictions had identical affines and zero differing voxels. Temporary rerun outputs were removed.

The 40 inference and report tests and 161 Workbench tests passed. This single scan does not establish performance on other scans, Windows, or a 16 GB computer. The installer has not been rebuilt for this change.

## Standard 0.3.0 installer checks

[Build 51532719418](https://github.com/berkekus/tms-headseg/actions/runs/51532719418) at 3740184 produced the Apple Silicon DMG and Windows x64 EXE with SHA-256 files. Both jobs passed update tests, E5 model loading and viewer startup checks. The macOS job verified the DMG and checked the app on the mounted image. The Windows job installed the EXE, verified restart from the installed location and repeated startup checks. The separate local source run after the memory change completed in 111 s.

The original Actions artifacts have 14-day retention. The installer checks did not run a full MRI prediction on Windows. The new study database starts empty on upgrade. Previous files remain in place and are not imported automatically.

## Standard 0.3.0 publication

[Standard 0.3.0](https://github.com/berkekus/tms-headseg/releases/tag/workbench-standard-v0.3.0) was published as Latest from 3740184 on 2026-12-24. The two installers and their checksum files matched the reviewed build. The 0.2.1 updater accepted both signatures and asset digests from the public Latest response. Its offscreen Qt check offered the in-app download on macOS. No installed user copy was replaced during this check.

## Standard 0.3.1 download hotfix

The 0.3.0 publication check verified the offer and signatures but missed the transfer. A live check with 0.2.1 reproduced a failure on GitHub's HTTP 302 response. PySide6 requires emitting the redirect approval signal. The regression test now uses a real Qt reply. The fix retains the HTTPS host allowlist and installer verification.

[Build 51646043920](https://github.com/berkekus/tms-headseg/actions/runs/51646043920) passed the Apple Silicon and Windows x64 installer checks at 66aaed9. The local 161-test Workbench suite passed. [Standard 0.3.1](https://github.com/berkekus/tms-headseg/releases/tag/workbench-standard-v0.3.1) was published as Latest with both update signatures and checksums. Install 0.3.1 manually from 0.2.1 or 0.3.0 because the affected updater runs in the installed version.

On macOS, the 0.3.1 Qt downloader read the public Latest response using 0.3.0 as the comparison version. It followed both live redirects, completed the DMG (736,529,408 bytes) and EXE (764,057,891 bytes) transfers, and verified both against their signed digests. This check did not install either package or run the downloader on Windows.

## E5 study guide and colors

On 2026-12-24 the local guide resolved Aphasia to right parstriangularis and Depression to left rostralmiddlefrontal by hemisphere and DKT31 name. Missing or hidden parcels have no fallback. The guide centers the camera on the predicted region. Only manual picks enter review. Geometric comparisons remain specific to verified MNI152 templates.

Region icons and surface colors use one palette. The English and Turkish legend explains unlabeled gray areas and the additional neutral regions in target mode. Checks covered a saved E5 result and both MNI152 atlases. All 164 application and 29 region tests passed.

### Five examples in one list

Speech production highlights left pars opercularis ([Lu et al., abstract](https://pubmed.ncbi.nlm.nih.gov/33792674/)). Motor function highlights left precentral gyrus ([Yousry et al., abstract](https://pubmed.ncbi.nlm.nih.gov/9055804/)). Sensory function highlights left postcentral gyrus ([finger stimulation fMRI, abstract](https://pubmed.ncbi.nlm.nih.gov/10841363/)). The left side is an illustrative UI choice. The studies do not validate individual functional localization from these whole parcels. A local check selected all five expected regions on E5 DKT31 and both MNI152 atlases.

## Standard 0.3.2 publication

[Build 51657291776](https://github.com/berkekus/tms-headseg/actions/runs/51657291776) passed both installer jobs at 17a0acf. Local tests passed for Workbench (165) and brain regions (29). [Standard 0.3.2](https://github.com/berkekus/tms-headseg/releases/tag/workbench-standard-v0.3.2) was published as Latest on 2026-12-24 with Apple Silicon and Windows x64 installers, checksums and update signatures.

The unchanged 0.3.1 updater on macOS accepted both public update offers, downloaded the DMG (736,538,112 bytes) and EXE (764,061,823 bytes), and verified both signed digests. No installed copy was replaced. The Windows downloader was not run natively in this live check.

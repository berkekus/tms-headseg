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

## Limits

These checks establish software behavior on this Windows setup. Physical touchpad hardware, macOS behavior, clinical use, atlas accuracy and human usability acceptance were not tested. Display labels retain their original atlas names in tooltips. Highlights are temporary and do not change saved geometry or labels. See [Explore an atlas](../../tools/mri_prototype/README.md#explore-an-atlas).

---
name: medical-ui-ux
description: "Design or simplify MRI import, segmentation progress, result review and study reopening for Physician and Technical Team users. Use for workflow, labels and recovery states."
---

# Medical UI/UX

Trace the user's task through the [workspace guide](../../../tools/mri_prototype/README.md#physician-and-technical-team-workspaces) and the actual handlers in `physician_workspace.py`, `prototype.py` and `workspace_store.py`. Specify the role, available input, next action, success signal and recovery for each affected state.

- Physician starts with a T1. Distinguish **Build 3D view** from **Create detailed head model** (CHARM). Check model availability in the actual settings. Keep technical test models and machine-specific setup in their existing role boundaries.
- During a job show the current stage and useful recovery on failure. Use estimates only when supported by the runner. A missing estimate can use an indeterminate state. Keep earlier results distinguishable from new work and preserve the selected study on cancellation.
- Make source, side, tissue/region selection and overlay visibility legible without relying on color alone. Distinguish predicted regions from atlas-derived structures. Describe highlighted regions as display selections. Do not imply diagnosis, registration, clinical validation or stimulation targeting from a visualization.
- **Save view** records display state tied to existing files. Check unsaved changes, moved MRI verification and reopening under the correct account. Explain the consequence before the user leaves a modified study.

For workflow changes, exercise the affected paths with synthetic fixtures in [test_workspace.py](../../../tools/mri_prototype/test_workspace.py). Separate observed results from proposed copy or untested steps.

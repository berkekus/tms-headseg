---
name: ui-visual-qa
description: "Verify MRI Workbench rendering across sizes and scale factors, compare screenshots and reproduce clipping, focus visibility or overflow regressions. Includes a synthetic sign-in capture tool."
---

# Workbench Visual QA

Use a reproducible fixture. From the repository root use the [Workbench environment](../../../tools/mri_prototype/README.md#run) for the following helper. Replace `python` with its interpreter if the environment is inactive.

```sh
python .agents/skills/ui-visual-qa/scripts/capture_login.py --width 800 --height 600 --scale 1
python .agents/skills/ui-visual-qa/scripts/capture_login.py --width 980 --height 640 --scale 1.5
```

The [helper](scripts/capture_login.py) renders role selection and both sign-in variants offscreen with a new temporary store and no accounts. It prints JSON with a fresh local temp folder, logical and pixel sizes and device scale. Check actual sizes against requested ones. An enlarged minimum size can hide the original failure. Inspect PNGs for clipped labels, unreachable actions, excess whitespace and clear primary focus. Rendered files are local review artifacts. Avoid putting them in commits.

For other screens use synthetic data from [test_prototype.py](../../../tools/mri_prototype/test_prototype.py) or [test_workspace.py](../../../tools/mri_prototype/test_workspace.py). Compare the same state, OS, font, Qt version, size and scale before and after the change. Check natural tab order and scrolling interactively when relevant. Compare text metrics and geometry as well as pixels to distinguish clipping from antialiasing noise. Exercise the exact failing case and a neighboring size.

Report observations with the role, screen, conditions and evidence. Offscreen snapshots do not test native window borders, multi-monitor DPI transitions, animation timing or VTK rendering. Use native checks for those claims.

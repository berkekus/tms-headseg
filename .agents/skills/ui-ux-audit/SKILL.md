---
name: ui-ux-audit
description: "Conduct a usability review of Workbench screens, navigation, accessibility or recovery paths. Use when the user requests findings, friction analysis or prioritized UX recommendations."
---

# Workbench UX Audit

Identify the role, starting state, goal and evidence available. A static screenshot supports visual findings. Verify interactive claims by exercising a synthetic flow or tracing the actual code. For a review request deliver findings first and leave implementation for a requested change.

Choose the relevant task from the [workspace guide](../../../tools/mri_prototype/README.md#physician-and-technical-team-workspaces). For example, follow a Physician opening a T1, inspecting the result, modifying the view and returning to studies, or a Technical Team member switching model configuration. Include one likely recovery path for the selected task, such as a missing source file or unsaved changes. Use temporary accounts, simulated runners or an approved existing result to avoid changing workstation settings or starting jobs.

Check whether the primary action is visible at each step, whether focus follows navigation and returns after dialogs, and whether keyboard-only users can reach the same controls. Check disabled actions, error recovery, unreadable selections and dependence on color. Verify that changing role, study or region cannot leave a misleading result on screen.

Rank findings by impact on the task. Put a blocked workflow, wrong study context or possible loss of work ahead of cosmetic issues. For each finding include location, evidence and reproduction, expected behavior, consequence, smallest useful change and a verification step. Distinguish observed defects from hypotheses. Report untested roles, input states and platforms even when no issue was reproduced.

---
name: ui-animation
description: "Create or refine Qt transitions, welcome fades, loading indicators, progress feedback and reduced-motion paths in MRI Workbench."
---

# Workbench UI Animation

For the intro inspect [SignIn](../../../tools/mri_prototype/workspace_login.py) and `WorkspaceSession` in `prototype.py`. The existing `intro` group starts in `showEvent` and calls `show_initial` on completion. Preserve the direct `animate=False` route and initial role. Both paths should reach the same page and focus target.

- Animate presentation properties with parented Qt animations. Keep references alive. On skip or close, stop the group, clean up effects and settle once. Guard callbacks against a stale dialog or second navigation. Test repeated show events and Escape during transitions.
- Use a bounded transition for a state change. Keep keyboard activation available and offer an immediate path for reduced motion. Avoid opacity effects over the VTK framebuffer or resizing a layout that contains a live GL canvas on every frame.
- Bind progress to real task events from the relevant runner. For unknown totals use indeterminate progress, preserve cancellation, and stop on error, completion or close. Avoid GUI-thread sleeps, synthetic percentage ramps and simulated success.

Use `python -m unittest test_workspace.WorkspaceTests.test_welcome_precedes_sign_in_and_routes_to_the_original_workspaces` from `tools/mri_prototype` in its environment. For new transitions drive the animation clock to intermediate and terminal states in tests, including interruption. Inspect real-time motion separately before claiming smooth playback.

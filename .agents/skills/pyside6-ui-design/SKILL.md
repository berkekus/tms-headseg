---
name: pyside6-ui-design
description: "Implement or fix MRI Workbench PySide6 widgets, forms, dialogs, panel sizing, keyboard navigation and responsive layouts, including clipped Qt text."
---

# PySide6 UI Design

Locate the owning widget before changing layout. Paths below are in [tools/mri_prototype](../../../tools/mri_prototype/).

- `workspace_login.py` owns role selection and account forms. `physician_workspace.py` wires Physician actions into the shared `prototype.Window`. Inspect both modes when moving a shared widget. `inference_panel.py` and `batch_panel.py` own technical controls.
- Compare parent layout margins, stretch, size policies, style padding and the actual font metrics. For clipped button text, compare the style's button content rectangle with the label advance, including any icon. Reuse the approach in `test_workspace.py`. Let long feedback wrap and keep a reachable action row. Avoid fixing one resolution by shrinking the global font.
- Reuse `visual_theme.compact_action` or `compact_choice` for short controls. Distinguish `center_page_content` for scroll content from `centered_page` for pages with internal scrolling. Keep the inspection canvas expandable. Ensure Tab and Shift+Tab can reach and reveal controls in a scrolled panel.
- Connect signals once. When restoring values, guard signals that would trigger recomputation or mark a saved view dirty. Preserve existing task, cancel and close handlers. Keep heavy work outside Qt event handlers.

Reproduce at the failing logical size and a larger one. Add a targeted regression if changing behavior. From this directory with its virtual environment run `python -m unittest test_prototype.PrototypeTests.test_startup_fits_available_screen_and_slice_controls_remain_reachable` for window sizing or `python -m unittest test_workspace` for accounts and roles.

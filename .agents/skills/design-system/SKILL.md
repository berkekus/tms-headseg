---
name: design-system
description: "Define or revise shared MRI Workbench visual conventions, palette roles, typography, spacing, icons, Qt stylesheets and reusable component states across screens."
---

# Workbench Design System

Start with [visual_theme.py](../../../tools/mri_prototype/visual_theme.py). Trace `apply_light_theme`, `stylesheet` and the target widgets' object names and dynamic properties before editing. Inspect all consumers of a selector, including dialogs. The current light palette uses a pale window, white base, dark foreground and teal highlight. Read the actual values when implementing changes.

1. Identify the semantic role and state that should match across screens. Compare a similar existing component in the other workspace. Reuse shared helpers or extend a narrowly scoped selector. Keep QPalette and QSS consistent for native controls, disabled text, selections and tooltips.
2. For a disclosure, reuse `bind_disclosure` and `paint_disclosure` so the chevron, Show/Hide text and accessible description follow the same checked state. Use `refresh_style` after dynamic style changes. Pair icon-only controls with accessible names and visible focus.
3. Keep assets local in `tools/mri_prototype/assets`. Avoid changing image LUTs, label colors or functional overlay polarity as a side effect of theming. Preserve readable boundaries around dark image canvases.
4. Inspect normal, hover, keyboard focus, checked, disabled and error states as relevant. Check the light theme under a dark OS preference and at compact and expanded widths. Use `test_workspace` for palette and sign-in regressions. Document any intentional global visual change and its affected screens.

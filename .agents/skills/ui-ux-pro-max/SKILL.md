---
name: ui-ux-pro-max
description: "Explore alternative visual styles, color palettes, typography or interaction patterns with the local UI/UX Pro Max catalog, including PySide6 QSS. Use for design research and comparison."
---

# UI/UX Pro Max

Use the local search engine from the repository root with Python 3.11+ (python3 on macOS). Choose a query for the decision at hand. Use generic English terms without case names, images or local paths.

```sh
python .agents/skills/ui-ux-pro-max/scripts/search.py "medical dashboard" --design-system --format markdown
python .agents/skills/ui-ux-pro-max/scripts/search.py "focus keyboard" --domain ux
python .agents/skills/ui-ux-pro-max/scripts/search.py "layout" --stack pyside6-qss
python .agents/skills/ui-ux-pro-max/scripts/search.py "healthcare" --domain color
```

Run stack and design-system queries separately. Try a shorter term when a search yields no hits. Use `--json` for structured comparison. The default prints results locally. Skip persistence and preview generation unless the task calls for files.

Check candidate recommendations against [the actual theme](../../../tools/mri_prototype/visual_theme.py), the requested role and the space needed for the image. Explain the specific tradeoff, such as density versus text wrapping. Translate useful ideas into Qt Widgets. Some entries assume QFluentWidgets, web CSS, remote fonts or GSAP. The Workbench uses native PySide6 widgets and local assets. Treat catalog snippets as reference material. Keep tissue, region and functional map colors independent of UI accents.

This Workbench adaptation of [UI/UX Pro Max](https://github.com/nextlevelbuilder/ui-ux-pro-max-skill/tree/527fd5e888f929b0b58473136ae25a95c82d700e/.claude/skills/ui-ux-pro-max) includes the offline search and design-system runtime, the PySide6 stack and general catalogs, excluding the standalone Google Fonts index. The stack and domain configuration and these instructions are project-specific. See the [MIT license](LICENSE).

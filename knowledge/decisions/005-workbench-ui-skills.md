---
type: Decision
title: 'D-005: Shared Workbench UI Skills'
description: How the team shares UI development guidance, local design search and screen checks.
status: draft
decision_id: D-005
decision_state: accepted
sources:
- id: skills
  resource: https://developers.openai.com/codex/skills/
  title: Codex repository skill discovery
- id: design
  resource: https://github.com/nextlevelbuilder/ui-ux-pro-max-skill/tree/527fd5e888f929b0b58473136ae25a95c82d700e/.claude/skills/ui-ux-pro-max
  title: UI/UX Pro Max source package
- id: capture
  resource: https://github.com/openai/skills/tree/49f948faa9258a0c61caceaf225e179651397431/skills/.curated/screenshot
  title: OpenAI Screenshot source package
---

# D-005: Shared Workbench UI Skills

On 2026-12-15 the user accepted the proposed nine-skill package and requested that it be shared on main. This decision covers development tools. Individual UI changes and clinical evaluation remain separate.

## Distribution

Personal installations would require each contributor to obtain and update their own copy. Use [repository skills](../../.agents/skills/) so the checked-out revision carries the same guidance for all contributors. The [Codex skill locations table](https://developers.openai.com/codex/skills/) describes repository discovery. The [team guide](../../README.md#workbench-ui-skills-for-codex) lists the tasks and usage. Workbench does not load the skills at runtime.

## Source and maintenance

- [UI/UX Pro Max](https://github.com/nextlevelbuilder/ui-ux-pro-max-skill/tree/527fd5e888f929b0b58473136ae25a95c82d700e/.claude/skills/ui-ux-pro-max) provides offline search and design-system generation under the [MIT license](../../.agents/skills/ui-ux-pro-max/LICENSE). The local edition limits stack search to PySide6 QSS and omits the standalone Google Fonts catalog. Check suggestions against actual Qt dependencies.
- [OpenAI Screenshot](https://github.com/openai/skills/tree/49f948faa9258a0c61caceaf225e179651397431/skills/.curated/screenshot) provides OS helpers under [Apache 2.0](../../.agents/skills/screenshot/LICENSE.txt). Local guidance scopes captures to the requested content. The PowerShell helper avoids assigning to the read-only HOME variable and adds milliseconds to file names.
- Seven project workflows cover Qt layouts, study UX, visual QA, 3D interaction, theming, motion and usability audits. The [offscreen helper](../../.agents/skills/ui-visual-qa/scripts/capture_login.py) uses a temporary database and the real sign-in widgets.

When updating upstream material, compare the pinned revisions, retain the license notices and local adaptations, and check discovery metadata, catalog queries and synthetic captures. Desktop permissions and native rendering require checks on the target machine.

## Local checks on 2026-12-15

All nine skill manifests passed Skill Creator validation. Local PySide6, UX, color and design-system queries returned results. The Windows Qt 6.12 offscreen helper generated selection and both sign-in screens at 800 × 600 (1×) and 980 × 640 (1.5×). The first run showed missing glyphs. After loading local Windows fonts for an empty Qt font database, the inspected selection screen showed readable text. The desktop helper checks covered PowerShell parsing and Python test mode only.

The initial Workbench checks encountered setup failures and a timeout with a temporary folder under a Git repository. With a fresh temporary folder outside Git, all 45 tests in `python -m unittest test_workspace test_prototype test_regions_view test_e4_regions` passed from `tools/mri_prototype` using its Windows environment. These checks used synthetic fixtures. Native 3D, desktop capture permissions and other contributors' installations remain unverified.

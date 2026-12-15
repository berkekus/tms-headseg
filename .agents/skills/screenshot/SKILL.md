---
name: screenshot
description: "Capture an explicitly requested desktop screenshot or a specific window or region for visual inspection when a suitable in-app capture is unavailable. Includes Windows, macOS and Linux helpers."
---

# Screenshot Capture

Prefer a scoped application capture when available. For generated test screens use the [offscreen workflow](../ui-visual-qa/SKILL.md). Before a desktop capture, check the requested target and scope. Keep patient data, credentials, file paths, notifications and other windows out of the frame. Use synthetic studies for examples. Screen bounds can include overlapping windows. If the target is missing or occluded, stop and resolve that first. Never widen a failed window capture to the desktop automatically.

Run from this skill directory. Use a verified window ID or screen rectangle if focus may change. The following examples assume the intended test window is still in front.

- Windows PowerShell — `./scripts/take_screenshot.ps1 -ActiveWindow -Mode temp`. Replace `-ActiveWindow` with `-WindowHandle <integer>` or `-Region "x,y,width,height"` as needed. The Windows helper copies visible pixels.
- macOS — check Screen Recording access with `bash scripts/ensure_macos_permissions.sh` (requires Swift). Use `python3 scripts/take_screenshot.py --active-window --mode temp`. To select among multiple windows, list matches with `--list-windows --app "AppName"` and capture with `--window-id <id>`.
- Linux — use `python3 scripts/take_screenshot.py --active-window --mode temp` with scrot, gnome-screenshot or ImageMagick plus xdotool. Check desktop capture permissions if the compositor blocks the request.

For a requested destination replace the temp option with `-Path` or `--path` and a fresh filename. Keep review images local and out of Git. Inspect the result for correct scope, dimensions, legible text and blank GL surfaces. Report capture limitations. A desktop image alone cannot verify interaction or anatomical accuracy.

Adapted from [OpenAI Screenshot](https://github.com/openai/skills/tree/49f948faa9258a0c61caceaf225e179651397431/skills/.curated/screenshot) under [Apache 2.0](LICENSE.txt). Workbench instructions replace the original guide. The PowerShell helper adjusts filenames and the profile variable.

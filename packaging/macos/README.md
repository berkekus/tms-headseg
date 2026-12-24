# MRI Workbench Trial for Apple Silicon

This internal viewer trial includes Python, Qt, VTK, the bundled atlases and the [atlas notice](../../tools/brain_regions/data/ATLAS_NOTICE.md). The installer uses a Turkish background and the Workbench trial icon. Its application name and preferences are separate from the development launcher. This viewer opens studies directly. Use Standard for bundled E5 inference or the source checkout for model testing. The DMG contains no model weights, patient scans, automatic downloader or updater.

## Local build

Use an Apple Silicon Mac with Xcode command line tools and Python 3.14. From the repository root run

```bash
python3.14 -m venv outputs/mac-venv
source outputs/mac-venv/bin/activate
python -m pip install -r packaging/macos/requirements.txt
packaging/macos/build.sh 0.1.0
```

The script stages a copy under `outputs/macos/build.*` to adapt paths for a read-only application bundle. It leaves the desktop source and development environments intact. Each build keeps its own intermediate files for inspection. Reusing a version replaces its local DMG and checksum after verification.

The script verifies the image and ad hoc signature, mounts it read-only and launches the packaged app with synthetic NIfTI data. It checks both atlases, VTK geometry, Qt resources, the main window and direct startup. It does not test live GPU rendering or inference. Open the DMG and drag the app to Applications for a manual check. Gatekeeper can block downloaded copies. Public distribution still needs Developer ID signing, notarization and a review of redistribution rights.

## Team review

After the workflow reaches the default branch, use [Run workflow](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/manually-run-a-workflow) under **Build macOS trial**. Select a reviewed ref and a numeric version. Download the run artifact within 14 days. After extraction, run `shasum -a 256 -c *.dmg.sha256` in the artifact folder to check the copy.

Normal pushes and tags never trigger this packaging job. It has read-only repository access and creates no release. Record the run ID, source commit and checksum when reviewing a candidate. A public version should identify one immutable build. Keep model approval independent of the application version.

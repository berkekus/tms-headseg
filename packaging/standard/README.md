# MRI Workbench Standard with E5

Use a single native installer per computer. On Apple Silicon open the DMG and drag MRI Workbench Standard to Applications. On Windows x64 run the Setup EXE. The app contains the verified E5 fold 1 final checkpoint, plans, dataset and a private CPU Python runtime. No additional downloads are needed to run E5. Keep the entire app together.

Sign in with a local Physician account, open a T1 NIfTI in millimetres and choose **Build 3D view · E5**. Results go to user storage. The first local account and role setup still apply. Technical Team can choose an external E1 or E2 explicitly. Standard resolves E5 relative to the installed app on each start, including after moving it. CHARM and E1 through E4 are separate. The older Trial viewer does not include E5.

This research build has no clinical validation. The Mac build uses an ad hoc signature and has no notarization. The Windows installer is unsigned. Review distribution permissions, signing, target hardware and site acceptance before deployment.

## Update notifications

Standard builds from 0.2.1 check the public GitHub Latest release three seconds after opening a workspace and every six hours while it stays open. Both roles can disable **Automatically check for updates** or choose **Check for updates…** in the account menu. The preference belongs to the local OS user. The request contains no account, scan or file data. GitHub receives a normal HTTPS request including the network address. Offline checks fail quietly. MRI processing stays local.

**Update available** opens a menu with a platform download, release notes and **Remind me later**. Dismissal lasts for the open workspace and version. A manual check can show it again. The default browser handles downloads. Close Workbench and run the installer yourself. The application never runs a downloaded file. Users of 0.2.0 must install a newer build manually once.

For version X.Y.Z use a published Latest release with tag `workbench-standard-vX.Y.Z`. Attach `Workbench-E5-X.Y.Z-arm64.dmg` for Apple Silicon and `Workbench-E5-X.Y.Z-x64.exe` for Windows. A platform receives no notice until its matching installer is uploaded. Pass `--version X.Y.Z` to build.py for both platforms. The packaging check compares the embedded app version with the requested version.

## Build from the source root

Use Python 3.14 and uv on the target architecture. macOS needs Xcode command line tools. Windows needs Inno Setup 6. Use a fresh build environment. The build machine needs internet for dependencies.

```sh
python -m pip install uv==0.11.8 pyinstaller==6.22.3 -r tools/mri_prototype/requirements.txt
# macOS only
python -m pip install dmgbuild==2.0.0
# Create the three-file archive once from the reviewed model directory
python packaging/standard/payload.py --archive /path/to/model outputs/E5-fold1.zip
python packaging/standard/build.py outputs/E5-fold1.zip
```

The build checks the SHA-256 of each file against [the allowlist](../../tools/mri_prototype/bundled_e5.py). Only the three named files enter the archive. Keep weights, user settings, scans and build products outside Git. Outputs go to `outputs/standard`. Use the installer and its SHA-256 file. The build folder is disposable.

The [Windows workflow](../../.github/workflows/standard-e5.yml) takes the Apple Silicon DMG from release `workbench-standard-v0.2.0`. It checks the full image hash before extracting the three model files with 7-Zip, then checks each file. The model archive exists only on the builder. The workflow runs on updates to the installer branch, on the version tag or by manual dispatch once available on the default branch. It installs, tests and removes the Windows app on a fresh runner. Local Windows builds check the staged app without changing installed applications. Only the EXE and its checksum enter the workflow artifact. The installed application never contacts GitHub for weights. Anyone who can download the installers can extract the weights. Confirm distribution approval before publishing.

### Windows build kit

On a Windows x64 **build machine**, unpack the private build kit to a short writable path such as `C:\E5`. Install uv and Inno Setup 6. Run `packaging\standard\build-windows.cmd` from a command prompt. The kit includes the verified model archive under `outputs`. Dependencies download at build time. Give users only the tested EXE, never the development kit. An EXE produced locally still needs a clean Windows installation test.

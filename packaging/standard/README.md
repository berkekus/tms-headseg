# MRI Workbench Standard with E5

Use a single native installer per computer. On Apple Silicon open the DMG and drag MRI Workbench Standard to Applications. On Windows x64 run the Setup EXE. The app contains the verified E5 fold 1 final checkpoint, plans, dataset and a private CPU Python runtime. No additional downloads are needed to run E5. Keep the entire app together.

In the next build, the [language menu](../../tools/mri_prototype/README.md#language) beside **Open** switches between English and Turkish, including during study review.

Open a T1 NIfTI in millimetres and choose **Build 3D model**. Results go to user storage. The installer opens the study viewer directly. The [model test tool](../../tools/mri_prototype/README.md#physician-and-technical-team-workspaces) is available only from source. Standard resolves E5 relative to the installed app on each start, including after moving it. CHARM and E1 through E4 are separate. The older Trial viewer does not include E5.

This research build has no clinical validation. The Mac build uses an ad hoc signature and has no notarization. The Windows installer is unsigned. Review distribution permissions, signing, target hardware and site acceptance before deployment.

## Update notifications

Standard builds from 0.2.1 check the public GitHub Latest release three seconds after opening a workspace and every six hours while it stays open. You can disable **Automatically check for updates** or choose **Check for updates…** in **Settings**. The preference belongs to the local OS user. The request contains no account, scan or file data. GitHub receives a normal HTTPS request including the network address. Offline checks fail quietly. MRI processing stays local.

**Upgrading from 0.2.1 or 0.3.0** — These builds can show an update offer and then stall at 0% when GitHub redirects the download. Cancel the transfer, save your work and quit Workbench. Download the installer from [GitHub Releases](https://github.com/berkekus/tms-headseg/releases/latest) and install it manually. The redirect fix takes effect once a build containing it is installed.

In builds with the redirect fix, choose **Update available → Download vX.Y.Z in Workbench**. Keep working while the installer downloads, or select **Cancel download**. Once verified, choose **Restart to update → Install and restart**. Finish active jobs first. The usual unsaved-study prompt still applies. Closing without selecting installation discards the download. A failed download can be retried. Release notes open in the browser.

Users of 0.2.0 and internal test builds should install the latest package manually. On macOS, drag the app from the DMG into a writable Applications folder. The installer helper waits for exit, verifies the downloaded image again and checks the candidate bundle ID, version and code signature before swapping. It attempts to restore the previous bundle if the move or launch request fails. On Windows the per-user installer waits for Workbench to close and relaunches it in the same location. It does not reboot the PC. The user database and results live outside the installed app.

### Prepare a signed update

For version X.Y.Z use a published Latest release with tag `workbench-standard-vX.Y.Z`. Attach `Workbench-E5-X.Y.Z-arm64.dmg` for Apple Silicon and `Workbench-E5-X.Y.Z-x64.exe` for Windows. A platform receives no notice until its matching installer is uploaded. Pass `--version X.Y.Z` to build.py for both platforms. The packaging check compares the embedded app version with the requested version.

On the release computer, run the following after reviewing and testing the final installers. Use the actual version in both filenames.

```sh
python packaging/standard/sign_update.py Workbench-E5-X.Y.Z-arm64.dmg
python packaging/standard/sign_update.py Workbench-E5-X.Y.Z-x64.exe
```

Copy both emitted HTML comments verbatim into the raw release description before publishing. Each Ed25519 signature binds an exact installer filename and its SHA-256. The download is offered in-app only when the matching signature verifies against the bundled public key and the GitHub asset digest. A missing signature leaves the browser option available. Workbench rejects a mismatched download before installation. This authorization is separate from Apple's Developer ID and Windows Authenticode.

The release workstation stores its local signing key at `~/.config/mri-workbench-release/signing.key`. Protect and back it up separately with restricted access. Never include it in Git, CI artifacts or installer archives. Losing it requires a manual installer with a new public key.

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

The [macOS and Windows workflow](../../.github/workflows/standard-e5.yml) takes the Apple Silicon DMG from release `workbench-standard-v0.2.0`. It checks the full image hash before extracting the three model files with hdiutil on macOS or 7-Zip on Windows, then checks each file. The model archive exists only on the builder. The workflow runs on pushes to `build/standard-*` branches, on `workbench-standard-v*` tags or by manual dispatch once available on the default branch. It installs, tests and removes the Windows app on a fresh runner. Local Windows builds check the staged app without changing installed applications. Each platform uploads its installer and checksum as a separate build artifact. The installed application never contacts GitHub for weights. Anyone who can download the installers can extract the weights. Confirm distribution approval before publishing.

### Windows build kit

On a Windows x64 **build machine**, unpack the private build kit to a short writable path such as `C:\E5`. Install uv and Inno Setup 6. Run `packaging\standard\build-windows.cmd` from a command prompt. The kit includes the verified model archive under `outputs`. Dependencies download at build time. Give users only the tested EXE, never the development kit. An EXE produced locally still needs a clean Windows installation test.

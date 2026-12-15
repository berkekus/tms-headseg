#!/bin/bash
set -euo pipefail
version=${1:-0.1.0}
if [[ ! "$version" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ || "$(uname -sm)" != "Darwin arm64" ]]; then
  echo 'Expected Apple Silicon macOS and a version like 0.1.0' >&2
  exit 2
fi

src="$(cd "$(dirname "$0")" && pwd)"
root="$(cd "$src/../.." && pwd)"
tools="$root/tools"
desktop="$tools/mri_prototype"
name='MRI Workbench Trial'
out="$root/outputs/macos"
mkdir -p "$out"
work="$(mktemp -d "$out/build.XXXXXX")"
cd "$work"
python "$src/stage.py" staged
swift "$src/Installer.swift" "$version"
cp "$src/../assets/Workbench.icns" .
python -m PyInstaller --windowed --onedir --name "$name" --icon Workbench.icns \
  --osx-bundle-identifier local.tms.workbench.trial \
  --paths staged --paths "$src" --paths "$tools" --paths "$tools/charm_gui" --paths "$tools/charm_batch" \
  --add-data "$desktop/assets:assets" --add-data "$tools/brain_regions/data:brain_regions/data" \
  --add-data "$tools/e1_training/demo.py:e1_training" \
  --add-data "$tools/charm_batch/run_charm_batch.py:charm_batch" \
  --add-data "$tools/charm_batch/*assignment*.csv:charm_batch" \
  --hidden-import brain_regions.volume_regions --exclude-module tkinter \
  --exclude-module pytest --exclude-module IPython staged/launch.py
app="dist/$name.app"
plutil -replace CFBundleShortVersionString -string "$version" "$app/Contents/Info.plist"
plutil -replace CFBundleVersion -string "$version" "$app/Contents/Info.plist"
codesign --force --sign - "$app"
image="MRI-Workbench-Trial-$version-arm64.dmg"
python -m dmgbuild -s "$src/layout.py" "$name" "$image"
hdiutil verify "$image"
mkdir mount
hdiutil attach -readonly -nobrowse -mountpoint "$work/mount" "$image"
trap 'hdiutil detach "$work/mount"' EXIT
bundle="$work/mount/$name.app"
codesign --verify --deep --strict "$bundle"
test "$(readlink mount/Applications)" = /Applications
test -s mount/.background.tiff
test -s mount/.VolumeIcon.icns
(
  cd /private/tmp
  export PATH=/usr/bin:/bin:/usr/sbin:/sbin
  unset PYTHONPATH PYTHONHOME VIRTUAL_ENV
  "$bundle/Contents/MacOS/$name" --smoke-test &
  pid=$!
  wait "$pid"
  grep -F "Bundle checks passed" "$HOME/Library/Logs/TMSHeadSeg/"workbench-*-"$pid".log
)
hdiutil detach "$work/mount"
trap - EXIT
shasum -a 256 "$image" > "$image.sha256"
mv "$image" "$image.sha256" "$out/"
echo "Verified $out/$image"

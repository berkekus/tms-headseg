#!/bin/sh
# Run from a private temporary directory after the user approves restart.
set -eu
export PATH=/usr/bin:/bin:/usr/sbin:/sbin
pid=$1
app=$2
image=$3
version=$4
digest=$5
mount="$PWD/image"
stage=""
mounted=0
old_moved=0
cleanup() {
    result=$?
    trap - EXIT
    if [ "$mounted" = 1 ]; then hdiutil detach "$mount" || true; fi
    if [ "$old_moved" = 1 ] && [ ! -e "$app" ]; then mv "$stage/previous.app" "$app" || true; fi
    if [ -n "$stage" ] && [ ! -e "$stage/previous.app" ]; then rm -rf "$stage"; fi
    if [ "$result" != 0 ]; then
        osascript -e 'display alert "MRI Workbench update failed" message "Reopen Workbench and try again."'
    fi
}
trap cleanup EXIT
count=0
while kill -0 "$pid" 2>/dev/null; do
    count=$((count+1))
    [ "$count" -lt 120 ]
    sleep 0.5
done
[ "$(shasum -a 256 "$image" | cut -d ' ' -f 1)" = "$digest" ]
mkdir "$mount"
hdiutil attach -readonly -nobrowse -mountpoint "$mount" "$image"
mounted=1
source="$mount/MRI Workbench Standard.app"
plist="$source/Contents/Info.plist"
[ "$(plutil -extract CFBundleIdentifier raw "$plist")" = local.tms.workbench.standard ]
[ "$(plutil -extract CFBundleShortVersionString raw "$plist")" = "$version" ]
stage=$(mktemp -d "$(dirname "$app")/.workbench-update.XXXXXXXX")
ditto "$source" "$stage/next.app"
codesign --verify --deep --strict "$stage/next.app"
hdiutil detach "$mount"
mounted=0
mv "$app" "$stage/previous.app"
old_moved=1
mv "$stage/next.app" "$app"
if ! open "$app"; then
    mv "$app" "$stage/next.app"
    exit 1
fi
old_moved=0
rm -rf "$stage/previous.app"
rm -f "$image"
rmdir "$mount"

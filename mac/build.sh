#!/bin/bash
# Builds mac/Buddy.app from launcher.m. Needs Apple's command line tools; only for changing the launcher:
# the built one is in the repository.
set -euo pipefail
cd "$(dirname "$0")"
rm -rf Buddy.app && mkdir -p Buddy.app/Contents/MacOS Buddy.app/Contents/Resources
cp Info.plist Buddy.app/Contents/
clang -arch arm64 -mmacosx-version-min=14.0 -fobjc-arc -O2 -framework Cocoa launcher.m -o Buddy.app/Contents/MacOS/Buddy
set=$(mktemp -d)/Buddy.iconset && mkdir "$set"
for s in 16 32 128 256 512; do
  sips -z $s $s icon.png --out "$set/icon_${s}x$s.png" >/dev/null
  sips -z $((s * 2)) $((s * 2)) icon.png --out "$set/icon_${s}x$s@2x.png" >/dev/null
done
iconutil -c icns "$set" -o Buddy.app/Contents/Resources/Buddy.icns
codesign --force -s - --identifier com.orbuddy.buddy Buddy.app
codesign -dv Buddy.app

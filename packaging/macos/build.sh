#!/bin/bash
# Build the macOS app and its disk image (.dmg) on a Mac.
#
#   packaging/macos/build.sh
#
# Writes ChildTimeKeeper-macos-apple-silicon.dmg or
# ChildTimeKeeper-macos-intel.dmg, for the processor of this Mac.
# The app is signed "ad hoc" (without an Apple Developer ID): it runs, but
# macOS asks once to allow it under System Settings > Privacy & Security.
set -euo pipefail
cd "$(dirname "$0")/../.."

case "$(uname -m)" in
  arm64) out=ChildTimeKeeper-macos-apple-silicon.dmg ;;
  x86_64) out=ChildTimeKeeper-macos-intel.dmg ;;
  *) echo "unknown processor $(uname -m)" >&2; exit 1 ;;
esac

# App icon from the 1024 px picture.
rm -rf build/macos && mkdir -p build/macos/ChildTimeKeeper.iconset
for size in 16 32 128 256 512; do
  sips -z $size $size packaging/macos/icon-1024.png \
    --out build/macos/ChildTimeKeeper.iconset/icon_${size}x${size}.png > /dev/null
  sips -z $((size * 2)) $((size * 2)) packaging/macos/icon-1024.png \
    --out build/macos/ChildTimeKeeper.iconset/icon_${size}x${size}@2x.png > /dev/null
done
iconutil -c icns build/macos/ChildTimeKeeper.iconset -o build/macos/ChildTimeKeeper.icns

uv run --frozen --group build pyinstaller --noconfirm packaging/pyinstaller/child-time-keeper.spec
app="dist/Child Time Keeper.app"

# Apple silicon only starts signed code: sign the whole bundle ad hoc.
codesign --force --deep --sign - "$app"
codesign --verify --deep --strict "$app"

# Disk image: the app and a link to Applications to drag it onto.
mkdir -p build/macos/dmg
cp -R "$app" build/macos/dmg/
ln -s /Applications build/macos/dmg/Applications
rm -f "$out"
hdiutil create -volname "Child Time Keeper" -srcfolder build/macos/dmg -ov -format UDZO "$out"
echo "Built $out"

#!/bin/sh
# Build the Linux package from the PyInstaller bundle in dist/arcx/.
#   packaging/linux/build-deb.sh 0.5.0      -> dist/arcx_0.5.0_amd64.deb
# (arm64 when built on an arm64 machine, for the hub image: packaging/hub/).
# `make package-linux` builds the bundle first. See docs/RELEASING.md.
#
# Installs to /opt/arcx, with `arcx` on the PATH and an app menu entry.
# Learner data stays in each user's ~/.local/share/arcx, so removing the
# package never deletes progress.
set -eu

VERSION=${1:?usage: build-deb.sh VERSION (for example 0.5.0)}
ROOT=$(cd "$(dirname "$0")/../.." && pwd)
BUNDLE="$ROOT/dist/arcx"
ARCH=$(dpkg --print-architecture)
OUT="$ROOT/dist/arcx_${VERSION}_${ARCH}.deb"

[ -x "$BUNDLE/arcx" ] || { echo "No bundle in $BUNDLE. Run: make package-linux" >&2; exit 1; }

STAGE=$(mktemp -d)
trap 'rm -rf "$STAGE"' EXIT

mkdir -p "$STAGE/opt" "$STAGE/usr/bin" "$STAGE/usr/share/applications" \
    "$STAGE/usr/share/icons/hicolor/256x256/apps" "$STAGE/DEBIAN"
cp -a "$BUNDLE" "$STAGE/opt/arcx"
ln -s /opt/arcx/arcx "$STAGE/usr/bin/arcx"
install -m 644 "$ROOT/packaging/linux/arcx.desktop" "$STAGE/usr/share/applications/"
install -m 644 "$ROOT/packaging/icons/arcx.png" "$STAGE/usr/share/icons/hicolor/256x256/apps/"
install -m 755 "$ROOT/packaging/linux/postinst" "$STAGE/DEBIAN/postinst"

# Readable by every user, writable only by root, whatever the builder's umask.
chmod -R u+rwX,go+rX,go-w "$STAGE"

SIZE=$(du -sk "$STAGE" | cut -f1)
cat > "$STAGE/DEBIAN/control" <<CONTROL
Package: arcx
Version: $VERSION
Architecture: $ARCH
Maintainer: ARCx contributors <https://github.com/snipher-marube/arcx>
Homepage: https://github.com/snipher-marube/arcx
Section: education
Priority: optional
Installed-Size: $SIZE
Depends: curl, zstd, speech-dispatcher, speech-dispatcher-espeak-ng
Recommends: xdg-utils
Conflicts: math-tutor
Replaces: math-tutor
Description: Offline maths tutor for Kenyan Lower Primary (Grades 1-3)
 Teaches maths step by step, with hints, placement checks and a class view
 for teachers. Runs on this computer only; learner data never leaves it.
 Installs Ollama, the local AI helper, if it is missing.
CONTROL

fakeroot dpkg-deb --build -Zxz "$STAGE" "$OUT" >/dev/null
echo "$OUT"

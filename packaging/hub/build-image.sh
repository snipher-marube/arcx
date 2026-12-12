#!/bin/sh
# Builds the hub image (PR-30) with pi-gen, in Docker, on an arm64 Linux machine:
#   packaging/hub/build-image.sh dist/arcx_0.30.0_arm64.deb   -> dist/arcx-hub.img
# The .deb comes from packaging/linux/build-deb.sh run on arm64. See docs/HUB_IMAGE.md.
set -eu

DEB=$(readlink -f "${1:?usage: build-image.sh ARCX_ARM64_DEB}")
HUB=$(cd "$(dirname "$0")" && pwd)
ROOT=$(cd "$HUB/../.." && pwd)
PIGEN_TAG=2026-12-11-raspios-bookworm-arm64 # Raspberry Pi OS Lite, 64-bit
WORK=${WORK:-$ROOT/build/pi-gen}

rm -rf "$WORK"
git clone --quiet --depth 1 --branch "$PIGEN_TAG" https://github.com/RPi-Distro/pi-gen.git "$WORK"
cp "$HUB/pi-gen/config" "$WORK/config"
echo "FIRST_USER_PASS=$(openssl rand -hex 24)" >>"$WORK/config" # thrown away; locked
cp -r "$HUB/pi-gen/stage-arcx" "$WORK/"
touch "$WORK/stage2/SKIP_IMAGES" # only the ARCx image, not plain Lite
F="$WORK/stage-arcx/00-arcx/files"
mkdir -p "$F"
cp "$HUB/arcx-data-key" "$HUB/arcx-data-open" "$HUB/arcx-hub-env" "$HUB/arcx-hotspot" \
    "$HUB/arcx-data.service" "$HUB/arcx.service" "$HUB/arcx-hotspot.service" \
    "$HUB/arcx-captive.conf" "$HUB/arcx.txt" "$HUB/arcx-tick" "$HUB/arcx-clock.service" \
    "$HUB/arcx-tick.service" "$HUB/arcx-tick.timer" "$HUB/arcx-watchdog.conf" "$F/"
cp "$DEB" "$F/arcx.deb"

(cd "$WORK" && ./build-docker.sh)
mkdir -p "$ROOT/dist"
img=$(find "$WORK/deploy" -name '*arcx-hub*.img' | head -n 1)
[ -n "$img" ] || { echo "pi-gen made no image" >&2; exit 1; }
mv "$img" "$ROOT/dist/arcx-hub.img"
"$HUB/add-data-partition.sh" "$ROOT/dist/arcx-hub.img"
echo "$ROOT/dist/arcx-hub.img"

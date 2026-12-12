#!/bin/sh
# Checks the image tools that need no root (PR-30): sh packaging/hub/test-image-tools.sh
set -eu

HERE=$(dirname "$(readlink -f "$0")")
WORK=$(mktemp -d)
trap 'rm -rf "$WORK"' EXIT
fail() { echo "FAIL: $*" >&2; exit 1; }

# add-data-partition.sh: a third partition, ext4, labelled arcx-data, after the others.
# Like a Raspberry Pi OS image: free space before the boot partition.
truncate -s 64M "$WORK/img"
printf '16384,16M,c\n49152,+,83\n' | sfdisk --quiet "$WORK/img"
"$HERE/add-data-partition.sh" "$WORK/img" 32
[ "$(sfdisk --dump "$WORK/img" | grep -c 'start=')" = 3 ] || fail "no third partition"
start=$(sfdisk --dump "$WORK/img" | tail -n 1 | sed -n 's/.*start= *\([0-9]*\),.*/\1/p')
root_end=$(sfdisk --dump "$WORK/img" | grep 'start=' | sed -n 2p | sed -n 's/.*start= *\([0-9]*\), *size= *\([0-9]*\),.*/\1 \2/p')
[ "$start" -ge $(( ${root_end% *} + ${root_end#* } )) ] || fail "data partition not after root"
[ "$(blkid -p -O "$((start * 512))" -o value -s LABEL "$WORK/img")" = arcx-data ] ||
    fail "not labelled arcx-data"

# arcx-hub-env: the PIN from arcx.txt (Windows line endings too), or one it picks.
export ARCX_BOOT_CONFIG="$WORK/arcx.txt" ARCX_HUB_ENV="$WORK/hub.env" ARCX_DATA_MOUNT="$WORK"
printf 'ARCX_ADMIN_PIN=2580\r\nARCX_TEACHER_PIN=13\r\n' >"$ARCX_BOOT_CONFIG"
"$HERE/arcx-hub-env"
[ "$(cat "$ARCX_HUB_ENV")" = "ARCX_ADMIN_PIN=2580" ] || fail "PIN not read (short teacher PIN ignored)"
[ "$(stat -c %a "$ARCX_HUB_ENV")" = 600 ] || fail "settings readable by others"
cp "$HERE/arcx.txt" "$ARCX_BOOT_CONFIG"
"$HERE/arcx-hub-env"
picked=$(sed -n 's/^ARCX_ADMIN_PIN=\([0-9]\{6\}\)$/\1/p' "$ARCX_BOOT_CONFIG")
[ -n "$picked" ] || fail "no PIN picked"
grep -qx "ARCX_ADMIN_PIN=$picked" "$ARCX_HUB_ENV" || fail "picked PIN not used"
"$HERE/arcx-hub-env"
grep -qx "ARCX_ADMIN_PIN=$picked" "$ARCX_HUB_ENV" || fail "PIN changed on the next start"
echo "ok: data partition added, PIN read or picked once"

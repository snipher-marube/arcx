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

# arcx-hotspot: the Wi-Fi name and password from arcx.txt, given to NetworkManager.
mkdir "$WORK/bin"
printf '#!/bin/sh\necho "$*" >>"%s"\n' "$WORK/nmcli.log" >"$WORK/bin/nmcli" && chmod +x "$WORK/bin/nmcli"
printf 'ARCX_WIFI_NAME=Shule ya Amani \r\nARCX_WIFI_PASSWORD=hisabati123\r\n' >"$ARCX_BOOT_CONFIG"
PATH="$WORK/bin:$PATH" "$HERE/arcx-hotspot" 2>/dev/null
grep -q "ssid Shule ya Amani 802-11-wireless.mode ap" "$WORK/nmcli.log" || fail "Wi-Fi name not used"
grep -q "ipv4.method shared ipv4.addresses 10.42.0.1/24" "$WORK/nmcli.log" || fail "no hub address"
grep -q "wifi-sec.psk hisabati123" "$WORK/nmcli.log" || fail "password not set"
: >"$WORK/nmcli.log"
cp "$HERE/arcx.txt" "$ARCX_BOOT_CONFIG" && echo "ARCX_WIFI_PASSWORD=short" >>"$ARCX_BOOT_CONFIG"
PATH="$WORK/bin:$PATH" "$HERE/arcx-hotspot" 2>/dev/null
grep -q "ssid ARCx " "$WORK/nmcli.log" || fail "default name not used"
grep -q "psk" "$WORK/nmcli.log" && fail "a too-short password was used"
echo "ok: data partition added, PIN read or picked once, Wi-Fi set up from arcx.txt"

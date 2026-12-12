#!/bin/sh
# Checks the encrypted data partition on a loop-file disk (PR-27). Needs root:
#   sudo sh packaging/hub/test-data-crypt.sh
# A plain ext4 with a database is encrypted in place, keeps its data, can't be read
# on the raw disk or opened with another key, and opens again on the next "boot".
set -eu

HERE=$(dirname "$(readlink -f "$0")")
WORK=$(mktemp -d)
export ARCX_DATA_KEY_FILE="$WORK/secret" ARCX_DATA_MOUNT="$WORK/mnt" ARCX_DATA_NAME="arcx-test-$$"
MARK="ARCX-PLAINTEXT-$$"

cleanup() {
    umount "$ARCX_DATA_MOUNT" 2>/dev/null || true
    cryptsetup close "$ARCX_DATA_NAME" 2>/dev/null || true
    [ -n "${DEV:-}" ] && losetup -d "$DEV"
    rm -rf "$WORK"
}
trap cleanup EXIT
fail() { echo "FAIL: $*" >&2; exit 1; }

truncate -s 200M "$WORK/disk"
DEV=$(losetup --find --show "$WORK/disk")
export ARCX_DATA_DEVICE="$DEV"

# A hub that ran unencrypted: a database on a plain partition.
mkfs.ext4 -q "$DEV" && mkdir "$WORK/mnt" && mount "$DEV" "$WORK/mnt"
sqlite3 "$WORK/mnt/arcx.db" "CREATE TABLE t (v TEXT); INSERT INTO t VALUES ('$MARK');"
umount "$WORK/mnt"
grep -qa "$MARK" "$DEV" || fail "the marker should be readable before"

"$HERE/arcx-data-open"
cryptsetup isLuks "$DEV" || fail "not encrypted"
[ "$(blkid -o value -s LABEL "$DEV")" = arcx-data ] || fail "lost its label"
[ "$(sqlite3 "$WORK/mnt/arcx.db" 'SELECT v FROM t')" = "$MARK" ] || fail "data lost"
sqlite3 "$WORK/mnt/arcx.db" "INSERT INTO t VALUES ('$MARK-after');"
umount "$WORK/mnt" && cryptsetup close "$ARCX_DATA_NAME"
sync
grep -qa "$MARK" "$DEV" && fail "the database is readable on the raw disk"

openssl rand 32 | cryptsetup open --test-passphrase --key-file - "$DEV" 2>/dev/null &&
    fail "another key opened it"

"$HERE/arcx-data-open" # the next boot
[ "$(sqlite3 "$WORK/mnt/arcx.db" 'SELECT COUNT(*) FROM t')" = 2 ] || fail "data lost on reopen"
"$HERE/arcx-data-open" # running twice is harmless
echo "ok: encrypted in place, data kept, unreadable without the key"

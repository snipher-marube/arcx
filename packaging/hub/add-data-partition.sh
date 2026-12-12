#!/bin/sh
# Adds the empty data partition to a built hub image (PR-30), labelled arcx-data:
#   packaging/hub/add-data-partition.sh arcx-hub.img [size in MiB, default 256]
# On the hub's first start arcx-data-open grows it to fill the card and encrypts it.
# Needs no root: sfdisk and mkfs.ext4 work on the image file.
set -eu

IMG=${1:?usage: add-data-partition.sh IMAGE [MIB]}
MIB=${2:-256}

field() { sfdisk --dump "$IMG" | tail -n 1 | sed -n "s/.*$1= *\([0-9]*\),.*/\1/p"; }

truncate -s "+${MIB}M" "$IMG"
# After the last partition, on a 1 MiB boundary: not in the gap before the first one.
start=$(( ($(field start) + $(field size) + 2047) / 2048 * 2048 ))
echo "$start,+,83" | sfdisk --quiet --append "$IMG"
size=$(field size)
mkfs.ext4 -q -F -L arcx-data -E "offset=$((start * 512))" "$IMG" "$((size / 2))k"

#!/bin/sh
# Adds the empty data partition to a built hub image (PR-30), labelled arcx-data:
#   packaging/hub/add-data-partition.sh arcx-hub.img [size in MiB, default 256]
# On the hub's first start arcx-data-open grows it to fill the card and encrypts it.
# Needs no root: sfdisk and mkfs.ext4 work on the image file.
set -eu

IMG=${1:?usage: add-data-partition.sh IMAGE [MIB]}
MIB=${2:-256}

truncate -s "+${MIB}M" "$IMG"
echo ',+,83' | sfdisk --quiet --append "$IMG"
start=$(sfdisk --dump "$IMG" | tail -n 1 | sed -n 's/.*start= *\([0-9]*\),.*/\1/p')
size=$(sfdisk --dump "$IMG" | tail -n 1 | sed -n 's/.*size= *\([0-9]*\),.*/\1/p')
mkfs.ext4 -q -F -L arcx-data -E "offset=$((start * 512))" "$IMG" "$((size / 2))k"

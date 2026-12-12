#!/bin/bash -e
# Puts ARCx on the hub (PR-30). build-image.sh fills files/.
install -d "${ROOTFS_DIR}/usr/lib/arcx"
install -m 755 files/arcx-data-key files/arcx-data-open files/arcx-hub-env files/arcx-hotspot \
    files/arcx-tick "${ROOTFS_DIR}/usr/lib/arcx/"
install -m 644 files/arcx-data.service files/arcx.service files/arcx-hotspot.service \
    files/arcx-clock.service files/arcx-tick.service files/arcx-tick.timer "${ROOTFS_DIR}/etc/systemd/system/"
install -D -m 644 files/arcx-watchdog.conf "${ROOTFS_DIR}/etc/systemd/system.conf.d/arcx-watchdog.conf"
install -D -m 644 files/arcx-captive.conf "${ROOTFS_DIR}/etc/NetworkManager/dnsmasq-shared.d/arcx-captive.conf"
install -m 644 files/arcx.txt "${ROOTFS_DIR}/boot/firmware/arcx.txt"
install -m 644 files/arcx.deb "${ROOTFS_DIR}/tmp/arcx.deb"
# The Pi 5's OTP secret keys the data partition; written once, on the first start.
echo "ARCX_DATA_PROVISION_OTP=yes" > "${ROOTFS_DIR}/etc/default/arcx-data"
# Raspberry Pi OS grows the root partition on its first start, and if it can't (the
# data partition comes after it) it waits for a key press: there is no keyboard.
# arcx-data-open grows the data partition instead.
sed -i 's| init=/usr/lib/raspberrypi-sys-mods/firstboot||' "${ROOTFS_DIR}/boot/firmware/cmdline.txt"
# Read-only root: changes to the system live in memory and are gone at the next start,
# so a power cut can't damage it. recurse=0 leaves the boot partition (arcx.txt)
# writable; the data partition is mounted later, outside the overlay.
sed -i 's|$| overlayroot=tmpfs:recurse=0|' "${ROOTFS_DIR}/boot/firmware/cmdline.txt"

#!/bin/bash -e
# shortcut: no AI helper on the hub yet (Ollama needs the internet to install and to
# fetch its model); lessons work without it. Ship it in a pack later.
ARCX_SKIP_OLLAMA=1 apt-get install -y /tmp/arcx.deb
rm /tmp/arcx.deb
id arcx >/dev/null 2>&1 || useradd --system --home-dir /var/lib/arcx --no-create-home --shell /usr/sbin/nologin arcx
systemctl enable arcx-data.service arcx.service arcx-hotspot.service arcx-clock.service \
    arcx-tick.timer
passwd -l arcx-admin # no login: settings come from arcx.txt

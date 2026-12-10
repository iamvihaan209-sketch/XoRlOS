#!/bin/sh
# Stage 5: copy the installer into the rootfs so the live system can run it.
set -eu

install -m 755 "$ROOT/installer/xorlos-install" "$ROOTFS/usr/sbin/xorlos-install"
echo "Installer written to $ROOTFS/usr/sbin/xorlos-install"

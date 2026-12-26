#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Stage 1: bootstrap a minimal Ubuntu 26.04 root filesystem (run as root)
set -e; cd "$(dirname "$0")"; umask 022
ARCH=$(dpkg --print-architecture)   # amd64 or arm64: builds for the kind of machine it runs on
P=$(cat packages.txt packages-$ARCH.txt | grep -v '^#' | tr -s ' \n' ',' | sed 's/,$//')
rm -rf rootfs
mmdebstrap --mode=root --variant=minbase --components=main,restricted,universe \
 --aptopt='APT::Install-Recommends "false"' --dpkgopt="$PWD/dpkg-excludes" \
 --setup-hook='mkdir -p "$1/etc/initramfs-tools/conf.d"; echo COMPRESS=zstd > "$1/etc/initramfs-tools/conf.d/compress"' \
 --include="$P" resolute rootfs - < sources-$ARCH.list

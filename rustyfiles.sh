#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Builds the RustyFiles package for this machine's processor into debs/. The Intel/AMD one is already there; ARM needs this once.
# Needs Rust, git, build-essential, pkg-config and the lib*-dev packages named in .github/workflows/build.yml.
set -e; cd "$(dirname "$0")"; ls debs/rustyfiles_*_$(dpkg --print-architecture).deb 2>/dev/null && exit 0
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
git clone -q --depth 1 -b v1.3.4 https://github.com/gelenmedya/rustyfiles "$T/rf"
[ "$(git -C "$T/rf" rev-parse HEAD)" = 2b7940947639e814be8354182bf47145d4df56d2 ] || { echo "v1.3.4 is not the commit PaneOS was tested with"; exit 1; }
"$T/rf/packaging/linux/build-deb.sh"; cp "$T"/rf/target/linux-deb/*.deb debs/

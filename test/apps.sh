#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Checks the added apps inside the built system (work/root). Run after image.sh, as root.
set -e; cd "$(dirname "$0")/.."; R=work/root; C=$(mktemp -d); trap 'umount -R -l "$C/dev" "$C/proc" 2>/dev/null; umount "$C" 2>/dev/null || true' EXIT
mkdir -p work/t/{up,wk}; mount -t overlay overlay -o "lowerdir=$R,upperdir=$PWD/work/t/up,workdir=$PWD/work/t/wk" "$C"   # nothing here ends up in the ISO
mount -t proc proc "$C/proc"; mount --rbind /dev "$C/dev"; mount --make-rslave "$C/dev"; rm -f "$C/etc/resolv.conf"; cp -L /etc/resolv.conf "$C/etc/resolv.conf"
u(){ chroot "$C" env -i TERM=xterm su - user -c "$1"; }   # a clean login, without the build machine's settings
u 'opencode --version'; u 'brave-browser --version'
[ "$(u 'xdg-mime query default x-scheme-handler/https')" = brave-browser.desktop ]
u 'printf "y\n" | timeout 300 script -qec "claude --version" /dev/null' | tail -8; u '~/.local/bin/claude --version'
# the assistant: its rules, then the real store and a real free AI model. The model is someone else's free service, so its bad days only warn.
mkdir -p "$C/tmp/at"; cp test/assistant.py test/fake-ai.py "$C/tmp/at/"; chmod -R a+rX "$C/tmp/at"
u 'python3 /tmp/at/assistant.py rules'; u 'python3 /tmp/at/assistant.py store'
u 'timeout 700 python3 /tmp/at/assistant.py live' || echo "::warning::The assistant's live AI check didn't pass. See the log."
chroot "$C" /usr/lib/paneos/refresh; u 'apt-get -s dist-upgrade' | grep -c ^Inst || true
echo "apps: ok"

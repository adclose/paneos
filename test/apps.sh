#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Checks the added apps inside the built system (work/root). Run after image.sh, as root.
set -e; cd "$(dirname "$0")/.."; R=work/root; C=$(mktemp -d); trap 'umount -R -l "$C/dev" "$C/proc" 2>/dev/null; umount "$C" 2>/dev/null || true' EXIT
mkdir -p work/t/{up,wk}; mount -t overlay overlay -o "lowerdir=$R,upperdir=$PWD/work/t/up,workdir=$PWD/work/t/wk" "$C"   # nothing here ends up in the ISO
mount -t proc proc "$C/proc"; mount --rbind /dev "$C/dev"; mount --make-rslave "$C/dev"; rm -f "$C/etc/resolv.conf"; cp -L /etc/resolv.conf "$C/etc/resolv.conf"
u(){ chroot "$C" env -i TERM=xterm su - user -c "$1"; }   # a clean login, without the build machine's settings
u 'opencode --version'; u 'brave-browser --version'; u 'artcraft-launcher --version'
[ "$(u 'xdg-mime query default x-scheme-handler/https')" = brave-browser.desktop ]
u 'printf "y\n" | timeout 300 script -qec "claude --version" /dev/null' | tail -8; u '~/.local/bin/claude --version'
# the assistant: its rules, then the real store and a real free AI model. The model is someone else's free service, so its bad days only warn.
mkdir -p "$C/run/live/medium" "$C/tmp/at"; cp test/assistant.py test/fake-ai.py test/create.py "$C/tmp/at/"; chmod -R a+rX "$C/tmp/at"
u 'python3 /tmp/at/assistant.py rules'; u 'python3 /tmp/at/assistant.py store'; u 'python3 /tmp/at/assistant.py ubuntu'; u 'python3 /tmp/at/assistant.py vscode'; [ "$(dpkg --print-architecture)" != amd64 ] || { u 'python3 /tmp/at/assistant.py graphics'; u 'python3 /tmp/at/assistant.py resolve'; }
u 'timeout 700 python3 /tmp/at/assistant.py live' || echo "::warning::The assistant's live AI check didn't pass. See the log."
# Create: entered with bwrap instead of chroot, because sandboxes can't start inside a chroot
# (on Ubuntu 24.04, `sysctl kernel.apparmor_restrict_unprivileged_userns=0` first)
b(){ bwrap --bind "$C" / --proc /proc --dev-bind /dev /dev --bind /sys /sys setpriv --reuid 1000 --regid 1000 --clear-groups env -i PANEOS_BOX=1 HOME=/home/user USER=user PATH=/usr/local/bin:/usr/bin:/bin:/usr/sbin LANG=C.UTF-8 TERM=xterm "$@"; }
mkdir -p "$C/tmp/at/repo"; git -c safe.directory='*' archive HEAD -- . ':!icons' ':!themes' ':!debs' ':!overlay/usr/share/backgrounds' ':!*.png' ':!*.jpg' | tar x -C "$C/tmp/at/repo"; (cd "$C/tmp/at/repo"; git init -q -b main; git add -A; git -c user.name=test -c user.email=test@localhost commit -qm test); chown -R 1000:1000 "$C/tmp/at"
b python3 /tmp/at/create.py /tmp/at/repo
b timeout 600 python3 /tmp/at/assistant.py build || echo "::warning::The live check of building an app with AI didn't pass. See the log."
chroot "$C" /usr/lib/paneos/refresh; u 'apt-get -s dist-upgrade' | grep -c ^Inst || true
echo "apps: ok"

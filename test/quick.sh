#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Tests changes to the overlay in about two minutes, without making an ISO: puts them on a throwaway copy of the last built system
# (work/root, from ./image.sh) in the state of a fresh image, and runs the tests that need no AI service. As root.
# Usage: test/quick.sh [rules|ubuntu|create ...]. It installs what packages.txt has gained, but image.sh itself isn't run.
set -e; cd "$(dirname "$0")/.."; T=$(mktemp -d "$PWD/work/quick.XXXX"); C=$T/c; trap 'umount -R -l "$C/dev" "$C/proc" 2>/dev/null; umount "$C" 2>/dev/null; rm -rf "$T"' EXIT
/usr/bin/python3 - $(git ls-files -co --exclude-standard overlay test) <<'P'
import ast, sys
for f in sys.argv[1:]:
    try: b = open(f, "rb").read(200)
    except OSError: continue
    if f.endswith(".py") or b.startswith(b"#!") and b"python" in b.split(b"\n")[0]: ast.parse(open(f).read(), f)
P
mkdir -p "$C" "$T/up" "$T/wk"; mount -t overlay overlay -o "lowerdir=$PWD/work/root,upperdir=$T/up,workdir=$T/wk" "$C"; mount -t proc proc "$C/proc"; mount --rbind /dev "$C/dev"; mount --make-rslave "$C/dev"
rm -f "$C/etc/resolv.conf"; cp -L /etc/resolv.conf "$C/etc/resolv.conf"; [ -z "$http_proxy" ] || printf 'Acquire::http::Proxy "%s";\nAcquire::https::Proxy "%s";\n' "$http_proxy" "${https_proxy:-$http_proxy}" > "$C/etc/apt/apt.conf.d/99quick"
new=$(comm -23 <(cat packages.txt "packages-$(dpkg --print-architecture).txt" | grep -v '^#' | tr -s ' ' '\n' | sort -u) <(chroot "$C" dpkg-query -W -f '${Package}\n' | sort -u) | tr '\n' ' ')
if [ "${new// }" ]; then echo "adding: $new"; chroot "$C" apt-get -qq update; rm -f "$C/usr/share/paneos/base-packages"; DEBIAN_FRONTEND=noninteractive chroot "$C" apt-get -qq -y install --no-install-recommends $new > /dev/null; fi
cp -rP --no-preserve=ownership overlay/. "$C/"; chmod 755 "$C"/usr/bin/paneos-* "$C"/usr/lib/paneos/{admin,refresh,mcp,menu,tool,shell/bash,shell/build/bash}
eval "$(grep -E '^(mkdir -p "\$R/usr/share/paneos"; chroot|rm -rf "\$R"/var/lib/swcatalog)' image.sh | sed 's/\$R/$C/g')"   # the same clean-up as in the ISO
mkdir -p "$C/run/live/medium" "$C/tmp/at/repo"; chmod 1777 "$C/tmp"; cp test/*.py "$C/tmp/at/"; chmod -R a+rX "$C/tmp/at"
[ $# -gt 0 ] || set -- rules ubuntu create
for t in "$@"; do S=$SECONDS
  if [ "$t" = create ]; then
    git ls-files -co --exclude-standard -- . ':!icons' ':!themes' ':!debs' ':!overlay/usr/share/backgrounds' ':!*.png' ':!*.jpg' | tar c --ignore-failed-read -T - 2>/dev/null | tar x -C "$C/tmp/at/repo"; (cd "$C/tmp/at/repo"; git init -q -b main; git add -A; git -c user.name=test -c user.email=test@localhost commit -qm test); chown -R 1000:1000 "$C/tmp/at"
    bwrap --bind "$C" / --proc /proc --dev-bind /dev /dev --bind /sys /sys setpriv --reuid 1000 --regid 1000 --clear-groups env -i PANEOS_BOX=1 HOME=/home/user USER=user PATH=/usr/local/bin:/usr/bin:/bin:/usr/sbin LANG=C.UTF-8 TERM=xterm python3 /tmp/at/create.py /tmp/at/repo
  else chroot "$C" env -i TERM=xterm su - user -c "python3 /tmp/at/assistant.py $t"; fi
  echo "-- $t: $((SECONDS - S)) s"
done
echo "quick: ok"

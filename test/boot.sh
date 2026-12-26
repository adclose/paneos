#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Boots paneos.iso in a virtual machine and takes pictures: boot-test-1.jpg (desktop), boot-test-2.jpg (Brave). Needs KVM.
set -e; cd "$(dirname "$0")/.."; S=$(mktemp -d)
qemu-system-x86_64 -machine q35 -enable-kvm -cpu host -smp 4 -m 5120 -cdrom paneos.iso -device virtio-vga,xres=1280,yres=800 -display none -monitor "unix:$S/m,server,nowait" -nic user,model=virtio-net-pci & Q=$!
trap 'kill $Q 2>/dev/null || true' EXIT
m(){ python3 - "$S/m" "$@" <<'P'
import socket, sys, time
s = socket.socket(socket.AF_UNIX); s.connect(sys.argv[1]); time.sleep(.2)
for c in sys.argv[2:]: s.sendall(c.encode() + b"\n"); time.sleep(.4)
P
}
shot(){ m "screendump $S/$1.ppm"; sleep 2; convert "$S/$1.ppm" -quality 80 "boot-test-$1.jpg"; }
sleep 75; shot 1; m "sendkey meta_l-spc"; sleep 2;
for k in b r a v e ret; do m "sendkey $k"; done; sleep 25; shot 2
for i in 1 2; do [ "$(convert boot-test-$i.jpg -format '%k' info:)" -gt 2000 ] || { echo "picture $i looks blank"; exit 1; }; done; echo "boot: ok"
# small copies in the log, so the result can be seen without downloading it
[ -z "$GITHUB_ACTIONS" ] || for i in 1 2; do echo "::group::picture $i"; convert boot-test-$i.jpg -resize 800x -quality 55 jpg:- | base64 -w 200; echo "::endgroup::"; done

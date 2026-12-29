#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Boots the ISO in a virtual machine and takes pictures: boot-test-1*.jpg (desktop), boot-test-2*.jpg (Brave),
# boot-test-3*.jpg (the wallpaper picker), boot-test-4*.jpg and 5 (the assistant, asked for dark mode),
# boot-test-6.jpg (an app installed from the store), 7 (one from the community shelf) and 8 (the Start menu after apt install).
# Uses KVM where there is one; without it (GitHub's ARM machines) everything is emulated and takes several minutes.
# It goes on as soon as the screen shows something new and holds still; W is the longest it waits for that.
set -e; cd "$(dirname "$0")/.."; S=$(mktemp -d); ARCH=$(dpkg --print-architecture); [ $ARCH = amd64 ] && SUF= || SUF=-$ARCH
if [ -w /dev/kvm ]; then A=(-accel kvm -cpu host); W=25; P=1; MEM=8192; else A=(-accel tcg,thread=multi -cpu max); W=300; P=5; [ $ARCH = arm64 ] && A=(-accel tcg,thread=multi -cpu max,pauth-impdef=on); fi
C=(-smp 4 -m ${MEM:-5120} -display none -monitor "unix:$S/m,server,nowait" -serial "file:$S/serial" -nic user,model=virtio-net-pci -drive if=none,id=cd,media=cdrom,readonly=on,file=paneos$SUF.iso)
if [ $ARCH = amd64 ]; then qemu-system-x86_64 -machine q35 "${A[@]}" "${C[@]}" -device ide-cd,drive=cd -device virtio-vga,xres=1280,yres=800 & Q=$!
else qemu-system-aarch64 -machine virt "${A[@]}" "${C[@]}" -bios /usr/share/qemu-efi-aarch64/QEMU_EFI.fd -device virtio-scsi-pci -device scsi-cd,drive=cd -device virtio-gpu-pci,xres=1280,yres=800 -device virtio-keyboard-pci & Q=$!; fi
trap 'kill $Q 2>/dev/null || true' EXIT
m(){ python3 - "$S/m" "$@" <<'P'
import socket, sys, time
s = socket.socket(socket.AF_UNIX); s.connect(sys.argv[1]); time.sleep(.2)
for c in sys.argv[2:]: s.sendall(c.encode() + b"\n"); time.sleep(.4)
P
}
shot(){ m "screendump $S/$1.ppm"; sleep 2; convert "$S/$1.ppm" -quality 80 "boot-test-$1$SUF.jpg"; }
grab(){ m "screendump $S/$1.ppm"; sleep 1; convert "$S/$1.ppm" -resize 320x "$S/$1.png" 2>/dev/null || true; }
differ(){ python3 - "$S/$1.png" "$S/$2.png" "$3" <<'P'
import sys
from PIL import Image, ImageChops
try: a, b = (Image.open(f).convert("L") for f in sys.argv[1:3])
except OSError: sys.exit(1)
h = ImageChops.difference(a, b).histogram() if a.size == b.size else [0] * 255 + [a.size[0] * a.size[1]]; sys.exit(sum(h[24:]) < a.size[0] * a.size[1] * float(sys.argv[3]))   # more than this share of the picture changed
P
}
mark(){ grab before; }
# settle MAX: until the screen is clearly different from the last mark, and has then held still for three looks
settle(){ local t=$SECONDS same=0; grab now; while [ $((SECONDS - t)) -lt $1 ] && [ $same -lt 3 ]; do mv "$S/now.png" "$S/last.png" 2>/dev/null || true; sleep $P; grab now; if differ before now .01 && ! differ last now .003; then same=$((same + 1)); else same=0; fi; done; echo "waited $((SECONDS - t)) of at most $1 s"; }
said(){ local t=$SECONDS; until grep -q "$1" "$S/serial" 2>/dev/null; do [ $((SECONDS - t)) -lt $2 ] || { echo "::warning::$1: no answer from the machine in $2 s"; return 0; }; sleep 1; done; echo "$1 after $((SECONDS - t)) s"; }   # the machine says over its serial port that a command is done
busy(){ [ "$(convert "boot-test-$1$SUF.jpg" -format '%k' info:)" -gt 500 ]; }   # a real picture, not a blank or text screen
show(){ [ -z "$GITHUB_ACTIONS" ] || { echo "::group::picture $1"; convert "boot-test-$1$SUF.jpg" -resize 800x -quality 55 jpg:- | base64 -w 200; echo "::endgroup::"; }; } # to see it in the log
find_app(){ mark; m "sendkey meta_l-spc"; settle $((W / 5)); for k in $1; do m "sendkey $k"; done; sleep $((W / 25 + 1)); mark; m "sendkey ret"; settle $2; }
close(){ mark; m "sendkey alt-f4"; settle $((W / 5)); }
sleep 15; for _ in $(seq 150); do shot 1; busy 1 && break; sleep 5; done; convert -size 320x200 xc:black "$S/before.png"; settle $((W + 10)); shot 1; show 1; busy 1 || { echo "the desktop didn't appear"; exit 1; }
find_app "b r a v e" $((W + 10)); shot 2; show 2; busy 2 || { echo "picture 2 looks blank"; exit 1; }
close; find_app "w a l l p a p e r" $((W / 2)); shot 3; show 3
close; mark; m "sendkey meta_l-c"; settle $((W / 2)); shot 4; show 4
mark; m "sendkey ret"; settle $((W / 2)); for k in t u r n spc o n spc d a r k spc m o d e; do m "sendkey $k"; done; sleep 2; m "sendkey ret"; sleep $((W / 6 + 15)); mark; settle $((W / 5 + 30)); shot 5; show 5   # the AI's answer
# with KVM, also install an app from the store and open it: this needs the sandbox to work on the booted system
if [ -n "$MEM" ]; then
  find_app "t e r m i n a l" 10
  t(){ python3 - "$S/m" "$1" <<'P'
import socket, sys, time
K = {" ": "spc", "-": "minus", "/": "slash", ".": "dot", ";": "semicolon", ",": "comma", "=": "equal", "'": "apostrophe", '"': "shift-apostrophe", "(": "shift-9", ")": "shift-0", "_": "shift-minus", "|": "shift-backslash", "\n": "ret"}
s = socket.socket(socket.AF_UNIX); s.connect(sys.argv[1]); time.sleep(.2)
for c in sys.argv[2] + "\n": s.sendall(("sendkey " + (K.get(c) or ("shift-" + c.lower() if c.isupper() else c)) + "\n").encode()); time.sleep(.12)
P
}
  t 'cd /usr/lib/paneos; python3 -c "import system; print(system.install_app('"'org.gnome.Calculator'"'))"; echo installed-1 | sudo tee /dev/ttyS0; clear; flatpak run org.gnome.Calculator'
  said installed-1 240; mark; settle 40; shot 6; show 6
  close; m "sendkey ctrl-c"; sleep 1; t 'clear; python3 -c "import workshop; workshop.install('"'focus-timer'"')"; echo installed-2 | sudo tee /dev/ttyS0; clear; paneos-app run focus-timer'; said installed-2 60; mark; settle 25; shot 7; show 7   # from the community shelf, in its own sandbox
  close; m "sendkey ctrl-c"; sleep 1; t 'clear; sudo apt-get update; sudo apt-get -y install 3dchess ffmpeg; echo installed-3 | sudo tee /dev/ttyS0; clear; paneos-start'; said installed-3 180; mark; settle 10; for k in f f m p e g; do m "sendkey $k"; done; sleep 3; shot 8; show 8   # apps added in a terminal are in the Start menu
fi
echo "boot: ok"

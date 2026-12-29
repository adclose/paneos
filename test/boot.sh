#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Boots the ISO in a virtual machine and takes pictures: boot-test-1*.jpg (desktop), boot-test-2*.jpg (Brave),
# boot-test-3*.jpg (the wallpaper picker), boot-test-4*.jpg and 5 (the assistant, asked for dark mode),
# boot-test-6.jpg (an app installed from the store), 7 (one from the community shelf) and 8 (the Start menu after apt install).
# Uses KVM where there is one; without it (GitHub's ARM machines) everything is emulated and takes several minutes.
set -e; cd "$(dirname "$0")/.."; S=$(mktemp -d); ARCH=$(dpkg --print-architecture); [ $ARCH = amd64 ] && SUF= || SUF=-$ARCH
if [ -w /dev/kvm ]; then A=(-accel kvm -cpu host); W=25; MEM=8192; else A=(-accel tcg,thread=multi -cpu max); W=300; [ $ARCH = arm64 ] && A=(-accel tcg,thread=multi -cpu max,pauth-impdef=on); fi
C=(-smp 4 -m ${MEM:-5120} -display none -monitor "unix:$S/m,server,nowait" -nic user,model=virtio-net-pci -drive if=none,id=cd,media=cdrom,readonly=on,file=paneos$SUF.iso)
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
busy(){ [ "$(convert "boot-test-$1$SUF.jpg" -format '%k' info:)" -gt 500 ]; }   # a real picture, not a blank or text screen
show(){ [ -z "$GITHUB_ACTIONS" ] || { echo "::group::picture $1"; convert "boot-test-$1$SUF.jpg" -resize 800x -quality 55 jpg:- | base64 -w 200; echo "::endgroup::"; }; } # to see it in the log
sleep 40; for i in $(seq 100); do shot 1; busy 1 && break; sleep 10; done; sleep $((W + 10)); shot 1; show 1; busy 1 || { echo "the desktop didn't appear"; exit 1; }
m "sendkey meta_l-spc"; sleep $((W / 10)); for k in b r a v e; do m "sendkey $k"; done; sleep $((W / 10)); m "sendkey ret"; sleep $W; shot 2; show 2; busy 2 || { echo "picture 2 looks blank"; exit 1; }
m "sendkey alt-f4"; sleep $((W / 5)); m "sendkey meta_l-spc"; sleep $((W / 10)); for k in w a l l p a p e r; do m "sendkey $k"; done; sleep $((W / 10)); m "sendkey ret"; sleep $((W / 2)); shot 3; show 3
m "sendkey alt-f4"; sleep $((W / 5)); m "sendkey meta_l-c"; sleep $((W / 2)); shot 4; show 4
m "sendkey ret"; sleep $((W / 2)); for k in t u r n spc o n spc d a r k spc m o d e; do m "sendkey $k"; done; sleep 2; m "sendkey ret"; sleep $((W / 2 + 60)); shot 5; show 5
# with KVM, also install an app from the store and open it: this needs the sandbox to work on the booted system
if [ -n "$MEM" ]; then
  m "sendkey meta_l-spc"; sleep 3; for k in t e r m i n a l; do m "sendkey $k"; done; sleep 3; m "sendkey ret"; sleep 8
  t(){ python3 - "$S/m" "$1" <<'P'
import socket, sys, time
K = {" ": "spc", "-": "minus", "/": "slash", ".": "dot", ";": "semicolon", ",": "comma", "=": "equal", "'": "apostrophe", '"': "shift-apostrophe", "(": "shift-9", ")": "shift-0", "_": "shift-minus", "\n": "ret"}
s = socket.socket(socket.AF_UNIX); s.connect(sys.argv[1]); time.sleep(.2)
for c in sys.argv[2] + "\n": s.sendall(("sendkey " + (K.get(c) or ("shift-" + c.lower() if c.isupper() else c)) + "\n").encode()); time.sleep(.15)
P
}
  t 'cd /usr/lib/paneos; python3 -c "import system; print(system.install_app('"'org.gnome.Calculator'"'))"; flatpak run org.gnome.Calculator'
  sleep 210; shot 6; show 6
  m "sendkey alt-f4"; sleep 4; m "sendkey ctrl-c"; sleep 1; t 'clear; python3 -c "import workshop; workshop.install('"'focus-timer'"')"; paneos-app run focus-timer'; sleep 25; shot 7; show 7   # from the community shelf, in its own sandbox
  m "sendkey alt-f4"; sleep 4; m "sendkey ctrl-c"; sleep 1; t 'clear; sudo apt-get update; sudo apt-get -y install 3dchess ffmpeg; clear; paneos-start'; sleep 100; for k in f f m p e g; do m "sendkey $k"; done; sleep 4; shot 8; show 8   # apps added in a terminal are in the Start menu
fi
echo "boot: ok"

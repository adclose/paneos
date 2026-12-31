#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Boots the ISO in a virtual machine and takes pictures: boot-test-1*.jpg (desktop), boot-test-2*.jpg (Brave),
# boot-test-3*.jpg (the wallpaper picker), boot-test-4*.jpg and 5 (the assistant, asked for dark mode),
# boot-test-6.jpg (an app installed from the store), 7 (one from the community shelf) and 8 (the Start menu after apt install).
# Uses KVM where there is one; without it (GitHub's ARM machines) everything is emulated and takes several minutes.
# watch.py, which the emulator hands to the machine, says which windows are open; W is the longest a window may take.
set -e; cd "$(dirname "$0")/.."; S=$(mktemp -d); ARCH=$(dpkg --print-architecture); [ $ARCH = amd64 ] && SUF= || SUF=-$ARCH
if [ -w /dev/kvm ]; then A=(-accel kvm -cpu host); W=60; D=3; MEM=8192; else A=(-accel tcg,thread=multi -cpu max); W=900; D=40; [ $ARCH = arm64 ] && A=(-accel tcg,thread=multi -cpu max,pauth-impdef=on); fi
C=(-smp 4 -m ${MEM:-5120} -display none -monitor "unix:$S/m,server,nowait" -serial "file:$S/serial" -nic user,model=virtio-net-pci -drive if=none,id=cd,media=cdrom,readonly=on,file=paneos$SUF.iso)
b(){ printf 'io.systemd.credential.binary:%s=%s' "$1" "$(base64 -w0)" > "$S/$2"; C+=(-smbios "type=11,path=$S/$2"); }
b boot-test.py c1 < test/watch.py
b systemd.extra-unit.boot-test.service c2 <<< $'[Service]\nImportCredential=boot-test.py\nExecStart=/usr/bin/python3 ${CREDENTIALS_DIRECTORY}/boot-test.py\nRestart=always\nRestartSec=2'
b systemd.unit-dropin.graphical.target c3 <<< $'[Unit]\nWants=boot-test.service'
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
# window REGEX MAX: until a window with that title is open and has had a moment to draw itself (D)
window(){ local t=$SECONDS; until grep -a '^windows: ' "$S/serial" 2>/dev/null | tail -1 | grep -qE -- "$1"; do [ $((SECONDS - t)) -lt $2 ] || { echo "no window called $1 in $2 s. $(grep -a '^windows: ' "$S/serial" | tail -1)"; return 1; }; sleep .5; done; echo "$1 after $((SECONDS - t)) s"; sleep $D; }
said(){ local t=$SECONDS; until grep -aq "^$1" "$S/serial" 2>/dev/null; do [ $((SECONDS - t)) -lt $2 ] || { echo "::warning::$1: no answer from the machine in $2 s"; return 0; }; sleep 1; done; echo "$1 after $((SECONDS - t)) s"; }   # the machine says over its serial port that a command is done
missed(){ echo "::warning::$1 did not open. The machine said: $(grep -av '^windows: \|^$\|^installed' "$S/serial" | tail -1 | tr -d '\r' | cut -c1-300)"; }   # these come over the internet, so a bad day there only warns
busy(){ [ "$(convert "boot-test-$1$SUF.jpg" -format '%k' info:)" -gt 500 ]; }   # a real picture, not a blank or text screen
show(){ [ -z "$GITHUB_ACTIONS" ] || { echo "::group::picture $1"; convert "boot-test-$1$SUF.jpg" -resize 800x -quality 55 jpg:- | base64 -w 200; echo "::endgroup::"; }; } # to see it in the log
launch(){ m "sendkey meta_l-spc"; window '\*Search' $W || true; for k in $1; do m "sendkey $k"; done; sleep $D; m "sendkey ret"; }
close(){ m "sendkey alt-f4"; sleep $D; }
window 'Desktop' $((W * 3)); shot 1; show 1; busy 1 || { echo "the desktop didn't appear"; exit 1; }
launch "b r a v e"; window Brave $W; sleep $D; shot 2; show 2; busy 2 || { echo "picture 2 looks blank"; exit 1; }
close; launch "w a l l p a p e r"; window '\*Wallpaper' $W; shot 3; show 3
close; launch "t a s k spc m a n"; window '\*Resources' $W; shot 9; show 9   # Task Manager
close; m "sendkey meta_l-c"; window '\*Assistant' $W; shot 4; show 4
m "sendkey ret"; sleep $D; for k in t u r n spc o f f spc d a r k spc m o d e; do m "sendkey $k"; done; sleep 2; m "sendkey ret"; sleep $((W / 12 + 25)); shot 5; show 5   # the AI's answer
# with KVM, also install an app from the store and open it: this needs the sandbox to work on the booted system
if [ -n "$MEM" ]; then
  launch "t e r m i n a l"; window '\*Terminal' $W
  t(){ python3 - "$S/m" "$1" <<'P'
import socket, sys, time
K = {" ": "spc", "-": "minus", "/": "slash", ".": "dot", ";": "semicolon", ",": "comma", "=": "equal", "'": "apostrophe", '"': "shift-apostrophe", "(": "shift-9", ")": "shift-0", "_": "shift-minus", "|": "shift-backslash", ">": "shift-dot", "&": "shift-7", "\n": "ret"}
s = socket.socket(socket.AF_UNIX); s.connect(sys.argv[1]); time.sleep(.2)
for c in sys.argv[2] + "\n": s.sendall(("sendkey " + (K.get(c) or ("shift-" + c.lower() if c.isupper() else c)) + "\n").encode()); time.sleep(.12)
P
}
  t 'cd /usr/lib/paneos; python3 -c "import system; print(system.install_app('"'org.gnome.Calculator'"'))" 2>&1 | tail -1 | sudo tee /dev/ttyS0; echo installed-1 | sudo tee /dev/ttyS0; clear; flatpak run org.gnome.Calculator'
  said installed-1 240; window Calculator 60 && open=1 || { open=; missed "the store app"; }; shot 6; show 6
  [ -z "$open" ] || close; m "sendkey ctrl-c"; sleep 1; t 'clear; python3 -c "import workshop; workshop.install('"'focus-timer'"')" 2>&1 | tail -1 | sudo tee /dev/ttyS0; echo installed-2 | sudo tee /dev/ttyS0; clear; paneos-app run focus-timer'; said installed-2 60; window 'Focus Timer' 60 && open=1 || { open=; missed "the shelf app"; }; shot 7; show 7   # from the community shelf, in its own sandbox
  [ -z "$open" ] || close; m "sendkey ctrl-c"; sleep 1; t 'clear; sudo apt-get update; sudo apt-get -y install 3dchess ffmpeg; echo installed-3 | sudo tee /dev/ttyS0; clear; paneos-start'; said installed-3 180; sleep $D; for k in f f m p e g; do m "sendkey $k"; done; sleep 3; shot 8; show 8   # apps added in a terminal are in the Start menu
  m "sendkey esc"; sleep 1; t 'clear; loupe /usr/share/backgrounds/xfce/xfce-blue.jpg & gnome-calculator & sleep 1; clear'; window 'xfce-blue' 30; window Calculator 30; shot 10; show 10   # Photos and Calculator
  close; close; t 'clear; gnome-disks & sleep 1; clear'; window '\*Disks' 30; shot 11; show 11   # Disks
  close; t 'clear; (sudo ufw status | head -1; systemctl is-active ufw) | sudo tee /dev/ttyS0; clear; paneos-graphics & sleep 1; clear'; said 'Status: active' 30; window '\*Graphics Drivers' 60; sleep 12; shot 12; show 12   # looks for the card and its driver
  close; t 'clear; paneos-welcome & sleep 1; clear'; window '\*Starter Apps' 60; shot 13; show 13
  close; t 'clear; libreoffice --writer & sleep 1; clear'; window 'LibreOffice Writer' 90; sleep 5; shot 14; show 14
  close; t 'clear; artcraft-launcher & sleep 1; clear'; window 'ArtCraft' 90; sleep 12; shot 15; show 15
fi
echo "boot: ok"

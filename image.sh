#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Stage 2: apply the PaneOS look, add rustyfiles, and pack a bootable BIOS+UEFI ISO (run as root)
set -e; cd "$(dirname "$0")"; umask 022
ARCH=$(dpkg --print-architecture)   # amd64 or arm64, as in base.sh
[ $ARCH = amd64 ] && SUF= || SUF=-$ARCH
OPENCODE=1.19.6; ARTCRAFT=0.21.3
case $ARCH in
amd64) AC=x86_64 ARTCRAFT_SHA256=0e8d4488a9df8242c9528103a9496c18aadc9665c26b86cf7d66a4edc66694a5
  OC=opencode-linux-x64-baseline OPENCODE_SHA512=e75e22d5c8fc64672040a5e0dc4a807b6615579203ec42b7bba2ee22ab123e1a559d60f05a38897a363384e5876d1318a5f6d56ede831da6ecf4151bc079fbce;;
arm64) AC=aarch64 ARTCRAFT_SHA256=1af038a5bbd2be38f8fae27af67363bccec6a75c3449b748639e614e844b954a
  OC=opencode-linux-arm64 OPENCODE_SHA512=5a79597ba060c4a31e6ae9e25ab7e228d4aadad933e051b001db0131e37958fc2cc54455bba426d9e42ebf54af98960612634ac7255f5f79b5c28aef70ff9cf5;;
esac
R=$PWD/work/root; DEB=${DEB:-$(ls debs/rustyfiles_*_$ARCH.deb | tail -1)}
if [ -z "$FAST" ]; then
rm -rf work; mkdir -p work/iso/live work/iso/boot/grub; cp -a rootfs "$R"
cp dpkg-excludes "$R/etc/dpkg/dpkg.cfg.d/90paneos"; rm -f "$R"/etc/dpkg/dpkg.cfg.d/99mmdebstrap
cp sources-$ARCH.list "$R/etc/apt/sources.list"
cp -a themes/. "$R/usr/share/themes/"; cp -a icons/. "$R/usr/share/icons/"
fi
cp -rP --no-preserve=ownership overlay/. "$R/"; chmod 755 "$R"/usr/bin/paneos-* "$R"/usr/local/bin/* "$R"/usr/lib/paneos/{admin,refresh,mcp,menu,tool,shell/bash,shell/build/bash}; rm -rf "$R/usr/lib/paneos/__pycache__"
mkdir -p "$R/usr/share/doc/paneos"; cp -r LICENSE THIRD-PARTY.md licenses "$R/usr/share/doc/paneos/"
# rustyfiles package
cp "$DEB" "$R/tmp/rf.deb"; chroot "$R" dpkg -i /tmp/rf.deb; rm "$R/tmp/rf.deb"
# the blue RustyFiles icon in the icon themes comes before the package's own
# the firewall is on: nothing comes in that wasn't asked for, except finding printers
sed -i 's/^ENABLED=.*/ENABLED=yes/' "$R/etc/ufw/ufw.conf"; grep -q '^ENABLED=yes' "$R/etc/ufw/ufw.conf"
# Discord, Steam and DaVinci Resolve are only made for Intel and AMD computers
[ $ARCH = amd64 ] || rm -f "$R"/usr/local/share/applications/{com.discordapp.Discord,com.valvesoftware.Steam,com.blackmagicdesign.resolve}.desktop
# Task Manager is GNOME's Resources with PaneOS's own icon, also where the icon theme has another one
for f in "$R"/usr/share/icons/.Fluent*/scalable/apps/net.nokyan.Resources.svg; do [ -e "$f" ] || [ -L "$f" ] || continue; rm -f "$f"; cp "$R/usr/share/icons/hicolor/scalable/apps/paneos-monitor.svg" "$f"; done
# Photos keeps the picture it had, and Bluetooth is blue like the rest
for d in "$R"/usr/share/icons/.Fluent*/scalable/apps; do [ -e "$d/org.xfce.ristretto.svg" ] || continue; ln -sf org.xfce.ristretto.svg "$d/org.gnome.Loupe.svg"; rm -f "$d/blueman.svg"; cp "$R/usr/share/icons/hicolor/scalable/apps/paneos-bluetooth.svg" "$d/blueman.svg"; done
chroot "$R" glib-compile-schemas /usr/share/glib-2.0/schemas
for t in Fluent Fluent-light Fluent-dark hicolor; do chroot "$R" gtk-update-icon-cache -qf /usr/share/icons/$t; done
# photo wallpapers from Wikimedia Commons (NO_PHOTOS=1 leaves them out)
if [ -z "$NO_PHOTOS" ]; then
  /usr/bin/python3 photos/fetch.py; B=$R/usr/share/backgrounds/paneos/photos; mkdir -p "$B" "$R/usr/share/paneos/photos/thumbs"
  while IFS=$'\t' read -r id n _; do case $id in \#*|'') ;; *) install -m644 "photos/out/$n.jpg" "$B/"; install -m644 "photos/out/thumbs/$n.jpg" "$R/usr/share/paneos/photos/thumbs/";; esac; done < <(cat photos/photos.tsv photos/classics.tsv)
  install -m644 photos/out/credits.json "$R/usr/share/paneos/photos/"; install -m644 photos/out/CREDITS.md "$R/usr/share/doc/paneos/PHOTOS.md"
fi
# lets the moving wallpaper show through the desktop
mkdir -p "$R/usr/lib/paneos"; gcc -shared -fPIC -O2 -o "$R/usr/lib/paneos/desktop-shim.so" src/desktop-shim.c -ldl
# opencode (MIT): on PCs the build that also runs on older processors, checked against the published hash
if [ -z "$NO_APPS" ] && [ ! -x "$R/usr/local/bin/opencode" ]; then
  curl -fsSL -o work/opencode.tgz "https://registry.npmjs.org/$OC/-/$OC-$OPENCODE.tgz"
  echo "$OPENCODE_SHA512  work/opencode.tgz" | sha512sum -c --quiet
  tar xzf work/opencode.tgz -C work package/bin/opencode; install -m755 work/package/bin/opencode "$R/usr/local/bin/opencode"; rm -rf work/package work/opencode.tgz
fi
# ArtCraft Launcher (MIT or Apache-2.0): the maker's package, whose signature was checked when this hash was noted. It updates itself.
if [ -z "$NO_APPS" ] && [ ! -x "$R/usr/bin/artcraft-launcher" ]; then
  curl -fsSL --retry 3 -o "$R/tmp/ac.deb" "https://github.com/storytold/craft-launcher/releases/download/v$ARTCRAFT/artcraft-launcher-$ARTCRAFT-linux-$AC.deb"
  echo "$ARTCRAFT_SHA256  $R/tmp/ac.deb" | sha256sum -c --quiet
  chroot "$R" dpkg -i /tmp/ac.deb; D=$R/usr/share/doc/paneos/licenses/artcraft-launcher; mkdir -p "$D" work/ac; dpkg-deb -x "$R/tmp/ac.deb" work/ac
  cp work/ac/usr/share/doc/artcraft-launcher/{LICENSE-MIT,LICENSE-APACHE,NOTICE,ATTRIBUTION.md} "$D/"; rm -rf work/ac "$R/tmp/ac.deb"
fi
# where the assistant's Apps page gets apps from; the file holds Flathub's address and signing key
if [ -z "$NO_APPS" ] && [ ! -s "$R/usr/share/paneos/flathub.flatpakrepo" ]; then
  mkdir -p "$R/usr/share/paneos"; curl -fsSL -o "$R/usr/share/paneos/flathub.flatpakrepo" https://dl.flathub.org/repo/flathub.flatpakrepo
  grep -q '^Url=https://dl.flathub.org/repo/$' "$R/usr/share/paneos/flathub.flatpakrepo"; grep -q '^GPGKey=.\{100\}' "$R/usr/share/paneos/flathub.flatpakrepo"
fi
# Brave, from Brave's own signed package source, which also delivers its updates
if [ -z "$NO_APPS$NO_BRAVE" ] && [ ! -x "$R/usr/bin/brave-browser" ]; then
  B=https://brave-browser-apt-release.s3.brave.com
  curl -fsSL -o "$R/usr/share/keyrings/brave-browser-archive-keyring.gpg" $B/brave-browser-archive-keyring.gpg
  curl -fsSL -o "$R/etc/apt/sources.list.d/brave-browser-release.sources" $B/brave-browser.sources
  mv "$R/etc/resolv.conf" work/resolv.conf; cp -L /etc/resolv.conf "$R/etc/resolv.conf"; mount -t proc proc "$R/proc"
  trap 'umount "$R/proc" 2>/dev/null || true' EXIT
  chroot "$R" apt-get update; DEBIAN_FRONTEND=noninteractive chroot "$R" apt-get install -y --no-install-recommends brave-browser
  umount "$R/proc"; rm -f "$R/etc/resolv.conf"; mv work/resolv.conf "$R/etc/resolv.conf"; rm -f "$R"/var/cache/apt/archives/*.deb
fi
# hide entries a Windows user would never look for
for f in xfce4-file-manager xfce4-mail-reader xfce4-web-browser xfce4-terminal-emulator python3.14 org.gnome.Zenity panel-desktop-handler panel-preferences xfce4-notifyd-config xfce4-accessibility-settings xfce4-color-settings xfce-wmtweaks-settings xfce-workspaces-settings xfce4-settings-editor xfce4-session-logout blueman-adapters libreoffice-startcenter libreoffice-draw libreoffice-math libreoffice-xsltfilter org.remmina.Remmina-file remmina-gnome xfce4-terminal-settings xfce4-clipman xfce4-clipman-settings org.xfce.xfdashboard-settings org.xfce.xfdashboard redshift redshift-gtk xfce-backdrop-settings xfce-session-settings xfce4-mime-settings xfce4-power-manager-settings xfce-ui-settings xfce-wm-settings; do
  D="$R/usr/share/applications/$f.desktop"; [ -f "$D" ] && { grep -q ^NoDisplay= "$D" && sed -i 's/^NoDisplay=.*/NoDisplay=true/' "$D" || sed -i '0,/^\[Desktop Entry\]/s//&\nNoDisplay=true/' "$D"; }; done
nm(){ [ -f "$R/usr/share/applications/$1.desktop" ] && sed -i "/^Name\[/d;/^GenericName/d;0,/^Name=.*/s//Name=$2/" "$R/usr/share/applications/$1.desktop" || true; }
nm xfce4-terminal Terminal; nm org.gnome.TextEditor Notepad; nm org.gnome.Calculator Calculator; nm org.gnome.DiskUtility Disks; nm org.gnome.baobab "Disk Usage"; nm org.gnome.FileRoller "Zip Files"; nm simple-scan Scanner; nm org.gnome.clocks Clock; nm timeshift-gtk "System Restore"; nm gufw Firewall; nm org.remmina.Remmina "Remote Desktop"; nm libreoffice-writer Writer; nm libreoffice-calc Calc; nm libreoffice-impress Impress; nm net.nokyan.Resources "Task Manager"; nm org.gnome.Loupe Photos; nm xfce4-screenshooter "Snipping Tool"; nm xfce-settings-manager Settings; nm xfce-display-settings Display; nm org.pulseaudio.pavucontrol Sound; nm nm-connection-editor "Network Connections"
nm org.gnome.DejaDup Backup; nm mpv "Media Player"; nm system-config-printer Printers; nm brave-browser Brave; nm xfce4-appfinder "Search Apps"; nm xfce4-run Run
# identity
cat > "$R/etc/os-release" <<X
NAME="PaneOS"
PRETTY_NAME="PaneOS 1.8 (based on Ubuntu 26.04 LTS)"
VERSION_ID="26.04"
PANEOS_VERSION=1.8
VERSION_CODENAME=resolute
UBUNTU_CODENAME=resolute
ID=paneos
ID_LIKE="ubuntu debian"
X
ln -sf /usr/share/zoneinfo/${TZONE:-America/Denver} "$R/etc/localtime"; echo ${TZONE:-America/Denver} > "$R/etc/timezone"
echo paneos > "$R/etc/hostname"; printf '127.0.0.1 localhost\n127.0.1.1 paneos\n' > "$R/etc/hosts"
sed -i 's/^# *en_US.UTF-8/en_US.UTF-8/' "$R/etc/locale.gen"; chroot "$R" locale-gen >/dev/null; echo LANG=en_US.UTF-8 > "$R/etc/default/locale"
echo 'GRUB_DISTRIBUTOR=PaneOS
GRUB_TIMEOUT=2
GRUB_CMDLINE_LINUX_DEFAULT="quiet loglevel=3"' > "$R/etc/default/grub"
printf 'network:\n  version: 2\n  renderer: NetworkManager\n' > "$R/tmp/np"; [ -d "$R/etc/netplan" ] && install -m600 "$R/tmp/np" "$R/etc/netplan/01-nm.yaml"; rm -f "$R/tmp/np"
printf '[keyfile]\nunmanaged-devices=none\n' > "$R/etc/NetworkManager/conf.d/10-paneos.conf"
# live user
chroot "$R" id user >/dev/null 2>&1 || chroot "$R" useradd -m -s /bin/bash -c User -G sudo,audio,video,plugdev,netdev user
chroot "$R" passwd -d user >/dev/null
# the live user has no password, so its password store is a plain one (installed users get one locked with their own password)
K="$R/home/user/.local/share/keyrings"; mkdir -p "$K"; printf '[keyring]\ndisplay-name=Default\nctime=0\nmtime=0\nlock-on-idle=false\nlock-after=false\n' > "$K/Default.keyring"; printf Default > "$K/default"
chmod 700 "$K"; chmod 600 "$K"/*; chroot "$R" chown -R user:user /home/user/.local
echo 'user ALL=(ALL) NOPASSWD:ALL' > "$R/etc/sudoers.d/live"; chmod 440 "$R/etc/sudoers.d/live"
chroot "$R" systemctl -q enable lightdm NetworkManager systemd-resolved systemd-timesyncd cups avahi-daemon unattended-upgrades || true
chroot "$R" systemctl -q --global enable paneos-app-updates.timer
chroot "$R" systemctl -q set-default graphical.target
ln -sf /lib/systemd/system/lightdm.service "$R/etc/systemd/system/display-manager.service"
chroot "$R" fc-cache -f; chroot "$R" update-desktop-database -q || true
if [ -z "$FAST" ]; then chroot "$R" update-initramfs -u -k all; fi
chroot "$R" dpkg-query -W -f "\${binary:Package}\t\${Version}\t\${source:Package}\t\${source:Version}\n" > packages-manifest$SUF.txt
# what PaneOS came with, so that apps added later can be told apart
mkdir -p "$R/usr/share/paneos"; chroot "$R" dpkg-query -W -f "\${Package}\n" | sort -u > "$R/usr/share/paneos/base-packages"
rm -rf "$R"/var/lib/swcatalog/* "$R"/var/cache/swcatalog/* "$R"/var/lib/apt/lists/* "$R"/var/cache/apt/*.bin "$R"/var/log/*.log "$R"/tmp/*; : > "$R/etc/machine-id"
cp -L "$R/boot/vmlinuz" work/iso/live/vmlinuz; cp -L "$R/boot/initrd.img" work/iso/live/initrd.img
cat > work/iso/boot/grub/grub.cfg <<'X'
set timeout=3
set default=0
insmod all_video
insmod gzio
menuentry "PaneOS" { linux /live/vmlinuz boot=live quiet loglevel=3 noeject $extra; initrd /live/initrd.img }
menuentry "PaneOS (safe graphics)" { linux /live/vmlinuz boot=live nomodeset noeject; initrd /live/initrd.img }
menuentry "PaneOS (load to RAM, then remove the USB stick)" { linux /live/vmlinuz boot=live toram quiet; initrd /live/initrd.img }
X
rm -f work/iso/live/filesystem.squashfs
mksquashfs "$R" work/iso/live/filesystem.squashfs -comp ${COMP:-xz} -b 1M -noappend -quiet -no-progress -wildcards -e 'proc/*' 'sys/*' 'dev/*' 'run/*'
grub-mkrescue -o "${OUT:-paneos$SUF.iso}" work/iso -- -volid PANEOS 2>&1 | tail -1
ls -lh "${OUT:-paneos$SUF.iso}"

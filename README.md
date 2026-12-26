# PaneOS

A bare-bones Linux that looks like Windows 11, borrows the best of macOS, and uses [RustyFiles](https://github.com/gelenmedya/rustyfiles) as its file explorer. Runs from a USB stick or installs to disk.

![PaneOS desktop with the Start menu open](screenshot.png)

**[Download the latest release](https://github.com/adclose/paneos/releases/latest)** (about 1 GB, 64-bit PCs)

Built on Ubuntu 26.04 LTS and XFCE, with no snaps and no web browser. To add a browser: `sudo apt update && sudo apt install epiphany-browser`.

## Try it
- **Virtual machine:** 64-bit Linux guest, 2 CPUs, 4 GB RAM, attach `paneos.iso`.
- **USB stick:** write `paneos.iso` with Rufus (choose DD mode) or balenaEtcher. This erases the stick. Turn Secure Boot off, then boot from it.
- **Install:** Start > Install PaneOS. **This erases the whole disk you choose.** There is no dual boot.

## What's in it
| Windows-style | |
|---|---|
| Start menu, centered taskbar | Win, or click |
| File explorer, Run, Settings, Task Manager | Win+E, Win+R, Win+I, Ctrl+Shift+Esc |
| Snap, show desktop, lock, snip | Win+arrows, Win+D, Win+L, Win+Shift+S |

| Mac-inspired | |
|---|---|
| Search (Spotlight) | Win+Space: apps, files, sums, unit conversions, actions |
| Quick preview (Quick Look) | Space on a file in RustyFiles |
| Window overview (Mission Control) | Win+Tab, or the top-left corner |
| Desktops (Spaces) | Ctrl+Win+Left/Right to switch, Ctrl+Win+D to add, Ctrl+Win+F4 to remove |
| Hot corners | top-left: overview, bottom-right: desktop. Change in `/etc/xdg/paneos/corners.conf` |
| Clipboard history | Win+V |
| Backup (Time Machine) | Start > Backup; choose a drive and schedule first |
| Nearby sharing (AirDrop) | Ferry in RustyFiles: experimental, off by default, only between computers running RustyFiles |
| Night light, do not disturb | Win+Space, then "night" or "disturb" |

![Window overview](overview.png)
![Search box](search.png)

## Known limits
- Tested in an emulator only, not yet on real hardware. Reports are welcome.
- Secure Boot must be off.
- NVIDIA firmware is left out to save space, so newer cards may get basic graphics only.
- RustyFiles for Linux is a beta. On some Intel graphics its text can show as white squares ([upstream issue](https://github.com/gelenmedya/rustyfiles/issues/4156)).
- RustyFiles windows don't go narrower than 720 pixels, so they won't snap to half of a small screen.

## Build it
On Ubuntu 24.04 or later:

    sudo apt install mmdebstrap xorriso squashfs-tools mtools dosfstools grub-pc-bin grub-efi-amd64-bin grub-common
    sudo ./base.sh      # downloads the base system
    sudo ./image.sh     # builds paneos.iso

`sudo TZONE=Europe/London ./image.sh` changes the time zone (default America/Denver).

| To change | Edit |
|---|---|
| Installed packages | `packages.txt` |
| Start menu, search, corners, installer | `overlay/usr/bin/` |
| Taskbar style | `overlay/etc/skel/.config/gtk-3.0/gtk.css` |
| RustyFiles defaults | `overlay/etc/skel/.config/rustyfiles/settings.toml` |

## License
PaneOS's own code is [GPL-3.0-or-later](LICENSE). Bundled parts keep their own licenses: see [THIRD-PARTY.md](THIRD-PARTY.md). Not affiliated with Microsoft, Apple or Canonical.

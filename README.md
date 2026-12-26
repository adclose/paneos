# PaneOS

A bare-bones Linux that looks like Windows 11, borrows the best of macOS, and uses [RustyFiles](https://github.com/gelenmedya/rustyfiles) as its file explorer. Runs from a USB stick or installs to disk.

![PaneOS desktop with the Start menu open](screenshot.png)

**[Download the latest release](https://github.com/adclose/paneos/releases/latest)** 

| File | For |
|---|---|
| `paneos.iso` | PCs with an Intel or AMD processor |
| `paneos-arm64.iso` | ARM: virtual machines on Apple silicon Macs (UTM, Parallels, VMware Fusion) and ARM computers that start from a standard UEFI USB stick. Not for Raspberry Pi or Snapdragon laptops, which need their own start-up files |


Built on Ubuntu 26.04 LTS and XFCE, with no snaps. Comes with the Brave browser and two AI coding tools for the terminal: `opencode` and `claude`.

## Try it
- **Virtual machine:** 64-bit Linux guest, 2 CPUs, 4 GB RAM, attach the ISO. On an Apple silicon Mac use the ARM one, and choose "virtualize", not "emulate".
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

## Wallpapers
Pick one in Start > Wallpaper, or use your own video or picture.

**Moving:** five original scenes that drift slowly and loop without a seam: Above the clouds, Golden dunes, Ocean sunset, Aurora lake and Silk. They pause when a window covers the screen, and on battery unless you say otherwise.

![Moving wallpapers](wallpapers.jpg)

They are computed, not filmed: `wallpapers/scenes.c` draws them and `wallpapers/render.sh` makes the videos (`SIZE=3840x2160 ./render.sh` for 4K). The "Render wallpapers" workflow does it on GitHub.

**Photos:** 41 landscapes and 30 cities from every continent, by Wikimedia Commons photographers under free licenses. The picker shows who took each one. To add or change photos, edit `photos/photos.tsv`; `photos/fetch.py` downloads and crops them during the build.

## Coding tools
- **`opencode`** is ready to use.
- **`claude`** (Claude Code) can't be redistributed, so the first run asks and then installs it from Anthropic. It needs a paid Claude plan or a Console account.

## Known limits
- Tested in an emulator only, not yet on real hardware. Reports are welcome.
- Secure Boot must be off.
- Without a graphics card, as in most virtual machines, the moving wallpaper uses some processor time. Choose a still picture if it feels slow.
- NVIDIA firmware is left out to save space, so newer cards may get basic graphics only.
- RustyFiles for Linux is a beta. On some Intel graphics its text can show as white squares ([upstream issue](https://github.com/gelenmedya/rustyfiles/issues/4156)).
- RustyFiles windows don't go narrower than 720 pixels, so they won't snap to half of a small screen.

## Build it
On Ubuntu 24.04 or later:

    sudo apt install mmdebstrap xorriso squashfs-tools mtools dosfstools grub-pc-bin grub-efi-amd64-bin grub-common gcc curl python3-pil
    sudo ./base.sh      # downloads the base system
    sudo ./image.sh     # builds paneos.iso

On an ARM machine the same steps make `paneos-arm64.iso`: install `grub-efi-arm64-bin` instead of the two `grub-...` packages for PCs, and run `./rustyfiles.sh` first to build RustyFiles (needs Rust).

Options go before `./image.sh`: `TZONE=Europe/London` changes the time zone (default America/Denver), `NO_BRAVE=1` leaves out Brave, `NO_PHOTOS=1` leaves out the photo wallpapers, `NO_APPS=1` leaves out Brave and opencode.

| To change | Edit |
|---|---|
| Installed packages | `packages.txt`, and `packages-amd64.txt` or `packages-arm64.txt` for one kind of processor |
| Start menu, search, corners, installer | `overlay/usr/bin/` |
| Taskbar style | `overlay/etc/skel/.config/gtk-3.0/gtk.css` |
| RustyFiles defaults | `overlay/etc/skel/.config/rustyfiles/settings.toml` |

## License
PaneOS's own code is Copyright (C) 2026 Close Group LLC, [GPL-3.0-or-later](LICENSE). Bundled parts keep their own licenses: see [THIRD-PARTY.md](THIRD-PARTY.md). Not affiliated with Microsoft, Apple, Canonical, Brave or Anthropic.

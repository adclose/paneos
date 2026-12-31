# PaneOS

A bare-bones Linux that looks like Windows 11, borrows the best of macOS, and uses [RustyFiles](https://github.com/gelenmedya/rustyfiles) as its file explorer. Runs from a USB stick or installs to disk.

![PaneOS desktop with the Start menu open](screenshot.png)

**[Download the latest release](https://github.com/adclose/paneos/releases/latest)** 

| File | For |
|---|---|
| `paneos.iso` | PCs with an Intel or AMD processor |
| `paneos-arm64.iso` | ARM: virtual machines on Apple silicon Macs (UTM, Parallels, VMware Fusion) and ARM computers that start from a standard UEFI USB stick. Not for Raspberry Pi or Snapdragon laptops, which need their own start-up files |


Built on Ubuntu 26.04 LTS and XFCE, with no snaps. An **Assistant** finds apps, changes settings, updates and troubleshoots the computer in plain words. LibreOffice, photos, camera, scanner and backup are built in, and ArtCraft Launcher installs open source creative apps. **Graphics Drivers** installs the right driver for your video card, and **Starter Apps** gets Discord, Steam, Spotify, VS Code, DaVinci Resolve and more in a few clicks. Also comes with the Brave browser and two AI coding tools for the terminal: `opencode` and `claude`.

## Try it
- **Virtual machine:** 64-bit Linux guest, 2 CPUs, 4 GB RAM, attach the ISO. On an Apple silicon Mac use the ARM one, and choose "virtualize", not "emulate".
- **USB stick:** write `paneos.iso` with Rufus (choose DD mode) or balenaEtcher. This erases the stick. Turn Secure Boot off, then boot from it.
- **Install:** Start > Install PaneOS. **This erases the whole disk you choose.** There is no dual boot.

## Assistant
Win+C, or type a request in the Win+Space box: "find me a photo editor", "make the text bigger", "why is my computer slow?"

![The Assistant installing an app](assistant.png)

- **You approve every change.** Looking things up is automatic. Installing, changing a setting, running a command or reading a file waits for you to click Allow, on a card PaneOS writes from the real request, not from the AI's words. Settings can be undone with one click.
- **Apps** come from [Flathub](https://flathub.org), from Ubuntu's own archives (the open source parts, installed with `apt`) and from other PaneOS users. An app in both big stores is one card with a choice. Anything you `apt install` in a terminal also gets a Start menu entry and an icon, command-line tools included. Closed source Flathub apps are labeled. **Updates** covers the system and apps; security fixes install by themselves each day. The Apps, Updates and Settings pages also work without AI.
- **[opencode](https://opencode.ai) is the engine.** It starts with a free model that needs no account. Switch to your own Claude, OpenAI, Gemini or OpenRouter key, or to a model running on your computer with Ollama.
- **Privacy:** with an online model, what you type and what the assistant looks up is sent to that AI service, and some free models may keep or learn from it. Nothing is sent before you click Get started. Passwords are asked for in separate windows and never reach the AI.

AI makes mistakes. Read the card before you click Allow, above all for commands.

## Create: make PaneOS do something new
Say what you wish the computer could do. The Assistant suggests, in this order: an app that **already exists**, an app **of your own** that the AI builds while you watch, or, if it would really help many people, a **change to PaneOS** itself.

- **Try it at once.** Apps and changes run in a sandbox, so nothing on your computer is touched.
- **Share it.** One button checks it, signs you in to GitHub and opens a pull request. Accepted apps appear in everyone's Apps page.
- **Improve what others made.** Every shared app has an Improve button, and Create itself is part of what can be improved.
- **Open and scanned.** Shared apps must have open code and open dependencies, and are scanned for threats, on your computer and again on GitHub. PaneOS holds itself to the same checks. See the [rules](apps/README.md) and [how to contribute](CONTRIBUTING.md).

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
| Dark mode | On from the start. For light: Assistant > Settings, or ask for it |

![Window overview](overview.png)
![Search box](search.png)

## Wallpapers
Pick one in Start > Wallpaper, or use your own video or picture.

**Nerdy:** 36 pictures of space, starships, math, physics, chemistry, biology, geology, geophysics, code and anime, with old patents, maps and NASA photos. The default is a black hole, traced ray by ray.

![Nerdy wallpapers](nerdy.jpg)

**Moving:** eight original scenes that drift slowly and loop without a seam: Above the clouds, Golden dunes, Ocean sunset, Aurora lake, Silk, Black hole, Solar system and Code rain. They pause when a window covers the screen, and on battery unless you say otherwise.

![Moving wallpapers](wallpapers.jpg)

They are computed, not filmed: `wallpapers/nerdy.py` draws the Nerdy pictures and `wallpapers/moving.py` their moving versions; `wallpapers/scenes.c` draws the landscapes and `wallpapers/render.sh` makes the videos (`SIZE=3840x2160 ./render.sh` for 4K). The "Render wallpapers" workflow does it on GitHub.

**Photos:** 41 landscapes and 30 cities from every continent, by Wikimedia Commons photographers under free licenses. The picker shows who took each one. To add or change photos, edit `photos/photos.tsv`; `photos/fetch.py` downloads and crops them during the build. The patents, maps and NASA photos are in `photos/classics.tsv`.

## Coding tools
- **`opencode`** is ready to use.
- **`claude`** (Claude Code) can't be redistributed, so the first run asks and then installs it from Anthropic. It needs a paid Claude plan or a Console account.

## Known limits
- Tested in an emulator only, not yet on real hardware. Reports are welcome.
- Secure Boot must be off.
- PaneOS itself doesn't update in place yet: the Updates page tells you when a new version is out.
- The free AI models are run by others and can be slow, limited or withdrawn.
- Without a graphics card, as in most virtual machines, a moving wallpaper uses some processor time. The default is a still picture.
- NVIDIA firmware is left out to save space, so newer cards may get basic graphics only.
- RustyFiles for Linux is a beta. On some Intel graphics its text can show as white squares ([upstream issue](https://github.com/gelenmedya/rustyfiles/issues/4156)).
- RustyFiles windows don't go narrower than 720 pixels, so they won't snap to half of a small screen.

## Build it
On Ubuntu 24.04 or later:

    sudo apt install mmdebstrap xorriso squashfs-tools mtools dosfstools grub-pc-bin grub-efi-amd64-bin grub-common gcc curl python3-pil
    sudo ./base.sh      # downloads the base system
    sudo ./image.sh     # builds paneos.iso

On an ARM machine the same steps make `paneos-arm64.iso`: install `grub-efi-arm64-bin` instead of the two `grub-...` packages for PCs, and run `./rustyfiles.sh` first to build RustyFiles (needs Rust).

Options go before `./image.sh`: `TZONE=Europe/London` changes the time zone (default America/Denver), `NO_BRAVE=1` leaves out Brave, `NO_PHOTOS=1` leaves out the photo wallpapers, `NO_APPS=1` leaves out Brave, opencode, ArtCraft Launcher and the app store, so the Assistant has only its Settings and Updates pages.

After a first build, `sudo test/quick.sh` tests changes to `overlay/` in about two minutes, without making a new ISO.

| To change | Edit |
|---|---|
| Installed packages | `packages.txt`, and `packages-amd64.txt` or `packages-arm64.txt` for one kind of processor |
| Start menu, search, corners, installer | `overlay/usr/bin/` |
| Starter Apps, Graphics Drivers, apps fetched when first opened | `overlay/usr/lib/paneos/{picks,gpu,ui}.py`, `overlay/usr/bin/paneos-{welcome,graphics,get,resolve,code}` |
| Apps from Ubuntu; Start menu entries and icons | `overlay/usr/lib/paneos/aptstore.py`, `menu` |
| Building, checking and sharing apps | `overlay/usr/lib/paneos/workshop.py`, `storecheck.py` |
| What the Assistant can do, and its instructions | `overlay/usr/lib/paneos/system.py`, `overlay/etc/paneos/assistant/` |
| Taskbar style | `overlay/etc/skel/.config/gtk-3.0/gtk.css` |
| RustyFiles defaults | `overlay/etc/skel/.config/rustyfiles/settings.toml` |

## License
PaneOS's own code is Copyright (C) 2026 Close Group LLC, [GPL-3.0-or-later](LICENSE). Bundled parts keep their own licenses: see [THIRD-PARTY.md](THIRD-PARTY.md). Not affiliated with Microsoft, Apple, Canonical, Brave or Anthropic.

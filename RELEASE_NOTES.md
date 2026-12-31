**New in 1.8: ArtCraft Launcher.** Install and update the [ArtCraft](https://github.com/storytold/craft-launcher) family of open source creative apps, for photos, video, vector drawing, CAD, sound and more, from one window. It is an early version by the ArtCraft team.

Also in PaneOS since 1.7:

**Dark by default, with nerdy wallpapers.** 36 new pictures: spaceships, patents, old maps, math, physics, chemistry, biology, geology, astronomy, code and anime. Three new ones move, including code rain. You can go back to light in Assistant > Settings.

**New Task Manager.** Live graphs for processor, memory, drives, network and graphics, and what each app uses. It is [Resources](https://github.com/nokyan/resources), with PaneOS's look.

**Better basics.** New Photos, Calculator and Notepad, plus Disks, Disk Usage and Bluetooth. VS Code is in the Start menu: it comes from Microsoft the first time you open it.

**Graphics Drivers.** Finds your video card and installs the right, current driver for it: NVIDIA's from Ubuntu's tested set, and the video and computing parts for AMD and Intel.

**Ready for work.** LibreOffice opens Word, Excel and PowerPoint files. Also new: Camera, Scanner, Clock, Zip Files, Remote Desktop, System Restore, FileZilla and a firewall, which is on.

**Starter Apps.** Pick from Discord, Steam, Spotify, Zoom, GIMP and more at your first sign-in and get them in one go. DaVinci Resolve has a guided installation.

**Ubuntu's apps in the store.** Thousands of open source apps from Ubuntu's archives, next to Flathub's. Whatever you add with `apt`, from the store or a terminal, shows up in the Start menu with an icon.

**Create.** Wish for something, and the Assistant finds an app that does it, builds you one, or helps you change PaneOS and send the change as a pull request. Everything it builds runs in a sandbox. **sources.txt** lists where the source of every package is.

**The Assistant.** Ask in plain words for apps, settings, updates or help with a problem, and approve each change before it happens. It runs on opencode with a free AI model, or your own. Also new: an app store (Flathub and Ubuntu), daily security updates, dark mode and printing.

A minimal Ubuntu 26.04 LTS system styled like Windows 11, with Mac-inspired search, window overview, hot corners, slow moving wallpapers and over 100 still wallpapers. Includes RustyFiles 1.3.4 as the file explorer, the Brave browser and opencode; `claude` installs Claude Code on first use.

**Download `paneos.iso`** for Intel and AMD PCs, or **`paneos-arm64.iso`** for ARM, such as a virtual machine on an Apple silicon Mac. Then see the [README](https://github.com/adclose/paneos#try-it) for running it in a virtual machine or from USB.

- Tested in an emulator only, not yet on real hardware. This ISO was built by GitHub from this repository.
- The ARM version doesn't run on Raspberry Pi or Snapdragon laptops.
- Turn Secure Boot off.
- The installer erases the whole disk you choose.

`SHA256SUMS` checks the download. The `packages-manifest` files list every included package with its source version; see [THIRD-PARTY.md](https://github.com/adclose/paneos/blob/main/THIRD-PARTY.md) for licenses and source code.

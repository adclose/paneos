# Licenses

PaneOS's own code and artwork (build scripts, Start menu, search, hot corners, installer, configuration, logo, still and
moving wallpapers and the program that renders them) is Copyright (C) 2026 Close Group LLC, licensed **GPL-3.0-or-later** (see `LICENSE`).

Everything else keeps its own license.

## Included in this repository
| Part | Where | License | Source |
|---|---|---|---|
| RustyFiles 1.3.4, unmodified, built from tag v1.3.4 (the ARM build is made by `rustyfiles.sh`) | `debs/` | MIT, plus its own dependencies' notices | https://github.com/gelenmedya/rustyfiles/tree/v1.3.4 |
| Fluent GTK theme, generated, unused parts removed | `themes/` | GPL-3.0 | https://github.com/vinceliuice/Fluent-gtk-theme commit 7a49a464 |
| Fluent icon theme, generated; a RustyFiles icon was added, recolored blue in December 2026 from the original (MIT; bolt from Lucide, ISC) | `icons/` | GPL-3.0 | https://github.com/vinceliuice/Fluent-icon-theme commit c8a244f5 |
| Selawik font, compiled from its published sources | `overlay/usr/share/fonts/truetype/selawik/` | SIL OFL 1.1 | https://github.com/microsoft/Selawik commit 89362e84 |
| Overview theme, changed December 2026 from xfdashboard's default theme, (C) 2012-2022 Stephan Haller | `overlay/usr/share/themes/PaneOS-overview/` | GPL-2.0-or-later | https://git.xfce.org/apps/xfdashboard/ |
| Star positions and constellation lines behind the star chart, from d3-celestial, (C) 2015 Olaf Frohn | `wallpapers/data/sky.json` | BSD-3-Clause, in `wallpapers/data/` | https://github.com/ofrohn/d3-celestial |

License texts are in `LICENSE` and `licenses/`.

## Included in the ISO
Unmodified Ubuntu 26.04 LTS packages, some with documentation, translations and unused firmware files left out. Each package's
license is in the running system at `/usr/share/doc/<package>/copyright`. Firmware files are redistributable but not all are open source.

Added on top of those:

| Part | License | Source |
|---|---|---|
| Brave browser, unmodified, from Brave's package source, which also updates it | MPL-2.0 and others: open `brave://credits` | https://github.com/brave/brave-browser |
| 71 photo wallpapers, cropped and resized; the cropped CC BY-SA photos are under the same license as their originals | CC0, CC BY and CC BY-SA: one line per photo with its photographer, license and Commons page number in `photos/photos.tsv`, and in the system in the wallpaper picker and `/usr/share/doc/paneos/PHOTOS.md` | https://commons.wikimedia.org/ |
| 14 old patents, maps, plates and NASA pictures, cropped and resized; the patents are recolored | Public domain: one line each in `photos/classics.tsv`, and in the system in the same places as the photos. Cosmic Cliffs: NASA, ESA, CSA, STScI | https://commons.wikimedia.org/ |
| ArtCraft Launcher 0.21.3, unmodified, from its maker's release; it updates itself | MIT or Apache-2.0 | https://github.com/storytold/craft-launcher |
| opencode 1.19.6, unmodified | MIT | https://github.com/anomalyco/opencode |

VS Code is not included, because Microsoft's license doesn't allow handing out copies. Its Start menu entry downloads it from Microsoft once you agree to that license. The same goes for the closed source apps in Starter Apps (Discord, Steam, Spotify, Zoom, Slack), which come from Flathub when picked, for DaVinci Resolve, which you download from Blackmagic Design yourself, and for NVIDIA's driver, which comes from Ubuntu's archives.

**Apps from the Assistant's Apps page are not included.** They are downloaded from [Flathub](https://flathub.org) or Ubuntu's archives when you install them, each under
its own license. The AI models the Assistant uses are online services with their own terms: see [OpenCode's](https://opencode.ai/docs/zen).

**Claude Code is not included.** It is proprietary software of Anthropic PBC, so the `claude` command downloads it from Anthropic the
first time it is run, under [Anthropic's terms](https://code.claude.com/docs/en/legal-and-compliance).

**Source code:** The `packages-manifest` files on each release list every package with its source name and version. Get any of them from
`https://launchpad.net/ubuntu/+source/<source>/<version>`, or with `apt-get source <package>` once `deb-src` is enabled.

## Names
The photographers don't endorse PaneOS, and neither does NASA. PaneOS is an independent project. It is not affiliated with or endorsed by Microsoft, Apple, Canonical, Brave Software, Anthropic, ArtCraft, Anomaly
or the RustyFiles authors. Windows, macOS, Ubuntu, Brave, Claude, opencode and other names belong to their owners and are used only to describe compatibility and origin.

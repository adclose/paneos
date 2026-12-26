# Licenses

PaneOS's own code and artwork (build scripts, Start menu, search, hot corners, installer, configuration, wallpaper, logo) is
Copyright (C) 2026 adclose and PaneOS contributors, licensed **GPL-3.0-or-later** (see `LICENSE`).

Everything else keeps its own license.

## Included in this repository
| Part | Where | License | Source |
|---|---|---|---|
| RustyFiles 1.3.4, unmodified, built from tag v1.3.4 | `debs/` | MIT, plus its own dependencies' notices | https://github.com/gelenmedya/rustyfiles/tree/v1.3.4 |
| Fluent GTK theme, generated, unused parts removed | `themes/` | GPL-3.0 | https://github.com/vinceliuice/Fluent-gtk-theme commit 7a49a464 |
| Fluent icon theme, generated | `icons/` | GPL-3.0 | https://github.com/vinceliuice/Fluent-icon-theme commit c8a244f5 |
| Selawik font, compiled from its published sources | `overlay/usr/share/fonts/truetype/selawik/` | SIL OFL 1.1 | https://github.com/microsoft/Selawik commit 89362e84 |
| Overview theme, changed December 2026 from xfdashboard's default theme, (C) 2012-2022 Stephan Haller | `overlay/usr/share/themes/PaneOS-overview/` | GPL-2.0-or-later | https://git.xfce.org/apps/xfdashboard/ |

License texts are in `LICENSE` and `licenses/`.

## Included in the ISO
Unmodified Ubuntu 26.04 LTS packages, some with documentation, translations and unused firmware files left out. Each package's
license is in the running system at `/usr/share/doc/<package>/copyright`. Firmware files are redistributable but not all are open source.

**Source code:** `packages-manifest.txt`, on each release, lists every package with its source name and version. Get any of them from
`https://launchpad.net/ubuntu/+source/<source>/<version>`, or with `apt-get source <package>` once `deb-src` is enabled.

## Names
PaneOS is an independent project. It is not affiliated with or endorsed by Microsoft, Apple, Canonical or the RustyFiles authors.
Windows, macOS, Ubuntu and other names belong to their owners and are used only to describe compatibility and origin.

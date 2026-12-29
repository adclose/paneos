# SPDX-License-Identifier: GPL-3.0-or-later
"""Ubuntu's own apps in the store, from the catalog (AppStream) that apt downloads with its package lists: names, words and icons.
Only main and universe are offered, the parts of Ubuntu that are open source. Their ids here are apt.PACKAGE."""
import json, os, re, subprocess, threading
PACKAGE = re.compile(r"[a-z0-9][a-z0-9.+-]+"); CATALOG = "/var/lib/swcatalog/yaml"; MENU = "/var/lib/paneos/menu.json"
GOOD = """gimp inkscape krita darktable blender vlc audacity kdenlive shotcut obs-studio handbrake libreoffice calibre scribus xournalpp keepassxc filezilla transmission-gtk qbittorrent
 gnome-chess supertuxkart 0ad gnome-mines aisleriot freecad openscad geany meld gparted putty remmina stellarium musescore3 lmms cheese gnome-maps gnome-clocks simple-scan""".split()
try: RELEASE = re.search(r"^VERSION_CODENAME=(\w+)", open("/etc/os-release").read(), re.M)[1]
except (OSError, TypeError): RELEASE = "resolute"
_pool, _lock = None, threading.Lock()

def package(id):
    """The package an id stands for: apt.NAME, or a Start menu entry that came from a package the person added"""
    s = str(id)
    if s.startswith("apt."): return s[4:] if PACKAGE.fullmatch(s[4:]) else None
    return menu().get(s, {}).get("package")
def menu():
    try: return json.load(open(MENU))
    except (OSError, ValueError): return {}
def sh(*a): return subprocess.run(a, capture_output=True, text=True, env={"PATH": "/usr/bin:/bin", "LC_ALL": "C.UTF-8"}).stdout
def there(p): return "ok installed" in sh("dpkg-query", "-W", "-f", "${Status}", p)
def ready(): return os.path.isdir(CATALOG) and any("Components" in f for f in os.listdir(CATALOG))

def pool():
    global _pool
    with _lock:
        t = os.stat(CATALOG).st_mtime if ready() else 0
        if _pool is None or _pool[1] != t:
            import gi; gi.require_version("AppStream", "1.0"); from gi.repository import AppStream as A
            p = A.Pool(); p.set_flags(A.PoolFlags.LOAD_OS_CATALOG); p.load(); _pool = (p, t, A)
        return _pool

def seq(x): return x.as_array() if hasattr(x, "as_array") else x or []
def candidate(names):
    """{package: version that would be installed}. Leaves out stand-ins that fetch a snap, and whatever isn't from Ubuntu's main or universe."""
    out, n, v, at = {}, None, None, None
    for l in sh("apt-cache", "policy", *names).splitlines() if names else []:
        if l and not l[0].isspace(): n = l.rstrip(":"); v = at = None
        elif l.startswith("  Candidate:"): v = l.split()[1]
        elif m := re.match(r"(?: {5}| \*\*\* )(\S+) -?\d+$", l): at = m[1]
        elif v and at == v and "snap" not in v and (m := re.match(r"\s+-?\d+ (\S+) (\S+)/(main|universe) \S+ Packages$", l)) and m[2].split("-")[0] == RELEASE and "launchpad" not in m[1]: out[n] = v
    return out

def card(c, A):
    n = c.get_pkgname(); i = c.get_icon_by_size(64, 64) or c.get_icon_stock(); f = (i.get_filename() if i else "") or ""; d = c.get_developer()
    return {"id": "apt." + n, "component": c.get_id().removesuffix(".desktop"), "name": c.get_name() or n, "summary": c.get_summary() or "", "developer": (d.get_name() if d else "") or "", "icon": f if os.path.exists(f) else (i.get_name() if i and not f else "") or "",
            "source": "Ubuntu", "verified": False, "open_source": True, "installs_last_month": 0, "installed": False}

def cards(comps, A, limit):
    out, seen = [], set()
    for c in comps:
        n = c.get_pkgname(); o = c.get_origin() or ""
        if c.get_kind() not in (A.ComponentKind.DESKTOP_APP, A.ComponentKind.CONSOLE_APP) or not n or n in seen or not PACKAGE.fullmatch(n) or o.endswith(("restricted", "multiverse")): continue
        seen.add(n); out.append(card(c, A))
        if len(out) >= limit * 2: break
    ok = candidate([a["id"][4:] for a in out]); out = [a for a in out if a["id"][4:] in ok][:limit]; have = set(sh("dpkg-query", "-W", "-f", "${Package} ${db:Status-Status}\n", *[a["id"][4:] for a in out]).split("\n")) if out else set()
    for a in out: a["installed"] = f"{a['id'][4:]} installed" in have
    return out

def find(q, limit=8):
    p, _, A = pool(); out = cards(seq(p.search(str(q)[:200])), A, limit) if ready() else []; w = str(q).strip().lower()
    if PACKAGE.fullmatch(w) and all(a["id"] != "apt." + w for a in out) and (t := tool(w)): out.insert(0, t)   # asked for by its exact name: command-line tools aren't in the catalog
    return out[:limit]

def tool(n):
    """A card for a package that isn't in the catalog"""
    if not candidate([n]): return None
    s = sh("apt-cache", "show", "--no-all-versions", n); f = lambda k: (re.search(rf"^{k}: (.*)$", s, re.M) or [0, ""])[1]
    return {"id": "apt." + n, "component": n, "name": n, "summary": f("Description-en") or f("Description"), "developer": "", "icon": "utilities-terminal", "source": "Ubuntu", "verified": False, "open_source": True, "installs_last_month": 0, "installed": there(n)}

def good():
    p, _, A = pool(); C = {}
    for c in seq(p.get_components()):
        if c.get_pkgname() in GOOD and c.get_kind() == A.ComponentKind.DESKTOP_APP: C.setdefault(c.get_pkgname(), []).append(c)
    best = [min(C[n], key=lambda c: (n not in c.get_id().lower(), len(c.get_id()))) for n in GOOD if n in C]; return cards(best, A, 40)

def info(n):
    p, _, A = pool(); L = [c for c in seq(p.get_components()) if c.get_pkgname() == n] if ready() else []; L = cards(sorted(L, key=lambda c: (c.get_kind() != A.ComponentKind.DESKTOP_APP, n not in c.get_id().lower())), A, 1); return L[0] if L else tool(n)

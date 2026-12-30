# SPDX-License-Identifier: GPL-3.0-or-later
"""What the assistant and its pages can do to this computer: a fixed list of named actions.
Actions with change=True alter something (opening a window does not count); the assistant may only run those after the person allows them."""
import glob, html, json, os, platform, pty, re, shutil, subprocess, sys, time, urllib.parse, urllib.request
sys.path.insert(0, "/usr/lib/paneos")
FLATHUB = os.environ.get("PANEOS_FLATHUB", "https://flathub.org/api/v2"); ARCH = platform.machine()
RUN = os.path.join(os.environ.get("XDG_RUNTIME_DIR") or f"/tmp/paneos-{os.getuid()}", "paneos")
APP_ID = re.compile(r"[A-Za-z_][\w-]*(\.[A-Za-z0-9_][\w-]*){1,}"); PACKAGE = re.compile(r"[a-z0-9][a-z0-9.+-]+")
class Problem(Exception): """A failure worded for the person"""

def run(*a, timeout=60, ok=True, **k):
    try: r = subprocess.run(a, capture_output=True, text=True, timeout=timeout, **k)
    except FileNotFoundError: raise Problem(f"{a[0]} isn't available on this computer.")
    except subprocess.TimeoutExpired: raise Problem(f"{a[0]} took too long.")
    if ok and r.returncode: raise Problem((r.stderr or r.stdout).strip()[-600:] or f"{a[0]} failed.")
    return r.stdout.strip()

def progress(key, text, part=None):
    """Lets the window follow long jobs that run in another process"""
    try:
        os.makedirs(RUN, mode=0o700, exist_ok=True); f = os.path.join(RUN, re.sub(r"[^\w.-]", "_", key) + ".json")
        with open(f + ".part", "w") as o: json.dump({"text": text, "part": part, "time": time.time()}, o)
        os.replace(f + ".part", f)
    except OSError: pass

def follow(cmd, key, text):
    """Runs a command on a terminal of its own, so that it reports percentages"""
    pid, fd = pty.fork()
    if pid == 0:
        os.environ.update(LC_ALL="C.UTF-8", TERM="xterm", COLUMNS="100")
        try: os.execvp(cmd[0], cmd)
        except OSError: os._exit(127)
    out = b""; last = 0
    while True:
        try: b = os.read(fd, 4096)
        except OSError: break
        if not b: break
        out = (out + b)[-20000:]; p = re.findall(rb"(\d{1,3})%", out[-400:]); n = re.findall(rb"(?:Installing|Updating|Uninstalling)\D{0,3}(\d+)/(\d+)", out)
        if time.time() - last > .4:
            last = time.time(); f = int(p[-1]) / 100 if p else None
            if f is not None and n: i, t = int(n[-1][0]), int(n[-1][1]); f = (i - 1 + f) / t
            progress(key, text, f)
    code = os.waitstatus_to_exitcode(os.waitpid(pid, 0)[1]); os.close(fd); out = re.sub(r"\x1b\[[0-9;?]*[A-Za-z]|\r", "\n", out.decode(errors="replace")); lines = [l.strip() for l in out.splitlines() if l.strip()]
    if code == 127: raise Problem(f"{cmd[0]} isn't available on this computer.")
    if code: raise Problem("\n".join(lines[-6:]) or f"{cmd[0]} failed.")
    return lines

def as_root(*a, key=None, text=""):
    """Runs one of the fixed administrator jobs. The system asks for the person's password; the assistant never sees it."""
    pre = ["sudo", "-n"] if os.path.isdir("/run/live/medium") else ["pkexec"]   # the live system's user has no password
    try: return follow([*pre, "/usr/lib/paneos/admin", *a], key or a[0], text)
    except Problem as e:
        if "dismissed" in str(e) or "Not authorized" in str(e): raise Problem("The administrator password wasn't entered, so nothing was changed.")
        raise

# ---- apps, from Flathub
def web(path, data=None):
    q = urllib.request.Request(FLATHUB + path, data=json.dumps(data).encode() if data is not None else None, headers={"Content-Type": "application/json", "User-Agent": "PaneOS"})
    try:
        with urllib.request.urlopen(q, timeout=20) as r: return json.load(r)
    except (OSError, ValueError) as e: raise Problem("The app store (Flathub) can't be reached. Check the internet connection.") from e

def short(h):
    return {"id": h["app_id"], "name": h["name"], "summary": h.get("summary") or "", "developer": h.get("developer_name") or "", "icon": h.get("icon") or "", "verified": bool(h.get("verification_verified")),
            "open_source": bool(h.get("is_free_license")), "installs_last_month": h.get("installs_last_month") or 0, "installed": h["app_id"] in installed_ids()}

def fits(h): return h.get("type") in ("desktop-application", "desktop") and (not h.get("arches") or ARCH in h["arches"])
def shelf(): import workshop; return workshop   # the community apps
def ours(id): s = str(id); return s[10:] if s.startswith("community.") and shelf().SLUG.fullmatch(s[10:]) else None
import aptstore
def ubuntu(fn, *a):
    """Asks Ubuntu's catalog, fetching it first if this computer doesn't have it yet"""
    if not aptstore.ready(): progress("store", "Getting Ubuntu's list of apps…"); refresh()
    if not aptstore.ready(): raise Problem("Ubuntu's list of apps couldn't be downloaded. Check the internet connection and try again.")
    try: return fn(*a)
    except (ImportError, ValueError, OSError): raise Problem("Ubuntu's list of apps can't be read.")
def refresh(): run(*(["sudo", "-n"] if os.path.isdir("/run/live/medium") else ["pkexec"]), "/usr/lib/paneos/refresh", timeout=300)

def search_apps(query):
    """Community apps, Flathub's and Ubuntu's together. An app that is in both big stores is one card that offers both."""
    q = str(query)[:200]; own, hub, apt, err = [], [], [], []
    try: own = shelf().find(q)
    except Problem: pass
    try: hub = [short(h) | {"source": "Flathub"} for h in web("/search", {"query": q, "filters": []})["hits"] if fits(h)][:8]
    except Problem as e: err.append(e)
    try: apt = ubuntu(aptstore.find, q)
    except Problem as e: err.append(e)
    if len(err) == 2: raise err[0]
    key = lambda s: re.sub(r"[^a-z0-9]", "", s.lower())
    for a in list(apt):
        t = next((h for h in hub if key(h["id"]) == key(a["component"]) or key(h["name"]) == key(a["name"]) or key(h["id"]).endswith(key(a["id"][4:])) and len(key(a["id"][4:])) > 3), None)
        if t: t["ubuntu_id"] = a["id"]; t["installed"] = t["installed"] or a["installed"]; apt.remove(a)
    exact = [a for a in apt if key(q) in (key(a["name"]), key(a["id"][4:]))]; rest = [a for a in apt if a not in exact]
    return {"apps": (own + exact + hub[:6] + rest)[:12]}
def collection(name): return [short(h) for h in web(f"/collection/{name}?page=1&per_page=40")["hits"] if fits(h)][:24]

def installed_ids():
    try: return set(run("flatpak", "list", "--app", "--columns=application", ok=False).split())
    except Problem: return set()

def list_apps():
    """Store and community apps can be removed here; the rest came with PaneOS"""
    out = []; ids = installed_ids() | {"community." + s for s in shelf().installed()}; added = aptstore.menu(); seen = set()
    for d in (os.path.expanduser("~/.local/share/flatpak/exports/share/applications"), "/var/lib/flatpak/exports/share/applications", os.path.expanduser("~/.local/share/applications"), "/usr/local/share/applications", "/usr/share/applications"):
        for f in sorted(glob.glob(d + "/*.desktop")):
            b = os.path.basename(f)[:-8]
            if b in seen: continue
            seen.add(b); e = {}
            try:
                for l in open(f, encoding="utf-8", errors="replace"):
                    if l.startswith("[") and l.strip() != "[Desktop Entry]": break
                    k, _, v = l.rstrip("\n").partition("="); e.setdefault(k, v)
            except OSError: continue
            if e.get("Type") == "Application" and e.get("NoDisplay") != "true" and e.get("Hidden") != "true" and "XFCE" in (e.get("OnlyShowIn") or "XFCE").split(";") and "XFCE" not in e.get("NotShowIn", "").split(";"): out.append({"id": b, "name": e.get("Name", b), "icon": e.get("Icon", ""), "removable": b in ids or b in added} | ({"source": "Ubuntu"} if b in added and b != "code" else {}))
    return {"apps": sorted(out, key=lambda a: a["name"].lower())}

def app_info(id):
    if not aptstore.package(id) and not APP_ID.fullmatch(str(id)): raise Problem(f"“{id}” isn't an app ID.")
    if p := aptstore.package(id):
        a = ubuntu(aptstore.info, p)
        if not a: raise Problem(f"Ubuntu has no app called “{p}”.")
        return a | {"about": a["summary"]}
    if s := ours(id):
        a = next((x for x in shelf().cards() if x["id"] == id), None)
        if not a: raise Problem("That app isn't on the community shelf.")
        return a | {"about": a["summary"]}
    a = web("/appstream/" + urllib.parse.quote(id)); v = False
    try: v = bool(web(f"/verification/{urllib.parse.quote(id)}/status").get("verified"))
    except Problem: pass
    return {"id": id, "name": a.get("name", id), "summary": a.get("summary", ""), "developer": a.get("developer_name") or "", "icon": a.get("icon") or "", "verified": v, "open_source": bool(a.get("is_free_license")),
            "about": re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", a.get("description") or ""))).strip()[:900], "installed": id in installed_ids()}

def flathub():
    f = "/usr/share/paneos/flathub.flatpakrepo"
    if not os.path.exists(f): raise Problem("This PaneOS was built without the app store.")
    run("flatpak", "remote-add", "--user", "--if-not-exists", "flathub", f, timeout=120)

def install_app(id):
    if str(id).startswith("apt.") and (p := aptstore.package(id)):
        if not ubuntu(aptstore.candidate, [p]): raise Problem(f"Ubuntu's open source archives have no app called “{p}”.")
        if not aptstore.there(p): as_root("install-app", p, key="app-" + id, text="Installing…")
        if not aptstore.there(p): raise Problem(f"{p} wasn't installed.")
        m = next((d for d, x in aptstore.menu().items() if x["package"] == p), None); return {"done": f"{named(m) if m else p} is installed" + (" and in the Start menu." if m else ".")}
    if not APP_ID.fullmatch(str(id)): raise Problem(f"“{id}” isn't an app ID.")
    if s := ours(id): m = shelf().install(s); return {"done": f"{m['name']} is installed and in the Start menu."}
    if id in installed_ids(): return {"done": f"{id} is already installed."}
    progress("app-" + id, "Preparing…"); flathub(); follow(["flatpak", "install", "--user", "-y", "--or-update", "flathub", id], "app-" + id, "Installing…"); menus()
    if id not in installed_ids(): raise Problem(f"{id} wasn't installed.")
    return {"done": f"{named(id)} is installed and in the Start menu."}

def remove_app(id):
    if p := aptstore.package(id): n = named(id) if not str(id).startswith("apt.") else p; as_root("remove", p, key="app-" + id, text="Removing…"); return {"done": f"{n} was removed. Its saved data was kept."}
    if s := ours(id): n = named(id); shelf().remove(s); return {"done": f"{n} was removed. Its saved data was kept."}
    if not APP_ID.fullmatch(str(id)) or id not in installed_ids(): raise Problem(f"{id} isn't an app that can be removed here.")
    n = named(id); progress("app-" + id, "Removing…"); follow(["flatpak", "uninstall", "-y", id], "app-" + id, "Removing…"); menus(); return {"done": f"{n} was removed. Its saved data was kept."}

def named(id): return next((a["name"] for a in list_apps()["apps"] if a["id"] == id), id)
def menus(): run("update-desktop-database", "-q", os.path.expanduser("~/.local/share/flatpak/exports/share/applications"), ok=False)

def open_app(name):
    q = str(name).strip().lower(); L = list_apps()["apps"]
    if q.startswith("apt.") and not any(x["id"] == q for x in L): M = aptstore.menu(); D = [d for d in M if M[d]["package"] == q[4:]]; q = min(D, key=lambda d: (q[4:] not in d.lower(), len(d)), default=q).lower()
    a = next((x for x in L if q in (x["id"].lower(), x["name"].lower())), None) or next((x for x in L if x["name"].lower().startswith(q)), None) or next((x for x in L if q and q in x["name"].lower()), None)
    if not a: raise Problem(f"No installed app is called “{name}”.")
    launch(["gtk-launch", a["id"]]); return {"done": f"Opened {a['name']}."}

def launch(cmd):
    e = {k: v for k, v in os.environ.items() if not k.startswith("OPENCODE")}; subprocess.Popen(cmd, start_new_session=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=e)

# ---- updates
def check_updates():
    """Refreshing the package lists needs no password, and listing what's new needs no administrator"""
    sysup, apps, err = [], [], []; progress("updates", "Checking…")
    try:
        refresh()
        for l in run("apt-get", "-s", "dist-upgrade", timeout=120).splitlines():
            m = re.match(r"Inst (\S+)(?: \[[^\]]*\])? \((\S+)", l)
            if m: sysup.append({"package": m[1], "version": m[2]})
    except Problem as e: err.append("System updates couldn't be checked. " + str(e)[-200:])
    try: apps = [l.split("\t") for l in run("flatpak", "remote-ls", "--user", "--updates", "--app", "--columns=application,name", timeout=120).splitlines() if l.strip()] if installed_ids() else []
    except Problem as e: err.append("App updates couldn't be checked. " + str(e)[-200:])
    try: com = shelf().updates() if shelf().installed() else []
    except Problem: com = []
    return {"system": sysup, "apps": [{"id": a[0], "name": a[1] if len(a) > 1 else a[0]} for a in apps] + com, "restart_needed": os.path.exists("/run/reboot-required"), "problems": err}

def new_release(mine):
    """(version, page) when a newer PaneOS has been published"""
    try:
        with urllib.request.urlopen(urllib.request.Request("https://api.github.com/repos/adclose/paneos/releases/latest", headers={"User-Agent": "PaneOS"}), timeout=10) as r: d = json.load(r)
        num = lambda v: [int(x) for x in re.findall(r"\d+", v)]; v = d["tag_name"].lstrip("v"); u = d["html_url"]
        return (v, u) if num(v) > num(mine) and u.startswith("https://github.com/adclose/paneos/") else None
    except (OSError, ValueError, KeyError): return None

def install_updates():
    as_root("upgrade", key="updates", text="Updating the system…")
    if installed_ids(): follow(["flatpak", "update", "--user", "-y"], "updates", "Updating apps…"); menus()
    for a in shelf().updates() if shelf().installed() else []: shelf().install(ours(a["id"]))
    return {"done": "Everything is up to date." + (" Restart to finish." if os.path.exists("/run/reboot-required") else "")}

def install_package(name):
    if not PACKAGE.fullmatch(str(name)): raise Problem(f"“{name}” isn't a package name.")
    as_root("install", name, key="package-" + name, text="Installing…"); return {"done": f"The {name} package is installed."}

# ---- settings
def xf(c, p, v=None, t="string"):
    if v is None: return run("xfconf-query", "-c", c, "-p", p, ok=False)
    run("xfconf-query", "-c", c, "-p", p, "-n", "-t", t, "-s", str(v).lower() if t == "bool" else str(v)); return v

def light(): d = sorted(glob.glob("/sys/class/backlight/*")); return d[0] if d else None
def night_file(): return os.path.join(os.environ.get("XDG_RUNTIME_DIR", "/tmp"), "paneos-night")
def flip(what, on, now):
    if on != now: run("paneos-toggle", what)
def volume():
    m = re.search(r"Volume: ([\d.]+)( \[MUTED\])?", run("wpctl", "get-volume", "@DEFAULT_AUDIO_SINK@", timeout=8))
    if not m: raise Problem("No speakers were found.")
    return round(float(m[1]) * 100), bool(m[2])

def live_settings():
    s = {"scene": "", "battery": False}
    try: s.update(json.load(open(os.path.expanduser("~/.config/paneos/live.json"))))
    except (OSError, ValueError): pass
    return s

MOVING = ("peaks", "dunes", "ocean", "aurora", "silk", "black-hole-moving", "orrery", "code-rain")
def wallpapers():
    d = {n: n for n in MOVING if os.path.exists(f"/usr/share/backgrounds/paneos/live/{n}.mp4")}
    try: d |= {x["name"]: f"/usr/share/backgrounds/paneos/photos/{x['name']}.jpg" for x in json.load(open("/usr/share/paneos/photos/credits.json", encoding="utf-8"))}
    except (OSError, ValueError): pass
    try: d |= {x["name"]: f"/usr/share/backgrounds/paneos/nerdy/{x['name']}.jpg" for x in json.load(open("/usr/share/paneos/nerdy/list.json", encoding="utf-8"))}
    except (OSError, ValueError): pass
    return d

def monitors(): return re.findall(r"^(\S+) connected", run("xrandr", "--query", ok=False), re.M)
def get_wallpaper():
    s = live_settings()["scene"]; W = wallpapers()
    if s: return s
    f = next((p for m in monitors() if (p := xf("xfce4-desktop", f"/backdrop/screen0/monitor{m}/workspace0/last-image"))), ""); return next((n for n, p in W.items() if p == f), f)

def set_wallpaper(v):
    W = wallpapers(); p = W.get(v) or (v if v.startswith("/") and os.path.isfile(v) else None)
    if not p: raise Problem(f"There is no wallpaper called “{v}”.")
    still = p.startswith("/") and p.lower().endswith((".jpg", ".jpeg", ".png", ".webp")); s = live_settings(); s["scene"] = "" if still else p
    os.makedirs(os.path.expanduser("~/.config/paneos"), exist_ok=True); json.dump(s, open(os.path.expanduser("~/.config/paneos/live.json"), "w"))
    if still:
        for m in monitors(): xf("xfce4-desktop", f"/backdrop/screen0/monitor{m}/workspace0/last-image", p); xf("xfce4-desktop", f"/backdrop/screen0/monitor{m}/workspace0/image-style", 5, "int")
    launch(["paneos-live", "--reload"])

def set_brightness(v): d = light(); m = int(open(d + "/max_brightness").read()); run("busctl", "call", "org.freedesktop.login1", "/org/freedesktop/login1/session/auto", "org.freedesktop.login1.Session", "SetBrightness", "ssu", "backlight", os.path.basename(d), str(max(1, round(m * v / 100))))
def set_dark(v): import look; look.set_dark(v)
def get_dark(): import look; return look.is_dark()
def dpi(): return int(float(xf("xsettings", "/Xft/DPI") or 96))
def bluetooth():
    r = run("bluetoothctl", "show", ok=False, timeout=6)
    if "Powered:" not in r: raise Problem("No Bluetooth was found.")
    return "Powered: yes" in r
def zones(): return run("timedatectl", "list-timezones").split()
def zone(): return os.path.realpath("/etc/localtime").removeprefix("/usr/share/zoneinfo/")

class S:
    def __init__(s, label, group, kind, get, put, note="", low=0, high=100, step=5, unit="", choices=None, there=lambda: True): s.label, s.group, s.kind, s.get, s.put, s.note, s.low, s.high, s.step, s.unit, s.choices, s.there = label, group, kind, get, put, note, low, high, step, unit, choices, there

SETTINGS = {
    "dark_mode": S("Dark mode", "Look", "bool", get_dark, set_dark, "Dark windows, taskbar and menus"),
    "wallpaper": S("Wallpaper", "Look", "choice", get_wallpaper, set_wallpaper, "peaks, dunes, ocean, aurora, silk, black-hole-moving, orrery and code-rain move; the others are photos named after a place, and science, space, code, anime, patent and old map pictures", choices=lambda: list(wallpapers())),
    "text_size": S("Text size", "Look", "number", lambda: round(dpi() / .96), lambda v: xf("xsettings", "/Xft/DPI", round(v * .96), "int"), "Size of text everywhere", 80, 200, 10, "%"),
    "hide_taskbar": S("Hide the taskbar when a window needs the space", "Look", "bool", lambda: (xf("xfce4-panel", "/panels/panel-1/autohide-behavior") or "0") != "0", lambda v: xf("xfce4-panel", "/panels/panel-1/autohide-behavior", 1 if v else 0, "uint")),
    "night_light": S("Night light", "Screen and sound", "bool", lambda: os.path.exists(night_file()), lambda v: flip("night", v, os.path.exists(night_file())), "Warmer colors for the evening"),
    "brightness": S("Brightness", "Screen and sound", "number", lambda: round(int(open(light() + "/brightness").read()) / int(open(light() + "/max_brightness").read()) * 100), set_brightness, "", 5, 100, 5, "%", there=lambda: bool(light())),
    "volume": S("Volume", "Screen and sound", "number", lambda: volume()[0], lambda v: run("wpctl", "set-volume", "@DEFAULT_AUDIO_SINK@", f"{v / 100:.2f}"), "", 0, 100, 5, "%"),
    "mute": S("Mute", "Screen and sound", "bool", lambda: volume()[1], lambda v: run("wpctl", "set-mute", "@DEFAULT_AUDIO_SINK@", "1" if v else "0")),
    "do_not_disturb": S("Do not disturb", "Screen and sound", "bool", lambda: xf("xfce4-notifyd", "/do-not-disturb") == "true", lambda v: xf("xfce4-notifyd", "/do-not-disturb", v, "bool"), "No pop-up notifications"),
    "wifi": S("Wi-Fi", "Connections and power", "bool", lambda: run("nmcli", "radio", "wifi") == "enabled", lambda v: run("nmcli", "radio", "wifi", "on" if v else "off")),
    "bluetooth": S("Bluetooth", "Connections and power", "bool", bluetooth, lambda v: run("bluetoothctl", "power", "on" if v else "off", timeout=10)),
    "screen_off_after": S("Turn the screen off after", "Connections and power", "number", lambda: int(xf("xfce4-power-manager", "/xfce4-power-manager/dpms-on-ac-off") or 15), lambda v: [xf("xfce4-power-manager", f"/xfce4-power-manager/dpms-on-{p}-off", v, "uint") for p in ("ac", "battery")], "0 means never", 0, 120, 5, " min"),
    "time_zone": S("Time zone", "Connections and power", "choice", zone, lambda v: as_root("timezone", v), "For example America/Denver", choices=zones),
    "computer_name": S("Computer name", "Connections and power", "text", lambda: platform.node(), lambda v: as_root("hostname", v), "Letters, digits and hyphens"),
}

def get_settings():
    out = {}
    for k, s in SETTINGS.items():
        try:
            if s.there(): out[k] = {"label": s.label, "value": s.get()} | ({"note": s.note} if s.note else {}) | ({"range": [s.low, s.high]} if s.kind == "number" else {})
        except (Problem, OSError, ValueError): pass
    if "wallpaper" in out: out["wallpaper"]["choices"] = list(wallpapers())
    return {"settings": out}

def clean(name, value):
    s = SETTINGS.get(name)
    if not s or not s.there(): raise Problem(f"There is no setting called “{name}” on this computer.")
    if s.kind == "bool":
        v = value if isinstance(value, bool) else {"true": True, "on": True, "yes": True, "1": True, "false": False, "off": False, "no": False, "0": False}.get(str(value).strip().lower())
        if v is None: raise Problem(f"{s.label} can be on or off.")
        return v
    if s.kind == "number":
        try: v = round(float(str(value).strip().rstrip("%")))
        except ValueError: raise Problem(f"{s.label} needs a number.")
        if not s.low <= v <= s.high: raise Problem(f"{s.label} can be from {s.low} to {s.high}.")
        return v
    v = str(value).strip()
    if name == "computer_name" and not re.fullmatch(r"[A-Za-z0-9]([A-Za-z0-9-]{0,61}[A-Za-z0-9])?", v): raise Problem("A computer name can have letters, digits and hyphens.")
    if name == "time_zone" and v not in zones(): raise Problem(f"“{v}” isn't a time zone. Use a name like America/Denver.")
    if name == "wallpaper" and v not in wallpapers() and not (v.startswith("/") and os.path.isfile(v)): raise Problem(f"There is no wallpaper called “{v}”.")
    return v

def worded(name, v):
    s = SETTINGS[name]; return ("On" if v else "Off") if s.kind == "bool" else f"{v}{s.unit}"

def change_setting(name, value):
    v = clean(name, value); s = SETTINGS[name]
    try: old = s.get()
    except (Problem, OSError, ValueError): old = None
    s.put(v); return {"done": f"{s.label}: {worded(name, v)}", "setting": name, "before": old, "now": v}

PAGES = {"all settings": "xfce4-settings-manager", "display": "xfce4-display-settings", "sound": "pavucontrol", "network": "nm-connection-editor", "bluetooth": "paneos-bluetooth", "graphics drivers": "paneos-graphics", "firewall": "gufw", "system restore": "timeshift-launcher", "starter apps": "paneos-welcome", "disks": "gnome-disks", "disk usage": "baobab", "mouse and touchpad": "xfce4-mouse-settings", "keyboard": "xfce4-keyboard-settings", "power": "xfce4-power-manager-settings",
         "default apps": "xfce4-mime-settings", "wallpaper": "paneos-wallpaper", "backup": "deja-dup", "printers": "system-config-printer", "startup and session": "xfce4-session-settings", "task manager": "resources", "files": "rustyfiles"}
def open_settings(page):
    c = PAGES.get(str(page).strip().lower())
    if not c: raise Problem("Choose one of: " + ", ".join(PAGES))
    if not shutil.which(c): raise Problem(f"{page} isn't available on this computer.")
    launch([c]); return {"done": f"Opened {page}."}

def list_wifi():
    out = {}
    for l in run("nmcli", "-t", "-f", "IN-USE,SIGNAL,SECURITY,SSID", "device", "wifi", "list", timeout=40).splitlines():
        u, sig, sec, ssid = re.split(r"(?<!\\):", l, maxsplit=3); ssid = re.sub(r"\\(.)", r"\1", ssid)
        if ssid and int(sig or 0) >= out.get(ssid, {"signal": -1})["signal"]: out[ssid] = {"name": ssid, "signal": int(sig or 0), "secured": bool(sec), "connected": u == "*"}
    return {"networks": sorted(out.values(), key=lambda n: -n["signal"])[:20]}

def connect_wifi(name):
    """A password is asked for in a window of its own, and never reaches the assistant"""
    if str(name).startswith("-"): raise Problem("That isn't a network name.")
    n = next((x for x in list_wifi()["networks"] if x["name"] == name), None); known = name in [re.sub(r"\\(.)", r"\1", l) for l in run("nmcli", "-t", "-f", "NAME", "connection", "show").splitlines()]
    if known: run("nmcli", "connection", "up", "id", name, timeout=60); return {"done": f"Connected to {name}."}
    if not n: raise Problem(f"“{name}” isn't in range.")
    if n["secured"]:
        r = subprocess.run(["zenity", "--password", "--title", f"Password for {name}"], capture_output=True, text=True); pw = r.stdout.rstrip("\n")
        if r.returncode or not pw: raise Problem("No password was entered.")
        r = subprocess.run(["nmcli", "--ask", "device", "wifi", "connect", name], input=pw + "\n", capture_output=True, text=True, timeout=90)
        if r.returncode: run("nmcli", "connection", "delete", "id", name, ok=False); raise Problem(f"Couldn't connect to {name}. Check the password.")
    else: run("nmcli", "device", "wifi", "connect", name, timeout=90)
    return {"done": f"Connected to {name}."}

def system_status():
    mem = {l.split(":")[0]: int(l.split()[1]) for l in open("/proc/meminfo")}; d = shutil.disk_usage("/"); up = float(open("/proc/uptime").read().split()[0]); cpu = next((l.split(":", 1)[1].strip() for l in open("/proc/cpuinfo") if l.startswith("model name")), ARCH)
    osn = next((l.split("=", 1)[1].strip().strip('"') for l in open("/etc/os-release") if l.startswith("PRETTY_NAME")), "PaneOS"); top = [l.split(None, 2) for l in run("ps", "-eo", "rss=,pcpu=,comm=", "--sort=-rss").splitlines()[:6]]
    out = {"system": osn, "processor": cpu, "memory_gb": {"total": round(mem["MemTotal"] / 1048576, 1), "free": round(mem["MemAvailable"] / 1048576, 1)}, "disk_gb": {"total": round(d.total / 1e9), "free": round(d.free / 1e9)}, "running_for_hours": round(up / 3600, 1),
           "load": os.getloadavg()[0], "biggest_apps": [{"name": t[2], "memory_mb": int(t[0]) // 1024, "cpu_percent": float(t[1])} for t in top], "live_usb": os.path.isdir("/run/live/medium")}
    try: out["network"] = [dict(zip(("device", "type", "state"), l.split(":")[:3])) for l in run("nmcli", "-t", "-f", "DEVICE,TYPE,STATE", "device").splitlines() if not l.startswith("lo:")]
    except Problem: pass
    b = sorted(glob.glob("/sys/class/power_supply/BAT*/capacity"))
    if b: out["battery_percent"] = int(open(b[0]).read())
    f = run("systemctl", "--failed", "--no-legend", "--plain", ok=False).splitlines(); out["failed_services"] = [l.split()[0] for l in f if l.strip()]; return out

def recent_problems(): return {"log": run("journalctl", "-b", "-p", "3", "--no-pager", "-n", "60", "-o", "short", ok=False)[-8000:] or "Nothing was logged as an error since the computer started."}
POWER = {"lock": ["dm-tool", "lock"], "sleep": ["systemctl", "suspend"], "restart": ["xfce4-session-logout", "--reboot"], "shut down": ["xfce4-session-logout", "--halt"], "sign out": ["xfce4-session-logout", "--logout"]}
def power(action):
    c = POWER.get(str(action).replace("_", " "))
    if not c: raise Problem("Choose one of: " + ", ".join(POWER))
    launch(c); return {"done": action}

# ---- something new: which way to get it
def suggest_ways(wish, existing, own_app, os_change, helps_others, why):
    """Always in the same order: an app that exists, an app of their own, and last a change to PaneOS, only if it would help many"""
    found = []
    for i in dict.fromkeys(re.findall(r"[\w.-]+", str(existing))):
        if APP_ID.fullmatch(i) and len(found) < 3:
            try: a = app_info(i); found.append({k: v for k, v in a.items() if k != "about"})
            except Problem: pass
    helps = str(helps_others).strip().lower() == "yes" and bool(str(os_change).strip()); c = lambda s, n: str(s).strip()[:n]
    return {"ways": {"wish": c(wish, 300), "existing": found, "own_app": c(own_app, 300), "os_change": c(os_change, 300), "helps_others": helps, "why": c(why, 400), "best": "existing" if found else "app" if c(own_app, 9) or not helps else "os"}}

# ---- the list itself
def text(d, **k): return {"type": "string", "description": d} | k
class A:
    def __init__(s, fn, about, args=None, change=False, private=False): s.fn, s.about, s.args, s.change, s.private = fn, about, args or {}, change, private
ACTIONS = {
    "search_apps": A(search_apps, "Search the app store: community apps, Flathub and Ubuntu's own (ids that start with apt.). ubuntu_id on a Flathub app is the same app from Ubuntu. The person sees the results as cards with Install buttons.", {"query": text("One or a few words, such as 'photo editor' or 'spotify'")}),
    "app_info": A(app_info, "Details of one app in the store.", {"id": text("App ID from search_apps")}),
    "suggest_ways": A(suggest_ways, "For a wish for something new: shows the person three ways to get it, best first. Search the store before calling it.", {"wish": text("What they want, in their words"), "existing": text("App IDs from search_apps that would do it well, best first, separated by commas. Empty if none."),
        "own_app": text("One sentence: the small app that could be built for it. Empty if an app couldn't do it."), "os_change": text("One sentence: how PaneOS itself could change. Empty if that makes no sense."), "helps_others": text("Would building it into PaneOS meaningfully help many other users?", enum=["yes", "no"]), "why": text("One sentence on who it would help, or why it isn't for everyone")}),
    "list_apps": A(list_apps, "List the apps on this computer."),
    "install_app": A(install_app, "Install an app from the store.", {"id": text("Exact app ID from search_apps. Never guess it.")}, True),
    "remove_app": A(remove_app, "Remove an installed store app.", {"id": text("App ID from list_apps, with removable true")}, True),
    "open_app": A(open_app, "Open an installed app.", {"name": text("App name")}),
    "check_updates": A(check_updates, "Look for updates to the system and apps."),
    "install_updates": A(install_updates, "Install all available updates.", {}, True),
    "install_package": A(install_package, "Install an Ubuntu package, for drivers and parts that aren't apps. For apps and command-line tools use install_app.", {"name": text("Exact Ubuntu package name")}, True),
    "get_settings": A(get_settings, "Read the current settings, their ranges and choices."),
    "change_setting": A(change_setting, "Change one setting.", {"name": text("Setting", enum=list(SETTINGS)), "value": text("New value: on or off, a number, or one of the choices")}, True),
    "open_settings": A(open_settings, "Open a settings window for things change_setting doesn't cover.", {"page": text("Page", enum=list(PAGES))}),
    "list_wifi": A(list_wifi, "List Wi-Fi networks in range."),
    "connect_wifi": A(connect_wifi, "Connect to a Wi-Fi network. If it needs a password, a separate window asks the person. Never ask for it in the chat.", {"name": text("Network name")}, True),
    "system_status": A(system_status, "Processor, memory, disk space, battery, network, the apps using most memory, and failed services."),
    "recent_problems": A(recent_problems, "Errors the system logged since it started. The person is asked first because logs can hold personal details.", {}, False, True),
    "power": A(power, "Lock, sleep, sign out, restart or shut down.", {"action": text("Action", enum=list(POWER))}, True),
}

def call(name, args):
    a = ACTIONS.get(name)
    if not a: raise Problem(f"There is no action called {name}.")
    args = args or {}
    if set(args) != set(a.args): raise Problem(f"{name} needs: {', '.join(a.args) or 'nothing'}.")
    return a.fn(**args)

def describe(name, args, look_up=True):
    """What the approval card says. Built from the real request, never from the assistant's own words."""
    a = args or {}; g = lambda k: str(a.get(k, ""))
    if name in ("install_app", "remove_app"):
        i = {}
        if look_up:
            try: i = app_info(g("id"))
            except (Problem, KeyError): pass
        n = i.get("name") or g("id"); by = f"By {i['developer']}. " if i.get("developer") else ""
        if aptstore.package(g("id")): return {"title": f"{'Remove' if name == 'remove_app' else 'Install'} {n}?", "text": ("Its saved data is kept." if name == "remove_app" else by + "From Ubuntu's archives: open source, and kept up to date with the system.") + " The system will ask for your password.", "yes": "Remove" if name == "remove_app" else "Install", "icon": i.get("icon", "")}
        if ours(g("id")): kind = f"A community app, checked by PaneOS's maintainers. It can use {i.get('can_use', 'only what it lists')}. "; return {"title": f"{'Remove' if name == 'remove_app' else 'Install'} {n}?", "text": "Its saved data is kept." if name == "remove_app" else by + kind, "yes": "Remove" if name == "remove_app" else "Install", "icon": i.get("icon", "")}
        if name == "remove_app": return {"title": f"Remove {n}?", "text": f"{g('id')}. Its saved data is kept.", "yes": "Remove", "icon": i.get("icon", "")}
        return {"title": f"Install {n}?", "text": by + (("Verified: published by its developer. " if i["verified"] else "Not verified: packaged by someone other than its developer, or not checked. ") if i else "Its details couldn't be looked up. ") + ("" if not i or i["open_source"] else "Closed source: its code can't be checked by others. ") + g("id"), "yes": "Install", "icon": i.get("icon", "")}
    if name == "change_setting":
        s = SETTINGS.get(g("name"))
        try: v = worded(g("name"), clean(g("name"), a.get("value"))); o = worded(g("name"), s.get())
        except Problem as e: return {"title": "Change a setting?", "text": f"{g('name')} to {g('value')}. {e}", "yes": "Change"}
        except (OSError, ValueError, AttributeError): return {"title": f"Change {s.label if s else g('name')}?", "text": f"To {g('value')}", "yes": "Change"}
        return {"title": f"{s.label}: {v}?", "text": f"Now: {o}", "yes": "Change"}
    return {"install_package": {"title": f"Install the {g('name')} package?", "text": "From Ubuntu. The system will ask for your password.", "yes": "Install"}, "install_updates": {"title": "Install all updates?", "text": "Updates the system and your apps.", "yes": "Update"},
            "open_app": {"title": f"Open {g('name')}?", "text": "", "yes": "Open"}, "open_settings": {"title": f"Open {g('page')}?", "text": "", "yes": "Open"}, "connect_wifi": {"title": f"Connect to {g('name')}?", "text": "If it needs a password, a separate window will ask for it.", "yes": "Connect"},
            "power": {"title": f"{g('action').replace('_', ' ').capitalize()} now?", "text": "Save your work first.", "yes": g("action").replace("_", " ").capitalize()}, "recent_problems": {"title": "Send the error log to the AI?", "text": "It helps find the cause, but logs can hold personal details, such as file and network names.", "yes": "Send"}}.get(name, {"title": f"Allow {name}?", "text": json.dumps(a), "yes": "Allow"})

# SPDX-License-Identifier: GPL-3.0-or-later
"""Create: people build their own apps and PaneOS changes with opencode, try them, and send them as pull requests.
Code an AI writes here is never run loose: the builder and every community app run in a sandbox (bubblewrap).
paneos-app is the command for running and checking apps; the window is paneos-assistant."""
import base64, hashlib, json, os, re, shutil, signal, stat, subprocess, sys, tempfile, time, urllib.error, urllib.parse, urllib.request
import xml.etree.ElementTree as ET
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import storecheck
from system import Problem, progress, run
REPO = "adclose/paneos"; API = os.environ.get("PANEOS_GITHUB_API", "https://api.github.com"); RAW = os.environ.get("PANEOS_GITHUB_RAW", "https://raw.githubusercontent.com"); GIT = os.environ.get("PANEOS_GITHUB_GIT", "https://github.com")
HOME = os.path.expanduser("~"); PROJECTS = HOME + "/Projects"; SHARE = HOME + "/.local/share/paneos"; STATE = SHARE + "/projects"; APPS = SHARE + "/community"; KEEP = SHARE + "/community-data"; CACHE = HOME + "/.cache/paneos"
TEMPLATE = os.environ.get("PANEOS_TEMPLATE", "/usr/share/paneos/new-app"); NESTED = bool(os.environ.get("PANEOS_BOX"))
SLUG = re.compile(r"[a-z][a-z0-9]*(-[a-z0-9]+)*"); PERMISSIONS = {"network": "the internet", "files": "your Desktop, Documents, Downloads, Music, Pictures and Videos", "sound": "sound"}
FOLDERS = ("Desktop", "Documents", "Downloads", "Music", "Pictures", "Videos"); LICENSES = ("GPL-3.0-or-later", "MIT", "Apache-2.0", "BSD-3-Clause", "MPL-2.0", "CC0-1.0")
KINDS = (".py", ".json", ".svg", ".png", ".md", ".txt", ".css", ".ui", ".csv", ".ogg", ".wav"); SECRET = re.compile(rb"(gh[pousr]_[A-Za-z0-9]{30,}|github_pat_\w{40,}|sk-[A-Za-z0-9_-]{24,}|AKIA[A-Z0-9]{16}|AIza[\w-]{35}|-----BEGIN [A-Z ]*PRIVATE KEY)")

# ---- the sandbox
def base(net=False):
    """A view of the system with nothing personal in it: no home folder, no session services, no other programs"""
    e = os.environ; a = ["bwrap", "--unshare-user", "--unshare-ipc", "--unshare-uts", "--unshare-cgroup-try", "--die-with-parent", "--new-session", "--clearenv", "--ro-bind", "/usr", "/usr"]
    if not net: a += ["--unshare-net"]
    a += ["--bind", "/proc", "/proc"] if NESTED else ["--unshare-pid", "--proc", "/proc"]
    for d in ("bin", "sbin", "lib", "lib64"):
        if os.path.islink("/" + d): a += ["--symlink", os.readlink("/" + d), "/" + d]
        elif os.path.isdir("/" + d): a += ["--ro-bind", "/" + d, "/" + d]
    for f in ("alternatives", "ca-certificates", "fonts", "gtk-3.0", "group", "hosts", "ld.so.cache", "localtime", "mime.types", "nsswitch.conf", "os-release", "passwd", "resolv.conf", "ssl", "timezone", "xdg", "skel", "paneos"): a += ["--ro-bind-try", "/etc/" + f, "/etc/" + f]
    a += ["--dev", "/dev", "--dev-bind-try", "/dev/dri", "/dev/dri", "--tmpfs", "/tmp", "--tmpfs", "/run", "--dir", "/var", "--symlink", "/tmp", "/var/tmp"]
    for k, v in {"PATH": "/usr/local/bin:/usr/bin:/bin", "LANG": e.get("LANG", "C.UTF-8"), "TERM": "dumb", "PYTHONDONTWRITEBYTECODE": "1", "PANEOS_BOX": "1", "XDG_RUNTIME_DIR": "/run/me"}.items(): a += ["--setenv", k, v]
    return a + ["--perms", "0700", "--dir", "/run/me"]

def screen():
    """Lets a program show windows"""
    d = os.environ.get("DISPLAY", ""); a = ["--ro-bind-try", "/tmp/.X11-unix", "/tmp/.X11-unix", "--setenv", "DISPLAY", d]; x = os.environ.get("XAUTHORITY") or HOME + "/.Xauthority"
    return a + (["--ro-bind", x, "/run/me/xauth", "--setenv", "XAUTHORITY", "/run/me/xauth"] if os.path.exists(x) else [])

def app_box(folder, meta, data, extra=()):
    """How a community app runs: its own files read-only, a folder of its own to save in, and only what its app.json asks for"""
    p = meta["permissions"]; a = base("network" in p) + screen() + ["--ro-bind", os.path.realpath(folder), "/app", "--bind", data, "/home/me", "--setenv", "HOME", "/home/me", "--chdir", "/app"]
    if "files" in p:
        for f in FOLDERS:
            if os.path.isdir(f"{HOME}/{f}"): a += ["--bind", os.path.realpath(f"{HOME}/{f}"), "/home/me/" + f]
    if "sound" in p:
        r = os.environ.get("XDG_RUNTIME_DIR", "/run/none")
        for s in ("pipewire-0", "pulse/native"): a += ["--ro-bind-try", f"{r}/{s}", "/run/me/" + s]
    return a + [*extra, "--remount-ro", "/", "/usr/bin/python3", "/app/main.py"]

def builder_box(slug):
    """How opencode runs while building: it can write in the project, and see nothing else that is personal. It needs the internet to reach the AI."""
    d, s = folder(slug), f"{STATE}/{slug}"; os.makedirs(s + "/opencode", exist_ok=True); os.makedirs(s + "/settings", exist_ok=True); a = base(True) + ["--dir", HOME, "--setenv", "HOME", HOME, "--bind", d, d, "--ro-bind", d + "/.git", d + "/.git", "--bind", s + "/settings", s + "/settings", "--bind", s + "/opencode", HOME + "/.local/share/opencode"]
    k = HOME + "/.local/share/opencode/auth.json"
    if os.path.exists(k): a += ["--ro-bind", k, k]
    return a + ["--ro-bind-try", "/usr/share/zoneinfo", "/usr/share/zoneinfo", "--setenv", "PANEOS_PROJECT", d, "--chdir", d]

# ---- projects
def folder(slug):
    if not SLUG.fullmatch(slug) or len(slug) > 40: raise Problem("That isn't a project name.")
    return f"{PROJECTS}/{slug}"
def info(slug):
    try: return json.load(open(f"{STATE}/{slug}.json", encoding="utf-8"))
    except (OSError, ValueError): raise Problem("That project isn't here any more.")
def note(slug, /, **kw):
    os.makedirs(STATE, exist_ok=True); f = f"{STATE}/{slug}.json"; m = (json.load(open(f, encoding="utf-8")) if os.path.exists(f) else {}) | kw
    with open(f + ".part", "w", encoding="utf-8") as o: json.dump(m, o, ensure_ascii=False)
    os.replace(f + ".part", f); return m
def projects():
    out = []
    for f in os.listdir(STATE) if os.path.isdir(STATE) else []:
        if f.endswith(".json") and os.path.isdir(f"{PROJECTS}/{f[:-5]}"):
            try: out.append(info(f[:-5]))
            except Problem: pass
    return sorted(out, key=lambda m: -m.get("time", 0))

def slugify(name):
    s = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:32].strip("-"); return s if SLUG.fullmatch(s) else ("app-" + s).strip("-") if s else "my-app"
def free(slug):
    n, s = 1, slug
    while os.path.exists(f"{PROJECTS}/{s}") or os.path.exists(f"{STATE}/{s}.json"): n += 1; s = f"{slug}-{n}"
    return s
def git(d, *a, **k):
    """git, with nothing in the project able to make it run other programs"""
    return run("git", "-c", "core.hooksPath=/dev/null", "-c", "core.fsmonitor=false", "-c", "core.quotePath=false", "-C", d, *a, **k)

def new_app(name, idea):
    """A small working app to start from"""
    s = free(slugify(name)); d = folder(s); shutil.copytree(TEMPLATE, d); f = d + "/app.json"; m = json.load(open(f)); m |= {"name": name.strip()[:40] or "My app", "summary": idea.strip().split("\n")[0][:80], "author": author()}
    with open(f, "w", encoding="utf-8") as o: json.dump(m, o, indent=2, ensure_ascii=False)
    start(d); return note(s, slug=s, kind="app", title=m["name"], idea=idea, publish=s, time=time.time())

def improve_app(slug):
    """A copy of a community app to change and send back"""
    d0 = f"{APPS}/{slug}"; there = os.path.isdir(d0) and origin(slug) != "local"
    if not there: d0 = fetch(slug)
    s = free(slug); d = folder(s); shutil.copytree(d0, d); start(d); m = manifest(d); return note(s, slug=s, kind="app", title=m["name"], idea="", publish=slug, improves=True, time=time.time())

def start(d):
    git(d, "init", "-q", "-b", "main"); git(d, "add", "-A"); git(d, "-c", "user.name=PaneOS", "-c", "user.email=paneos@localhost", "commit", "-q", "-m", "Start")

def new_change(title, idea, helps):
    """PaneOS's own source, without the big pictures and videos"""
    s = free(slugify("paneos-" + title)); d = folder(s); os.makedirs(PROJECTS, exist_ok=True); progress("project", "Getting PaneOS's source…")
    try:
        run("git", "clone", "-q", "--depth", "1", "--filter=blob:none", "--no-checkout", "--single-branch", "--branch", "main", f"{GIT}/{REPO}.git", d, timeout=300)
        git(d, "sparse-checkout", "set", "--no-cone", "/*", "!/icons/", "!/themes/", "!/overlay/usr/share/backgrounds/", "!/*.png", "!/*.jpg"); git(d, "checkout", "-q", "main", timeout=600)
    except Problem: shutil.rmtree(d, ignore_errors=True); raise Problem("PaneOS's source couldn't be downloaded. Check the internet connection.")
    return note(s, slug=s, kind="os", title=title, idea=idea, helps=helps, base=git(d, "rev-parse", "HEAD"), time=time.time())

def delete(slug): d = folder(slug); shutil.rmtree(d, ignore_errors=True); shutil.rmtree(f"{STATE}/{slug}", ignore_errors=True); os.path.exists(f"{STATE}/{slug}.json") and os.remove(f"{STATE}/{slug}.json")
def author(): return (run("git", "config", "--global", "user.name", ok=False) or os.environ.get("USER") or "").strip()[:60] or "A PaneOS user"

# ---- checking apps
def manifest(d):
    try: m = json.loads(read(d + "/app.json"))
    except (OSError, ValueError): raise Problem("app.json is missing or isn't valid JSON.")
    if not isinstance(m, dict): raise Problem("app.json must be an object.")
    for k, n in (("name", 40), ("summary", 80), ("author", 60), ("version", 20), ("license", 30)):
        if not isinstance(m.get(k), str) or not 0 < len(m[k].strip()) <= n or re.search(r"[\x00-\x1f\u202a-\u202e\u2066-\u2069]", m[k]): raise Problem(f"app.json needs “{k}”: plain text of up to {n} characters.")
    if m["license"] not in LICENSES: raise Problem("The license in app.json must be one of: " + ", ".join(LICENSES))
    p = m.setdefault("permissions", [])
    if not isinstance(p, list) or any(x not in PERMISSIONS for x in p): raise Problem("permissions in app.json can hold: " + ", ".join(PERMISSIONS))
    h = m.setdefault("hosts", [])
    if not isinstance(h, list) or len(h) > 20 or any(not isinstance(x, str) or not re.fullmatch(r"[a-z0-9-]+(\.[a-z0-9-]+)+", x) for x in h): raise Problem("hosts in app.json lists the sites the app uses, such as api.example.org.")
    if ("network" in p) != bool(h): raise Problem("An app that uses the internet needs both “network” under permissions and the sites it uses under “hosts”.")
    return m

def read(p, limit=1 << 20):
    """A project's file, never through a link that could point at something personal"""
    fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as f:
        s = os.fstat(fd)
        if not stat.S_ISREG(s.st_mode): raise OSError("not a file")
        if s.st_size > limit: raise Problem(f"{os.path.basename(p)} is over 1 MB.")
        return f.read()

def app_files(d):
    out = {}
    for r, D, F in os.walk(d):
        D[:] = sorted(x for x in D if x not in (".git", "__pycache__"))
        for x in [*D, *F]:
            if os.path.islink(f"{r}/{x}"): raise Problem(f"{x} is a link. Links aren't allowed in apps.")
        for x in sorted(F):
            n = os.path.relpath(f"{r}/{x}", d)
            if x.startswith("."): continue
            if not re.fullmatch(r"[\w./ -]+", n) or not x.lower().endswith(KINDS) and x != "LICENSE": raise Problem(f"{n}: apps can hold only {' '.join(KINDS)} files with plain names.")
            out[n] = read(f"{r}/{x}")
            if SECRET.search(out[n]): raise Problem(f"{n} seems to hold a password or key. Take it out before sharing.")
    if len(out) > 80 or sum(map(len, out.values())) > 3 << 20: raise Problem("An app can have up to 80 files and 3 MB.")
    return out

def check(d):
    """Raises a Problem worded for the person (and the AI) unless the app is ready to run and share"""
    m = manifest(d); F = app_files(d)
    for n in ("main.py", "icon.svg", "README.md"):
        if n not in F: raise Problem(f"{n} is missing.")
    for n, b in F.items():
        if n.endswith(".py"):
            try: compile(b, n, "exec")
            except (SyntaxError, ValueError) as e: raise Problem(f"{n}: {e}")
        if n.endswith(".svg"):
            if b"<!ENTITY" in b or b"<!DOCTYPE" in b: raise Problem(f"{n}: use plain SVG without a DOCTYPE.")
            try: ET.fromstring(b)
            except ET.ParseError as e: raise Problem(f"{n} isn't valid SVG: {e}")
    bad = storecheck.scan(F, m["hosts"])
    if bad: raise Problem("The community shelf's rules aren't met yet:\n" + "\n".join(f"- {n}{f', line {i}' if i else ''}: {w}." for n, i, w in bad[:15]))
    return m, F

def trial(d, seconds=5):
    """Starts the app on a hidden screen for a few seconds. Returns what went wrong, or an empty string."""
    m, _ = check(d)
    if not shutil.which("Xvfb"): return ""
    r, w = os.pipe(); x = subprocess.Popen(["Xvfb", "-displayfd", str(w), "-screen", "0", "1280x800x24", "-nolisten", "tcp"], pass_fds=[w], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True); os.close(w); old = {k: os.environ.pop(k, None) for k in ("DISPLAY", "XAUTHORITY")}
    try:
        n = os.read(r, 20).decode().strip()
        if not n: return "The hidden screen for testing didn't start."
        os.environ["DISPLAY"] = ":" + n
        with tempfile.TemporaryDirectory() as t:
            p = subprocess.Popen(app_box(d, m, t), stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, start_new_session=True)
            try: err = p.communicate(timeout=seconds)[1]; return f"It closed by itself after starting.\n{err[-1500:]}" if p.returncode else ""
            except subprocess.TimeoutExpired: os.killpg(p.pid, signal.SIGKILL); err = p.communicate()[1] or ""; i = err.find("Traceback (most recent"); return err[i:][-1500:] if i >= 0 else ""
    finally:
        os.close(r); x.kill(); x.wait(); os.environ.pop("DISPLAY", None); os.environ.update({k: v for k, v in old.items() if v is not None})

# ---- the community shelf: folders under apps/ in PaneOS's repository, each merged by a maintainer
def ask(url, token=None, data=None, method=None, raw=False, again=False):
    h = {"User-Agent": "PaneOS", "Accept": "application/vnd.github+json"} | ({"Authorization": "Bearer " + token} if token else {})
    try:
        with urllib.request.urlopen(urllib.request.Request(url, data=None if data is None else json.dumps(data).encode(), headers=h, method=method), timeout=40) as r: b = r.read(8 << 20); return b if raw else json.loads(b) if b else None
    except urllib.error.HTTPError as e:
        t = e.read().decode(errors="replace")
        try: j = json.loads(t); t = "; ".join([j.get("message", "")] + [x.get("message", "") for x in j.get("errors", []) if isinstance(x, dict)])
        except (ValueError, AttributeError): pass
        x = Problem(f"GitHub answered: {t[:300] or e.code}"); x.code = e.code; raise x from None
    except (OSError, ValueError):
        if data is None and method is None and not again: time.sleep(2); return ask(url, token, raw=raw, again=True)   # a dropped connection
        x = Problem("GitHub can't be reached. Check the internet connection."); x.code = 0; raise x from None

def listed():
    """The list of the shelf's files as git gives it. GitHub answers only 60 questions an hour for everyone behind one internet connection, but git isn't counted."""
    with tempfile.TemporaryDirectory() as t:
        run("git", "clone", "-q", "--bare", "--depth", "1", "--filter=tree:0", "--single-branch", "--branch", "main", f"{GIT}/{REPO}.git", t + "/r", timeout=60); L = run("git", "-C", t + "/r", "ls-tree", "-r", "-t", "-z", "main:apps", timeout=60)
    return [dict(zip(("mode", "type", "sha"), m.split())) | {"path": p} for m, _, p in (x.partition("\t") for x in (L if isinstance(L, str) else L.stdout).split("\0") if x)]

def shelf(fresh=False):
    """{slug: {version, files, name, summary, …}} of the community apps, kept for half an hour"""
    f = CACHE + "/community.json"
    try:
        if not fresh and time.time() - os.path.getmtime(f) < 1800: return json.load(open(f, encoding="utf-8"))
    except (OSError, ValueError): pass
    try: old = json.load(open(f, encoding="utf-8"))
    except (OSError, ValueError): old = {}
    try: T = ask(f"{API}/repos/{REPO}/git/trees/main:apps?recursive=1"); T = T["tree"] if isinstance(T, dict) and isinstance(T.get("tree"), list) else []
    except Problem as e:
        if e.code == 404: return {}
        try:
            if e.code not in (403, 429): raise
            T = listed()
        except Problem:
            if old: return old
            raise
    out = {}
    for t in T:
        s, _, n = t["path"].partition("/")
        if not SLUG.fullmatch(s): continue
        if t["type"] == "tree" and not n: out.setdefault(s, {"files": {}})["version"] = t["sha"]
        elif t["type"] == "blob" and n and t.get("mode") != "120000": out.setdefault(s, {"files": {}})["files"][n] = t["sha"]
    for s, a in list(out.items()):
        if old.get(s, {}).get("version") == a.get("version") and old[s].get("name"): out[s] = old[s]; continue
        try:
            with tempfile.TemporaryDirectory() as t:
                open(t + "/app.json", "wb").write(blob(s, "app.json", a["files"]["app.json"])); m = manifest(t)
            icon = f"{CACHE}/icons/community-{s}-{a['version'][:12]}.svg"; os.makedirs(CACHE + "/icons", exist_ok=True); open(icon, "wb").write(blob(s, "icon.svg", a["files"]["icon.svg"])); a |= {k: m[k] for k in ("name", "summary", "author", "permissions", "hosts", "license")} | {"icon": icon}
        except (Problem, KeyError, OSError): del out[s]
    os.makedirs(CACHE, exist_ok=True); json.dump(out, open(f, "w", encoding="utf-8")); return out

def blob(slug, name, sha):
    """One file of the shelf, accepted only if it is exactly the listed version"""
    b = ask(f"{RAW}/{REPO}/main/apps/{slug}/{urllib.parse.quote(name)}", raw=True)
    if hashlib.sha1(b"blob %d\0" % len(b) + b, usedforsecurity=False).hexdigest() != sha: raise Problem("The app changed while it was being downloaded. Try again in a few minutes.")
    return b

def fetch(slug):
    a = shelf(True).get(slug)
    if not a: raise Problem("That app isn't on the community shelf.")
    t = tempfile.mkdtemp(prefix="paneos-app-")
    for i, (n, sha) in enumerate(a["files"].items()):
        p = os.path.normpath(f"{t}/{n}")
        if not p.startswith(t + "/"): raise Problem("That app has a file with an odd name.")
        os.makedirs(os.path.dirname(p), exist_ok=True); progress("app-community." + slug, "Downloading…", i / len(a["files"])); open(p, "wb").write(blob(slug, n, sha))
    check(t); return t

def origin(slug):
    try: return open(f"{APPS}/{slug}.from").read().strip()
    except OSError: return None
def installed(): return {f[:-5] for f in os.listdir(APPS) if f.endswith(".from")} if os.path.isdir(APPS) else set()

def place(d, slug, version):
    """Puts an app's checked files in their place and in the Start menu"""
    m, F = check(d); t = f"{APPS}/{slug}"; shutil.rmtree(t + ".new", ignore_errors=True)
    for n, b in F.items(): os.makedirs(os.path.dirname(f"{t}.new/{n}"), exist_ok=True); open(f"{t}.new/{n}", "wb").write(b)
    shutil.rmtree(t, ignore_errors=True); os.rename(t + ".new", t); open(t + ".from", "w").write(version); k = HOME + "/.local/share/applications"; os.makedirs(k, exist_ok=True); e = lambda s: s.replace("\\", "\\\\")
    with open(f"{k}/community.{slug}.desktop", "w", encoding="utf-8") as o: o.write(f"[Desktop Entry]\nType=Application\nName={e(m['name'])}\nComment={e(m['summary'])}\nExec=paneos-app run {slug}\nIcon={t}/icon.svg\nStartupWMClass=community.{slug}\nCategories=Utility;\n")
    run("update-desktop-database", "-q", k, ok=False); return m

def install(slug):
    if origin(slug) == "local": raise Problem("An app you made yourself has this name. Remove it first.")
    t = fetch(slug)
    try: return place(t, slug, shelf()[slug]["version"])
    finally: shutil.rmtree(t, ignore_errors=True)
def add_mine(slug):
    p = info(slug)["publish"]
    if (origin(p) or "local") != "local" and not info(slug).get("improves"): raise Problem("A community app has this name. Rename yours first.")
    return place(folder(slug), p, "local")
def remove(slug):
    if slug not in installed(): raise Problem("That app isn't installed.")
    shutil.rmtree(f"{APPS}/{slug}", ignore_errors=True); os.remove(f"{APPS}/{slug}.from"); f = f"{HOME}/.local/share/applications/community.{slug}.desktop"; os.path.exists(f) and os.remove(f)
def updates(): S = shelf(); return [{"id": "community." + s, "name": S[s]["name"]} for s in sorted(installed()) if s in S and origin(s) not in ("local", S[s]["version"])]
def card(slug, a): return {"id": "community." + slug, "name": a["name"], "summary": a["summary"], "developer": a["author"], "icon": a["icon"], "verified": False, "community": True, "open_source": True, "can_use": uses(a), "installs_last_month": 0, "installed": slug in installed()}
def uses(a): return ", and ".join(PERMISSIONS[p] + (f" ({', '.join(a.get('hosts') or [])})" if p == "network" else "") for p in a.get("permissions", [])) or "nothing but its own folder"
def cards(): return [card(s, a) for s, a in sorted(shelf().items(), key=lambda x: x[1]["name"].lower())]
def find(q):
    W = [w for w in re.findall(r"\w+", q.lower()) if len(w) > 2 and w not in ("app", "the", "and", "for")]; S = shelf()
    return [card(s, a) for s, a in S.items() if W and all(w.rstrip("s") in f"{s} {a['name']} {a['summary']}".lower() for w in W)][:3]

def open_installed(slug):
    d = f"{APPS}/{slug}"; m = manifest(d); k = f"{KEEP}/{slug}"; os.makedirs(k, exist_ok=True); return app_box(d, m, k, ["--setenv", "PANEOS_APP", slug])

# ---- trying a project
def try_app(slug):
    d = folder(slug); m, _ = check(d); k = f"{STATE}/{slug}/try"; os.makedirs(k, exist_ok=True); return app_box(d, m, k, ["--setenv", "PANEOS_APP", info(slug)["publish"]])

def programs(slug):
    """The PaneOS programs a change touches, which can be tried in a window without installing anything"""
    C = changed(slug); P = [n.rsplit("/", 1)[1] for n in C if re.fullmatch(r"overlay/usr/bin/paneos-[a-z]+", n) and C[n] is not None]
    if any(n.startswith("overlay/usr/lib/paneos/") for n in C) and "paneos-assistant" not in P: P.append("paneos-assistant")
    return [p for p in P if p not in ("paneos-install", "paneos-corners", "paneos-live", "paneos-app")]

def try_change(slug, program):
    """Runs one changed program over an unchanged copy of the system, with an empty home folder, so nothing on this computer changes"""
    if program not in programs(slug): raise Problem("That program can't be tried here.")
    k = f"{STATE}/{slug}/try"; os.makedirs(k, exist_ok=True); o = f"{STATE}/{slug}/layer"; shutil.rmtree(o, ignore_errors=True)
    for n, b in changed(slug).items():
        if n.startswith("overlay/usr/") and b is not None: f = f"{o}/{n[12:]}"; os.makedirs(os.path.dirname(f), exist_ok=True); open(f, "wb").write(b); os.chmod(f, 0o700)
    return base() + screen() + ["--overlay-src", "/usr", "--overlay-src", o, "--ro-overlay", "/usr", "--bind", k, "/home/me", "--setenv", "HOME", "/home/me", "--setenv", "XDG_CURRENT_DESKTOP", "XFCE", "--chdir", "/home/me", "sh", "-c", 'cp -rn /etc/skel/. . 2>/dev/null; exec dbus-run-session -- "/usr/bin/$0"', program]

# ---- what changed, and sending it
def changed(slug):
    """{path in the repository: contents, or None when deleted}"""
    m = info(slug); d = folder(slug)
    if m["kind"] == "app":
        F = {f"apps/{m['publish']}/{n}": b for n, b in check(d)[1].items()}
        if m.get("improves"): F |= {f"apps/{m['publish']}/{n}": None for n in git(d, "ls-files").splitlines() if f"apps/{m['publish']}/{n}" not in F}
        return F
    out = {}
    for l in git(d, "status", "--porcelain=v1", "-z", "-uall", "--no-renames").split("\0"):
        l = l if l[2:3] == " " else " " + l   # run() trims the first line's leading space
        n = l[3:]
        if not n: continue
        p = f"{d}/{n}"
        if n.startswith(".github/") or n.startswith(".git"): raise Problem(f"{n}: how PaneOS is built on GitHub can't be changed from here.")
        if os.path.lexists(p):
            if os.path.islink(p): raise Problem(f"{n} is a link. Links can't be sent from here.")
            out[n] = read(p)
            if SECRET.search(out[n]): raise Problem(f"{n} seems to hold a password or key. Take it out before sharing.")
        else: out[n] = None
    if len(out) > 60: raise Problem("This change touches more than 60 files. Smaller changes are easier to review.")
    return out

def difference(slug):
    d = folder(slug); git(d, "add", "-A", "-N"); return git(d, "diff", "--no-ext-diff", "--no-textconv", "--no-color", "HEAD")

def ready(slug):
    """Checks the project and says what will be sent"""
    m = info(slug); F = changed(slug)
    if m["kind"] == "app":
        t = trial(folder(slug))
        if t: raise Problem("The app has a problem when it starts:\n" + t)
        return {"files": list(F), "difference": difference(slug), "care": [], "manifest": manifest(folder(slug))}
    if not F: raise Problem("Nothing has changed yet.")
    for n, b in F.items():
        if b and (n.endswith(".py") or b.startswith(b"#!/usr/bin/python3")):
            try: compile(b, n, "exec")
            except (SyntaxError, ValueError) as e: raise Problem(f"{n}: {e}")
        if b and re.match(rb"#!/bin/(ba)?sh", b):
            r = subprocess.run(["bash", "-n"], input=b, capture_output=True)
            if r.returncode: raise Problem(f"{n}: {r.stderr.decode(errors='replace')[:300]}")
    return {"files": list(F), "difference": difference(slug), "care": [n for n in F if sensitive(n)]}
def sensitive(n): return bool(re.search(r"polkit|sudoers|systemd|/admin$|/refresh$|workshop\.py|shell/|assistant/|sources-|base\.sh|image\.sh|paneos-install|apt/", n))

def token():
    t = run("gh", "auth", "token", "--hostname", "github.com", ok=False)
    return t if t.startswith("gh") else None

def sign_in(show):
    """GitHub's own sign-in, in the browser. show(code) is called with the code to type there."""
    p = subprocess.Popen(["gh", "auth", "login", "--hostname", "github.com", "--git-protocol", "https", "--web", "--skip-ssh-key"], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=os.environ | {"BROWSER": "/bin/true", "GH_BROWSER": "/bin/true", "GH_PROMPT_DISABLED": "1", "NO_COLOR": "1"}); out = ""
    for l in p.stdout:
        out += l; c = re.search(r"\b([A-Z0-9]{4}-[A-Z0-9]{4})\b", l)
        if c: show(c[1], p)
    if p.wait() or not token(): raise Problem("GitHub sign-in didn't finish. " + out.strip().split("\n")[-1][:200])

def me(t): return ask(f"{API}/user", t)["login"]

def body(m, words, model, care):
    b = [words.strip(), ""]
    if m["kind"] == "os": b += ["### Who this helps", (m.get("helps") or "").strip() or "Not said", ""]
    else: b += [f"### {'A change to' if m.get('improves') else 'A new'} community app", f"`apps/{m['publish']}`, which can use {uses(m['manifest'])}.", ""]
    if care: b += ["### Please look closely at", *[f"- `{n}`" for n in care], ""]
    return "\n".join(b + ["---", f"Made with Create in PaneOS: written with opencode{f' ({model})' if model else ''}, then tried and sent by the person opening this pull request."])

def send(slug, title, words, model=""):
    """Opens a pull request from the person's own copy of the repository, or updates the one that is open. Returns its address."""
    t = token()
    if not t: raise Problem("Sign in to GitHub first.")
    m = info(slug); F = changed(slug); R = f"{API}/repos/{REPO}"; say = lambda x, p: progress("send", x, p)
    if m["kind"] == "app": m["manifest"] = manifest(folder(slug))
    if not F: raise Problem("Nothing has changed yet.")
    say("Signing in…", .05); who = me(t); say("Making your copy of PaneOS on GitHub…", .1)
    if who.lower() == REPO.split("/")[0].lower(): fork = REPO
    else:
        fork = ask(f"{R}/forks", t, {"default_branch_only": True})["full_name"]
        for _ in range(40):
            try: ask(f"{API}/repos/{fork}/git/ref/heads/main", t); break
            except Problem as e:
                if e.code not in (404, 409): raise
                time.sleep(1.5)
        else: raise Problem("GitHub is still making your copy of PaneOS. Try again in a minute.")
        try: ask(f"{API}/repos/{fork}/merge-upstream", t, {"branch": "main"})
        except Problem: pass
    K = f"{API}/repos/{fork}/git"; base_sha = m.get("base") or ask(f"{R}/git/ref/heads/main", t)["object"]["sha"]; tree = ask(f"{K}/commits/{base_sha}", t)["tree"]["sha"]; E = []
    for i, (n, b) in enumerate(F.items()):
        say("Sending the files…", .2 + .6 * i / len(F)); mode = "100755" if b and b.startswith(b"#!") else "100644"
        E.append({"path": n, "mode": mode, "type": "blob", "sha": None if b is None else ask(f"{K}/blobs", t, {"content": base64.b64encode(b).decode(), "encoding": "base64"})["sha"]})
    if m["kind"] == "app" and m.get("improves"):   # deletions of files that are no longer in the repository would be refused
        try: have = {x["path"] for x in ask(f"{R}/git/trees/main:apps/{m['publish']}?recursive=1", t)["tree"]}
        except Problem: have = set()
        E = [x for x in E if x["sha"] or x["path"].split("/", 2)[2] in have]
    say("Opening the pull request…", .85); c = ask(f"{K}/commits", t, {"message": title, "tree": ask(f"{K}/trees", t, {"base_tree": tree, "tree": E})["sha"], "parents": [base_sha]})["sha"]; br = m.get("branch") or f"{m['kind']}-{slug}-{int(time.time()) % 100000}"
    try: ask(f"{K}/refs", t, {"ref": "refs/heads/" + br, "sha": c})
    except Problem as e:
        if e.code != 422: raise
        ask(f"{K}/refs/heads/{br}", t, {"sha": c, "force": True}, "PATCH")
    note(slug, branch=br); text = body(m, words, model, [n for n in F if sensitive(n)]); head = f"{fork.split('/')[0]}:{br}"
    for p in ask(f"{R}/pulls?state=open&head={urllib.parse.quote(head)}", t): u = p["html_url"]; ask(f"{R}/pulls/{p['number']}", t, {"title": title, "body": text}, "PATCH"); break
    else: u = ask(f"{R}/pulls", t, {"title": title, "head": head, "base": "main", "body": text, "maintainer_can_modify": True})["html_url"]
    if not u.startswith("https://github.com/") and "PANEOS_GITHUB_API" not in os.environ: raise Problem("GitHub gave an unexpected answer.")
    note(slug, sent=u); return u

# SPDX-License-Identifier: GPL-3.0-or-later
"""Which graphics cards this computer has, and whether each has the right, current driver. NVIDIA's comes from Ubuntu, whose ubuntu-drivers
knows which version fits which card; AMD's and Intel's are part of the system, with a few extra parts for video and computing."""
import glob, os, re, subprocess
SYS = os.environ.get("UBUNTU_DRIVERS_SYS_DIR") or "/sys"; MAKERS = {"10de": "NVIDIA", "1002": "AMD", "8086": "Intel"}
EXTRAS = {"AMD": ["mesa-vulkan-drivers", "libgl1-mesa-dri", "mesa-opencl-icd"], "Intel": ["mesa-vulkan-drivers", "libgl1-mesa-dri", "mesa-opencl-icd", "intel-media-va-driver"]}   # as in admin
def sh(*a):
    try: return subprocess.run(a, capture_output=True, text=True, timeout=90, env=os.environ | {"LC_ALL": "C.UTF-8"}).stdout
    except (OSError, subprocess.TimeoutExpired): return ""
def read(f):
    try: return open(f).read().strip()
    except OSError: return ""

def cards():
    """[{maker, name, driver}] of every graphics card"""
    out = []
    for d in sorted(glob.glob(SYS + "/bus/pci/devices/*") or glob.glob(SYS + "/devices/pci*/*")):
        m = re.match(r"pci:v0000(\w{4})d0000(\w{4})sv\w+bc03", read(d + "/modalias"))
        if not m: continue
        v, p = m[1].lower(), m[2].lower(); n = next((l.split("\t", 1)[1] for l in sh("lspci", "-vmm", "-d", f"{v}:{p}").splitlines() if l.startswith("Device:")), "") or name(v, p)
        maker = MAKERS.get(v, ""); n = (re.search(r"\[(.+)\]", n) or [0, n])[1]; n = re.sub(r"\s*\[?[0-9a-f]{4}\]?$", "", n) if not maker else n; b = d + "/driver"
        out.append({"maker": maker, "name": " ".join(x for x in (maker, n) if x) or "Unknown graphics card", "driver": os.path.basename(os.path.realpath(b)) if os.path.exists(b) else ""})
    return out
def name(v, p):
    f = False
    for l in open("/usr/share/misc/pci.ids", encoding="utf-8", errors="replace") if os.path.exists("/usr/share/misc/pci.ids") else []:
        if l[:4].lower() == v and l[4:5] == " ": f = True
        elif f and l.startswith("\t" + p): return l.strip()[6:]
        elif f and l[0] not in "\t#\n": break
    return ""
def fit():
    """The NVIDIA driver Ubuntu recommends for the card in this computer"""
    m = re.search(r"^driver\s*:\s*(nvidia-driver-\d+(?:-open)?) .*\brecommended\b", sh("ubuntu-drivers", "devices"), re.M); return m[1] if m else None
def versions(names):
    """{package: (installed version or None, available version)}"""
    out, n = {}, None
    for l in sh("apt-cache", "policy", *names).splitlines():
        if l and l[0] != " ": n = l.rstrip(":")
        elif l.startswith("  Installed:"): out[n] = (None if "(none)" in l else l.split()[1], None)
        elif l.startswith("  Candidate:"): out[n] = (out[n][0], l.split()[1])
    return out

def check(c):
    """What to tell the person about a card: state is ok, get (something to install), restart or old; job is what admin should do"""
    if c["maker"] == "NVIDIA":
        p = fit(); have = [x for x in sh("dpkg-query", "-W", "-f", "${db:Status-Abbrev}${Package}\n", "nvidia-driver-*").split("\n") if x.startswith("ii")]; have = have[0][3:].strip() if have else None
        if not p: return {"state": "ok", "text": "NVIDIA's driver is working."} if c["driver"] == "nvidia" else {"state": "old", "text": "NVIDIA no longer makes drivers for this card that work with current systems. The built-in one is in use: fine for everyday work, slow for games and video editing."}
        n = p.split("-")[2]; v = versions([p]).get(p, (None, None))
        if have != p: return {"state": "get", "job": "nvidia", "text": f"Driver {n} is the newest one that fits this card." + (f" You have {have.split('-')[2]}." if have else " The slow built-in driver is in use."), "do": f"{'Update to' if have else 'Install'} driver {n}"}
        if v[0] != v[1]: return {"state": "get", "job": "nvidia", "text": f"Driver {n} is installed, and there is an update.", "do": "Update"}
        return {"state": "ok", "text": f"NVIDIA driver {v[0].split('-')[0]}, the newest that fits this card, is working."} if c["driver"] == "nvidia" else {"state": "restart", "text": f"Driver {n} is installed. Restart the computer to use it."}
    if c["maker"] in EXTRAS:
        V = versions(EXTRAS[c["maker"]]); new = [p for p, (i, a) in V.items() if a and a != "(none)" and i != a]
        if not c["driver"]: return {"state": "old", "text": "The system has no driver for this card yet. Install all updates and restart; very new cards sometimes need a newer kernel."}
        if new: return {"state": "get", "job": c["maker"].lower(), "text": "The driver is part of the system and working. " + ("There are updates for it." if all(V[p][0] for p in new) else "The parts for faster video and for computing apps, such as video editors, aren't installed yet."), "do": "Update" if all(V[p][0] for p in new) else "Add them"}
        return {"state": "ok", "text": "The driver is part of the system, working and up to date."}
    return {"state": "ok", "text": "This is a virtual machine's display or a basic adapter. It needs no driver."}
def needs(): return next((c for c in cards() if c["maker"] == "NVIDIA" and check(c)["state"] == "get"), None)

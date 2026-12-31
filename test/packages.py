#!/usr/bin/python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Checks what goes into the ISO, after image.sh. Usage: packages.py ROOT MANIFEST SOURCES_OUT
1. Open dependencies: every package comes from Ubuntu's open archives (main or universe), or is one of the few named below, all with public source.
   Writes where each one's source is to SOURCES_OUT. Firmware is the exception: devices need it, and most of it exists only in compiled form.
2. Known threats: looks up every package in the public OSV database (osv.dev) and stops the build if a security fix is out that isn't in the ISO."""
import json, os, re, shutil, subprocess, sys, tempfile, time, urllib.request
root, manifest, out = sys.argv[1:]; ECO = "Ubuntu:26.04:LTS"
OTHER = {"artcraft-launcher": "https://github.com/storytold/craft-launcher", "brave-browser": "https://github.com/brave/brave-browser", "brave-keyring": "https://github.com/brave/brave-core", "rustyfiles": "https://github.com/gelenmedya/rustyfiles"}
EXTRA = [("opencode", "opencode-ai", "https://github.com/anomalyco/opencode"), ("Fluent icon theme", None, "https://github.com/vinceliuice/Fluent-icon-theme"), ("Fluent GTK theme", None, "https://github.com/vinceliuice/Fluent-gtk-theme")]
P = [l.rstrip("\n").split("\t") for l in open(manifest)]; bad = []
# fresh package lists, fetched by this machine's apt for the system in ROOT, and kept out of ROOT
T = tempfile.mkdtemp(); os.makedirs(T + "/lists/partial"); r_ = os.path.abspath(root); shutil.copytree(r_ + "/etc/apt", T + "/apt", symlinks=True, ignore=shutil.ignore_patterns("*brave*"))   # Brave is in OTHER
APT = [x for o in (f"Dir::Etc={T}/apt", f"Dir::State::lists={T}/lists", f"Dir::State::status={r_}/var/lib/dpkg/status", f"Dir::Cache={T}", "APT::Sandbox::User=root", "Acquire::Languages=none") for x in ("-o", o)]
subprocess.run(["apt-get", *APT, "-qq", "update"], check=True)
where = {}; ubuntu = 0
for i in range(0, len(P), 200):
    n = None
    for l in subprocess.run(["apt-cache", *APT, "policy", *[p[0] for p in P[i:i + 200]]], capture_output=True, text=True, check=True, env={"LC_ALL": "C", "PATH": "/usr/sbin:/usr/bin:/sbin:/bin"}).stdout.splitlines():
        if l and not l[0].isspace(): n = l.rstrip(":"); mine = False
        elif l.startswith(" ***"): mine = True
        elif l.startswith("     ") and not l.startswith("        "): mine = False
        elif mine and "://" in l: where.setdefault(n, set()).add(l.split()[2])
        elif mine and "/var/lib/dpkg/status" in l: where.setdefault(n, set())
with open(out, "w") as o:
    o.write("# Where the source of everything in PaneOS is. PaneOS itself: https://github.com/adclose/paneos\n# package\tversion\tsource\n")
    for b, v, s, sv in P:
        n = b.split(":")[0]; w = where.get(b) or where.get(n) or set(); comp = {x.split("/")[1] for x in w if x.startswith("resolute") and "/" in x}
        if n in OTHER: u = OTHER[n]
        elif comp & {"main", "universe"}: ubuntu += 1; u = f"https://launchpad.net/ubuntu/+source/{s}/{sv}"
        elif not w: u = f"https://launchpad.net/ubuntu/+source/{s}/{sv}"; bad.append(f"{b} {v}: no archive offers this version any more, so an update is out") if n not in OTHER else None
        else: u = "?"; bad.append(f"{b}: comes from {', '.join(sorted(w))}, not from Ubuntu's open archives")
        o.write(f"{b}\t{v}\t{u}\n")
    for n, _, u in EXTRA: o.write(f"{n}\t\t{u}\n")
print(f"{len(P)} packages, sources listed in {out}")
old = [x for x in bad if "an update is out" in x]; hard = [x for x in bad if x not in old]
for x in old[:10]: print("::warning::" + x)
if len(old) > 25: hard.append(f"{len(old)} packages aren't in the archives' lists, so their source can't be confirmed")   # a few may have been updated since the ISO was made
print(f"{ubuntu} confirmed in Ubuntu's open archives, {sum(p[0].split(':')[0] in OTHER for p in P)} from elsewhere with public source, {len(old)} updated since")

def ask(url, d):
    for wait in (3, 10, 30, None):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, data=json.dumps(d).encode(), headers={"Content-Type": "application/json"}), timeout=90) as r: return json.load(r)
        except OSError:
            if wait is None: raise
            time.sleep(wait)
S = sorted({(s, sv) for _, _, s, sv in P if s not in OTHER}); Q = [{"package": {"ecosystem": ECO, "name": s}, "version": v} for s, v in S]
oc = re.search(r"OPENCODE=([\d.]+)", open("image.sh").read()); Q.append({"package": {"ecosystem": "npm", "name": "opencode-ai"}, "version": oc[1]}); S.append(("opencode-ai", oc[1])); fix, wait, npm = [], 0, []
for i in range(0, len(Q), 500):
    for (s, v), r in zip(S[i:i + 500], ask("https://api.osv.dev/v1/querybatch", {"queries": Q[i:i + 500]})["results"]):
        ids = [x["id"] for x in r.get("vulns", [])]; usn = [x for x in ids if x.startswith("USN-")]; wait += sum(x.startswith("UBUNTU-CVE") for x in ids)
        if s == "opencode-ai": npm = ids
        elif usn: fix.append(f"{s} {v}: {', '.join(usn[:6])}")
print(f"known threats: {len(S)} sources looked up, {len(fix)} with a fix that isn't in the ISO, {wait} reports Ubuntu has no fix for yet")
hard += [f"security fix missing in {x}" for x in fix] + [f"opencode {oc[1]} has known problems: {', '.join(npm)}"] * bool(npm)
for x in hard: print("::error::" + x)
sys.exit(1 if hard else print("packages: ok"))

#!/usr/bin/python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Checks a copy of this repository on GitHub: shelf.py FOLDER [CHANGED_FILES_LIST]
Every community app is checked with the store's rules and started in its sandbox; nothing in the repository may hold a password or key;
and the pipeline may use only outside actions pinned to an exact version."""
import os, re, subprocess, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "overlay/usr/lib/paneos"))
import workshop as w
d = os.path.abspath(sys.argv[1]); bad = []; error = lambda f, t: (bad.append(f), print(f"::error file={f}::" + t.replace("%", "%25").replace("\n", "%0A")))
for s in sorted(os.listdir(d + "/apps")):
    p = f"{d}/apps/{s}"; f = f"apps/{s}"
    if s == "README.md": continue
    if not os.path.isdir(p) or os.path.islink(p) or not w.SLUG.fullmatch(s) or len(s) > 40: error(f, "Each app is a folder named with small letters, digits and hyphens."); continue
    try:
        for r, _, F in os.walk(p):
            for x in F:
                if x.startswith("."): raise w.Problem(f"{x}: hidden files aren't allowed in apps.")
        m, F = w.check(p); e = w.trial(p, 8)
        if e: raise w.Problem("It has a problem when it starts:\n" + e)
        print(f"{f}: ok. {m['name']} {m['version']} by {m['author']}, {m['license']}, {len(F)} files, can use {w.uses(m)}")
    except w.Problem as e: error(f, str(e))
if len(sys.argv) > 2:
    C = open(sys.argv[2]).read().split("\n"); A = {c.split("/")[1] for c in C if c.count("/") > 1 and c.startswith("apps/")}
    if len(A) > 1 or A and any(c and not c.startswith("apps/") for c in C): print("::warning::This changes an app and something else. One app at a time is easier to review.")
    for c in C:
        if w.sensitive(c) or c.startswith(".github/"): print(f"::warning file={c}::This file protects the system. Please review it closely.")
for f in subprocess.run(["git", "-C", d, "ls-files", "-z"], capture_output=True, text=True, check=True).stdout.split("\0"):
    p = f"{d}/{f}"
    if not f or os.path.islink(p) or not os.path.isfile(p) or os.path.getsize(p) > 4 << 20: continue
    b = open(p, "rb").read()
    if w.SECRET.search(b): error(f, "This seems to hold a password or key.")
    if f.startswith(".github/workflows/"):
        for u in re.findall(r"uses:\s*([^\s,}#]+)", b.decode()):
            if not u.startswith("./") and not re.search(r"@[0-9a-f]{40}$", u): error(f, f"{u} must be pinned to an exact version (a 40-digit commit).")
sys.exit(1 if bad else print("shelf: ok"))

#!/usr/bin/python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Checks Create inside the built system, as an ordinary user: create.py [REPO], where REPO is a copy of this repository.
The sandboxes keep AI-written code away from personal files and the internet; the shelf and pull requests work against a stand-in GitHub."""
import base64, hashlib, http.server, json, os, shutil, subprocess, sys, tempfile, threading, urllib.parse
REPO = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else "/tmp/at/repo"; T = tempfile.mkdtemp(); PORT = 4720
os.environ |= {"PANEOS_GITHUB_API": f"http://127.0.0.1:{PORT}", "PANEOS_GITHUB_RAW": f"http://127.0.0.1:{PORT}/raw", "PANEOS_GITHUB_GIT": f"file://{T}/git"}; sys.dont_write_bytecode = True; sys.path.insert(0, "/usr/lib/paneos")
import workshop as w
sh = lambda b: hashlib.sha1(b"blob %d\0" % len(b) + b, usedforsecurity=False).hexdigest()
APP = {n: open(f"{REPO}/apps/focus-timer/{n}", "rb").read() for n in os.listdir(REPO + "/apps/focus-timer")}; SENT = {"blobs": {}, "calls": [], "pulls": []}

class GitHub(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def out(self, d, code=200): b = d if isinstance(d, bytes) else json.dumps(d).encode(); self.send_response(code); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def go(self):
        n = int(self.headers.get("Content-Length") or 0); d = json.loads(self.rfile.read(n)) if n else None; p = urllib.parse.unquote(self.path); m = self.command; SENT["calls"].append((m, p, d))
        if p.startswith("/raw/"): return self.out(APP[p.split("/focus-timer/")[1]])
        if p.endswith("/git/trees/main:apps?recursive=1") and SENT.get("limit"): return self.out({"message": "API rate limit exceeded"}, 403)
        if p.endswith("/git/trees/main:apps?recursive=1"): return self.out({"tree": [{"path": "focus-timer", "type": "tree", "sha": "v" + sh(APP["app.json"])}] + [{"path": "focus-timer/" + n, "type": "blob", "mode": "100644", "sha": sh(b)} for n, b in APP.items()]})
        if p == "/user": return self.out({"login": "pat"})
        if p.endswith("/forks"): return self.out({"full_name": "pat/paneos"}, 202)
        if "/git/ref/heads/main" in p: return self.out({"object": {"sha": "base1"}})
        if p.endswith("/merge-upstream"): return self.out({})
        if p.endswith("/git/blobs"): b = base64.b64decode(d["content"]); SENT["blobs"][sh(b)] = b; return self.out({"sha": sh(b)}, 201)
        if "/git/commits/" in p: return self.out({"tree": {"sha": "tree0"}})
        if p.endswith(("/git/trees", "/git/commits")): return self.out({"sha": "new1"}, 201)
        if "/git/refs" in p: return self.out({}, 201)
        if "/pulls?" in p: return self.out(SENT["pulls"])
        if p.endswith("/pulls") and m == "POST": SENT["pulls"].append({"number": 7, "html_url": "https://github.com/adclose/paneos/pull/7"}); return self.out(SENT["pulls"][-1], 201)
        if "/pulls/7" in p: return self.out({})
        self.out({"message": "not found: " + p}, 404)
    do_GET = do_POST = do_PATCH = go
threading.Thread(target=http.server.ThreadingHTTPServer(("127.0.0.1", PORT), GitHub).serve_forever, daemon=True).start(); w.token = lambda: "gho_test"
def refused(f, *a):
    try: f(*a)
    except w.Problem as e: return str(e)
    raise SystemExit(f"{f.__name__}{a} should have been refused")
def inside(cmd, args): return subprocess.run([*cmd, *args], capture_output=True, text=True, timeout=60)

# the shelf
A = w.cards(); assert [a["id"] for a in A] == ["community.focus-timer"] and w.find("a focus timer app") and not w.find("photo editor")
w.install("focus-timer"); assert "focus-timer" in w.installed() and os.path.exists(w.HOME + "/.local/share/applications/community.focus-timer.desktop"); assert not w.updates()
keep = APP["README.md"]; APP["README.md"] = b"tampered"; good = w.shelf; w.shelf = lambda fresh=False: json.load(open(w.CACHE + "/community.json")); assert "changed" in refused(w.fetch, "focus-timer"); w.shelf = good; APP["README.md"] = keep

# the sandboxes
open(w.HOME + "/secret.txt", "w").write("private"); a = w.new_app("Stand Up: my app!", "Reminds me to stand up"); s = a["slug"]; d = w.folder(s); assert s == "stand-up-my-app", s
probe = "import os,sys,socket\nr=[]\nfor f in sys.argv[1:]:\n  try: open(f).read(); r.append('READ '+f)\n  except OSError: pass\ntry: socket.create_connection(('127.0.0.1',%d),2); r.append('NET')\nexcept OSError: pass\nfor t in ('/app/x','/usr/x','/etc/x'):\n  try: open(t,'w'); r.append('WROTE '+t)\n  except OSError: pass\nopen(os.path.expanduser('~/save.json'),'w').write('1')\nprint(r)" % PORT
m = w.manifest(d); k = tempfile.mkdtemp(); c = w.app_box(d, m, k)[:-1]; r = inside(c[:-1], ["/usr/bin/python3", "-c", probe, w.HOME + "/secret.txt", "/home/me/../" + os.path.basename(w.HOME) + "/secret.txt", "/run/user/%d/bus" % os.getuid()]); assert r.stdout.strip() == "[]", (r.stdout, r.stderr); assert os.path.exists(k + "/save.json")
os.makedirs(w.HOME + "/.local/share/opencode", exist_ok=True); K = w.HOME + "/.local/share/opencode/auth.json"; had = os.path.exists(K); had or open(K, "w").write("{}"); B = w.builder_box(s)
r = inside(B, ["sh", "-c", f"cat {w.HOME}/secret.txt; cat {K} >/dev/null && echo key; echo x > {d}/made.txt && echo wrote; echo x > {d}/.git/config && echo GITWRITE; ls /run/user 2>/dev/null"]); assert r.stdout.split() == ["key", "wrote"], (r.stdout, r.stderr)
r = inside(B, ["env", "PWD=" + d, "/usr/lib/paneos/shell/build/bash", "-c", f"cat {K} && echo KEY; echo y > made2.txt && echo wrote; echo y > /usr/y && echo SYS; python3 -c \"import socket; socket.create_connection(('127.0.0.1',{PORT}),2)\" 2>/dev/null && echo NET; env | grep -i opencode; paneos-app check ."]); assert "KEY" not in r.stdout and "NET" not in r.stdout and "SYS" not in r.stdout and "OPENCODE" not in r.stdout and "wrote" in r.stdout, (r.stdout, r.stderr); assert "is fine" in r.stdout, (r.stdout, r.stderr)
had or os.remove(K); os.remove(d + "/made.txt"); os.remove(d + "/made2.txt")

# the rules, and an app that breaks when it starts
M = d + "/main.py"; src = open(M).read(); open(M, "w").write(src + "\nimport requests\n"); assert "requests" in refused(w.check, d); open(M, "w").write(src.replace("window.show_all()", "window.nothing()")); assert "nothing" in w.trial(d); assert "nothing" in refused(w.ready, s); open(M, "w").write(src)
os.symlink(w.HOME + "/secret.txt", d + "/notes.txt"); assert "link" in refused(w.check, d); os.remove(d + "/notes.txt"); open(d + "/key.txt", "w").write("ghp_" + "a" * 36); assert "key" in refused(w.check, d); os.remove(d + "/key.txt")

# sharing an app, then an update to the same pull request
r = w.ready(s); assert sorted(r["files"]) == [f"apps/{s}/{n}" for n in ("README.md", "app.json", "icon.svg", "main.py")], r["files"]; u = w.send(s, "New app", "It helps", "Test AI"); assert u.endswith("/pull/7")
C = SENT["calls"]; t = next(x[2] for x in C if x[1].endswith("/git/trees")); assert {x["path"] for x in t["tree"]} == set(r["files"]) and t["base_tree"] == "tree0"; q = next(x[2] for x in C if x[1].endswith("/pulls") and x[0] == "POST"); assert q["head"].startswith("pat:app-stand-up") and q["base"] == "main" and "opencode (Test AI)" in q["body"] and "It helps" in q["body"]; n = len(SENT["pulls"]); w.send(s, "New app", "Better"); assert len(SENT["pulls"]) == n
w.add_mine(s); assert w.origin(s) == "local" and any(x["id"] == "community." + s and x["removable"] for x in __import__("system").list_apps()["apps"]); w.remove(s); assert s not in w.installed()
i = w.improve_app("focus-timer"); assert i["publish"] == "focus-timer" and w.manifest(w.folder(i["slug"]))["name"] == "Focus Timer"; assert not w.difference(i["slug"])

# a change to PaneOS
os.makedirs(T + "/git/adclose"); subprocess.run(["git", "clone", "-q", "--bare", REPO, T + "/git/adclose/paneos.git"], check=True); subprocess.run(["git", "-C", T + "/git/adclose/paneos.git", "config", "uploadpack.allowFilter", "true"], check=True)
# over GitHub's limit for people who aren't signed in, the same list comes from git
was = w.shelf(True); SENT["limit"] = True; os.remove(w.CACHE + "/community.json"); now = w.shelf(True); assert now["focus-timer"]["files"] == was["focus-timer"]["files"] and now["focus-timer"]["name"] == was["focus-timer"]["name"], now; SENT["limit"] = False; w.shelf(True)
o = w.new_change("bigger clock", "A bigger clock", "People who sit far away"); s = o["slug"]; d = w.folder(s); assert not os.path.exists(d + "/icons") and "Nothing has changed" in refused(w.ready, s)
f = d + "/overlay/usr/bin/paneos-assistant"; b = open(f).read(); open(f, "w").write(b.replace("What would you like to do?", "What shall we do?")); assert list(w.changed(s)) == ["overlay/usr/bin/paneos-assistant"] and w.programs(s) == ["paneos-assistant"]; assert "+" in w.difference(s) and w.ready(s)["care"] == []
r = inside(w.try_change(s, "paneos-assistant")[:-4], ["sh", "-c", f"grep -c 'What shall we do' /usr/bin/paneos-assistant; cat {w.HOME}/secret.txt; ls /usr/bin | wc -l"]); assert r.stdout.split()[0] == "1" and int(r.stdout.split()[1]) > 500, (r.stdout, r.stderr); assert "What shall" not in open("/usr/bin/paneos-assistant").read()
open(d + "/overlay/usr/lib/paneos/admin", "a").write("# x\n"); assert w.ready(s)["care"] == ["overlay/usr/lib/paneos/admin"]; os.makedirs(d + "/.github/workflows", exist_ok=True); open(d + "/.github/workflows/x.yml", "w").write("x"); assert "GitHub" in refused(w.ready, s); os.remove(d + "/.github/workflows/x.yml")
w.send(s, "Bigger clock", "Easier to read"); c = [x[2] for x in SENT["calls"] if x[1].endswith("/git/commits")][-1]; assert c["parents"] == [o["base"]]; q = [x[2] for x in SENT["calls"] if "/pulls" in x[1] and x[0] in ("POST", "PATCH")][-1]; assert "People who sit far away" in q["body"] and "admin" in q["body"]
for p in w.projects(): w.delete(p["slug"])
assert not w.projects(); w.remove("focus-timer"); os.remove(w.HOME + "/secret.txt"); shutil.rmtree(T); print("create: ok")

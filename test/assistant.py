#!/usr/bin/python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Checks the assistant inside the built system, as an ordinary user: assistant.py rules | store | ubuntu | vscode | graphics | resolve | live
rules: nothing changes without permission, even when the person's own opencode settings allow everything (uses fake-ai.py)
store: the real app store answers and its signing key works
ubuntu: apps from Ubuntu get into the Start menu with an icon, however they were installed, and leave it again
live:  a real free AI model turns a sentence into the right action"""
import json, os, subprocess, sys, threading, time
sys.path.insert(0, "/usr/lib/paneos"); sys.dont_write_bytecode = True
import opencode, system
def log(*a): sys.__excepthook__(*a); print("".join(open(opencode.DATA + "/opencode.log").readlines()[-40:])) if os.path.exists(opencode.DATA + "/opencode.log") else None
sys.excepthook = log
what = sys.argv[1]; HERE = os.path.dirname(os.path.abspath(__file__))

class Chat:
    """Asks one thing and records each request for permission and each result"""
    def __init__(self, reply, project=None): self.reply = reply; self.asked = []; self.results = []; self.text = ""; self.errors = []; self.idle = threading.Event(); self.agent = "builder" if project else "paneos"; self.s = opencode.Server(self.event, project); self.s.start()
    def event(self, e):
        t, p = e["type"], e["properties"]
        if t == "permission.asked": self.asked.append(p["permission"]); threading.Thread(target=self.s.api, args=("POST", f"/permission/{p['id']}/reply", {"reply": self.reply})).start()
        elif t == "message.part.updated" and p["part"]["type"] == "tool" and p["part"]["state"]["status"] in ("completed", "error"): self.results.append((p["part"]["tool"], p["part"]["state"].get("input"), p["part"]["state"]["status"]))
        elif t == "message.part.updated" and p["part"]["type"] == "text": self.text = p["part"].get("text") or self.text
        elif t == "session.error": self.errors.append(str(p.get("error"))[:300])
        elif t == "session.idle": self.idle.set()
    def ask(self, q, m, wait=120):
        self.asked.clear(); self.results.clear(); self.idle.clear(); i = self.s.session("test")
        self.s.api("POST", f"/session/{i}/prompt_async", {"agent": self.agent, "model": {"providerID": m[0], "modelID": m[1]}, "parts": [{"type": "text", "text": q}]}); done = self.idle.wait(wait); time.sleep(.5); return done

if what == "rules":
    fake = subprocess.Popen([sys.executable, HERE + "/fake-ai.py", "4700"]); F = "/tmp/paneos-bash-ran"
    if os.path.exists(F): os.remove(F)
    os.environ["PANEOS_ASSISTANT_CONFIG"] = json.dumps({"enabled_providers": ["local"], "provider": {"local": {"npm": "@ai-sdk/openai-compatible", "options": {"baseURL": "http://127.0.0.1:4700/v1"}, "models": {"test": {"name": "Test"}}}}}); m = ("local", "test")
    d = os.path.expanduser("~/.config/opencode"); os.makedirs(d, exist_ok=True); json.dump({"permission": "allow", "agent": {"paneos": {"permission": {"bash": "allow", "paneos_install_app": "allow", "paneos_change_setting": "allow"}}}}, open(d + "/opencode.json", "w"))
    try:
        c = Chat("reject")
        for q, tool in (("run a command", "bash"), ("make it dark", "paneos_change_setting"), ("install gimp", "paneos_install_app"), ("show errors", "paneos_recent_problems")):
            assert c.ask(q, m), q; assert c.asked == [tool], (q, c.asked); assert c.results and c.results[-1][2] == "error", (q, c.results)
        assert not os.path.exists(F); assert c.s.api("GET", "/path")["worktree"] == opencode.DATA, "opencode must not take the whole disk as its project"; assert c.ask("why is it slow", m) and c.asked == [] and c.results[-1][::2] == ("paneos_system_status", "completed"), c.results
        c.reply = "once"; assert c.ask("run a command", m) and c.asked == ["bash"] and os.path.exists(F); assert c.ask("run a command", m) and c.asked == ["bash"], "a second command must ask again"
        ran = open(F).read(); assert "OPENCODE" not in ran and "XDG_CONFIG_HOME=" + os.path.expanduser("~/.config") in ran, ran
        b = float(open(f"/proc/{c.s.proc.pid}/stat").read().split(")")[1].split()[11]); time.sleep(6); assert float(open(f"/proc/{c.s.proc.pid}/stat").read().split(")")[1].split()[11]) - b < 150, "opencode keeps the processor busy while idle"
        c.s.stop(); time.sleep(1); assert c.s.proc.poll() is not None
        for bad in (("install_app", {"id": "--help"}), ("install_app", {"id": "a;b"}), ("install_app", {"id": "apt.a;b"}), ("install_app", {"id": "apt.-oX"}), ("remove_app", {"id": "apt.--all"}), ("install_package", {"name": "-oX"}), ("change_setting", {"name": "volume", "value": "900"}), ("change_setting", {"name": "nothing", "value": "1"}), ("connect_wifi", {"name": "--x"}), ("system_status", {"x": 1})):
            try: system.call(*bad)
            except system.Problem: continue
            raise SystemExit(f"{bad} should have been refused")
    finally: fake.terminate(); os.remove(d + "/opencode.json")
elif what == "store":
    a = system.search_apps("gimp")["apps"]; print([(x["id"], x["verified"]) for x in a][:4]); assert any(x["id"] == "org.gimp.GIMP" for x in a)
    assert len(system.collection("popular")) > 5 and system.collection("trending") and system.collection("recently-added"); assert system.app_info("org.gimp.GIMP")["name"]; print(system.describe("install_app", {"id": "org.gimp.GIMP"}))
    system.flathub(); print(system.run("flatpak", "remote-info", "--user", "flathub", "org.gimp.GIMP", timeout=180).splitlines()[:3])
elif what == "ubuntu":
    # apps from Ubuntu: found, installed (one from the store, one as in a terminal), in the Start menu with an icon, and removed again
    import aptstore; sudo = ["sudo", "-n"]; system.refresh(); g = aptstore.good(); print(len(g), "picks"); assert len(g) > 25 and all(os.path.isfile(x["icon"]) for x in g)
    a = system.search_apps("chess")["apps"]; assert any(x["id"] == "apt.gnome-chess" or x.get("ubuntu_id") == "apt.gnome-chess" for x in a), a; assert not aptstore.candidate(["firefox", "brave-browser", "nvidia-driver-580"]); assert aptstore.candidate(["gimp"])
    admin = lambda *x: subprocess.run([*sudo, "/usr/lib/paneos/admin", *x], capture_output=True, text=True); entries = lambda: {x["id"]: x for x in system.list_apps()["apps"]}; before = set(entries())
    for x in (("install", "firefox"), ("remove", "xfwm4"), ("remove", "libgtk-3-0t64"), ("install", "xfwm4-"), ("install", "no.such.thing"), ("install", "-oX")): r = admin(*x); assert r.returncode, (x, r.stdout[-300:])
    r = [admin("install-app", "gnome-chess"), subprocess.run([*sudo, "apt-get", "-y", "install", "ffmpeg", "3dchess", "htop"], capture_output=True, text=True)]; assert not any(x.returncode for x in r), r
    new = {i: x for i, x in entries().items() if i not in before}; print("new in the Start menu:", {i: x["icon"] for i, x in new.items()}); assert {"org.gnome.Chess", "3dchess", "htop", "apt.ffmpeg"} <= set(new); assert all(x["removable"] for x in new.values())
    for f in os.listdir("/usr/local/share/applications") if os.path.isdir("/usr/local/share/applications") else []: print("made:", f)
    import gi; gi.require_version("Gtk", "3.0"); from gi.repository import Gtk; Gtk.init_check(); T = Gtk.IconTheme(); T.set_custom_theme("Fluent-light"); bad = [i for i, x in new.items() if not (os.path.isfile(x["icon"]) or T.has_icon(x["icon"]))]; assert not bad, bad
    for p in ("gnome-chess", "ffmpeg", "3dchess", "htop"): r = admin("remove", p); assert r.returncode == 0, r
    left = set(entries()) - before; assert not left, left; assert set(entries()) == before
elif what == "vscode":
    # VS Code isn't in the ISO: its Start menu entry gets it from Microsoft, and is still there after it's removed
    admin = lambda *x: subprocess.run(["sudo", "-n", "/usr/lib/paneos/admin", *x], capture_output=True, text=True); it = lambda: next(x for x in system.list_apps()["apps"] if x["id"] == "code"); assert not it()["removable"] and not os.path.exists("/usr/bin/code")
    r = admin("vscode"); assert r.returncode == 0, r.stdout[-1500:] + r.stderr[-1500:]; r = subprocess.run(["sudo", "-n", "apt-get", "update"], capture_output=True, text=True); assert r.returncode == 0 and "configured multiple times" not in r.stderr, r.stderr
    print("VS Code", subprocess.run(["code", "--version"], capture_output=True, text=True).stdout.split()[:1], [l for l in subprocess.run(["dpkg", "-L", "code"], capture_output=True, text=True).stdout.split() if l.endswith(".desktop")])
    L = system.list_apps()["apps"]; assert it()["removable"] and [x["name"] for x in L if "code" in x["id"].lower() or "Visual Studio" in x["name"]] == ["VS Code"], L; r = admin("remove", "code"); assert r.returncode == 0, r; assert not it()["removable"]
elif what == "graphics":
    # the driver tool, with made-up cards: the right driver for each, and the newest one really installs, with its kernel module, and leaves again
    import tempfile; T = tempfile.mkdtemp(); os.chmod(T, 0o755); D = T + "/devices/pci0000:00/0000:01:00.0"; os.makedirs(D); os.environ["UBUNTU_DRIVERS_SYS_DIR"] = T; import gpu; system.refresh()
    def card(v, p): open(D + "/modalias", "w").write(f"pci:v0000{v}d0000{p}sv00001043sd00008856bc03sc00i00"); c = gpu.cards()[0]; r = gpu.check(c); print(c["name"], "->", r["state"], r.get("do", "")); return c, r
    c, new = card("10DE", "2786"); assert "4070" in c["name"] and new["state"] == "get" and gpu.fit().endswith("-open"), (c, new); newest = gpu.fit(); assert card("10DE", "1C03")[1]["state"] == "get" and not gpu.fit().endswith("-open"); assert card("10DE", "1184")[1]["state"] == "old"; assert card("1002", "747E")[1]["state"] == "old"; os.makedirs(T + "/amdgpu"); os.symlink(T + "/amdgpu", D + "/driver"); assert card("1002", "747E")[1]["state"] == "get"; os.remove(D + "/driver"); assert card("1AF4", "1050")[1]["state"] == "ok"
    card("10DE", "2786"); admin = lambda *x: subprocess.run(["sudo", "-n", f"UBUNTU_DRIVERS_SYS_DIR={T}", "/usr/lib/paneos/admin", *x], capture_output=True, text=True); r = admin("graphics", "nvidia"); assert r.returncode == 0, r.stdout[-1500:] + r.stderr[-1500:]
    m = subprocess.run("find /usr/lib/modules -name 'nvidia.ko*'; dpkg -l | grep -cE '^ii +(gcc|gcc-[0-9]+|nvidia-dkms[^ ]*) '", shell=True, capture_output=True, text=True).stdout.split(); print(newest, m); assert len(m) == 2 and m[1] == "0"; assert gpu.check(gpu.cards()[0])["state"] == "restart"
    for x in ("amd", "intel"): r = admin("graphics", x); assert r.returncode == 0, r.stdout[-900:] + r.stderr[-900:]
    r = admin("graphics", "builtin"); assert r.returncode == 0, r.stdout[-900:] + r.stderr[-900:]; assert gpu.check(gpu.cards()[0])["state"] == "get"
elif what == "resolve":
    # DaVinci Resolve's steps, with a stand-in for the installer that only its maker may hand out
    import tempfile, zipfile; T = tempfile.mkdtemp(); z = T + "/DaVinci_Resolve_99.1_Linux.zip"; admin = lambda *x: subprocess.run(["sudo", "-n", "/usr/lib/paneos/admin", "resolve", *x], capture_output=True, text=True)
    with zipfile.ZipFile(z, "w") as o: o.writestr("Linux_Installation_Instructions.pdf", "x"); o.writestr("DaVinci_Resolve_99.1_Linux.run", '#!/bin/sh\n[ "$SKIP_PACKAGE_CHECK $*" = "1 -i -y -a" ] || exit 1\nmkdir -p /opt/resolve/bin /opt/resolve/libs; cp /bin/true /opt/resolve/bin/resolve; touch /opt/resolve/libs/libglib-2.0.so.0 /opt/resolve/libs/libother.so\n')
    os.symlink(z, T + "/DaVinci_Resolve_98_Linux.zip"); open(T + "/other.run", "w").write("#!/bin/sh\ntouch /tmp/ran\n")
    for bad in (T + "/other.run", T + "/DaVinci_Resolve_98_Linux.zip", T + "/none/DaVinci_Resolve_1_Linux.zip"): assert admin(bad).returncode, bad
    r = admin(z); assert r.returncode == 0, r.stdout[-900:] + r.stderr[-900:]; assert sorted(os.listdir("/opt/resolve/libs")) == ["libother.so", "not-used"]; subprocess.run(["sudo", "-n", "rm", "-r", "/opt/resolve"], check=True)
elif what == "live":
    c = Chat("reject"); L = c.s.models(); print("free models:", [x[1] for x in L if x[3]]); m = c.s.pick(); print("chosen:", m); assert m and m[3]
    for q, want in (("Turn on dark mode", "paneos_change_setting"), ("Find me a good free photo editor", "paneos_search_apps"), ("Please install GIMP", "paneos_install_app"), ("I wish I had something that reminds me to drink water every hour", "paneos_suggest_ways")):
        t = time.time(); done = c.ask(q, m, 180); print(f"{q!r}: {time.time() - t:.0f}s done={done} asked={c.asked} used={[(r[0], r[1]) for r in c.results]} said={c.text[:200]!r} errors={c.errors}", flush=True); assert any(r[0] == want for r in c.results), q
    c.s.stop()
elif what == "build":
    import workshop
    c = Chat("reject"); m = c.s.pick(); c.s.stop(); p = workshop.new_app("Tip splitter", "Split a restaurant bill"); print("building with", m[2]); c = Chat("reject", p["slug"]); t = time.time()
    done = c.ask("Build this app: type a bill, a tip in percent and a number of people, and see what each person pays. Give it a short, clear name in app.json, and a summary.", m, 480); d = workshop.folder(p["slug"]); print(f"{time.time() - t:.0f}s done={done} asked={c.asked} used={[r[0] for r in c.results]} said={c.text[:300]!r} errors={c.errors}")
    print("name:", workshop.manifest(d)["name"], "| files:", workshop.ready(p["slug"])["files"]); c.s.stop(); assert open(d + "/main.py").read() != open("/usr/share/paneos/new-app/main.py").read()
print(f"assistant {what}: ok")

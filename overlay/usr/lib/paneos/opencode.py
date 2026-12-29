# SPDX-License-Identifier: GPL-3.0-or-later
"""Starts a private opencode server for the assistant and talks to it"""
import base64, ctypes, json, os, secrets, shutil, signal, socket, subprocess, threading, time, urllib.error, urllib.request
CONF = os.path.expanduser("~/.config/paneos/assistant.json"); DATA = os.path.expanduser("~/.local/share/paneos/assistant"); ETC = os.environ.get("PANEOS_ASSISTANT_ETC", "/etc/paneos/assistant"); OLLAMA = "http://127.0.0.1:11434"
# free models to try first, when they are on offer: these were listed as not kept and not used for training
FIRST = ("deepseek", "hy4", "glm", "minimax")

def saved():
    try: return json.load(open(CONF))
    except (OSError, ValueError): return {}

def save(**kw): s = saved() | kw; os.makedirs(os.path.dirname(CONF), exist_ok=True); json.dump(s, open(CONF, "w"))
def available(): return bool(shutil.which("opencode"))

def local_models():
    """Models of an Ollama running on this computer"""
    try:
        with urllib.request.urlopen(OLLAMA + "/api/tags", timeout=1.5) as r: return [m["name"] for m in json.load(r)["models"]]
    except (OSError, ValueError, KeyError): return []

class Server:
    """The assistant's own server, or with `project` (a name from workshop.py) one that builds, sealed in that project's sandbox"""
    def __init__(self, on_event, project=None): self.project = project; self.on_event, self.proc, self.port, self.key, self.stopping = on_event, None, 0, secrets.token_urlsafe(32), False

    def start(self):
        # opencode takes the nearest repository as its project and lists every file in it. Without one here that would be the
        # whole disk, which keeps a processor core busy and takes over 1 GB of memory, so the assistant gets a small one of its own.
        DATA_ = DATA; box = []
        if self.project: import workshop; DATA_ = workshop.folder(self.project); box = workshop.builder_box(self.project)
        os.makedirs(DATA, exist_ok=True)
        if not os.path.isdir(DATA_ + "/.git"): subprocess.run(["git", "init", "-q", DATA_], capture_output=True)
        # a settings folder of its own: the person's opencode plugins and permissions stay out of the assistant. It is marked as set up,
        # because opencode would otherwise install its plugin kit there first and answer nothing while it does.
        own = f"{workshop.STATE}/{self.project}/settings" if self.project else DATA + "-config"; d = own + "/opencode"; os.makedirs(d + "/node_modules", exist_ok=True); kit = {"dependencies": {"@opencode-ai/plugin": "*"}}
        for f, x in (("package.json", kit), ("package-lock.json", {"lockfileVersion": 3, "packages": {"": kit}})):
            with open(f"{d}/{f}", "w") as o: json.dump(x, o)
        extra = json.loads(os.environ.get("PANEOS_ASSISTANT_CONFIG", "{}")); L = local_models()
        if L: extra.setdefault("provider", {})["ollama"] = {"npm": "@ai-sdk/openai-compatible", "name": "On this computer", "options": {"baseURL": OLLAMA + "/v1"}, "models": {m: {"name": m} for m in L}}
        s = socket.socket(); s.bind(("127.0.0.1", 0)); self.port = s.getsockname()[1]; s.close()
        env = {k: v for k, v in os.environ.items() if not k.startswith("OPENCODE") or k in ("OPENCODE_API_KEY", "OPENCODE_MODELS_URL")} | {"OPENCODE_CONFIG": ETC + ("/builder.json" if self.project else "/opencode.json"), "OPENCODE_CONFIG_CONTENT": json.dumps(extra), "OPENCODE_SERVER_PASSWORD": self.key, "OPENCODE_DISABLE_PROJECT_CONFIG": "1",
            "XDG_CONFIG_HOME": own, "PANEOS_CONFIG_HOME": os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config"), "SHELL": "/usr/lib/paneos/shell/bash", "PANEOS_SHELL": os.environ.get("SHELL") or "/bin/bash",
            "OPENCODE_DISABLE_FFF": "1", "OPENCODE_EXPERIMENTAL_DISABLE_FILEWATCHER": "1"}
        if self.project: env = {k: v for k, v in env.items() if k.startswith(("OPENCODE", "XDG_CONFIG_HOME", "PANEOS_CONFIG")) or k.lower() in ("http_proxy", "https_proxy", "no_proxy", "ssl_cert_file", "node_extra_ca_certs")} | {"SHELL": "/usr/lib/paneos/shell/build/bash"}; box += [x for k, v in env.items() for x in ("--setenv", k, v)]
        libc = ctypes.CDLL(None)
        self.log = open(os.path.join(DATA, "builder.log" if self.project else "opencode.log"), "w")
        up = threading.Event()
        def keep():   # the "stop with me" signal follows the thread that starts the server, so this one stays as long as the server does
            try: self.proc = subprocess.Popen([*box, "opencode", "serve", "--hostname", "127.0.0.1", "--port", str(self.port)], cwd=DATA_, env=os.environ if self.project else env, stdin=subprocess.DEVNULL, stdout=self.log, stderr=subprocess.STDOUT, preexec_fn=lambda: libc.prctl(1, signal.SIGKILL))
            finally: up.set()
            self.proc.wait()
        threading.Thread(target=keep, daemon=True).start(); up.wait()
        if not self.proc: raise OSError("opencode couldn't be started.")
        for _ in range(120):
            if self.proc.poll() is not None: raise OSError("opencode stopped while starting.")
            try: self.api("GET", "/global/health", timeout=3); break   # a request that arrives too early can go unanswered, so ask again
            except OSError: time.sleep(.25)
        else: raise OSError("opencode didn't start in time.")
        threading.Thread(target=self.listen, daemon=True).start()

    def headers(self): return {"Authorization": "Basic " + base64.b64encode(f"opencode:{self.key}".encode()).decode(), "Content-Type": "application/json"}

    def api(self, method, path, data=None, timeout=60):
        q = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}", method=method, headers=self.headers(), data=None if data is None else json.dumps(data).encode())
        try:
            with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(q, timeout=timeout) as r: b = r.read()
        except urllib.error.HTTPError as e:
            t = e.read().decode(errors="replace")
            try: d = json.loads(t); t = (d.get("data") or {}).get("message") or d.get("message") or t
            except (ValueError, AttributeError): pass
            raise OSError(t[:300] or f"error {e.code}") from None
        except urllib.error.URLError: raise OSError("The assistant isn't answering. Ask again to restart it.") from None
        except TimeoutError: raise OSError("The assistant took too long to answer.") from None
        return json.loads(b) if b else None

    def listen(self):
        while not self.stopping:
            try:
                with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(urllib.request.Request(f"http://127.0.0.1:{self.port}/event", headers=self.headers())) as r:
                    for l in r:
                        if l.startswith(b"data:"): self.on_event(json.loads(l[5:]))
            except (OSError, ValueError):
                if self.stopping or self.proc.poll() is not None: break
            time.sleep(.5)
        if not self.stopping: self.on_event({"type": "paneos.stopped", "properties": {}})

    def session(self, title):
        for last in (False, True):
            try: return self.api("POST", "/session", {"title": title}, timeout=15)["id"]
            except OSError:
                if last: raise

    def models(self):
        """[(provider, model, name, free, provider's name)], the ones ready to use"""
        p = self.api("GET", "/provider"); ready = set(p.get("connected") or []); out = []
        for x in p["all"]:
            if x["id"] in ready or x["id"] == "opencode":
                for m in x["models"].values():
                    free = x["id"] == "opencode" and not any((m.get("cost") or {}).get(k) for k in ("input", "output"))
                    if (free or x["id"] in ready) and m.get("status") != "deprecated" and (m.get("capabilities") or {}).get("toolcall", True): out.append((x["id"], m["id"], m.get("name") or m["id"], free, x["name"]))
        return out

    def pick(self):
        """The chosen model, or else the best free one"""
        L = self.models(); c = saved().get("model"); hit = next((m for m in L if c == [m[0], m[1]]), None)
        if hit: return hit
        F = [m for m in L if m[3]] or L; order = lambda m: next((i for i, w in enumerate(FIRST) if w in m[1].lower()), len(FIRST)); return min(F, key=order) if F else None

    def stop(self):
        self.stopping = True
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
            try: self.proc.wait(3)
            except subprocess.TimeoutExpired: self.proc.kill()

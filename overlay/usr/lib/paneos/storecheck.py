# SPDX-License-Identifier: GPL-3.0-or-later
"""The community shelf's rules, as code. The same file runs on a person's computer before sharing and in PaneOS's pipeline on GitHub.
1. Open code: everything an app runs is readable source under an open license, in this public repository.
2. Open dependencies: an app uses only what ships with PaneOS, or carries its dependencies with it as source, checked like the rest.
3. Nothing hidden: no code that is generated, decoded, downloaded or started from outside while the app runs."""
import ast, re, sys
SHIPPED = set(sys.stdlib_module_names) | {"gi", "cairo"}   # comes with PaneOS, with public source
NOT = {"ctypes": "runs compiled code", "cffi": "runs compiled code", "marshal": "loads hidden code", "pickle": "can run code hidden in data", "shelve": "can run code hidden in data", "subprocess": "starts other programs", "multiprocessing": "starts other programs", "pty": "starts other programs",
       "importlib": "loads code by name", "imp": "loads code by name", "runpy": "loads code by name", "zipimport": "loads packed code", "code": "runs typed code", "codeop": "runs typed code", "pip": "downloads code", "ensurepip": "downloads code", "venv": "downloads code", "ptrace": "looks into other programs"}
CALLS = {"eval": "runs text as code", "exec": "runs text as code", "compile": "turns text into code", "__import__": "loads code by name", "breakpoint": "opens a debugger"}
OS = {"system", "popen", "fork", "forkpty", "posix_spawn", "posix_spawnp", "kill", "killpg"} ; HOST = re.compile(r"\b(?:https?|wss?|ftp)://([A-Za-z0-9.-]+)", re.I)

def scan(files, hosts=()):
    """What breaks the rules, worded for the person: a list of (file, line, problem)"""
    out = []; own = {n.split("/")[0].removesuffix(".py") for n in files if n.endswith(".py")}
    for n, b in files.items():
        try: t = b.decode("utf-8")
        except UnicodeDecodeError:
            if n.endswith((".png", ".ogg", ".wav")):
                if not b.startswith((b"\x89PNG\r\n", b"OggS", b"RIFF")): out.append((n, 0, "isn't the kind of file its name says"))
            else: out.append((n, 0, "isn't readable text"))
            continue
        for i, l in enumerate(t.split("\n"), 1):
            if len(l) > 2000 and not n.endswith((".svg", ".csv")): out.append((n, i, "has a very long line. Packed or minified code can't be reviewed")); break
            if re.search(r"[\u200b-\u200f\u202a-\u202e\u2060-\u2069\ufeff]", l): out.append((n, i, "has invisible characters, which can hide what code does"))
        for m in HOST.finditer(t):
            if n.endswith((".py", ".json")) and not any(m[1].lower() == h or m[1].lower().endswith("." + h) for h in hosts): out.append((n, t.count("\n", 0, m.start()) + 1, f"uses {m[1]}, which isn't listed under “hosts” in app.json"))
        if n.endswith(".svg") and re.search(r"<script|\bon\w+\s*=|(?:href|src)\s*=\s*[\"'](?!#|data:image/)", t, re.I): out.append((n, 0, "a picture can't hold scripts or links to other files"))
        if not n.endswith(".py"): continue
        try: T = ast.parse(t)
        except (SyntaxError, ValueError) as e: out.append((n, getattr(e, "lineno", 0) or 0, f"isn't valid Python: {e}")); continue
        for x in ast.walk(T):
            ln = getattr(x, "lineno", 0)
            for m in [a.name for a in x.names] if isinstance(x, ast.Import) else [x.module or ""] if isinstance(x, ast.ImportFrom) and not x.level else []:
                r = m.split(".")[0]
                if r in own: continue
                if r in NOT: out.append((n, ln, f"“{r}” isn't allowed: it {NOT[r]}"))
                elif r and r not in SHIPPED: out.append((n, ln, f"needs “{r}”, which doesn't come with PaneOS. Include its source in the app, or do without it"))
            if isinstance(x, ast.ImportFrom) and x.module == "os":
                for a in x.names:
                    if a.name in OS or a.name.startswith(("exec", "spawn")): out.append((n, ln, f"“os.{a.name}” isn't allowed: it starts or stops other programs"))
            if isinstance(x, ast.Name) and x.id in CALLS: out.append((n, ln, f"“{x.id}” isn't allowed: it {CALLS[x.id]}"))
            if isinstance(x, ast.Name) and x.id in ("__builtins__", "__loader__", "__spec__") or isinstance(x, ast.Attribute) and x.attr in ("__globals__", "__builtins__", "__subclasses__", "__code__", "__loader__", "__import__"): out.append((n, ln, "reaches into Python's internals, which can hide what code does"))
            if isinstance(x, ast.Attribute) and isinstance(x.value, ast.Name) and x.value.id == "os" and (x.attr in OS or x.attr.startswith(("exec", "spawn"))): out.append((n, ln, f"“os.{x.attr}” isn't allowed: it starts or stops other programs"))
            if isinstance(x, ast.Attribute) and x.attr in ("modules", "meta_path", "path_hooks") and isinstance(x.value, ast.Name) and x.value.id == "sys": out.append((n, ln, f"“sys.{x.attr}” isn't allowed: it changes how code is loaded"))
            if isinstance(x, ast.Attribute) and x.attr in ("spawn_async", "spawn_sync", "spawn_command_line_async", "spawn_command_line_sync", "spawn_async_with_pipes", "Subprocess", "SubprocessLauncher", "launch_uris", "create_from_commandline"): out.append((n, ln, f"“{x.attr}” isn't allowed: it starts other programs"))
            if isinstance(x, ast.Constant) and isinstance(x.value, (str, bytes)) and len(x.value) > 1500:
                v = x.value if isinstance(x.value, str) else x.value.decode("latin1")
                if re.fullmatch(r"[A-Za-z0-9+/=_\-\s]+|(?:[0-9a-fA-F]{2}\s*)+", v) and v.count(" ") < len(v) / 40: out.append((n, ln, "holds a long block of encoded data. Put pictures and sounds in files of their own"))
    return sorted(set(out))

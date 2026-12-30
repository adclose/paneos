# SPDX-License-Identifier: GPL-3.0-or-later
"""Light and dark colors for PaneOS's own windows, and for the taskbar"""
import os, re, subprocess
SWAP = {b"#fff": b"#2b2b2b", b"#1b1b1b": b"#f3f3f3", b"#d5d5d5": b"#4a4a4a", b"#dcdcdc": b"#4a4a4a", b"#fbfbfb": b"#333333", b"#f9f9f9": b"#2b2b2b", b"#d0d0d0": b"#4a4a4a",
        b"#e9eff8": b"#1f232b", b"#666": b"#b0b0b0", b"#777": b"#a8a8a8", b"#6a6a6a": b"#b0b0b0", b"#0067c0": b"#2f8fe6",
        b"rgba(243,243,243,0.98)": b"rgba(36,36,38,0.98)", b"rgba(249,249,251,0.98)": b"rgba(36,36,38,0.98)", b"rgba(232,234,238,0.98)": b"rgba(28,28,30,0.98)",
        b"rgba(255,255,255,0.95)": b"rgba(255,255,255,0.10)", b"rgba(255,255,255,0.85)": b"rgba(255,255,255,0.12)", b"rgba(255,255,255,0.8)": b"rgba(255,255,255,0.14)", b"rgba(255,255,255,0.75)": b"rgba(255,255,255,0.12)",
        b"rgba(0,0,0,0.14)": b"rgba(255,255,255,0.16)", b"rgba(0,0,0,0.16)": b"rgba(255,255,255,0.16)", b"rgba(0,0,0,0.06)": b"rgba(255,255,255,0.08)", b"rgba(0,0,0,0.08)": b"rgba(255,255,255,0.08)"}

def is_dark():
    r = subprocess.run(["xfconf-query", "-c", "xsettings", "-p", "/Net/ThemeName"], capture_output=True, text=True); return r.stdout.strip().lower().endswith("dark")

def tint(css, dark=None):
    """The light style sheet, or its dark counterpart. `color: #fff` is text on blue and stays white."""
    if not (is_dark() if dark is None else dark): return css
    css = re.sub(rb"(?<![-\w])color: #fff\b", b"color: white", css)
    return re.sub(b"|".join(re.escape(k) + (rb"\b" if k.startswith(b"#") else b"") for k in sorted(SWAP, key=len, reverse=True)), lambda m: SWAP[m[0]], css)

def set_dark(on):
    s, i = ("Fluent-round-Dark", "Fluent-dark") if on else ("Fluent-round-Light", "Fluent-light")
    f = os.path.expanduser("~/.config/gtk-3.0/gtk.css"); src = "/usr/share/paneos/taskbar.css"
    # the taskbar's style: rewritten only while it is still one of ours, so a person's own style is kept
    try:
        light = open(src, "rb").read(); now = open(f, "rb").read() if os.path.exists(f) else light
        if now in (light, tint(light, True)): os.makedirs(os.path.dirname(f), exist_ok=True); open(f, "wb").write(tint(light, on))
    except OSError: pass
    for c, p, v in (("xsettings", "/Net/ThemeName", s), ("xsettings", "/Net/IconThemeName", i), ("xfwm4", "/general/theme", s)): subprocess.run(["xfconf-query", "-c", c, "-p", p, "-n", "-t", "string", "-s", v], capture_output=True)
    subprocess.run(["gsettings", "set", "org.gnome.desktop.interface", "color-scheme", "prefer-dark" if on else "prefer-light"], capture_output=True)
    try: subprocess.run(["dconf", "write", "/org/libreoffice/registry/org.openoffice.Office.Common/Misc/SymbolStyle", "'colibre_dark'" if on else "'colibre'"], capture_output=True)   # LibreOffice's toolbar icons
    except OSError: pass
    f = os.path.expanduser("~/.config/rustyfiles/settings.toml")   # RustyFiles has a theme of its own; it shows the change when it's opened next
    try: t = open(f, encoding="utf-8").read(); open(f, "w", encoding="utf-8").write(re.sub(r'(?m)^icon_theme_pack = "Fluent-(light|dark)"', f'icon_theme_pack = "{i}"', re.sub(r'(?m)^theme = "(light|dark)"', f'theme = "{"dark" if on else "light"}"', t)))
    except OSError: pass
    subprocess.run(["xfce4-panel", "-r"], capture_output=True)
    for d in ("paneos-start", "paneos-search"):   # these stay resident, so start them again with the new colors
        if subprocess.run(["pkill", "-u", str(os.getuid()), "-f", f"/usr/bin/{d} --daemon"]).returncode == 0: subprocess.Popen(["sh", "-c", f"sleep 1; exec /usr/bin/{d} --daemon"], start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

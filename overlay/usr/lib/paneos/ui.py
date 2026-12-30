# SPDX-License-Identifier: GPL-3.0-or-later
"""The small windows of PaneOS (starter apps, graphics drivers, apps that are fetched when first opened)"""
import json, os, re, sys, threading, warnings
warnings.simplefilter("ignore", DeprecationWarning)
import gi; gi.require_version("Gtk", "3.0"); gi.require_version("Gdk", "3.0"); from gi.repository import Gdk, GLib, Gtk
import system
CSS = b""".u-h { font-size: 20px; font-weight: bold; } .u-g { font-size: 14px; font-weight: bold; } .u-dim { color: alpha(@theme_fg_color, .66); } .u-small { font-size: 12px; }
.u-card { background: @theme_base_color; border: 1px solid alpha(@theme_fg_color, .12); border-radius: 9px; padding: 11px; } .u-note { border-color: #0a78d4; }
button.u-go { background: #0067c0; color: #fff; border: none; border-radius: 7px; box-shadow: none; padding: 6px 18px; } button.u-go label { color: #fff; } button.u-go:hover { background: #0a78d4; } button.u-go:disabled { background: alpha(@theme_fg_color, .2); }"""
LIVE = os.path.isdir("/run/live/medium")
def start(wmclass):
    GLib.set_prgname(wmclass); Gdk.set_program_class(wmclass); s = Gtk.CssProvider(); s.load_from_data(CSS); Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), s, 700)
def cls(w, *n):
    for x in n: w.get_style_context().add_class(x)
    return w
def label(t, *n, width=56): return cls(Gtk.Label(label=t, xalign=0, wrap=True, max_width_chars=width), *n)
def button(t, fn, *n): b = cls(Gtk.Button(label=t, valign=Gtk.Align.CENTER), *n); b.connect("clicked", lambda *_: fn()); return b
def icon(n, size=40):
    i = Gtk.Image(pixel_size=size, valign=Gtk.Align.CENTER); T = Gtk.IconTheme.get_default(); i.set_from_icon_name(n if T.has_icon(n) else "application-x-executable", Gtk.IconSize.DIALOG); return i
def bg(work, done):
    """work() on a thread, then done(result, error) in the window"""
    def go():
        try: r, e = work(), None
        except Exception as x: r, e = None, str(x) or type(x).__name__
        GLib.idle_add(lambda: done(r, e) and False)
    threading.Thread(target=go, daemon=True).start()
def follow(key, show):
    """show(text, part) with the progress of a long job, until the function returned here is called"""
    on = [True]
    def tick():
        if not on[0]: return False
        try: d = json.load(open(os.path.join(system.RUN, re.sub(r"[^\w.-]", "_", key) + ".json"))); show(d["text"], d["part"])
        except (OSError, ValueError, KeyError): show("Working…", None)
        return True
    GLib.timeout_add(300, tick); return lambda: on.__setitem__(0, False)

class Dialog(Gtk.Window):
    """An icon, a heading, some text and buttons, which can turn into a progress bar"""
    def __init__(self, title, pic):
        super().__init__(title=title, icon_name=pic, resizable=False, window_position=Gtk.WindowPosition.CENTER); self.connect("destroy", lambda *_: Gtk.main_quit()); o = Gtk.Box(spacing=18, border_width=22); self.add(o); i = icon(pic, 56); i.set_valign(Gtk.Align.START); o.pack_start(i, False, False, 0)
        self.v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12); o.pack_start(self.v, True, True, 0)
    def show(self, head, text, *buttons, bar=False):
        """buttons: (text, function), the last one is the main one"""
        for c in self.v.get_children(): self.v.remove(c)
        self.v.pack_start(label(head, "u-h", width=44), False, False, 0); self.t = label(text); self.v.pack_start(self.t, False, False, 0); self.bar = Gtk.ProgressBar()
        if bar: self.v.pack_start(self.bar, False, False, 4); self.bar.pulse()
        r = Gtk.Box(spacing=8, halign=Gtk.Align.END, margin_top=6)
        for i, (t, f) in enumerate(buttons): r.pack_start(button(t, f, *(["u-go"] if i == len(buttons) - 1 and len(buttons) > 1 else [])), False, False, 0)
        self.v.pack_start(r, False, False, 0); self.show_all()
    def progress(self, text, part): self.t.set_text(text); self.bar.set_fraction(min(1, part)) if part is not None else self.bar.pulse()
    def work(self, head, key, job, done):
        """Runs job() behind a progress bar, then done(); a problem is shown with a way to try again"""
        self.show(head, "Preparing…", bar=True); stop = follow(key, self.progress)
        def end(r, e): stop(); self.show("That didn't work", e[-500:], ("Close", self.destroy), ("Try again", lambda: self.work(head, key, job, done))) if e else done()
        bg(job, end)
    def run(self): self.show_all(); Gtk.main()

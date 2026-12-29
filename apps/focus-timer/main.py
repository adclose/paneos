#!/usr/bin/python3
"""Focus Timer: 25 minutes of work, 5 of rest, and a long rest after every fourth stretch"""
import datetime, json, math, os, time
import gi
gi.require_version("Gtk", "3.0")
from gi.repository import GLib, Gtk

HERE = os.path.dirname(os.path.abspath(__file__))
SAVE = os.path.expanduser("~/save.json")
WORK, REST, LONG = 25 * 60, 5 * 60, 15 * 60


def today():
    return datetime.date.today().isoformat()


class Window(Gtk.Window):
    def __init__(self):
        super().__init__(title="Focus Timer")
        self.set_default_size(360, 460)
        try:
            saved = json.load(open(SAVE))
        except (OSError, ValueError):
            saved = {}
        self.count = saved.get("count", 0) if saved.get("day") == today() else 0
        self.working, self.length, self.left, self.ends = True, WORK, WORK, None
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16, margin=24)
        self.add(box)
        self.ring = Gtk.DrawingArea()
        self.ring.connect("draw", self.draw)
        box.pack_start(self.ring, True, True, 0)
        row = Gtk.Box(spacing=8, halign=Gtk.Align.CENTER)
        box.pack_start(row, False, False, 0)
        self.go = Gtk.Button(label="Start")
        self.go.connect("clicked", lambda *_: self.pause() if self.ends else self.start())
        skip = Gtk.Button(label="Skip")
        skip.connect("clicked", lambda *_: self.switch(False))
        row.pack_start(self.go, False, False, 0)
        row.pack_start(skip, False, False, 0)
        self.note = Gtk.Label()
        box.pack_start(self.note, False, False, 0)
        self.tell()
        GLib.timeout_add(250, self.tick)

    def start(self):
        self.ends = time.monotonic() + self.left
        self.go.set_label("Pause")

    def pause(self):
        self.left, self.ends = max(0, self.ends - time.monotonic()), None
        self.go.set_label("Start")

    def switch(self, finished):
        """Moves on to the next stretch. Only finished work is counted."""
        if self.working and finished:
            self.count = self.count + 1
            with open(SAVE, "w") as f:
                json.dump({"day": today(), "count": self.count}, f)
        self.working = not self.working
        self.length = self.left = WORK if self.working else LONG if self.count and self.count % 4 == 0 else REST
        self.ends = None
        self.go.set_label("Start")
        self.tell()
        self.ring.queue_draw()
        if finished:
            self.set_urgency_hint(True)
            self.present()

    def tell(self):
        self.note.set_text(f"{self.count} finished today" if self.count else "Pick one thing to work on")

    def tick(self):
        if self.ends:
            self.left = self.ends - time.monotonic()
            if self.left <= 0:
                self.switch(True)
            self.ring.queue_draw()
        return True

    def draw(self, area, c):
        w, h = area.get_allocated_width(), area.get_allocated_height()
        r = min(w, h) / 2 - 12
        text = area.get_style_context().get_color(Gtk.StateFlags.NORMAL)
        c.set_line_width(12)
        c.set_line_cap(1)
        c.set_source_rgba(text.red, text.green, text.blue, 0.12)
        c.arc(w / 2, h / 2, r, 0, 2 * math.pi)
        c.stroke()
        done = 1 - self.left / self.length
        if done > 0:
            c.set_source_rgb(*((0.04, 0.47, 0.83) if self.working else (0.13, 0.64, 0.35)))
            c.arc(w / 2, h / 2, r, -math.pi / 2, -math.pi / 2 + 2 * math.pi * done)
            c.stroke()
        left = math.ceil(max(0, self.left))
        c.set_source_rgba(text.red, text.green, text.blue, 0.95)
        for line, size, y in ((f"{left // 60}:{left % 60:02}", r / 2.4, 0.1), ("Work" if self.working else "Rest", r / 7, 0.42)):
            c.set_font_size(size)
            e = c.text_extents(line)
            c.move_to(w / 2 - e.width / 2 - e.x_bearing, h / 2 + r * y)
            c.show_text(line)


GLib.set_prgname("community." + os.environ.get("PANEOS_APP", "focus-timer"))
window = Window()
window.set_icon_from_file(os.path.join(HERE, "icon.svg"))
window.connect("destroy", Gtk.main_quit)
window.show_all()
Gtk.main()

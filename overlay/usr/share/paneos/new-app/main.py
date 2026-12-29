#!/usr/bin/python3
import json, os
import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gdk, GLib, Gtk

HERE = os.path.dirname(os.path.abspath(__file__))
SAVE = os.path.expanduser("~/save.json")  # an app may write only in its home folder, which is its own


class Window(Gtk.Window):
    def __init__(self):
        super().__init__(title=json.load(open(os.path.join(HERE, "app.json")))["name"])
        self.set_default_size(420, 320)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12, margin=24)
        self.add(box)
        box.pack_start(Gtk.Label(label="Hello!"), True, True, 0)


GLib.set_prgname("community." + os.environ.get("PANEOS_APP", "app"))
window = Window()
window.set_icon_from_file(os.path.join(HERE, "icon.svg"))
window.connect("destroy", Gtk.main_quit)
window.show_all()
Gtk.main()

# SPDX-License-Identifier: GPL-3.0-or-later
"""Runs inside the machine during the boot test, handed over by the emulator (it isn't in the ISO): writes the titles of the open windows to
the serial port whenever they change, so the test knows what is open instead of guessing from the picture."""
import os, sys, time
PORT = next(p for p in ("/dev/ttyAMA0", "/dev/ttyS0") if os.path.exists(p))
def say(t):
    with open(PORT, "w") as f: f.write("\n" + t + "\n")   # opened each time: on ARM a login prompt also starts there, which cuts off whoever had it open
A = ("/home/user/.Xauthority", "/run/lightdm/user/xauthority"); say("watch: started")
while not any(map(os.path.exists, A)) or not os.path.exists("/tmp/.X11-unix/X0"): time.sleep(1)
os.environ.update(DISPLAY=":0", XAUTHORITY=next(filter(os.path.exists, A)), GDK_BACKEND="x11")
import gi; gi.require_version("Gtk", "3.0"); gi.require_version("Wnck", "3.0"); from gi.repository import GLib, Gtk, Wnck
if not Gtk.init_check()[0]: sys.exit("no screen yet")   # the service starts it again
screen = Wnck.Screen.get_default(); last = [None]
def look():
    GLib.timeout_add(500, look); screen.force_update(); a = screen.get_active_window(); t = "windows: " + " | ".join(("*" if w == a else "") + w.get_name().replace("\n", " ") for w in screen.get_windows() if not w.is_minimized())
    if t != last[0]: say(t); last[0] = t
GLib.timeout_add(500, look); Gtk.main()

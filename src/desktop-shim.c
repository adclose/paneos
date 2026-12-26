// SPDX-License-Identifier: GPL-3.0-or-later
// Loaded into xfdesktop only: gives its window an alpha channel, so a transparent backdrop colour shows the moving wallpaper below.
#define _GNU_SOURCE
#include <dlfcn.h>
#include <stdlib.h>
#define F(ret, name, ...) ret (*name)(__VA_ARGS__) = (ret (*)(__VA_ARGS__))dlsym(RTLD_NEXT, #name)
__attribute__((constructor)) static void start(void) { unsetenv("LD_PRELOAD"); } // programs started from the desktop don't inherit it
void gtk_window_set_type_hint(void *win, int hint) {
    F(void, gtk_window_set_type_hint, void *, int); F(void *, gtk_widget_get_screen, void *); F(void *, gdk_screen_get_rgba_visual, void *);
    F(void, gtk_widget_set_visual, void *, void *); F(void, gtk_widget_set_app_paintable, void *, int);
    if (hint == 7 && gtk_widget_get_screen && gdk_screen_get_rgba_visual && gtk_widget_set_visual) { // GDK_WINDOW_TYPE_HINT_DESKTOP
        void *v = gdk_screen_get_rgba_visual(gtk_widget_get_screen(win));
        if (v) { gtk_widget_set_visual(win, v); gtk_widget_set_app_paintable(win, 1); }
    }
    gtk_window_set_type_hint(win, hint);
}

"""Opt-in Linux preview. Read only the game XID on the private Xvfb server."""
import os
import subprocess
import gi

# Bind the source connection to DISPLAY even on hosts running a Wayland desktop.
os.environ['GDK_BACKEND'] = 'x11'
gi.require_version('Gtk', '3.0')
gi.require_version('Gdk', '3.0')
gi.require_version('GdkX11', '3.0')
from gi.repository import Gdk, GdkX11, GLib, Gtk


def show(xid, key, proc):
    game = GdkX11.X11Window.foreign_new_for_display(Gdk.Display.get_default(), xid)
    if not game:
        raise RuntimeError('Game window not found on the isolated display')
    # The desktop is a presentation target only. All input injection and
    # recording keep their original connection to the private game display.
    config = subprocess.check_output(['systemctl','--user','show-environment'], text=True)
    desktop = dict(line.split('=',1) for line in config.splitlines()
                   if line.startswith(('DISPLAY=', 'XAUTHORITY=')))
    old_auth = os.environ['XAUTHORITY']
    try:
        if 'XAUTHORITY' in desktop:
            os.environ['XAUTHORITY'] = desktop['XAUTHORITY']
        else:
            os.environ.pop('XAUTHORITY')
        output = Gdk.Display.open(desktop['DISPLAY'])
    finally:
        os.environ['XAUTHORITY'] = old_auth
    if not output:
        raise RuntimeError('Cannot open the Linux desktop for interactive play')
    win = Gtk.Window(title='Engrenagens · PS1')
    win.set_screen(output.get_default_screen())
    win.set_resizable(False)
    preview = Gtk.Image()
    win.add(preview)
    held = set()

    def send(_, event, down):
        name = Gdk.keyval_name(Gdk.keyval_to_lower(event.keyval))
        if name in ('Shift_L','Shift_R'):
            name = 'h'
        if name == 'Escape':
            win.destroy()
        elif name in ('w','a','s','d','q','e','u','i','x','z','v','h','j','k','f','c','Tab','Return') and down != (name in held):
            key(name,int(down))
            (held.add if down else held.discard)(name)
        return True

    def release(*_):
        for name in held:
            key(name,0)
        held.clear()

    def refresh():
        if proc.poll() is not None:
            win.destroy()
            return False
        preview.set_from_pixbuf(Gdk.pixbuf_get_from_window(game,0,0,640,480))
        return True

    win.connect('key-press-event',send,True)
    win.connect('key-release-event',send,False)
    win.connect('focus-out-event',release)
    win.connect('destroy',lambda *_: Gtk.main_quit())
    refresh()
    win.show_all()
    GLib.timeout_add(16,refresh)
    Gtk.main()
    release()

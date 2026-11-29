#!/usr/bin/env python3
# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""Watch a record being drawn, live, instead of waiting for a film.

The panels are already streams, so this puts them on screen as they are drawn rather than into the
encoder. Nothing is encoded and nothing is written, which takes about two fifths of a frame's work away;
what is left is the drawing itself. The town map needs no art and starts at once. The others read the art
first, which takes about a minute, and the art world is the slow one.

    ./pawne-live

The drawing runs in its own process (gui/live_producer.py) and hands finished pictures over a pipe, so the
window stays answerable however slow the drawing is, and Stop ends it at once. If the drawing cannot keep
up with the record's clock it simply runs slower; if it runs ahead it waits, so what you see is the world's
own speed.
"""
from __future__ import annotations

import json
import os
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
from gi.repository import Gdk, Gio, GLib, Gtk  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
HERE = Path(__file__).resolve().parent
SETTINGS = HERE / "settings.json"          # the film window's, read for the paths it already knows
LIVE_SETTINGS = HERE / "live_settings.json"

PANELS = [("town", "Town map (no art needed, starts at once)"),
          ("street", "Main Street"),
          ("art", "The art world (the slow one)"),
          ("first", "First person (draws the art world too)"),
          ("all", "All four, as the film has them")]
WORKERS = ("#io+", "#io-", "#ONE", "#ZRO", "#TRASH")


class Row(Gtk.Box):
    def __init__(self, window, label, mode="file", patterns=(), name="Files"):
        super().__init__(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        self.window, self.mode, self.patterns, self.name = window, mode, patterns, name
        lab = Gtk.Label(label=label, xalign=0.0)
        lab.set_size_request(130, -1)
        self.entry = Gtk.Entry(hexpand=True)
        button = Gtk.Button(label="Browse…")
        button.connect("clicked", self._browse)
        self.append(lab)
        self.append(self.entry)
        self.append(button)
        self._keep = None

    def get(self):
        return self.entry.get_text().strip()

    def set(self, text):
        self.entry.set_text(str(text or ""))

    def _browse(self, _b):
        action = Gtk.FileChooserAction.SELECT_FOLDER if self.mode == "folder" else Gtk.FileChooserAction.OPEN
        dialog = Gtk.FileChooserNative.new("Choose", self.window, action, "Choose", "Cancel")
        if self.patterns:
            flt = Gtk.FileFilter()
            flt.set_name(self.name)
            for pat in self.patterns:
                flt.add_pattern(pat)
            dialog.add_filter(flt)
        start = self.get()
        folder = Path(start).parent if start and Path(start).parent.is_dir() else ROOT
        try:
            dialog.set_current_folder(Gio.File.new_for_path(str(folder)))
        except GLib.Error:
            pass
        dialog.connect("response", self._chosen)
        self._keep = dialog
        dialog.show()

    def _chosen(self, dialog, response):
        if response == Gtk.ResponseType.ACCEPT:
            f = dialog.get_file()
            if f is not None and f.get_path():
                self.set(f.get_path())
        dialog.destroy()
        self._keep = None


def spin(low, high, step, value):
    s = Gtk.SpinButton.new_with_range(low, high, step)
    s.set_value(value)
    return s


def labelled(text, widget, width=130):
    box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
    lab = Gtk.Label(label=text, xalign=0.0)
    lab.set_size_request(width, -1)
    box.append(lab)
    box.append(widget)
    return box


class Window(Gtk.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title="Pawn-E live")
        self.set_default_size(1180, 860)
        self.proc = None
        self.header = None
        self.pending = None            # the newest frame waiting to be shown; older ones are dropped
        self.lock = threading.Lock()
        self.shown = 0
        self.received = 0
        self.started = 0.0          # when the FIRST frame arrived, not when the process started
        self.tick_id = None
        self.waiting = ""
        self.restart_wanted = False   # Play, or a new panel, while something is already drawing
        self.resume_at = None         # where the last view had got to, so a switch carries on from there

        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        for side in ("top", "bottom", "start", "end"):
            getattr(outer, "set_margin_" + side)(10)
        self.set_child(outer)

        self.picture = Gtk.Picture()
        self.picture.set_can_shrink(True)
        self.picture.set_content_fit(Gtk.ContentFit.CONTAIN) if hasattr(Gtk, "ContentFit") else None
        self.picture.set_vexpand(True)
        self.picture.set_hexpand(True)
        frame = Gtk.Frame()
        frame.set_child(self.picture)
        outer.append(frame)

        self.status = Gtk.Label(xalign=0.0, label="pick a record and press Play")
        outer.append(self.status)

        bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.panel = Gtk.DropDown.new_from_strings([d for _, d in PANELS])
        self.panel.set_selected(0)
        self.fps = spin(1, 60, 1, 12)
        self.supersample = spin(1, 3, 1, 1)
        self.at = spin(0, 100000, 10, 0)
        self.duration = spin(0, 100000, 10, 0)
        self.duration.set_tooltip_text("0 means play from Start at through the end of the record")
        self.viewer = Gtk.DropDown.new_from_strings(list(WORKERS))
        self.viewer.set_selected(1)
        self.viewer.connect("notify::selected", lambda *_: self.viewer_chosen())
        self.dimensions = spin(2, 60, 1, 45)
        self.seek = Gtk.CheckButton(label="Live it forward")
        self.seek.set_active(True)
        self.seek.set_tooltip_text("The art world is not a recording. To show it as it is late in the run it has to "
                                   "have been there, which costs about 0.37 s of catching up per second of film. "
                                   "Off, it starts fresh at the chosen moment: quick, but a new world on a late clock.")
        self.play = Gtk.Button(label="Play from the start box")
        self.play.connect("clicked", lambda _b: self.start())
        self.stop_button = Gtk.Button(label="Stop")
        self.stop_button.set_sensitive(False)
        self.stop_button.connect("clicked", lambda _b: self.stop())
        bar.append(Gtk.Label(label="Panel"))
        bar.append(self.panel)
        bar.append(labelled("Frames a second", self.fps, 110))
        bar.append(labelled("Supersample", self.supersample, 90))
        bar.append(labelled("Start at (s)", self.at, 80))
        bar.append(labelled("Play for (s, 0 = rest)", self.duration, 125))
        bar.append(labelled("Viewer", self.viewer, 50))
        bar.append(labelled("World axes", self.dimensions, 80))
        bar.append(self.seek)
        bar.append(self.play)
        bar.append(self.stop_button)
        outer.append(bar)

        self.expander = Gtk.Expander(label="Files")
        files = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        self.record = Row(self, "Record", patterns=("*.json",), name="JSON")
        self.town = Row(self, "Town folder", mode="folder")
        self.main_street = Row(self, "Main street", patterns=("*.json",), name="JSON")
        files.append(self.record)
        files.append(self.town)
        files.append(self.main_street)
        self.art = [Row(self, "Art %d" % (k + 1), patterns=("*.jpg", "*.jpeg", "*.png", "*.JPG")) for k in range(3)]
        self.pages = [Row(self, "Structure %d" % (k + 1), patterns=("*.json",), name="JSON") for k in range(6)]
        for r in self.art + self.pages:
            files.append(r)
        self.expander.set_child(files)
        outer.append(self.expander)

        self.log = Gtk.Label(xalign=0.0, wrap=True, label="")
        outer.append(self.log)

        self.load_settings()
        self.panel.connect("notify::selected", lambda *_: self.panel_chosen())
        self.describe()

    # ------------------------------------------------------------------ settings
    def rows(self):
        d = {"record": self.record, "town": self.town, "main_street": self.main_street}
        d.update({"art%d" % k: r for k, r in enumerate(self.art)})
        d.update({"page%d" % k: r for k, r in enumerate(self.pages)})
        return d

    def load_settings(self):
        for path in (SETTINGS, LIVE_SETTINGS):
            if not path.is_file():
                continue
            try:
                d = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            for key, row in self.rows().items():
                if d.get(key):
                    row.set(d[key])
            numeric = (("live_fps", self.fps), ("live_supersample", self.supersample), ("live_at", self.at),
                       ("live_duration", self.duration), ("live_dimensions", self.dimensions))
            if path == SETTINGS:
                numeric += (("fps", self.fps), ("supersample", self.supersample), ("seconds", self.duration))
            for key, w in numeric:
                if key in d:
                    w.set_value(d[key])
            for key, w in (("live_panel", self.panel), ("viewer", self.viewer)):
                if key in d:
                    w.set_selected(int(d[key]))
            if "live_seek" in d:
                self.seek.set_active(bool(d["live_seek"]))
        if not any(r.get() for r in self.rows().values()):
            self.expander.set_expanded(True)

    def save_settings(self):
        d = {k: r.get() for k, r in self.rows().items()}
        d.update({"live_fps": self.fps.get_value(), "live_supersample": self.supersample.get_value(),
                  "live_at": self.at.get_value(), "live_duration": self.duration.get_value(), "live_panel": self.panel.get_selected(),
                  "viewer": self.viewer.get_selected(), "live_dimensions": self.dimensions.get_value(),
                  "live_seek": self.seek.get_active()})
        try:
            LIVE_SETTINGS.write_text(json.dumps(d, indent=1), encoding="utf-8")
        except OSError:
            pass

    def describe(self):
        name = PANELS[self.panel.get_selected()][0]
        if name == "town":
            self.say("The town map needs no art, so this starts straight away.")
        elif name == "art":
            self.say("The art world is the slowest panel to draw, and with 'Live it forward' on it must first "
                     "live through every frame up to where you are, about 0.37 s of catching up per second of film.")
        elif name == "first":
            self.say("First person needs the art world drawn in step with it, so it costs both. The worker "
                     "starts flat and earns an axis for every art piece it reads and every interpretation it "
                     "opens; 'World axes' is how many the world holds, not how many it can tell apart.")
        elif name == "all":
            self.say("All four at once is about four times the drawing: expect well under the record's speed.")
        else:
            self.say("Main Street reads the art first (about a minute), then draws quickly.")

    def viewer_chosen(self):
        """Choosing a worker changes who is watched. Nothing restarts: the art world does not depend on who is
        looking at it, so the drawing carries straight on and only the view changes."""
        v = int(self.viewer.get_selected())
        if self.proc is not None and self.proc.stdin is not None:
            try:
                self.proc.stdin.write(b"viewer %d\n" % v)      # the pipe is unbuffered, so bytes
                self.proc.stdin.flush()
                self.say("watching %s" % WORKERS[v])
                return
            except (BrokenPipeError, ValueError, OSError):
                pass
        self.say("watching %s (press Play to start)" % WORKERS[v])

    def panel_chosen(self):
        self.describe()
        if self.proc is not None and self.header and self.received:
            # carry on from where this view had got to: switching should change the window, not the clock
            self.resume_at = self.header["start"] + self.received / max(1, self.header["fps"])
        self.start()                               # choosing a view shows it; that is what choosing means

    def say(self, text):
        self.log.set_text(text)

    # ------------------------------------------------------------------ running
    def start(self):
        if self.proc is not None:                  # already drawing: end that and come back here
            self.restart_wanted = True
            self.status.set_text("switching…")
            self.stop(quiet=True)
            return
        name = PANELS[self.panel.get_selected()][0]
        record, town, street = self.record.get(), self.town.get(), self.main_street.get()
        missing = [what for what, p, folder in (("record", record, False), ("town folder", town, True),
                                                ("main street file", street, False))
                   if not p or not (Path(p).is_dir() if folder else Path(p).is_file())]
        if missing:
            self.say("still needed: " + ", ".join(missing))
            self.expander.set_expanded(True)
            return
        if not Path(record + ".pos.npy").is_file():
            self.say("the record's positions file is missing: " + record + ".pos.npy")
            return
        arts = [r.get() for r in self.art if r.get()]
        pages = [r.get() for r in self.pages if r.get()]
        if name != "town" and not arts:
            self.say("the %s panel needs the art pictures" % name)
            self.expander.set_expanded(True)
            return
        if name in ("art", "first", "all") and len(pages) < 1:
            self.say("the %s panel needs the structure pages" % name)
            self.expander.set_expanded(True)
            return
        self.save_settings()

        argv = [sys.executable, "-u", str(HERE / "live_producer.py"), "--record", record,
                "--panel", name, "--town", town, "--main-street", street,
                "--fps", str(int(self.fps.get_value())), "--viewer", str(self.viewer.get_selected()),
                "--start", str(self.at.get_value() if self.resume_at is None else round(self.resume_at, 3)),
                "--dimensions", str(int(self.dimensions.get_value()))]
        if self.duration.get_value() > 0:
            argv += ["--seconds", str(self.duration.get_value())]
        if not self.seek.get_active():
            argv.append("--no-seek")
        if arts:
            argv += ["--art", *arts]
        if pages:
            argv += ["--structures", *pages]
        env = dict(os.environ)
        env["PYTHONUNBUFFERED"] = "1"
        env["PAWNE_SUPERSAMPLE"] = str(int(self.supersample.get_value()))
        try:
            self.proc = subprocess.Popen(argv, cwd=str(ROOT), env=env, stdin=subprocess.PIPE,
                                         stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                         bufsize=0, start_new_session=True)
        except OSError as exc:
            self.say("could not start the drawing: %s" % exc)
            self.proc = None
            return
        self.header, self.pending, self.shown, self.received = None, None, 0, 0
        self.started = 0.0
        self.waiting = ("getting the art first" if name != "town" else "starting")
        if self.resume_at is not None:
            self.say("carrying on from %.1fs" % self.resume_at)
        self.resume_at = None
        self.launched = time.time()
        self.stop_button.set_sensitive(True)
        self.status.set_text("starting…")
        threading.Thread(target=self._read_frames, args=(self.proc,), daemon=True).start()
        threading.Thread(target=self._read_errors, args=(self.proc,), daemon=True).start()
        self.tick_id = GLib.timeout_add(40, self._tick)

    def _read_frames(self, proc):
        pipe = proc.stdout
        line = pipe.readline()
        if not line:
            GLib.idle_add(self._ended, "the drawing stopped before it sent anything", proc.wait())
            return
        try:
            header = json.loads(line.decode("utf-8"))
        except ValueError:
            GLib.idle_add(self._ended, "the drawing sent something unexpected", proc.wait())
            return
        size = header["width"] * header["height"] * 3
        GLib.idle_add(self._got_header, header)
        while True:
            buf = bytearray()
            while len(buf) < size:
                chunk = pipe.read(size - len(buf))
                if not chunk:
                    GLib.idle_add(self._ended, None, proc.wait())
                    return
                buf += chunk
            with self.lock:                     # keep only the newest: a live view drops rather than lags
                self.pending = bytes(buf)
                self.received += 1
                if self.received == 1:
                    self.started = time.time()      # the clock starts at the first frame, not at the art read

    def _read_errors(self, proc):
        for line in iter(proc.stderr.readline, b""):
            text = line.decode("utf-8", "replace").rstrip()
            if text:
                GLib.idle_add(self.say, text)

    def _got_header(self, header):
        self.header = header
        self.status.set_text("%s, %dx%d, %d frames at %d a second (supersample %d)"
                             % (header["panel"], header["width"], header["height"], header["frames"],
                                header["fps"], header["supersample"]))
        return False

    def _tick(self):
        if self.proc is None:
            return False
        with self.lock:
            buf, self.pending = self.pending, None
        if buf is not None and self.header:
            w, h = self.header["width"], self.header["height"]
            texture = Gdk.MemoryTexture.new(w, h, Gdk.MemoryFormat.R8G8B8, GLib.Bytes.new(buf), w * 3)
            self.picture.set_paintable(texture)
            self.shown += 1
        if not self.received:                 # nothing drawn yet: say what it is doing, not nothing
            where = self.header["panel"] if self.header else "starting"
            self.status.set_text("%s - %s (%d s so far)" % (where, self.waiting,
                                                            int(time.time() - self.launched)))
        if self.header and self.received:
            spent = max(1e-6, time.time() - self.started)
            at = self.header["start"] + self.received / self.header["fps"]
            self.status.set_text("%s - %.1fs of the record, frame %d of %d, drawing %.1f a second, showing %.1f, %d dropped"
                                 % (self.header["panel"], at, self.received, self.header["frames"],
                                    self.received / spent, self.shown / spent, self.received - self.shown))
        return True

    def _ended(self, why, code=None):
        self.proc = None
        if self.tick_id:
            GLib.source_remove(self.tick_id)
            self.tick_id = None
        self.stop_button.set_sensitive(False)
        if why:
            self.say(why)
        elif code and code > 0:
            self.say("the drawing failed with exit code %d - the line above is its last message" % code)
        elif code and code < 0:
            self.say("stopped")
        elif not self.restart_wanted:
            self.status.set_text(self.status.get_text() + "  - reached the end of the record")
        if self.restart_wanted:
            self.restart_wanted = False
            GLib.idle_add(self.start)
        return False

    def stop(self, quiet=False):
        if self.proc is None:
            return
        try:
            os.killpg(os.getpgid(self.proc.pid), signal.SIGTERM)
        except (ProcessLookupError, PermissionError):
            try:
                self.proc.kill()
            except Exception:
                pass
        if not quiet:
            self.restart_wanted = False
            self.say("stopped")


class App(Gtk.Application):
    def __init__(self):
        super().__init__(application_id="org.pawne.engine.live")

    def do_activate(self):
        win = getattr(self, "win", None)
        if win is None:
            self.win = Window(self)
        self.win.present()

    def do_shutdown(self):
        win = getattr(self, "win", None)
        if win is not None:
            win.stop()
        Gtk.Application.do_shutdown(self)


def main():
    if not (ROOT / "pawne_engine").is_dir():
        print("this window must sit in gui/ inside the folder that holds pawne_engine/", file=sys.stderr)
        return 2
    return App().run(None)


if __name__ == "__main__":
    sys.exit(main())

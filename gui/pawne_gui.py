#!/usr/bin/env python3
# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""A window for making a film with the engine.

Everything the command line takes is here: the song, the six structure pages, the three art
pictures, the project's story, grammar, town, participation space and ledger, and every option of
the world run and the film. Each stage has its own switch, so a run can start from a record that
already exists, and the chosen files are remembered between runs (gui/settings.json).

The engine reads WAV and MP3. A song in any other format (M4A and the rest) is converted to WAV
first, by GStreamer or by FFmpeg, whichever is installed. Nothing outside the engine touches the
film itself.

    cd <the folder that holds pawne_engine/> && ./pawne-gui
"""
from __future__ import annotations

import json
import os
import re
import shlex
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gio, GLib, Gtk  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent          # the folder that holds pawne_engine/
HERE = Path(__file__).resolve().parent
SETTINGS = HERE / "settings.json"

ENGINE_AUDIO = (".wav", ".mp3")                        # what readers/formats.py reads
PICTURES = ("*.jpg", "*.jpeg", "*.JPG", "*.JPEG", "*.png", "*.PNG", "*.bmp", "*.BMP")
SONGS = ("*.mp3", "*.MP3", "*.wav", "*.WAV", "*.m4a", "*.M4A", "*.aac", "*.flac", "*.ogg", "*.opus", "*.mp4")
WORKERS = ("#io+", "#io-", "#ONE", "#ZRO", "#TRASH")
STYLES = ("ambient", "breakbeat", "drum-and-bass", "dubstep", "heavy-beats", "house", "lofi", "techno", "trance")
DRAWN_PROGRESS = re.compile(r"^\s*([\d.]+)s of\s*([\d.]+)s (?:drawn|written)")
CORES = os.cpu_count() or 1


def which(name):
    from shutil import which as _w
    return _w(name)


def rel(p):
    """a path inside the project shown the short way, as the engine's own scripts write it"""
    try:
        return str(Path(p).resolve().relative_to(ROOT))
    except (ValueError, OSError):
        return str(p)


# ----------------------------------------------------------------------------------- converting a song
def convert_argv(src, dst):
    """(argv, how) that writes `dst` as 48 kHz stereo 16-bit WAV, or (None, why) if nothing can."""
    if which("gst-launch-1.0"):
        return ([
            "gst-launch-1.0", "-q",
            "filesrc", "location=" + str(src), "!", "decodebin", "!", "audioconvert", "!", "audioresample", "!",
            "audio/x-raw,format=S16LE,channels=2,rate=48000", "!", "wavenc", "!",
            "filesink", "location=" + str(dst),
        ], "GStreamer")
    if which("ffmpeg"):
        return (["ffmpeg", "-v", "error", "-y", "-i", str(src), "-ac", "2", "-ar", "48000", "-c:a", "pcm_s16le", str(dst)], "FFmpeg")
    return (None, "neither GStreamer (gst-launch-1.0) nor FFmpeg is installed, so this song cannot be converted")


# ----------------------------------------------------------------------------------- one step of a run
class Step:
    """One command. `kind` is how its progress reads: 'film' lines give a fraction, anything else pulses."""

    def __init__(self, name, argv, kind="pulse", cwd=None, env=None, out=None, tag=None, skip_existing=True):
        self.name, self.argv, self.kind = name, [str(a) for a in argv], kind
        self.cwd, self.env = str(cwd or ROOT), env
        self.out = Path(out) if out else None          # what it writes: used to skip a done stage and to make the folder
        self.skip_existing = skip_existing
        self.tag = tag or ""                           # a short label in front of its lines when several run at once

    def line(self):
        return " ".join(shlex.quote(a) for a in self.argv)


# ----------------------------------------------------------------------------------- small widgets
class FileRow(Gtk.Box):
    """label, path entry, Browse. `mode` is 'file' or 'folder'."""

    def __init__(self, window, label, mode="file", patterns=(), filter_name="Files", width=46, hint=None):
        super().__init__(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        self.window, self.mode, self.patterns, self.filter_name = window, mode, patterns, filter_name
        lab = Gtk.Label(label=label, xalign=0.0)
        lab.set_size_request(150, -1)
        self.entry = Gtk.Entry(hexpand=True, width_chars=width)
        if hint:
            self.entry.set_placeholder_text(hint)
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
        dialog = Gtk.FileChooserNative.new(self.get_first_label(), self.window, action, "Choose", "Cancel")
        if self.patterns:
            flt = Gtk.FileFilter()
            flt.set_name(self.filter_name)
            for pat in self.patterns:
                flt.add_pattern(pat)
            dialog.add_filter(flt)
            every = Gtk.FileFilter()
            every.set_name("Everything")
            every.add_pattern("*")
            dialog.add_filter(every)
        start = self.get()
        folder = Path(start).parent if start and Path(start).parent.is_dir() else ROOT
        try:
            dialog.set_current_folder(Gio.File.new_for_path(str(folder)))
        except GLib.Error as exc:
            self.window.say("could not open that folder: %s" % exc.message)
        dialog.connect("response", self._chosen)
        self._keep = dialog
        dialog.show()

    def get_first_label(self):
        child = self.get_first_child()
        return ("Choose " + child.get_label()) if isinstance(child, Gtk.Label) else "Choose"

    def _chosen(self, dialog, response):
        if response == Gtk.ResponseType.ACCEPT:
            f = dialog.get_file()
            if f is not None and f.get_path():
                self.set(f.get_path())
        dialog.destroy()
        self._keep = None


def spin(low, high, step, value, digits=0):
    s = Gtk.SpinButton.new_with_range(low, high, step)
    s.set_digits(digits)
    s.set_value(value)
    return s


def labelled(label, widget, width=150):
    box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
    lab = Gtk.Label(label=label, xalign=0.0)
    lab.set_size_request(width, -1)
    box.append(lab)
    box.append(widget)
    return box


def heading(text):
    lab = Gtk.Label(xalign=0.0)
    lab.set_markup("<b>" + GLib.markup_escape_text(text) + "</b>")
    lab.set_margin_top(10)
    return lab


def page_box():
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
    for side in ("top", "bottom", "start", "end"):
        getattr(box, "set_margin_" + side)(12)
    scroller = Gtk.ScrolledWindow(hexpand=True, vexpand=True)
    scroller.set_child(box)
    return box, scroller


# ----------------------------------------------------------------------------------- the window
class Window(Gtk.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title="Pawn-E engine")
        self.set_default_size(1060, 820)
        self.running = {}            # the stages going right now, by id(step)
        self.pending = []             # the stages of this phase not started yet
        self.phases, self.phase_i, self.limit = [], -1, 1
        self.phase_label, self.phase_total, self.phase_done = "", 0, 0
        self.started = 0.0
        self.pulse_id = None
        self.stopping = False

        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.set_child(outer)
        notebook = Gtk.Notebook()
        notebook.set_vexpand(True)
        outer.append(notebook)
        notebook.append_page(self._inputs_page(), Gtk.Label(label="Inputs"))
        notebook.append_page(self._world_page(), Gtk.Label(label="World run"))
        notebook.append_page(self._film_page(), Gtk.Label(label="Film"))
        notebook.append_page(self._log_page(), Gtk.Label(label="Run"))
        self.notebook = notebook
        outer.append(self._run_bar())

        self.load_settings()
        self.say("Engine folder: " + str(ROOT))
        gst, ff = which("gst-launch-1.0"), which("ffmpeg")
        self.say("Song conversion: " + (("GStreamer at " + gst) if gst else ("FFmpeg at " + ff) if ff else
                                        "NOT AVAILABLE — install gstreamer1.0-tools or ffmpeg to use M4A"))
        self.say("Pick your files, switch the stages you want on, then press Run. "
                 "Dry run prints the exact commands without starting anything.\n")

    # ------------------------------------------------------------------ pages
    def _inputs_page(self):
        box, scroller = page_box()

        box.append(heading("Project folder"))
        hint = Gtk.Label(xalign=0.0, wrap=True,
                         label="Pick a project folder and every box below that can be filled in from it will be. "
                               "It looks for audio/, pictures/, structures/, story/, government/ and queue_run/.")
        box.append(hint)
        self.project = FileRow(self, "Project folder", mode="folder")
        box.append(self.project)
        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        fill = Gtk.Button(label="Fill in from this folder")
        fill.connect("clicked", lambda _b: self.autofill())
        row.append(fill)
        row.append(Gtk.Label(label="   "))
        row.append(Gtk.Label(xalign=0.0, label="(nothing is overwritten that you have already typed in, unless you tick this:)"))
        self.overwrite = Gtk.CheckButton(label="replace")
        row.append(self.overwrite)
        box.append(row)

        box.append(heading("Song"))
        self.song = FileRow(self, "Song", patterns=SONGS, filter_name="Audio")
        box.append(self.song)
        self.song_note = Gtk.Label(xalign=0.0, wrap=True, label="")
        box.append(self.song_note)
        self.song.entry.connect("changed", lambda _e: self.song_check())

        box.append(heading("Structure pages (six)"))
        box.append(Gtk.Label(xalign=0.0, wrap=True,
                             label="Either the read structures (.json) or the photographs of the pages. "
                                   "If you give photographs, switch on 'Read the pages' below and the doodle reader "
                                   "will turn each one into a structure first."))
        self.pages = []
        for k in range(6):
            r = FileRow(self, "Page %d" % (k + 1), patterns=("*.json", "*.JSON") + PICTURES, filter_name="Structure or picture")
            self.pages.append(r)
            box.append(r)
        sub = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        self.max_nodes = spin(2, 200, 1, 18)
        self.gap = spin(0, 30, 1, 3)
        sub.append(labelled("Most places kept", self.max_nodes, 150))
        sub.append(labelled("Gap", self.gap, 40))
        box.append(sub)

        box.append(heading("Art pictures (three)"))
        self.art = []
        for k in range(3):
            r = FileRow(self, "Art %d" % (k + 1), patterns=PICTURES, filter_name="Picture")
            self.art.append(r)
            box.append(r)

        box.append(heading("Project data"))
        self.story = FileRow(self, "Story", patterns=("*.txt", "*.TXT", "*.md"), filter_name="Text")
        self.grammar = FileRow(self, "Grammar (BNF)", patterns=("*.bnf", "*.BNF"), filter_name="Grammar")
        self.town = FileRow(self, "Town folder", mode="folder", hint="the folder holding town.py")
        self.main_street = FileRow(self, "Main street", patterns=("*.json",), filter_name="JSON")
        self.participation = FileRow(self, "Participation space", mode="folder", hint="the folder holding participation/")
        self.ledger = FileRow(self, "Decision ledger", patterns=("*.json",), filter_name="JSON")
        for r in (self.story, self.grammar, self.town, self.main_street, self.participation, self.ledger):
            box.append(r)
        return scroller

    def _world_page(self):
        box, scroller = page_box()
        self.do_convert = Gtk.CheckButton(label="Convert the song to WAV when the engine cannot read it")
        self.do_convert.set_active(True)
        self.do_pages = Gtk.CheckButton(label="Read the pages with the doodle reader (needed if the pages above are pictures)")
        self.do_world = Gtk.CheckButton(label="Run the world (writes the record)")
        self.do_world.set_active(True)
        self.do_film = Gtk.CheckButton(label="Make the film")
        self.do_film.set_active(True)
        self.do_m4a = Gtk.CheckButton(label="Write the soundtrack on its own as an M4A (the engine's AAC encoder and MP4 writer, no video track)")
        box.append(heading("Stages"))
        for c in (self.do_convert, self.do_pages, self.do_world, self.do_film, self.do_m4a):
            box.append(c)
        self.skip_done = Gtk.CheckButton(label="Skip a stage whose output file is already there")
        self.skip_done.set_active(True)
        box.append(self.skip_done)

        box.append(heading("The world run"))
        box.append(Gtk.Label(xalign=0.0, wrap=True,
                             label="This runs the queue government and writes the record the film is drawn from. "
                                   "It prints nothing until it finishes, so the bar below only shows that it is alive."))
        self.seconds = spin(1, 100000, 1, 1488)
        self.seed = spin(0, 10 ** 9, 1, 88)
        self.art_detail = spin(64, 4000, 20, 1200)
        self.newcomer = Gtk.Entry(text="", width_chars=28)
        self.newcomer.set_placeholder_text("name of the newcomer who opens locks; empty for none")
        self.script = FileRow(self, "Meetings script", patterns=("*.json",), filter_name="JSON", hint="optional")
        self.record = FileRow(self, "Record out", patterns=("*.json",), filter_name="JSON")
        box.append(labelled("Seconds", self.seconds))
        box.append(labelled("Seed", self.seed))
        box.append(labelled("Art detail (px)", self.art_detail))
        box.append(labelled("Newcomer", self.newcomer))
        box.append(self.script)
        box.append(self.record)
        return scroller

    def _film_page(self):
        box, scroller = page_box()
        box.append(heading("How the film is made"))
        self.mode_one = Gtk.CheckButton(label="One pass: one continuous file, written straight by the engine (needs no outside program)")
        self.mode_one.set_active(True)
        self.mode_acts = Gtk.CheckButton(label="Acts: one file per act, to be joined afterwards (joining needs FFmpeg)")
        self.mode_acts.set_group(self.mode_one)
        box.append(self.mode_one)
        box.append(self.mode_acts)

        box.append(heading("Picture"))
        self.fps = spin(1, 60, 1, 10)
        self.qp = spin(0, 51, 1, 34)
        self.keyframe = spin(1, 100000, 10, 1200)
        self.target_mb = spin(0, 100000, 10, 470)
        self.use_target = Gtk.CheckButton(label="aim at this many megabytes (the quantizer follows)")
        self.use_target.set_active(True)
        self.viewer = Gtk.DropDown.new_from_strings(list(WORKERS))
        self.viewer.set_selected(1)
        self.limit_seconds = spin(0, 100000, 10, 0)
        self.use_limit = Gtk.CheckButton(label="draw only this many seconds from the start (a check run)")
        box.append(labelled("Frames a second", self.fps))
        box.append(labelled("Quantizer", self.qp))
        box.append(labelled("Keyframe every", self.keyframe))
        box.append(labelled("Target MB", self.target_mb))
        box.append(self.use_target)
        box.append(labelled("First-person view", self.viewer))
        box.append(labelled("Seconds", self.limit_seconds))
        box.append(self.use_limit)

        box.append(heading("How many at a time"))
        box.append(Gtk.Label(xalign=0.0, wrap=True,
                             label="Acts mode renders pieces that do not depend on each other, so several can run at "
                                   "once and are joined afterwards by the engine's own writer. One-pass mode cannot: "
                                   "each picture is predicted from the one before it, so it is always one at a time. "
                                   "This machine has %d cores (%d of them real). Each worker holds its own copy of the "
                                   "art, so more workers want more memory; fewer, larger pieces spend less time reading "
                                   "the art and more memory while drawing."
                                   % (CORES, max(1, CORES // 2))))
        self.workers = spin(1, 16, 1, min(4, max(1, CORES // 2)))
        box.append(labelled("Workers", self.workers))
        self.do_join = Gtk.CheckButton(label="Join the pieces into one film when they are all done (the engine's own joiner)")
        self.do_join.set_active(True)
        box.append(self.do_join)

        box.append(heading("Drawing detail"))
        box.append(Gtk.Label(xalign=0.0, wrap=True,
                             label="The director draws each panel at this many times the output size and shrinks it. "
                                   "2 keeps thin pen lines smooth. 1 draws straight at the output size: about half the "
                                   "drawing work, with harder edges."))
        self.supersample = spin(1, 3, 1, 2)
        box.append(labelled("Supersample", self.supersample))

        box.append(heading("Soundtrack"))
        box.append(Gtk.Label(xalign=0.0, wrap=True,
                             label="The song plays first, then remixes the engine makes from it, in this order, "
                                   "repeating until the film is covered. Write them as style:seed. Styles: " + ", ".join(STYLES) + "."))
        self.remix = Gtk.Entry(text="techno:1 house:2 ambient:3 trance:4", width_chars=56)
        box.append(labelled("Remixes", self.remix))

        box.append(heading("Drawing (acts mode only)"))
        self.acts = spin(1, 200, 1, 12)
        self.act_from = spin(0, 199, 1, 0)
        self.act_to = spin(0, 199, 1, 11)
        self.parts = spin(1, 16, 1, 3)
        self.shape = Gtk.DropDown.new_from_strings(["drawn", "invented"])
        self.look = Gtk.DropDown.new_from_strings(["machines", "settings"])
        self.canvas = Gtk.DropDown.new_from_strings(["one", "each"])
        self.likeness = spin(0, 1, 0.05, 0.9, digits=2)
        self.colour_likeness = spin(0, 1, 0.05, 1.0, digits=2)
        for lab, w in (("Acts in all", self.acts), ("From act", self.act_from), ("To act", self.act_to),
                       ("Pieces per act", self.parts), ("Shape", self.shape), ("Look", self.look),
                       ("Canvas", self.canvas), ("Likeness", self.likeness), ("Colour likeness", self.colour_likeness)):
            box.append(labelled(lab, w))

        box.append(heading("Where it goes"))
        self.out = FileRow(self, "Film out", patterns=("*.mp4",), filter_name="MP4")
        box.append(self.out)
        self.m4a = FileRow(self, "Soundtrack out", patterns=("*.m4a", "*.M4A", "*.mp4"), filter_name="M4A")
        box.append(self.m4a)
        box.append(Gtk.Label(xalign=0.0, wrap=True,
                             label="The soundtrack M4A is the same audio the film carries, written on its own with one "
                                   "audio track and no video. It runs as long as the film does."))
        return scroller

    def _log_page(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        for side in ("top", "bottom", "start", "end"):
            getattr(box, "set_margin_" + side)(12)
        self.view = Gtk.TextView(editable=False, cursor_visible=False)
        self.view.set_monospace(True)
        self.view.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
        self.buf = self.view.get_buffer()
        scroller = Gtk.ScrolledWindow(hexpand=True, vexpand=True)
        scroller.set_child(self.view)
        self.log_scroller = scroller
        box.append(scroller)
        return box

    def _run_bar(self):
        bar = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        for side in ("top", "bottom", "start", "end"):
            getattr(bar, "set_margin_" + side)(12)
        self.progress = Gtk.ProgressBar(show_text=True, text="ready")
        bar.append(self.progress)
        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        self.run_button = Gtk.Button(label="Run")
        self.run_button.connect("clicked", lambda _b: self.start(dry=False))
        self.dry_button = Gtk.Button(label="Dry run (print the commands)")
        self.dry_button.connect("clicked", lambda _b: self.start(dry=True))
        self.stop_button = Gtk.Button(label="Stop")
        self.stop_button.set_sensitive(False)
        self.stop_button.connect("clicked", lambda _b: self.stop())
        save = Gtk.Button(label="Remember these settings")
        save.connect("clicked", lambda _b: (self.save_settings(), self.say("settings saved to " + str(SETTINGS))))
        clear = Gtk.Button(label="Clear the log")
        clear.connect("clicked", lambda _b: self.buf.set_text(""))
        for b in (self.run_button, self.dry_button, self.stop_button, Gtk.Label(label="    "), save, clear):
            row.append(b)
        bar.append(row)
        return bar

    # ------------------------------------------------------------------ log
    def say(self, text):
        self.buf.insert(self.buf.get_end_iter(), text.rstrip("\n") + "\n")
        GLib.idle_add(self._scroll)

    def _scroll(self):
        adj = self.log_scroller.get_vadjustment()
        adj.set_value(adj.get_upper() - adj.get_page_size())
        return False

    # ------------------------------------------------------------------ settings
    def fields(self):
        return {
            "project": self.project, "song": self.song, "story": self.story, "grammar": self.grammar,
            "town": self.town, "main_street": self.main_street, "participation": self.participation,
            "ledger": self.ledger, "script": self.script, "record": self.record, "out": self.out, "m4a": self.m4a,
            **{"page%d" % k: r for k, r in enumerate(self.pages)},
            **{"art%d" % k: r for k, r in enumerate(self.art)},
        }

    def save_settings(self):
        data = {k: r.get() for k, r in self.fields().items()}
        data.update({
            "newcomer": self.newcomer.get_text(), "remix": self.remix.get_text(),
            "seconds": self.seconds.get_value(), "seed": self.seed.get_value(), "art_detail": self.art_detail.get_value(),
            "fps": self.fps.get_value(), "qp": self.qp.get_value(), "keyframe": self.keyframe.get_value(),
            "target_mb": self.target_mb.get_value(), "use_target": self.use_target.get_active(),
            "limit_seconds": self.limit_seconds.get_value(), "use_limit": self.use_limit.get_active(),
            "viewer": self.viewer.get_selected(), "mode_one": self.mode_one.get_active(),
            "acts": self.acts.get_value(), "act_from": self.act_from.get_value(), "act_to": self.act_to.get_value(),
            "parts": self.parts.get_value(), "shape": self.shape.get_selected(), "look": self.look.get_selected(),
            "canvas": self.canvas.get_selected(), "likeness": self.likeness.get_value(),
            "colour_likeness": self.colour_likeness.get_value(),
            "max_nodes": self.max_nodes.get_value(), "gap": self.gap.get_value(),
            "workers": self.workers.get_value(), "supersample": self.supersample.get_value(),
            "do_join": self.do_join.get_active(),
            "do_convert": self.do_convert.get_active(), "do_pages": self.do_pages.get_active(),
            "do_world": self.do_world.get_active(), "do_film": self.do_film.get_active(),
            "do_m4a": self.do_m4a.get_active(),
            "skip_done": self.skip_done.get_active(),
        })
        try:
            SETTINGS.write_text(json.dumps(data, indent=1), encoding="utf-8")
        except OSError as exc:
            self.say("could not save settings: %s" % exc)

    def load_settings(self):
        if not SETTINGS.is_file():
            return
        try:
            d = json.loads(SETTINGS.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            self.say("could not read settings (%s); starting empty" % exc)
            return
        for k, r in self.fields().items():
            if d.get(k):
                r.set(d[k])
        self.newcomer.set_text(d.get("newcomer", ""))
        self.remix.set_text(d.get("remix", self.remix.get_text()))
        for key, w in (("seconds", self.seconds), ("seed", self.seed), ("art_detail", self.art_detail),
                       ("fps", self.fps), ("qp", self.qp), ("keyframe", self.keyframe), ("target_mb", self.target_mb),
                       ("limit_seconds", self.limit_seconds), ("acts", self.acts), ("act_from", self.act_from),
                       ("act_to", self.act_to), ("parts", self.parts), ("likeness", self.likeness),
                       ("colour_likeness", self.colour_likeness), ("max_nodes", self.max_nodes), ("gap", self.gap),
                       ("workers", self.workers), ("supersample", self.supersample)):
            if key in d:
                w.set_value(d[key])
        for key, w in (("use_target", self.use_target), ("use_limit", self.use_limit), ("mode_one", self.mode_one),
                       ("do_convert", self.do_convert), ("do_pages", self.do_pages), ("do_world", self.do_world),
                       ("do_film", self.do_film), ("do_m4a", self.do_m4a), ("skip_done", self.skip_done),
                       ("do_join", self.do_join)):
            if key in d:
                w.set_active(bool(d[key]))
        if not self.mode_one.get_active():
            self.mode_acts.set_active(True)
        for key, w in (("viewer", self.viewer), ("shape", self.shape), ("look", self.look), ("canvas", self.canvas)):
            if key in d:
                w.set_selected(int(d[key]))
        self.song_check()

    # ------------------------------------------------------------------ filling in from a project folder
    def song_check(self):
        s = self.song.get()
        if not s:
            self.song_note.set_text("")
            return
        suffix = Path(s).suffix.lower()
        if suffix in ENGINE_AUDIO:
            self.song_note.set_text("The engine reads this as it is; no conversion needed.")
            return
        what = suffix or "this file"
        argv, how = convert_argv(s, "x.wav")
        if argv:
            self.song_note.set_text("The engine does not read %s, so it will be converted to WAV by %s first." % (what, how))
        else:
            self.song_note.set_text("The engine does not read %s, and %s." % (what, how))

    def autofill(self):
        base = Path(self.project.get())
        if not base.is_dir():
            self.say("that project folder does not exist: " + str(base))
            return
        over = self.overwrite.get_active()

        def put(row, value):
            if value and (over or not row.get()):
                row.set(str(value))

        def first(*globs):
            for g in globs:
                hits = sorted(base.glob(g))
                if hits:
                    return hits[0]
            return None

        put(self.song, first("audio/song.*", "audio/*.m4a", "audio/*.mp3", "audio/*.wav", "*.m4a", "*.mp3", "*.wav"))
        structures = sorted(base.glob("structures/page_*.json"))
        page_pics = sorted(base.glob("pictures/page_*.jpg")) + sorted(base.glob("pictures/page_*.png"))
        chosen = structures if len(structures) >= 6 else page_pics
        for k in range(6):
            if k < len(chosen):
                put(self.pages[k], chosen[k])
        if chosen is page_pics and len(page_pics) >= 6 and not structures:
            self.do_pages.set_active(True)
            self.say("the pages are pictures, so 'Read the pages' has been switched on")
        arts = sorted(base.glob("pictures/art_*.jpg")) + sorted(base.glob("pictures/art_*.png"))
        for k in range(3):
            if k < len(arts):
                put(self.art[k], arts[k])
        put(self.story, first("story/*.txt", "*.txt"))
        put(self.grammar, first("government/*.bnf", "**/grammar_*.bnf"))
        town = first("government/sim_source/town.py", "**/sim_source/town.py", "**/town.py")
        put(self.town, Path(town).parent if town else None)
        put(self.main_street, first("government/build10/upstream/pawnee/main_street.json", "**/main_street.json"))
        space = first("government/build10/participation/space.py", "**/participation/space.py")
        put(self.participation, Path(space).parent.parent if space else None)
        put(self.ledger, first("queue_run/ledger.json", "**/ledger.json"))
        put(self.record, base / "queue_run" / "record.json")
        put(self.out, base / "film_gui" / "film.mp4")
        put(self.m4a, base / "film_gui" / "soundtrack.m4a")
        self.save_settings()
        self.say("filled in from " + str(base))
        for name, row in (("song", self.song), ("story", self.story), ("grammar", self.grammar), ("town", self.town),
                          ("main street", self.main_street), ("participation space", self.participation), ("ledger", self.ledger)):
            if not row.get():
                self.say("  still empty: " + name)
        self.song_check()

    # ------------------------------------------------------------------ building the run
    def build(self):
        """-> (phases, problems). A phase is (label, [steps], how many may run at once)."""
        problems, steps = [], []

        def need(row, what, folder=False):
            p = row.get()
            if not p:
                problems.append("no " + what + " chosen")
                return None
            q = Path(p)
            if folder and not q.is_dir():
                problems.append(what + " is not a folder: " + p)
            elif not folder and not q.is_file():
                problems.append(what + " is not a file: " + p)
            return q

        pages = [r.get() for r in self.pages]
        arts = [r.get() for r in self.art]
        if any(not p for p in pages):
            problems.append("all six structure pages are needed")
        if any(not p for p in arts):
            problems.append("all three art pictures are needed")
        for p in pages + arts:
            if p and not Path(p).is_file():
                problems.append("missing: " + p)

        song = self.song.get()
        song_for_film = song
        if self.do_film.get_active() or self.do_m4a.get_active():
            if not song:
                problems.append("no song chosen")
            elif not Path(song).is_file():
                problems.append("missing song: " + song)
            elif Path(song).suffix.lower() not in ENGINE_AUDIO:
                dst = Path(self.out.get() or (ROOT / "film.mp4")).parent / (Path(song).stem + "_48k.wav")
                if self.do_convert.get_active():
                    argv, how = convert_argv(song, dst)
                    if argv is None:
                        problems.append(how)
                    else:
                        steps.append(Step("convert the song to WAV (%s)" % how, argv, out=dst))
                        song_for_film = str(dst)
                else:
                    problems.append("the engine cannot read %s and conversion is switched off"
                                    % Path(song).suffix.lower())

        work = Path(self.record.get() or (ROOT / "record.json")).parent / "gui_pages"
        structures = list(pages)
        if self.do_pages.get_active():
            structures = []
            for k, p in enumerate(pages):
                if not p:
                    continue
                if Path(p).suffix.lower() == ".json":
                    structures.append(p)
                    continue
                dst = work / ("page_%d.json" % (k + 1))
                steps.append(Step("read page %d" % (k + 1),
                                  [sys.executable, "-u", "-m", "pawne_engine.doodle_reader", p, "--out", dst,
                                   "--overlay", work / ("page_%d_overlay.png" % (k + 1)),
                                   "--max-nodes", int(self.max_nodes.get_value()), "--gap", int(self.gap.get_value())],
                                  out=dst))
                structures.append(str(dst))

        record = self.record.get()
        if not record:
            problems.append("no record file chosen")
        if self.do_world.get_active():
            town = need(self.town, "town folder", folder=True)
            main_street = need(self.main_street, "main street file")
            story = need(self.story, "story file")
            grammar = need(self.grammar, "grammar file")
            argv = [sys.executable, "-u", "-m", "pawne_engine.queues.world",
                    "--town", town or "", "--main-street", main_street or "", "--story", story or "",
                    "--grammar", grammar or "", "--art", *arts, "--structures", *structures,
                    "--seconds", int(self.seconds.get_value()), "--seed", int(self.seed.get_value()),
                    "--art-detail", int(self.art_detail.get_value()), "--out", record]
            if self.participation.get():
                argv += ["--participation", self.participation.get()]
            if self.ledger.get():
                argv += ["--ledger", self.ledger.get()]
            if self.newcomer.get_text().strip():
                argv += ["--newcomer", self.newcomer.get_text().strip()]
            if self.script.get():
                argv += ["--script", self.script.get()]
            # A world run is an explicit request to apply the current duration/seed/settings.
            # Do not let the generic "skip existing output" option silently bypass it.
            steps.append(Step("run the world", argv, out=record, skip_existing=False))
        elif record and not Path(record).is_file():
            problems.append("the world run is switched off but there is no record at " + record)

        if self.do_film.get_active():
            out = self.out.get()
            if not out:
                problems.append("no film file chosen")
            town = self.town.get()
            main_street = self.main_street.get()
            if not town or not main_street:
                problems.append("the film needs the town folder and the main street file")
            if self.mode_one.get_active():
                argv = [sys.executable, "-u", "-m", "pawne_engine.queues.stream_film",
                        "--record", record, "--art", *arts, "--structures", *structures,
                        "--town", town, "--main-street", main_street, "--song", song_for_film,
                        "--fps", int(self.fps.get_value()), "--seed", int(self.seed.get_value()),
                        "--viewer", int(self.viewer.get_selected()), "--qp", int(self.qp.get_value()),
                        "--keyframe-every", int(self.keyframe.get_value()), "--out", out]
                remixes = self.remix.get_text().split()
                if remixes:
                    argv += ["--remix", *remixes]
                if self.use_target.get_active() and self.target_mb.get_value() > 0:
                    argv += ["--target-mb", self.target_mb.get_value()]
                if self.use_limit.get_active() and self.limit_seconds.get_value() > 0:
                    argv += ["--seconds", self.limit_seconds.get_value()]
                steps.append(Step("draw and encode the film in one pass", argv, kind="film", out=out))
            else:
                if not which("ffmpeg"):
                    problems.append("acts mode cannot run here: pawne_engine/queues/film.py pipes its frames to "
                                    "x264 through FFmpeg (film.py line 389), and FFmpeg is not installed. One-pass "
                                    "mode uses the engine's own encoder and needs nothing outside it.")
                lo, hi = int(self.act_from.get_value()), int(self.act_to.get_value())
                if hi < lo:
                    problems.append("'to act' is before 'from act'")
                parts = int(self.parts.get_value())
                shape = ["drawn", "invented"][self.shape.get_selected()]
                look = ["machines", "settings"][self.look.get_selected()]
                canvas = ["one", "each"][self.canvas.get_selected()]
                base = Path(out).with_suffix("")
                pieces = []
                for act in range(lo, hi + 1):
                    for part in range(parts):
                        piece = Path("%s_act%02d_p%d.mp4" % (base, act, part))
                        argv = [sys.executable, "-u", "-m", "pawne_engine.queues.film",
                                "--record", record, "--art", *arts, "--structures", *structures,
                                "--acts", int(self.acts.get_value()), "--act", act,
                                "--fps", int(self.fps.get_value()), "--town", town, "--main-street", main_street,
                                "--look", look, "--canvas", canvas, "--shape", shape,
                                "--likeness", self.likeness.get_value(), "--colour-likeness", self.colour_likeness.get_value(),
                                "--out", piece]
                        if parts > 1:
                            argv += ["--part", part, "--parts", parts]
                        pieces.append(Step("act %d, piece %d" % (act, part), argv, kind="film", out=piece,
                                           tag="a%02d.%d" % (act, part)))
                self._acts_pieces = pieces

        if self.do_m4a.get_active():
            m4a = self.m4a.get()
            if not m4a:
                problems.append("no soundtrack file chosen")
            length = (self.limit_seconds.get_value() if self.use_limit.get_active() and self.limit_seconds.get_value() > 0
                      else self.seconds.get_value())
            argv = [sys.executable, "-u", str(HERE / "soundtrack_m4a.py"),
                    "--song", song_for_film, "--seconds", length, "--out", m4a]
            remixes = self.remix.get_text().split()
            if remixes:
                argv += ["--remix", *remixes]
            steps.append(Step("write the soundtrack as an M4A", argv, kind="film", out=m4a))

        # one stage at a time, except the page readings and the act pieces, which do not depend on each other
        workers = int(self.workers.get_value())
        phases, pages = [], []
        for st in steps:
            if st.name.startswith("read page "):
                pages.append(st)
            else:
                if pages:
                    phases.append(("reading the pages", pages, workers)); pages = []
                phases.append((st.name, [st], 1))
        if pages:
            phases.append(("reading the pages", pages, workers))
        if getattr(self, "_acts_pieces", None) and self.do_film.get_active() and not self.mode_one.get_active():
            at = next((i for i, (lab, _, _) in enumerate(phases) if lab.startswith("write the soundtrack")), len(phases))
            inserted = [("rendering %d pieces, %d at a time" % (len(self._acts_pieces), workers), self._acts_pieces, workers)]
            if self.do_join.get_active():
                out = self.out.get()
                join_argv = [sys.executable, "-u", "-m", "pawne_engine.mp4.mp4_join",
                             *[str(st.out) for st in self._acts_pieces], "--out", out]
                inserted.append(("joining the pieces", [Step("join the pieces into one film", join_argv, out=out)], 1))
            phases[at:at] = inserted
        self._acts_pieces = None
        return phases, problems

    # ------------------------------------------------------------------ running
    def start(self, dry):
        if self.running:
            self.say("something is already running; press Stop first")
            return
        self.save_settings()
        phases, problems = self.build()
        if problems:
            self.notebook.set_current_page(3)
            self.say("\n--- cannot run yet ---")
            for p in problems:
                self.say("  " + p)
            return
        if not phases:
            self.say("no stages are switched on")
            return
        self.notebook.set_current_page(3)
        if dry:
            self.say("\n--- the commands, in order (run from %s) ---" % ROOT)
            for label, steps, limit in phases:
                self.say("\n# %s%s" % (label, "" if limit == 1 or len(steps) == 1 else "   (%d at a time)" % limit))
                for st in steps:
                    self.say(st.line())
            self.say("")
            return
        self.phases, self.phase_i = phases, -1
        self.started = time.time()
        self.stopping = False
        self.run_button.set_sensitive(False)
        self.dry_button.set_sensitive(False)
        self.stop_button.set_sensitive(True)
        self.say("\n=== run started: %d stage%s ===" % (len(phases), "" if len(phases) == 1 else "s"))
        self.next_phase()

    def next_phase(self):
        self.phase_i += 1
        while self.phase_i < len(self.phases):
            label, steps, limit = self.phases[self.phase_i]
            todo = []
            for st in steps:
                if self.skip_done.get_active() and getattr(st, "skip_existing", True) and st.out is not None and st.out.exists():
                    self.say("--- %s: skipped, %s is already there ---" % (st.name, rel(st.out)))
                else:
                    st.frac = 0.0
                    todo.append(st)
            if todo:
                self.pending, self.limit = list(todo), max(1, int(limit))
                self.phase_label, self.phase_total, self.phase_done = label, len(todo), 0
                self.say("\n=== %s (%d of %d) ===" % (label, self.phase_i + 1, len(self.phases)))
                self.show_progress()
                if self.pulse_id is None and not any(st.kind == "film" for st in todo):
                    self.pulse_id = GLib.timeout_add(250, self._pulse)
                self.fill()
                return
            self.phase_i += 1
        self.finish("all stages done")

    def fill(self):
        while self.pending and len(self.running) < self.limit:
            self.launch(self.pending.pop(0))

    def launch(self, step):
        self.say("\n--- %s ---" % step.name)
        self.say("$ " + step.line())
        if step.out is not None:
            try:
                step.out.parent.mkdir(parents=True, exist_ok=True)
            except OSError as exc:
                self.say("could not make the output folder: %s" % exc)
        env = dict(os.environ)
        env["PYTHONUNBUFFERED"] = "1"
        env["PAWNE_SUPERSAMPLE"] = str(int(self.supersample.get_value()))
        if step.env:
            env.update(step.env)
        try:
            proc = subprocess.Popen(step.argv, cwd=step.cwd, env=env, stdin=subprocess.DEVNULL,
                                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                    text=True, bufsize=1, start_new_session=True)
        except OSError as exc:
            self.say("could not start it: %s" % exc)
            self.finish("stopped: a stage would not start")
            return
        self.running[id(step)] = (proc, step)
        threading.Thread(target=self._reader, args=(proc, step), daemon=True).start()

    def _elapsed(self):
        s = int(time.time() - self.started)
        return "%d:%02d:%02d so far" % (s // 3600, (s % 3600) // 60, s % 60)

    def show_progress(self):
        if not self.phase_total:
            return
        running = [st for _, st in self.running.values()]
        part = sum(st.frac for st in running)
        done = self.phase_done + part
        f = max(0.0, min(1.0, done / self.phase_total))
        self.progress.set_fraction(f)
        if self.phase_total == 1:
            where = "%.0f%%" % (100 * f)
        else:
            where = "%d of %d done, %d running" % (self.phase_done, self.phase_total, len(running))
        left = ""
        spent = time.time() - self.started
        if f > 0.02:
            left = ", about %d min left" % max(0, (spent / f - spent) / 60)
        self.progress.set_text("%s - %s, %s%s" % (self.phase_label, where, self._elapsed(), left))

    def _pulse(self):
        if not self.running:
            return False
        self.progress.pulse()
        self.progress.set_text("%s - %s" % (self.phase_label, self._elapsed()))
        return True

    def _reader(self, proc, step):
        for line in proc.stdout:
            GLib.idle_add(self._line, line.rstrip("\n"), step)
        code = proc.wait()
        GLib.idle_add(self._done, code, step)

    def _line(self, text, step):
        self.say(("[%s] " % step.tag if step.tag and self.phase_total > 1 else "") + text)
        m = DRAWN_PROGRESS.match(text)
        if m and step.kind == "film":
            done, total = float(m.group(1)), float(m.group(2))
            if total > 0:
                step.frac = max(0.0, min(1.0, done / total))
                self.show_progress()
        return False

    def _done(self, code, step):
        self.running.pop(id(step), None)
        if code == 0:
            self.say("--- %s: finished ---" % step.name)
            self.phase_done += 1
        elif code < 0:
            self.say("--- %s: stopped ---" % step.name)
        else:
            self.say("--- %s: FAILED, exit code %d ---" % (step.name, code))
            if not self.stopping:
                self.stopping = True
                self.pending = []
                if self.running:
                    self.say("stopping the %d other stage%s still running"
                             % (len(self.running), "" if len(self.running) == 1 else "s"))
                    self.kill_running()
        if self.stopping:
            if not self.running:
                self.finish("failed at: " + step.name)
            return False
        self.show_progress()
        if self.pending:
            self.fill()
        elif not self.running:
            if self.pulse_id:
                GLib.source_remove(self.pulse_id)
                self.pulse_id = None
            self.next_phase()
        return False

    def kill_running(self):
        for proc, step in list(self.running.values()):
            try:
                os.killpg(os.getpgid(proc.pid), signal.SIGTERM)
            except (ProcessLookupError, PermissionError):
                try:
                    proc.kill()
                except Exception:
                    pass

    def finish(self, message):
        self.pending = []
        if self.pulse_id:
            GLib.source_remove(self.pulse_id)
            self.pulse_id = None
        self.run_button.set_sensitive(True)
        self.dry_button.set_sensitive(True)
        self.stop_button.set_sensitive(False)
        self.progress.set_fraction(1.0 if message.startswith("all") else 0.0)
        self.progress.set_text("%s (%s)" % (message, self._elapsed()))
        self.say("\n=== %s, %s ===" % (message, self._elapsed()))
        if message.startswith("all"):
            for what, row in (("film", self.out), ("soundtrack", self.m4a)):
                path = row.get()
                if path and Path(path).is_file():
                    self.say("%s: %s  (%.1f MB)" % (what, path, Path(path).stat().st_size / 1e6))

    def stop(self):
        if not self.running and not self.pending:
            return
        self.say("\n--- stopping ---")
        self.stopping = True
        self.pending = []
        self.kill_running()


class App(Gtk.Application):
    def __init__(self):
        super().__init__(application_id="org.pawne.engine.gui")

    def do_activate(self):
        win = getattr(self, "win", None)
        if win is None:
            self.win = Window(self)
        self.win.present()


def main():
    if not (ROOT / "pawne_engine").is_dir():
        print("this window must sit in gui/ inside the folder that holds pawne_engine/", file=sys.stderr)
        return 2
    return App().run(None)


if __name__ == "__main__":
    sys.exit(main())

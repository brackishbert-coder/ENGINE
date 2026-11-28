# HIGH-LEVEL, OUT-OF-SYSTEM WORK

# The engine's window

    ./pawne-gui

One window over the three commands that make a film, so a run needs no typing:

| Stage | What it runs | Switch |
|---|---|---|
| Convert the song | GStreamer (or FFmpeg), only when the engine cannot read the file | automatic for anything that is not WAV or MP3 |
| Read the pages | `pawne_engine.doodle_reader`, once per page picture | "Read the pages" |
| Run the world | `pawne_engine.queues.world`, writes the record | "Run the world" |
| Make the film | `pawne_engine.queues.stream_film` (one pass) or `pawne_engine.queues.film` (acts) | "Make the film" |
| Write the soundtrack | `gui/soundtrack_m4a.py` — the engine's own AAC encoder and MP4 writer, one audio track, no video | "Write the soundtrack ... as an M4A" |

Anything already made is skipped, so a run can pick up where the last one stopped: switch the world
run off and an existing record is used as it is.

## What it needs

Python 3.10 or newer with PyGObject (GTK 4), which Ubuntu has as `python3-gi` and
`gir1.2-gtk-4.0`. For a song that is not WAV or MP3: `gstreamer1.0-tools` and
`gstreamer1.0-plugins-good` (`gstreamer1.0-libav` or `gstreamer1.0-plugins-bad` for M4A), or
FFmpeg. The window says which of the two it found when it opens, and refuses the run in plain
words if neither is there.

## The buttons

- **Project folder**, then **Fill in from this folder** — fills in the song, the six pages, the
  three art pictures, the story, the grammar, the town, the main street, the participation space
  and the ledger by looking for the usual folder names. It leaves anything you have already typed
  alone unless "replace" is ticked, and says in the log what it could not find.
- **Dry run** — prints the exact commands it would run, in order, and runs nothing. Copy them into
  a terminal if you would rather drive it by hand.
- **Run** — runs the stages in order. The bar shows the film's real progress (it reads the engine's
  own "Ns of Ns drawn" lines) and an estimate of the time left. The world run prints nothing until
  it finishes, so there the bar only shows that it is alive.
- **Stop** — ends the running stage and everything it started, and stops the run there.
- **Remember these settings** — writes `gui/settings.json`, which is read back the next time the
  window opens. A run saves them too.

## Where things land

Pages read from pictures go to `gui_pages/` beside the record, and a converted song goes beside the
film, both leaving the originals untouched. The film is one MP4 with the soundtrack inside it, and
the soundtrack stage writes that same audio on its own as an M4A: the song the engine read, then the
remixes its remix engine made, joined by its own arranger, through its own AAC encoder and MP4
writer. Each output gets a `.json` beside it saying what went in.

The soundtrack stage runs on its own: switch the world run and the film off and it will convert the
song and write the M4A, nothing else.

One thing to know about the M4A: `mp4/mp4_writer.py` writes the same `ftyp` for every file it makes
(`isom`, listing `avc1` among the compatible brands), so an audio-only file carries that brand rather
than `M4A `. Players go by the track, not the brand, so it plays; making the brand follow the tracks
would be a small change inside the writer.

## What it does not do

It does not join the pieces of an acts-mode render; that needs FFmpeg, and the engine's own
`render_machines.sh` shows the command. One-pass mode needs no joining and no outside program.

# The 96969 engine

High-level, out-of-system work.

The 96969 engine runs one wave and reads it three ways every bar. The three readers are anger, love and fear. A simple rule decides what happens next. If one engine's key fits all three readings, that engine plays. If no engine fits and love is present, the mismatch becomes a new engine. If no engine fits and love is absent, the bar is a gap and anger and fear are left behind.

Every reading comes from the same wave run, so nothing is placed by hand. This package contains no recordings, no pictures from anyone's life, and no character material. The sounds and pictures it makes are generated from the mathematics.

## What is in the folder

| Path | What it is |
|---|---|
| `run96969.py` | Builds the piece: the picture, the sound, the report and the ledger. |
| `glyph.py` | The rule itself: the readers' thresholds, the fit test, new engines and gaps. |
| `wave_engine/` | The wave: the simulation, the sound it makes, and the drawing of its picture. |
| `wave_engine/pen.py` | The small drawing layer the pictures are made with. |
| `configs/wave_default.json` | Every setting of the wave, with its default values. |
| `tests/test_engine.py` | Fifteen tests, including a regression check against the reference counts. |
| `doctor.py` | Checks the machine and says whether the engine is ready to run. |
| `requirements.txt` | The Python packages needed. |
| `out/` | The finished piece from the last build: the video, the sound, the report and the ledger. |

## Setup

1. Install Python 3.
2. Install ffmpeg and put it on the PATH. It is used only for the video file.
3. Install the packages: `python3 -m pip install -r requirements.txt`.
4. Check the machine: `python3 doctor.py`.

## Running

- Build the whole piece: `python3 run96969.py`. This writes `out/96969.mp4`, `out/96969.wav`, `out/96969_report.json` and `out/96969_ledger.json`. It takes under a minute on an ordinary laptop.
- Save single frames: `python3 run96969.py preview 10 40`. Each number is a time in seconds.
- Run the tests: `python3 tests/test_engine.py`.

A correct build prints `pass` for all seven checks and the counts `{"fit": 34, "new mark": 2, "gap": 15}`.

## The readers

- **Anger** counts force in each bar: crests that charge the ratchet, hard two-tooth hits, and silence gates.
- **Love** asks whether the wave's five phases agree. The reading is the order r, from 0 to 1. Each new engine lowers the love threshold slightly, so love includes more over time.
- **Fear** asks how much of the wave's energy hides in the depth strand, which the picture does not show directly.

## The engines

An engine is a key with three teeth, one for each reader. A tooth stands up when that reader is present in the bar. The engines are named by the readers they use:

- `anger engine`, `love engine`, `fear engine`: the three starting engines.
- `anger and love, transmuted`, `love and fear, transmuted`, `all three, transmuted`: engines born from mismatches while love was present.
- `anger and fear, left behind` and `empty`: the two gap kinds, where love was absent.

Each engine has its own clock. That clock runs only while the engine is heard, so each sound source keeps its place in its own time.

## Rules the build keeps

- Every silence gate, called The Rest, is exact digital zero in the sound.
- The sound is never clipped.
- Two runs with the same settings give the same result.
- New engines appear only where love is present. Gaps appear only where love is absent.

## Changes from the earlier package

This package was made from the earlier engine package with these changes:

- The recordings and the story pieces built on them are removed. Those were the giraffe engine, the CAT3 whale film, the 696 heart engine and the voice recordings. The love and fear sounds are now generated in `run96969.py`.
- The engine names are the reader names. The whale and giraffe names are gone.
- Every name of a person or an AI collaborator is removed from the code, the credits and this document. The wave engine is credited to "an AI collaborator".
- The drawing layer is now `wave_engine/pen.py`, the generic part of the earlier drawing tool. Its character drawings, its personal credits and its research demos are not included.
- The whale drawing and the whale glide in the sound are now the release glide, with the same sound and no drawing.

## Open items for the owner

- Add the author's name to the credits in `run96969.py` (the line that says "Author: [name to be added by the owner]") and in `wave_engine/draw.py`.
- Choose a license before selling or giving it away. Check the rights to the wave engine's code, which was written with an AI collaborator.
- Decide when the work is "in-system". Until then, the marker "high-level, out-of-system work" stays in every file.

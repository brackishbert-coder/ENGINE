<!-- HIGH-LEVEL, OUT-OF-SYSTEM WORK -->
# Pawne engine: the five-minute guide

The engine makes films. Pictures are drawn by a *director*, sound comes from its own speech maker or from your
music, and the video file is written by the engine's own H.264, AAC and MP4 code. No outside video program is used.

## 1. Install (one minute)

You need Python 3.10 or newer.

    python3 -m venv pawne-env
    . pawne-env/bin/activate            # on Windows: pawne-env\Scripts\activate
    pip install .                       # run this in the folder that holds pyproject.toml

Check it: `pawne-speech-check --out hello` writes `hello.wav`, `hello.mp4` and `hello.txt`.

## 2. A film of a town (one minute)

    pawne-town --out town.mp4 --seconds 30 --seed 314

Walkers pick places, follow the roads and talk when they meet. The same seed always gives the same film.
Add `--gif town.gif` for a GIF of the same picture.

## 3. Your own town and cast (two minutes)

    pawne-town-edit mytown.json new "Pebble Cove" 1600 1200
    pawne-town-edit mytown.json add-place Bakery shop 400 360
    pawne-town-edit mytown.json add-place "Fish Dock" park 1200 840
    pawne-town-edit mytown.json check          # says plainly what is wrong, if anything
    pawne-town-edit mytown.json preview map.png

A cast file chooses who walks and how they sound (voices: narrator, bass, baritone, tenor, alto, soprano, child,
elder, whisper, robot; or your own settings, see `pawne_engine/town/cast.py`):

    {"agents": [{"name": "Moss", "speed": 110, "colour": [90, 220, 120], "voice": "alto"},
                {"name": "Pip",  "speed": 90,  "voice": {"base": "child", "rate": 1.2}}]}

    pawne-town --out mine.mp4 --town mytown.json --cast cast.json

## 4. A film from files (one minute)

    pawne-film --audio song.mp3 --structure ideas.md --art one.png two.jpg --seed 7 --output film.mp4

Audio is MP3 or WAV. Structure files are Markdown, text or JSON; lines like `wake -> coffee -> work` become
questions answered by their destinations on screen. Pictures are BMP, JPEG or PNG. Anything else: convert it first.
`--report notes.json` lists what was used and what was left alone. Add `--credit "Your Name"` for an end card.

## 5. Use your own director

Both films draw through a director. Yours only has to follow the contract in `pawne_engine/director/api.py`;
`pawne_engine/director/samples/` has two working examples. Pass it with `--director` (town) or `--toolkit` (files).

## What it reads and writes

In: MP3, WAV, BMP, JPEG, PNG, and text or JSON for structure. Out: MP4 (and GIF).

Every completed native MP4 also writes a deterministic `NAME.mp4.manifest.json` receipt beside it. The receipt
records the output hash and byte count, encoding configuration, stream dimensions, and hashes of the exact RGB
frames and padded PCM samples supplied to the encoders. It contains no wall-clock timestamp or absolute path.

## Good to know

- Speech is a formant synthesiser: clearly artificial, steady and reproducible. Listen with `pawne-speech-check`.
- Music is encoded by the engine's own AAC encoder, which is experimental and keeps only the strongest parts
  of each sound, so music comes out thin. Speech and simple tones come through better.
- Everything is held in memory while rendering; long, large films need a lot of it.
- Director scripts, toolkit `.py` files, plugin files and Python modules are trusted code. They execute with the
  same permissions as the engine; these extension mechanisms are not sandboxes.

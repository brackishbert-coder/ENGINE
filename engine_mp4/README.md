# Pawn-E Independent MP4 Engine - Step 8 final package

## What this actually is

A source distribution for the project-authored MP4 writer, H.264 video encoder,
AAC-LC audio encoder, synchronization engine, and bridge to the existing
Doodle Director. Its only media output format is MP4 with H.264 and AAC tracks.
No FFmpeg (nor another third-party media encoder or muxer) is invoked to
**produce** the video. No pre-rendered media, songs, photographs, or seed files
are bundled or required by the engine distribution.

Doodle Director is included as its original source, unchanged. It uses **Pillow**
for image drawing. Python and Pillow are runtime dependencies; the MP4 codecs
and muxer themselves are authored in this package and use the standard library.
This is *not* a claim that every line of the drawing stack is dependency-free.

## Quick start / interface

From the directory containing the engine source:

    python run_engine.py --check

The command above needs no external input files. To render, supply a trusted
Python script that defines `build_director()` and returns a Doodle Director
instance with a timeline. Supply an optional script defining
`make_pcm(sample_count)`, returning channel-major float PCM at **48,000 Hz**.
If no PCM provider is given, the bridge encodes silence.

    python run_engine.py --director-script example_director.py --audio-script example_audio.py --output output.mp4

`example_director.py` and `example_audio.py` are optional source examples
that synthesize their content on demand, not bundled media or required assets.
User-owned drawing/score code can replace either. The engine **does not
interpret or redefine seeds**, and the CLI path arguments are not seeds.

Other CLI flags: `--fps` (default 12), `--width` (720), `--height` (480),
`--channels` (1 or 2, default 2), `--max-sfb` (default 12).
The `--director-script`, `--audio-script`, and `--output` paths are validated as
**7-bit ASCII both as supplied and as resolved**. This includes directories,
filenames, extensions, and punctuation. Non-ASCII periods are rejected. The
scripts are executed as trusted **source code**, not as arbitrary data.
Direct calls to internal modules bypass the CLI's front-door argument handling,
but `ascii_path()` continues to validate output paths inside the writer.

## Tests

    python -m unittest discover -v

35 tests passed in the final build environment. The tests generate required
synthetic pictures/audio in memory and temporary files; they do not depend on
bundled media. The optional read-only independent decoder tests use installed
`ffmpeg` / `ffprobe` solely to **verify** produced files. If these QA tools are
absent, those specific tests skip. They are not necessary to *encode* MP4.

The QA-only tool may be invoked on any output:

    python quality_audit.py output.mp4 --out audit.json

For the production engine's own artifact, see `example_director.py` and
`example_audio.py`. The result is not a claim of a production-quality show.

## Limits and honest status

* H.264 is baseline-oriented with PCM macroblocks and P-skip on unchanged
  regions; no general motion estimation or advanced rate control.
* AAC-LC is functional but intentionally uses restricted spectral encoding.
  **Music-grade fidelity has not been established.**
* Director bridge materializes all RGB frames in RAM before encoding. Long
  1080p productions can consume substantial memory.
* Width/height should align to the current H.264 encoder constraints; the
  proven Director output resolution is **720x480**.
* Broad device/player compatibility, large files, and long-form durability have
  not been proved by the short independent decode and seeking checks.
* There was an in-app Step 7 playback issue. A retry loaded and looked crisp
  to the user, but the cause was undetermined. Open tickets are preserved.
* GOLD-001 (frame rate benchmark and draw_speed=+infinity) is **an optional
  future stretch goal**, not an implemented interface or a packaging blocker.

## Files and responsibilities

- `mp4_writer.py`: owned MP4 container serialization, path gate.
- `h264_encoder.py`: owned H.264 picture encoding, intra and P-skip.
- `aac_encoder.py`: owned AAC-LC PCM encoding.
- `av_engine.py`: own timed A/V encode pipeline.
- `doodle_director_original.py`: the original drawing engine, uses Pillow.
- `director_bridge.py`: native Director timeline to RGB24 frames to MP4.
- `run_engine.py`: **new Step 8** 7-bit ASCII validated CLI.
- `example_director.py`, `example_audio.py`: optional synthetic code examples.
- `test_*.py`: self-contained regression tests and optional decoder tests.
- `quality_audit.py`: read-only compatibility audit requiring external decoder.
- `tickets/`: observations and optional stretch goal; none are closed here.
- `test_results.txt`: full final-package test results.

## Source-history note

This distribution is an assembly of the verified **Step 7 source** plus the
**Step 8 CLI, tests, and documentation**. It preserves the original Doodle
Director module unmodified; it does not contain complete old Pawn-E episodes,
seeds or soundtrack material. It does not silently replace the user's broader
production machine with this narrowly scoped MP4 subsystem.

## Default credits (post-Step 8 revision)

The command-line entry point appends an **11-second final credits card** to
any Doodle Director timeline. Defaults are:

    Created by the author
    AI Creative Collaborator: Sparkle GPT
    Guardian of the translation: Commander Carrot

You can add credits without editing the engine or its seeds:

    python run_engine.py --director-script my_director.py --output film.mp4 --credit "Guest Artist" --credit "Sound Designer: Guest"

`--credit` is repeatable and additive: the default creators stay credited.
These are textual credit values, **not file paths**, so the 7-bit ASCII
*path* validator does not apply to them. `credits.py` is the only new engine
module; `run_engine.py` calls it after construction and before rendering.
This adds no artwork, soundtrack, or required input files.

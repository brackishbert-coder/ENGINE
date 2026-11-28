# HIGH-LEVEL, OUT-OF-SYSTEM WORK

# Pawn-E Production Machine: cleaned combined build

This build holds the cleaned Build 3 machine, the 96969 engine, the newest MP4 engine, and example projects. Every change is listed in `SCRUB_NOTES.md`. The original uploads were not changed.

- `engine_96969/`: the 96969 engine. Tests: `python3 tests/test_engine.py`.
- `engine_mp4/`: the newest MP4 engine (08 Default Credits Update). Tests: `python3 -m unittest discover`. Run it with `python3 run_engine.py --check`.
- `examples/`: the Seed 314 project, the internship film, and the first production test. These need their input files and, for the speech steps, eSpeak.
- `history/`: earlier engine demos, kept for reference.

The rest of this README describes the Build 3 machine as it was.

---


This copy was made from Build 3 of the Pawn-E Production Machine. It adds the whole 96969 engine in `engine_96969/` and removes the personal names and hard-coded paths. The changes are listed in `SCRUB_NOTES.md`. The original upload is untouched.

The 96969 engine runs on its own: `cd engine_96969 && python3 tests/test_engine.py` (needs numpy, Pillow and ffmpeg).

---

# Pawn-E Production Machine — Build 3 of 3

Complete integration release: **Build 1 live grammar-learning witnesses**, **Build 2 reproducible audiovisual performances**, **Build 3 auditable bridge** connecting witnessed rule exchange to a voiced review cut.

## Quick start

Requirements: Python 3.10+, FFmpeg + FFprobe, eSpeak, Pillow/Numpy for image readers.

```bash
python -m unittest discover -s tests -v
python -m bridge.live_to_episode --out review/replay
cd episode && python render_all.py
```

The bridge uses the actual Build 1 simulator's recorded learning events. It assembles separate synthesized *commentary* about the rules learned. These are **not words uttered by the characters during the original simulation**. Its video backdrop is real original Pawn-E animation supplied in Build 2. The participant's unresolved decisions remain unresolved, and no source artwork is rendered or included.

To reproduce a fresh bounded *learning simulation*, run from runtime/ `python -m learning.smoke` (then point `--events` to runtime/review/learning_live/live_events.json). This is CPU-intensive.

To regenerate all 3 original scripted 11:11 production films, run `cd episode && python render_all.py` (may take some time).

## Verified scopes / limits

* Real simulator hook: actual five-character rule-teaching events, original grammar untouched.
* Episodic narration: sourced exclusively from recorded witness entries and generated into human-readable commentary.
* Build 2 original three performances remain distinct **authored scripts**, not machine-generated continuation of the grammar.
* Full Ron+keys live episode regenerated directly from source remains **unverified and incomplete** due to missing upstream state/audio dependencies.
* Object and Path original algorithms remain source-preserved, not live execution callbacks.
* No private raw drawings or source artwork included.
* This is a complete audited, reproducible **research/production assembly**, not proof of universal arbitrary-image interpretation or a fully autonomous new character story.

See `review/bridge_demo/bridge_manifest.json`, `review/combined_test_results.txt`, and `review/production_inventory.json`.

31. Art likeness (drawing only; the world keeps every axis). `pawne_engine.queues.film` takes `--shape drawn|invented`
    (the picture's own outlines, or shapes invented from each part's measurements), `--likeness 0..1` (how closely each
    character keeps its own place on the page against the turned world), `--colour-likeness 0..1` (the colours it was
    drawn in against the colour axis's turn; dark ink drawn as chalk), and `--part/--parts` (draw an act in pieces to fit
    in memory). `pawne_engine.queues.world --art-detail N` reads the art at N pixels on the long side (finer keeps thin
    pen lines); the film reads the same value from the record. Phone photos now stand upright (their rotation tag is obeyed).
    All defaults draw exactly as before.

32. The machines read the art (owner D60-D62; choices C32, C33). In `pawne_engine.queues.world`, touching an art piece or walking a
    relationship line onto one is a machine reading it; the answering machine (object, path, inside) widens what the piece is
    understood through, and the pieces it reaches combine with it into one art machine; workers judge art as the combined machine.
    The record carries `art_readings` and `art_machines`; the bench carries `art_read`. `pawne_engine.queues.film --look machines
    --canvas one` draws every picture on one canvas (`queues/art_canvas.py`), each piece as the machines read it, with a loop
    around each combined machine.

33. Every structure page is read (owner D64): `Page` takes a list of structure graphs, lays each over the art by the same rule, and
    keeps every link; the world and the film pass all of them.
34. One continuous film with only the engine (owner D65): `python3 -m pawne_engine.queues.stream_film` streams the four panels
    (`cutout_frames`, `street_frames`, `first_person_frames`, `town_frames`), frame by frame, into the engine's MP4 writer; the
    soundtrack is the song plus remixes from the remix engine, joined by `music.slicer.arrange`. The whole-scene functions remain,
    as wrappers that run the streams to the end.
35. The compressing H.264 encoder (owner D66): `mp4/h264_transform.py` (transform, quantizer, CAVLC with the standard's tables in
    `mp4/cavlc_tables.py`; I_PCM keyframes; P_Skip). `AVSpec(..., transform=True, qp=..)`. Frame numbers now count from the last
    keyframe in every encoder (the old ones did not, and decoders saw two reference pictures). Outside check of exactness:
    `python3 -m pawne_engine.qa_outside_tools.h264_exactness`.
    It also has decimation (x264's rule for lone ones), motion vectors per region (`regions=`; quarter samples with `subpel=True`,
    using the standard's six-tap filter and eighth-sample chroma), motion vector prediction and P_Skip that follows motion, rate control
    (`target_bytes=`, `total_frames=`), and readouts: bits per region, the quantizer over the film, blocks skipped, coded and moved.

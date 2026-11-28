# Pawn-E Production Build 2 / 3 — Reproducible Episode and Performances

This is the **second independent increment**, following Build 1's actual grammar-learning witness hook. Build 3, the final unified production machine, is NOT included.

## What can run now

`production/build.py` makes three 11-minute, 11-second audiovisual performances from the same explicitly supplied **clean animated Pawn-E episode footage**. This release includes that footage and a user-provided music track for reproducibility.

1. **Exit Interviews** — source episode's 24:48 picture and original voice accelerated into 6:00 (4.133333x), followed by five distinct, 60-second interview slots and 11 seconds of credits. New synthesized interviews remain identified as new performances.
2. **Ron Swansong** — eleven separately authored and synthesized chapters examining “What is luv?” from Ron's perspective, composed over the original five-character town images.
3. **Unnamed Worker** — eleven different separately authored and synthesized chapters from the municipal task coordinator, composed over the town images.

The film editor uses FFmpeg, eSpeak, explicit timelines, and user-authored/previously collaboratively authored text stored under `inputs/`. It exports SRT chapter captions, one voice WAV per chapter, a machine-readable manifest containing the input film hash and actual stream probe, and the final MP4. Output speech and pictures are reproducible from source files with compatible FFmpeg and eSpeak installations.

## Single-command reproduction

Prerequisites: Python 3.10+, FFmpeg + FFprobe (with `subtitles` filter / libass), and `espeak` installed.

From this directory:

```
python render_all.py
python -m unittest discover -s tests -v
```

To render just one role or a shorter verification sample:

```
python -m production.build --mode worker --source-film assets/base_episode_24m48s.mp4 --music assets/Hi_Ducky_v11.m4a --out review/reproduction_worker --seconds 671
```

## What the verification does and does not prove

- All three full-length outputs in `review/full_*/` have been encoded and checked with FFprobe to **671 seconds**, video plus audio.
- The original story segment includes its accelerated source audio. Ron and the worker have separate generated voice tracks and separate scripts.
- The original **BNF grammar and story source** are bundled; the scripts are authored interpretations informed by them. They are **not** newly learned sentences from re-executing the five walkers' grammar model.
- The picture track in the Ron/worker films is **existing clean Pawn-E character animation**, not newly executed Ron or coordinator sprite behavior. Their character performances here are vocal / textual, not a newly learned decision loop.
- Regeneration of the complete original Ron + keys + doors source episode from raw original state still requires missing assets / state files. That dependency is not hidden.
- The six new private diagram files and original source artwork are **not bundled or displayed**; only preexisting animated town footage is used.
- The 11:11 soundtrack is an explicitly provided original song reused for each video, with chapter speech added. Author retains control of redistribution.

## Review data

- `inputs/*.json`: original earlier scripted dialogue schedules and meeting log; kept unchanged in this increment.
- `review/full_{exit,ron,worker}/manifest.json`: output streams, hashes, timeline, duration, and speech-fit flags.
- `review/full_{exit,ron,worker}/timeline.json`: each spoken text, voice timing, duration, and name.
- `review/full_{exit,ron,worker}/captions.srt`: displayed chapter headings.
- `review/full_{exit,ron,worker}/Pawne_Build2_...mp4`: production results.
- `review/checks.json`: independent output verification.
- `BUILD1_DEPENDENCY.zip`: the separately delivered real simulation grammar-learning bridge. Included only as a reference and for forward integration in Build 3.

## Known constraints before Build 3

Build 2 makes the **presentation production pipeline executable end-to-end** from the supplied **prerendered** character film and speech texts. It does **not** yet invoke Build 1's event stream to author new character dialogue or create new original animator character sprites. Build 3 should integrate the event / grammar-learning witness stream with the performance writer, reconcile the original film assets and partial Ron/keys renderer dependencies, and produce a single audited system. This statement intentionally distinguishes reproducible editing from a new simulated episode.

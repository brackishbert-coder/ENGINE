# HIGH-LEVEL, OUT-OF-SYSTEM WORK

# Scrub notes: cleaned copy of the Pawn-E build with the 96969 engine

This copy was made from the Pawn-E Production Machine Build 3 upload. The upload itself was not changed.

## What was added

- engine_96969/: the whole 96969 engine, copied unchanged from the cleaned 96969 upload. Its fifteen tests pass (15 of 15).

## What was removed or replaced

| Where | Before | After |
|---|---|---|
| doodle_director_original.py (and the copy inside the Build 1 archive) | The author's full name in the header; the author's first name as a speaker label in many places; a collaborator's first name in the colour notes | "the author"; "a collaborator" |
| grammar_001.bnf, lines.json, source_001.txt, grammar.py | Two grammar rule names that carried the author's name | Neutral rule names: join-clause and tag-clause |
| grammar_001.bnf, source_001.txt | A name literal that spelled out the author's name | A neutral literal, TAG.a.JOIN |
| sim2.py | Speech replacement that spoke the author's name | Speech replacement that speaks a neutral phrase |
| gen_script.py | Releaser token built from the author's name | Releaser token TAG |
| Review and registry JSON files, live_events.json, axioms.json | Origin field naming a collaborator with a date | "a collaborator, Nov 4, 2026" |
| town.py, sim2.py, gen_script.py, and the smoke and demo scripts | Hard-coded paths under the old home folder | Paths worked out from the file's own location |
| Docstrings in grammar.py, sim2.py, town.py | Possessive uses of the author's first name | "the author's ..." |

The Build 1 dependency archive (episode/BUILD1_DEPENDENCY.zip) was cleaned with the same edits and packed again.

## What was left on purpose

- Character names (Commander Carrot, Teeming, Pawn-E, Ron, Cloud and the others). These are characters, not personal details. Say if any should go.
- The ordinary English word "sew" used as a grammar operator meaning "join". It is not a name.
- The AI credit in the doodle director header. It credits an AI collaborator.
- Recorded narration in the review files. These are outputs from earlier runs. They still contain the old phrase, because that is what the earlier grammar produced.
- The media files. Their tags contain only a title, the marker line and device data. No names were found in them.

## Things that change because of the rename

- The spoken and written output of the name-rule line now uses a neutral phrase. Earlier recorded outputs keep their old wording.
- Anything that refers to the old rule names must use the new ones.

## Checks run

- All 59 Python files compile.
- The 96969 engine: 15 of 15 tests pass.
- Top-level tests: 9 of 9 pass.
- Runtime tests: 13 of 13 pass.
- Episode tests: 9 of 10 pass. The one failure needs the eSpeak speech program, which is not installed in this environment.
- The map file path resolves from its new location, and the map has its nine shops.

## Second round: MP4 engine line and example projects

### Added

- engine_mp4/: the newest engine version, from the 08 Default Credits Update. It contains everything in the 08 Final Package plus the credits feature. Its 40 tests pass.
- examples/seed314/: the 24:48 project and its build scripts. Its queue mod is in examples/seed314/queue_mod_v2/.
- examples/sparkle_internship/: the internship film's source, notes, and input photographs. The duplicate engine copy in that folder was left out, since engine_mp4/ replaces it.
- examples/three_travelers/: the first production test, its notes and its contact sheet.
- history/: the demo scripts from versions 02 to 08 (and the AAC 03 copy), plus the version 07 quality report. These are kept for reference and are not part of the live engine.

### Changed

- doodle_director_original.py in engine_mp4/: your name, the collaborator's first name, and the speaker labels "Wes" were replaced with "the author" or "a collaborator". Only comments, labels and descriptive text changed. This file was described as "unmodified" in the 08 README, and that statement no longer holds for this copy. The 40 tests still pass.
- credits.py and its README: the end card now reads "Created by the author", then "AI Creative Collaborator: Sparkle GPT", then "Guardian of the translation: Commander Carrot". The names of two people were removed from the credits.
- examples/seed314/README.md: the name of the supplied song (an artist's name) was replaced with "the supplied song".
- examples/sparkle_internship/NOTES.md: the credits line naming three people was replaced with "Created by the author".
- Example scripts: paths that pointed at an old project folder were made relative to each file. The engine is found at ../../engine_mp4 from the examples.
- history/6c448a38-quality_report.json: an old machine path was made relative.

### Not included (the uploads didn't contain them)

- The input music and photographs that the Seed 314 and Three Travelers scripts read. Put them in each folder's inputs/ folder (the Three Travelers one expects inputs/Wuuuuuuub 2(2).m4a). The Seed 314 scripts read their photographs from the folder itself.
- The 24:48 video. Its build notes say the final video was encoded with FFmpeg, not by the engine. The engine can't rebuild the complete video in one run.

### Checks run

- engine_mp4: 40 of 40 tests pass.
- All Python files in examples/, history/ and engine_mp4/ compile.
- The engine modules import cleanly.
- The example scripts were not run, because eSpeak and the input files aren't present here.

## Third round: town and speech features (new code)

- pawne_engine/speech/: new, written for this package. Replaces the need for eSpeak. The old tts.py (which called the eSpeak library) was not copied.
- pawne_engine/town/: new, written for this package. The earlier town and simulation scripts were used only to learn how the simulation works. None of their text, place names, character names, sentence frames, or art was copied. The bundled town, Lantern Harbor, is invented. Its dialogue is generic.
- The twelve Seed 314 film projects were not integrated. They are private content, not engine features.

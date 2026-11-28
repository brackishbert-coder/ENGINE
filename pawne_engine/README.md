# HIGH-LEVEL, OUT-OF-SYSTEM WORK

# Pawn-E engine (work in progress, not yet sellable)

This package is the engine without the film. It draws pictures with pen strokes, writes the sound, and encodes the result into an MP4 file using code that is inside this package. FFmpeg is not used to encode or mux anything.

## What is in it

- `mp4/`: the MP4 writer, the H.264 video encoder, the AAC-LC audio encoder, the audio and video timing, and the bridge from the drawing engine to the MP4 file.
- `director/`: the Doodle Director drawing engine, and the end-card credits.
- `wave/`: the 96969 wave engine: the simulation, the sound, the drawing, and the rule that matches each bar to an engine.
- `fonts/`: DejaVu Sans and DejaVu Sans Mono, found relative to this package. The licence text is in `fonts/LICENSE-DEJAVU.txt`.
- `speech/`: an in-house speech synthesiser (text to sounds to a formant voice). No eSpeak or other speech program. Voices differ by pitch, speed and head size.
- `town/`: a town you can simulate. A town is a JSON file (places, roads, land). Walkers pick places, follow the roads, trade items and talk when they meet. A demo town, Lantern Harbor, is bundled.
- `cli.py`: the command-line entry point for the MP4 engine.
- `examples/`: a generic drawing timeline and sound, the 96969 piece builder, and `town_film.py`, which makes a spoken film of the town.
- `tests/`: 57 unit tests. `check_wave_engine.py`: the 96969 engine's checks, run as a script.
- `qa_outside_tools/`: a checker that uses FFmpeg to decode and verify an MP4 made by this engine. It is not needed to make one, and it is kept out of the engine on purpose.

## Setup

    python3 -m pip install -r requirements.txt

## Commands

Run these from the folder that contains `pawne_engine/`:

    python3 -m pawne_engine.cli --check
    python3 -m unittest discover -s pawne_engine/tests -t .
    python3 -m pawne_engine.check_wave_engine
    python3 -m pawne_engine.examples.piece_96969
    python3 -m pawne_engine.examples.town_film --out film.mp4 --seconds 30 --seed 314

## Not finished

- The Doodle Director file still holds the cast drawn from personal photographs, some named characters, and worked examples. These must be removed or moved out before the engine can be sold.
- The credit line names a character. Decide whether it stays.
- Speech quality: the synthesiser is a small robot voice. Its vowels were measured against their target frequencies, but nobody has listened to it for clarity yet. Spelling rules cover ordinary English words and some exceptions; unusual words may sound wrong.
- The town film uses a plain Pillow renderer, not the Doodle Director.
- Input audio must be WAV for now. Decoding MP3 or AAC inputs would need code that does not exist yet.
- Long pictures use a lot of memory, because every picture is held in memory before it is encoded. The internal encoder is pure Python, so long films will take a long time.
- The H.264 encoder does not do real motion compression, so the files are large.

## Bring your own director

Every picture is drawn by a director. The default is the bundled Doodle Director (`director/town_adapter.py`).
A director is any object with `specs` (a list of `(spec, milliseconds)`) and `render(spec, check=False)` returning a Pillow image.
A town director builder is `build_town_director(town, sim, fps=, credits=)`. Pass it to `make_film(director=...)` as a name, a function,
a `.py` file that defines `build_town_director`, or `package.module:function`; or from the command line with `--director`.
See `director/api.py`. Scripts and modules you name are run as code, so use only ones you trust.

## What goes in

Images: BMP, JPEG, PNG. Audio: WAV and MP3. Anything else is refused with a plain message; convert it first.
There is no PDF reader and no compressed-video input. The MP3 reader is written in this package
(`readers/mp3.py`); no outside program is used. Use `from pawne_engine.readers import read_image, read_audio`.

## Layout

`pawne_engine/` is the engine. The Doodle Director is a separate package, `doodle_director/`, that sits beside it and
registers itself as the default director when present. The engine runs without it; see "Bring your own director".
The engine holds no hard-coded paths, no names and no credits of its own (`tests/test_clean_package.py` checks this).
End-card credits are whatever lines you pass in.

## Smaller video

`AVSpec(..., motion=True, motion_tolerance=2.0)` turns on motion copying (`mp4/h264_motion.py`): blocks that are a moved
piece of the previous picture cost a few bits instead of 384 bytes. Quarter-pixel moves use the standard H.264
interpolation. `motion_tolerance=0` keeps every pixel exact; larger values allow small differences for smaller files
(the encoder checks every block, so errors cannot pile up). `render_director_mp4(..., motion_tolerance=...)` and
`make_film(..., motion_tolerance=...)` pass it through. Without it the older exact encoder is used.
There is still no transform coding, so very noisy or fast-changing pictures stay large.

## Everything draws through a director

- **Town films:** `make_film(director=...)` (see "Bring your own director").
- **Wave engine and the 96969 piece:** they lay out their scenes with a *toolkit*, the pen classes a director provides
  (`director/toolkit.py`). The default is the Doodle Director; `python3 -m pawne_engine.wave --director my_toolkit.py`
  or `--director package.module` uses another. `director/samples/plain_toolkit.py` is a small working example.
  The 96969 piece builds its specs by hand, so a toolkit used with it must keep the Doodle Director's spec layout.
- **Samples:** `director/samples/plain_toolkit.py` and `director/samples/plain_town.py`.
- **GIF:** `render_director_gif(director, path)` writes the same frames the MP4 uses.
- **Subtitles and chapters:** `render_director_mp4(..., subtitles=True, chapters=[(seconds, "title")])`. Subtitle cues come
  from the `caption` in each spec when the director has one; town films add their speech lines by default.

## Films from files, voices, town editor, install

- **Films from files:** `pawne_engine/ingest/`. Audio (MP3 or WAV), diagram files (Markdown, text or JSON) and pictures
  (BMP, JPEG or PNG) plus a seed make one MP4 through any plugged-in toolkit (`--toolkit`). Only plain `a -> b` lines and JSON
  edges are read as arrows; pictures give their size only. The report lists what was left alone. Same files and seed give a
  byte-identical file. PDF files are not read.
- **Voices:** `speech.VOICES` (narrator, bass, baritone, tenor, alto, soprano, child, elder, whisper, robot) and
  `speech.voice(name, **changes)`. Controls on `Voice`: `rate`, `f0`, `tract`, `breath`, `jitter`, `pause`, `intonation`,
  `volume`, `whisper`. `{pause 400}` inside text adds a silence. `say(text, voice, sr=44100)` synthesises at a higher rate.
- **Listening check:** `python3 -m pawne_engine.speech.check --out listen` writes a WAV, an MP4 with subtitles and a sheet.
- **Town editor and cast:** `python3 -m pawne_engine.town.edit` and `town/cast.py`; see `GUIDE.md`.
- **Install:** `pip install .` in the folder with `pyproject.toml`; commands `pawne-film`, `pawne-town`, `pawne-town-edit`,
  `pawne-speech-check`.

## Speech

The speech maker is a formant synthesiser (a pulse train through five resonators, plus shaped noise for hissing sounds).
Words are looked up in a pronunciation list (`speech/data/pronunciations.txt.gz`, from the Carnegie Mellon University
dictionary, used under its licence, see `speech/data/NOTICE-PRONUNCIATIONS.txt`); the hand-written letter rules cover
words the list lacks. The settings in `synth.TUNE` were chosen by measuring against a reference voice, not by ear;
the listening check (`pawne_engine.speech.check`) is how a person confirms the result.

## Music videos from pictures of structures and drawings

`pawne_engine/ingest/film.py` makes a film in which the song plays, each structure file becomes a graph that a marker walks one
step on each beat, a voice says where it lands (mixed over the song, which dips under it), and each drawing is traced into pen
strokes (`ingest/trace.py`) and drawn. Every chapter is its own director; `director/chain.py` plays them in order, so a long
film does not repaint everything it ever drew. `director_frame_stream` makes frames one at a time, optionally in extra
processes (`workers`), so a seven minute film fits in memory. Structure files may be JSON with `title` and nodes carrying
`label`, `say` and `note`.

The engine reads text structure files only. A photographed page has to be transcribed first; `projects/bird_time_777/` shows
one such transcription and the build script.

## Audio encoder reach

The MP4 audio encoder used to keep only the lowest 56 bins of each frame (about 1.3 kilohertz) with a single level for the whole
frame, so everything above that, including the consonants of speech, was lost. It now covers up to about 15.7 kilohertz
(`max_sfb` 40) and sets a level for every scale-factor band, with bands that hold nothing switched off. The scale-factor code
table was found by feeding test frames to a decoder and recording what each bit string meant. Bands are still coded as one
plus-or-minus-one pulse per four bins, so the sound has the right spectrum but is rough; the larger spectral code tables are the
next step for fidelity. Measured on 15 seconds of a test song: level error per band within about 2 decibels, against
60 to 74 decibels missing above 2 kilohertz before.

## Speech softening

The voice was measured too bright: the band from 4 to 10 kilohertz sat only 3 decibels under the band from 0.5 to 2 kilohertz
(natural speech sits near 20 decibels under). The treble lift is now lighter (one pass, strength 0.6), which puts it at 18.7
decibels under. The hiss of s and f sounds also used to change in 5 millisecond steps; loudness now glides between steps, and
those sounds fade in over 5 steps instead of 3. All of these are values in `TUNE` in `speech/synth.py`.

## Music (pawne_engine/music)

HIGH-LEVEL, OUT-OF-SYSTEM WORK

One shared core for writing music and for remixing. `score.py` holds notes, tracks and a score with a tempo map (cut, shift and join scores). `instruments.py` has seven voices made from arithmetic only: keys, pluck, pad, bass, bell, lead and drums (General MIDI drum numbers). `player.py` turns a score into 48000 hertz stereo and writes WAV; the same note always sounds the same. `composer.py` writes a piece from a seed (`compose`) and turns any list of whole numbers into notes (`notes_from_counts`, the door for simulations such as births in a cell). `slicer.py` cuts a recorded song on its beats (`cut_on_beats`) and lays the pieces out in any order (`arrange`), the start of the remix side.

    python -m pawne_engine.music --seed 7 --bars 16 --out piece.wav

Not done yet: the remix does not choose its own order; no sound comes from the dimensional Life experiments yet; the voices are plain and the mix has no reverb or effects.


## The five projects (kept separate; not yet merged)
HIGH-LEVEL, OUT-OF-SYSTEM WORK

1. **Doodle interpreter** (`pawne_engine/doodle_reader`): picture in, structure JSON out. Reads shapes, links, containment, writing blocks and colours. Cannot read letters or follow arrows.
2. **Music composer** (`pawne_engine/music`): music from nothing but a seed, or from a structure (a seeded walk over the drawing: height is pitch, colour is instrument, left to right is stereo). Rooms and echoes included. `python -m pawne_engine.music --structure page.json --seed 3 --out walk.wav`
3. **Remixer** (`pawne_engine/remix`): finds the beat, bars and sections of a recording, then plays it whole or rearranged by seeded rules. `python -m pawne_engine.remix song.wav --mode whole|remix --seed 3 --out out.wav --plan plan.json`
4. **Dimensions** (`pawne_engine/dimensions`): Life in any number of dimensions, exact rule lift and lowering with fractions, births as notes.
5. **Map engine with acoustics** (`pawne_engine/mapping`): places, roads, walls, movers; sources and a listener walking a route; distance, travel time, air, walls, stereo side, pitch slide of moving sources.

Not built yet: reading the three theme pictures as cast and mood for the film; wiring 2, 3 and 5 into the film pipeline.

7. **Cast** (`pawne_engine/cast`): five default characters (#io+, #io-, #ONE, #ZRO, #TRASH) with plain-text reports; each character picks up and drops jobs by its own seeded choice after a film.
8. **Story** (`pawne_engine/story`): reads the structures for cycles, branches, hubs and tangles; a Mad Lib template fills characters, places, times and song sections from that story or from a default Pawn-E script, with any blank fillable by hand. It also gives each character the events to learn from.
9. **Bodies** (`pawne_engine/cast/body.py`): each character is drawn as a doodle, read back through the doodle interpreter, and rigged (torso, head, limbs, carried thing). The story, the film count and the seed change the drawing.
10. **Theme** (`pawne_engine/theme`): up to three theme pictures are read into separate dials (colours, brightness, warmth, busyness, turbulence, lean, symmetry) and carried across the scenes, so the film changes in colour, cutting pace, drift and swirl without drawing the pictures.
11. **Pipeline** (`pawne_engine/pipeline`): the whole film wired together. Song (whole or remixed), structures (pictures or JSON), theme pictures and a folder of character reports go in; an MP4 comes out, and the reports are written back after the film. `python -m pawne_engine.pipeline SONG --structures ... --themes ... --cast folder --mode whole|remix --seed N --out film.mp4`. Characters walk each place drawn by the doodle director; their footsteps are notes on the map, heard from the middle of the place. Rendering is slow: about three minutes for one minute of film.

12. Remix modes and electronic styles (remix/styles.py). `--mode both` plays the original all the way through, then the remix. `--style NAME` lays drums and treatment over the remix: heavy-beats, house, techno, breakbeat, drum-and-bass, dubstep, trance, lofi, ambient. `python -m pawne_engine.remix --list-styles` prints them. Works on the remixer (`--mode`, `--style`, `--intensity`) and on the film pipeline (same three options). Each style is a plain table of sixteen-step patterns, so new styles are added by editing the table.

13. Bodies that differ (cast/body.py). `signature(name)` fixes each character's torso shape, head shape and size, limb count and size from its name alone, so a character stays itself from film to film. The film gives each cast member its own colour slot, so no two share a main colour. The story and film count still tint the accent colour and can add a limb. `distinctness(names)` is the readout: it reads every body back through the interpreter and reports the smallest and mean distance between bodies and how many pairs are identical.

14. Render speed. The film used to take about three minutes per minute of film; most of it was colour conversion done pixel by pixel in plain Python (mp4/h264_encoder.py) and a nested loop in the audio encoder (mp4/aac_encoder.py shape_channel). Both now use numpy and produce byte-identical files (checked by comparing a rendered film before and after; `rgb_to_yuv420_reference` is kept so the tests can compare). A 158-second film at twelve frames per second now renders in about two minutes.

15. The film can write its own song. Leave the song off the command line (`python -m pawne_engine.pipeline --structures ... --themes ... --seconds 90 --out film.mp4`) and the composer walks each page's structure, one section per page, with the busier pages a little faster; `--style` and `--mode remix` still work on it. The composed song is written by `pipeline/compose_song.py`.

16. The deeper room (pipeline/world_scene.py). `--world N` (2 to 5) adds one scene where a Life world of N dimensions really runs: a living two-dimensional world is found, lifted to N dimensions by stacking three copies per added axis, and then run under the exact lifted rule (born 27, stays 26 to 35 in four dimensions). The scene draws every layer side by side through the doodle director, and the births, axis by axis, play as quiet notes. The script records `agrees`: whether every generation of the N-dimensional run, flattened back, is the flat world repeated three-to-the-(N-2) times. The scene borrows its time from the scene before it and a little from the party.

17. Swappable pieces (modules.py). Readers, annotators, styles and directors are named pieces in a registry: `python -m pawne_engine.pipeline --list-modules` lists them. `--reader NAME` swaps the picture reader; `--annotate A B` runs annotators after it in the order named (the place for an arrow reader and a text reader: each adds to the structure and may not remove anything). `--plugin file.py`, toolkit `.py` files and director modules execute trusted Python with the same permissions as the engine; they are extension hooks, not sandboxes. A plugin registers pieces with `register(kind, name, piece)`. `examples/plugin_example.py` shows an annotator and a style added without touching the engine. Heuristic, not rule: readers and annotators lean toward generic methods; nothing enforces it.

18. One engine, one command. `python -m pawne_engine COMMAND`: `read` (picture to structure), `compose`, `remix`, `dimensions`, `film`, `render` (the bare MP4 writer), `modules`, `audit`, `check`. Every command takes `--help`. `audit` is the sellable check: it scans the engine's source, readme and examples for absolute paths and personal names (the word list is in audit.py, so a seller can extend it) and fails if it finds any; it is also a test, so the engine cannot quietly lose that property. The first run of the audit found one personal song name in this readme, now removed. The map and acoustics package is used by the film (footsteps) but has no command of its own yet.

19. The map command. `python -m pawne_engine map MAP.json --out heard.wav` walks a hand-written map (format in mapping/build.py: places, roads, walls, movers, sources and a listener route; a source's sound is a recording, a repeated note or a composed piece). `python -m pawne_engine map --structure page.json --out heard.wav` turns a drawn page into a map: every place the interpreter found is a place on the map, every link a road, each place sounds its own note (higher on the page is higher in pitch), and the listener walks the graph depth first at the pace that covers every place in the time given. The printed readout gives, per source, the closest and farthest distance and the loudest level.

20. A better reading of drawings (doodle_reader/strokes.py, page.py). Three changes. (a) Ink counts only on the paper: the loader finds the sheet by its colour (coloured paper is far more saturated than what it lies on) and uses the convex hull of that region as a mask, so the pattern of a bedspread or table no longer reads as ink or shapes; white paper keeps the old crop (`mask_to_paper=False` turns the mask off). On six test pages this removed most of the junk the earlier readings were built on. (b) Lines that join things: long straight runs of ink (generic arithmetic, four directions) are treated as strokes, and a stroke with a place, word or single letter at each end becomes a link ("joined by a line"); single letters are now marks too (`stroke_links=False` turns this off). Arrow heads, direction and the letters themselves are still not read. (c) The story reader ignores "close by" links, which are guesses from nearness and not drawn. Known flaws: a stray patch of background can survive the mask when it has the paper's colour; a shadowed paper edge can be read as one big shape; lines that curve are only found where they have straight stretches.

21. Jobs fade when they never come up (cast/learning.py). Over twenty films of learning (no rendering needed), characters used to pick jobs up and almost never drop one, so every character ended with nearly the whole pool of ten and they all became alike. Now a job a character did not do in a film loses one point of liking, and any job with negative liking can be dropped with a chance that grows as it falls; any job can go, even the last, because nobody is locked in. In three trial runs of twenty films a character ended with between none and seven jobs, and drops, pick-ups and trying something alone all happened.

22. The art is the picture (pipeline/art_scene.py). The three art pages are traced to pen strokes (the sheet's own light is divided out, so lamp shadow and folds are not ink), cut into five figures, and each figure is carried by one of the cast. What a character is doing in the story is what happens to its figure: carried along the walk, followed, breathed, shaken, drawn in, eaten and regrown, or sung into ripples; its colour turns toward the theme's colours as the scene goes on; on the turn the whole page is turned through another axis (the width goes edge-on and comes back mirrored); in the deeper room the page is copied onto the corners of a cube. Each figure also makes a voice: pitch from its colour, pan from where it is on the page, thicker with more copies. The story itself (places, captions) is drawn only with --show-story; --no-art gives the older story look.

23. The computation is the picture (pipeline/math_scene.py, the default; `--motion moves` gives item 22). Life is carried up to 2, 3 or 4 dimensions by the exact lift and really run; a second copy of the same world runs beside it, and the cast touch that second copy by walking the doodle page's drawn edges (never the guesses from nearness): a node's place on the page is a cell, and a character's job does one exact thing there (draw makes a five-cell mark, consume bites a three-by-three, carry moves a live cell, every other job only reads). Each touch is written to a ledger file beside the film. With three or nine layers the extra axes carry a touch between layers, and the difference between the clean and touched worlds is drawn red. The traced art is the display: each stroke stands for the cells nearest it and is inked by the share of them that are alive (an analogy, labelled on screen). The title line states what is exact, the caption line reads the bench (generation, alive, layers, difference, touches), and the births are the sound. One generation is half a second of the scene, which is also labelled.

24. Characters read from the art, turned by the structure pages (characters/extract.py, characters/dynamics.py, pipeline/cutout_scene.py, the default; `--motion math` gives item 23, `--motion moves` item 22). The art pages are no longer traced along their ink. Each is read into parts (a patch of one colour that hangs together, kept as a filled polygon or as a line along its middle, dark ink kept as ink), characters (every big solid patch and every long line starts one; whatever is left joins the one it touches most) and relations measured from the picture (touches, sits inside, stands above). The sheet's own light is found from the paper pixels around each place, so a big patch of marker is not taken for paper; a spiral binding and the bed around the page are dropped. Nothing is named by hand: a character is called by its main colour and its shape ("yellow wide"). The six structure pages then act on that world. (1) Topology, whole numbers: the page's nodes are laid on the art's characters in reading order, so its drawn edges become links between characters that never touched; pieces (b0) and independent loops (b1 = edges - nodes + pieces) are counted before and after. (2) Clocks: every part has a phase; parts in a character, parts that touch, and the ends of a page link pull on each other (Kuramoto, fourth-order Runge-Kutta). A phase is a colour (the hue drifts from the picture's own colour, zero at the start) and a pitch. (3) Dimension: each character is a point in four dimensions (across, down, depth by size, colour as the fourth axis); the six planes of four dimensions swing, each at speed 0.55 (1 + cos(phase - mean phase)), only the xy plane in two dimensions, three planes in three, all six in four; the rotation is checked orthogonal every half second and the worst error is in the ledger. (4) Springs: the page's links (growing in over the first third of each scene, so it opens on the art as drawn) pull characters toward each other, what was drawn touching is held at its drawn distance, and what was drawn inside something is held inside it. The Doodle Director draws every part, every frame. The title line states the exact computation, a second line states the analogy, and the caption reads the bench (agreement r, loops and pieces before and after). The links are drawn only with --show-links, the story only with --show-story. A ledger beside the film records, for every scene, the characters read, the page-to-art mapping, the links, the topology numbers and the clocks. Known flaws: thin pale lines (the deer's outline) break into pieces, so a drawn animal can come apart into patches; characters are cut where colours change, so a body and its stripes can be separate characters; the mapping from page to art is a choice (reading order), not a recognition.

25. The art is interpreted, not traced (characters/figure.py; `--outline` gives the item 24 look). For every part the reader now keeps measurements: length along its long axis and width across, direction, which end is heavier, how much of its box and hull it fills, how ragged its edge is, how much it bends, and for a thin mark that goes round, the radius and the share of the circle that is there. The Doodle Director draws a new shape from those numbers: a ragged hollow patch becomes a lobed shape, a long narrow one a leaf, one heavy at an end a teardrop, one that fills its box a rounded rectangle, any other an ellipse scaled to the measured area; a thin mark that goes round becomes an arc of the measured radius and share, any other thin mark a curve of the measured length and bend. The picture's own outline is never drawn. The same numbers always draw the same shape (checked), and each shape sits where the part sat. Known flaw: this reads shape class and proportion only, so a character is recognisable by its layout and colours, not by its detail; what a character is, as a kind of thing, is not read.

26. The dimensional world (characters/dynamics.py, pipeline/cutout_scene.py), taken from the five-space film in "The Paper Has an Inside". (1) Five dimensions: across, down, depth (by size), colour (hue) and vividness (saturation); ten turning planes; two, three, four and five dimensions have 1, 3, 6 and 10 of them, and the dimension rises with the beat up to five on the party. The turn is checked orthogonal in five dimensions every half second. (2) Figures bend, they are not turned as flat cards: every point of every outline gets its own depth, colour and vividness worked out from where it sits on the figure and from the character's fold (set by its clocks), and perspective is taken one axis at a time, so a figure folds and shears as it passes through. (3) The world is drawn: three nested sheets that turn with the characters, the page's links as ribbons through five dimensions with travellers on them, a band sweeping through, three rings across the biggest character, and an echo of that character from a moment ago in another cross-section. `--no-scaffold` draws the characters alone. (4) The 96969 wave engine and its glyph rules drive each scene: the wave is simulated for the scene's length, read bar by bar into anger, love and fear, and the glyph ledger gives each bar's reading. The reading of the bar just completed directs the next: a bar that fits changes nothing apart from the bits (anger speeds the planes that reach the colour axis, love raises the coupling of the clocks, fear deepens the fold); a bar that cannot be read ("WAIT") holds the travellers in steps and slackens the springs; a new mark ("NEW ROUTE") adds a link no page drew, and the loops and pieces are counted again from that moment. The ledger file records each scene's bars, outcomes, new routes and the run's fingerprint. Known flaws: the scene can be busy; the nested sheets and ribbons are a fixed scaffold, not read from the art; the new routes are chosen by position, not by meaning.

27. Wobble, not turn: the whole-picture turn is now a small wobble (a fraction of a radian, slowly), and the movement is the characters sliding toward and away from each other along their relationship lines (each link's rest length breathes), so the pieces travel along the page's links instead of the picture rotating.

28. The recorded government on the art (pipeline/government.py, government_film.py). Takes a record file a Pawn-E run wrote (meetings with place and map spot, exchanges with their 17-number packets, the codebook lifted to 20 dimensions, the agency record) and the grammar file, and plays them on the characters read from the art; nothing in the record is invented or replaced. The five walkers are the five biggest characters; they stand where the agency record puts them; at a meeting the two walkers go to the meeting's place and its open offer stays as a ring nobody closes; an exchange draws a route from teller to listener with the packet on it (gold delivered, red lost), the codebook's points stand round the listener with the offered reading ringed, and the packet's numbers push the listener along the five axes; an exchange that was learned opens a permanent link and the loops and pieces are counted again. Real time (the record's own seconds), three acts (one per art page), links carried between acts. Run: python3 -m pawne_engine.pipeline.government_film song --government record.json --grammar grammar.bnf --themes ... --structures ... --out film.mp4. Analogy, labelled: which character stands for which walker, and the fixed projection from 17 numbers to five axes.

29. A story as input to the government run (story_input/, pipeline/government.py). `python3 -m pawne_engine.story_input.run --build BUILD10 --sim SIM_SOURCE --story story.txt --seconds N --out record.json` cuts the story text into fragments (one per line that carries content; lines that only open or close a block are dropped), adds the fragments to the five workers' knowledge beside the grammar's rules (dispersed the way the simulator disperses the rules), and runs the Pawn-E simulator copy with that one patch (patch.py refuses any other layout). The grammar file is used exactly as written. The government trades a fragment through its own channel like a rule. A worker that learns a fragment looks it over against the rules it knows: it places it under a rule only when it parses to a rule the worker already knows; everything else is left in the government's remainder, an append-only container that resolves nothing. The record gains a `story` block (fragments, who held them, what each worker did) and the remainder entries. The government film reads that block and says on screen, from the record alone, which fragment moved, whether it parses, might fit or lies outside the grammar, and what the listener did with it. The matching score is a plain text similarity (fragments.py), a stand-in, with fixed thresholds.

30. The queue government (queues/). `python3 -m pawne_engine.queues.world --town DIR --main-street FILE --story story.txt --grammar grammar_001.bnf --art a1 a2 a3 --structures s1..s6 --seconds N --seed S [--script script.json] --out record.json` runs five workers on the town map. The story is read into closures and endpoints by the engine (closures.py: emoji; brackets across lines; quotes; /* */; sentences; spaces decide endpoints; anything with no space between is also one unit); story items start in the workers' queues, art units are laid out at places to be fetched, each story item paired with art by the seed. Each worker has its own grammar (original, extended after turning rules in at City Hall, personal); the one test is exact fit of text and paired art. Workers travel the art's relationship lines and each line becomes a rule. At a meeting the more uncertain worker asks (where does this belong / where does this item go / where do I go for my next item / a queued question); the other presents its top three (#TRASH presents everything); the best answer by the grammar against the town's place names is taken to the bottom of the asker's queue, ties all taken, the rest refuse in the street, a fitting answer that names no place goes back to the presenter. #TRASH collects refuse, never drops it, grows up to four bodies, then forces items onto the top of other queues, and arranges its queue in the art space into the trash grammar. Every rule and every builder choice is in queues/ledger.py and in the record; readouts are measured, never used. The world (characters/dynamics.py) is n-dimensional and grows during a run; nothing is projected down. `python3 -m pawne_engine.queues.film` renders one act of the triptych from a record.

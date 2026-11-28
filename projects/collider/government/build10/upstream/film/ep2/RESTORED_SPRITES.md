# HIGH-LEVEL, OUT-OF-SYSTEM WORK

# The walkers' drawings, restored 28 November 2026

`film.py` loads the five walkers from `sprites.pkl`, built by `sprites.py` with helpers from
`puppets.py`. Neither file was in this package, and neither was the pickle. Everything else of the
film was here: the renderer, `lines.json` with its 371 spoken lines, the simulator, the grammar, the
town, the voices, and Ron's overlay.

`puppets.py` and `sprites.py` have been written again, and `sprites.pkl` built from them.

## What they are

**A reconstruction, not the originals.** They were drawn by reading the finished film itself,
`episode/assets/base_episode_24m48s.mp4`, frame by frame, and matching what is on screen:

| walker | kind | what it is |
|---|---|---|
| `#io+` | cloud | a pale blue cloud with legs and thin arms |
| `#io-` | nullcheck | a lumpy yellow head on a stick body |
| `#ONE` | marble | a purple ball with a glint |
| `#ZRO` | square | a green square with arms and legs |
| `#TRASH` | trash | a tapered red bin, torn at the rim, its eyes over the top on stalks |

Each is built in three mouth positions and two eye states, which is what `film.py` asks for
(`sprites.pkl[(kind, mouth, blink)]`). They stand with their feet 83/100 of the way down the picture,
because `film.py` pastes them at that point and draws the shadow itself. The colours are `film.py`'s
own `COL` table, unchanged.

Checked by placing them at the positions and scale `walkers_into` uses, masked the same way, against
the same frame of the real film.

**If the original `sprites.py` turns up, it replaces this.** Nothing else was changed to make them fit.

    python3 sprites.py            -> sprites.pkl, sprite_sheet.png

## What still stops the old film from running here

- `sim2.pkl` and `voice.wav`: made by `sim2.py` and `film.py build`, both of which need **eSpeak** and
  the **soundfile** module. Neither is installed.
- `picture_queues.py` and `picture_strokes.py`, which `ron_overlay.py` imports, are also missing.
- The original files carry hard-coded `/home/claude/film/ep2` paths. `sprites.py` and `puppets.py` do
  not: they find the engine from their own location.

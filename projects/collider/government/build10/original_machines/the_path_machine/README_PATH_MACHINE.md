# The path machine (route first)
high-level, out-of-system work

One of the two machines built from Wes's idea: the Doodle Director as the interpreter between slices, its choices giving a route through higher dimensions between versions of a doodle put in the 96969 engine. This zip is complete on its own. Its sister machine is in the other zip.

## The same in both (`sheet.py`)
- **The doodle.** Commander Carrot's own 36 Doodle Director strokes.
- **The director's choices.** A port of the circling game from Wes's Doodle Director page (D109):
  - It circles what stands out: how different the inside is from the surround, and how far it sits from its neighbours.
  - It can also go inside a closure (D103).
  - It picks among the circles with some chance, and never circles the whole page.
  - The same shape circled again gets the same letter.
- **The 96969 engine reads the doodle.** The three readers read the sheet four times a bar:
  - **Anger** (force and boundary): sharp corners on the ink's edges, plus two for every piece pushed against a wall of the sheet.
  - **Love** (hold and return): the engine's own love formula, the Kuramoto order of phases agreeing. Here the phases are the directions of the ink's edges.
  - **Fear** (tension and hiding): the share of Commander Carrot's own ink that isn't on the sheet right now, meaning what of him is hidden in the other directions.
  
  The glyph's rule (`glyph.run_glyph`, unchanged) gives fit, new mark or gap for each bar.
- **The sound** is the 96969 engine's own mix (`run96969.build_audio`), with the doodle's ledger in place of the wave's. The doodle's readings decide which engine you hear in every bar.
- **On screen:** the bench, plus a strip along the bottom with one mark per bar:
  - a dot for a fit
  - a star for a new mark
  - a broken ring for a gap

## Machine two: the route comes first (`route_first.py`)
- **Nothing exists but him.** Every choice opens a new direction, and travelling along it from 0 to 1 is the move itself. The moves are isolate, consume, ring, turn, spiral, and combine (D109's combined circles).
- **Twelve moves, four bars each,** so he ends in 14 dimensions.
- **The traced object.** On the right, each new axis gets its own direction, and the traced object is drawn: a copy of him at every corner the route turned, joined by the route and coloured by move. It only ever holds what has been travelled. In the last three bars the whole traced object turns.
- **What the director did:** turn, consume, combine, ring, turn, ring, spiral, consume, spiral, isolate, spiral, isolate. At bar 28 it consumed everything back to a blank sheet. On a blank sheet (a nothing) the only move that makes ink is the spiral, so it drew one.
- **Measured:** ledger 47 fits, 3 new marks, 1 gap; 9 letters.
- **Do two moves commute?** This is measured as the share of ink that lands in the same place when the same two moves are done in the other order:
  - turn then consume: 1.00
  - consume then combine: 0.95
  - ring then spiral: 0.67
  - spiral then consume: 0.00
  - spiral then isolate: 0.02
  
  Where moves don't commute, the order of the route is part of the object.

## Honest notes
- **Love was first read wrong.** Love was first read as closures held. Their median was 0, so love read on every bar and the glyph could never make a gap. That reader was replaced with the engine's own love formula before the films were rendered.
- **Mostly fits.** Both ledgers are mostly fits because of the engine's own rule: every triple it has seen once becomes an engine, and fits after that. The wave's own run was 34 fits, 2 new marks and 15 gaps.
- **The choice rules are ported, not run.** They follow the D103, D106 and D109 descriptions on Wes's page. They were ported to Python, not run from the page.

## Files
- `sheet.py`: the shared sheet (the doodle, the slices, the readers, the circling game, the glyph wiring, the sound).
- `route_first.py`: this machine.
- `out/route_first.mp4`: the film (720 by 480, 12 frames a second, 1:37).
- `out/route_first.wav`: the 96969 engine's mix with this machine's ledger.
- `out/route_first_report.json`: every choice, the route, the ledger and the measurements.
- **To run it:** it needs the 96969 engine (the deployable engine package) at `/home/claude/e96969`, or edit the path `E` at the top of `sheet.py`. Then `python3 route_first.py`; `python3 route_first.py preview 30 60` saves single frames.

Credits:
- The idea, both machines: Wes.
- Commander Carrot: Wes's character, who went through.
- The 96969 engine: Sesame's Doodle Wave, the giraffe engine, the CAT3 whale and the glyph.
- The choice rules: from Wes's Doodle Director page (D103, D106, D109).
- Versions, loft, slices, routes, tracing and readers: Claude.


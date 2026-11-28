# Pawnee environmental source repair — Object First and Route First

This repair is based on the original two archives and the Pawnee, Indiana Index PDF. Both projects retain their original core algorithms, seeds, and supplied output recordings. The default input now traces actual contours from **page 1 of Wes's island drawing**, instead of Commander Carrot. The older Commander Carrot geometry remains selectable as a legacy experiment.

## Selecting the original input

Use `PAWNEE_SOURCE=pawnee` (default) to operate on the Pawnee environment. Use `PAWNEE_SOURCE=carrot` to run the original Commander Carrot experiment. In Pawnee mode, the Carrot generator is not called. The original `.mp4`, `.wav`, and `.json` outputs remain in `out/`; new runs write separate `_pawnee` or `_carrot` files and will not replace them.

## What the environment contains

`pawnee_environment.json` stores actual traced outline geometry for the water, main land, small island, elevated terrain and yellow shoreline/path areas. Its contours were extracted from the **embedded original photograph**, not from a stock image or a fictional substitute. The photographed crayon drawing does not specify coordinates for the named sites; therefore the 30 numbered places and nine seeded Main Street businesses are indexed in metadata with site coordinates explicitly `null`. We do not pretend their locations are known. The map is a 2-D environmental representation of actual drawing geometry, not a surveyed town or an executable land-use simulator.

The same rules (isolate, consume, ring, turn, etc.) now act on island boundaries and regions. The fear reader uses the selected source geometry as its baseline, not a permanent Carrot silhouette. Route planning, field interpolation, glyph classification, audio logic, and seeds are unchanged. The historical Carrot outputs in these archives remain available unchanged.

## Running (full 96969 installation required)

The original machine scripts depend on external `run96969.py` and the Doodle Director package at `/home/claude/e96969`; neither is bundled in the uploaded machine archives. If installed elsewhere, set `E96969_ROOT` to that directory. Run from each machine directory so its `out/` relative paths work.

```bash
cd the_object_machine
PAWNEE_SOURCE=pawnee E96969_ROOT=/path/to/e96969 python object_first.py preview 3 25 65
PAWNEE_SOURCE=pawnee E96969_ROOT=/path/to/e96969 python object_first.py
PAWNEE_SOURCE=carrot E96969_ROOT=/path/to/e96969 python object_first.py

cd ../the_path_machine
PAWNEE_SOURCE=pawnee E96969_ROOT=/path/to/e96969 python route_first.py preview 3 25 65
PAWNEE_SOURCE=pawnee E96969_ROOT=/path/to/e96969 python route_first.py
PAWNEE_SOURCE=carrot E96969_ROOT=/path/to/e96969 python route_first.py
```

## What was verified

- Both scripts compile.
- Pawnee geometry loads and creates nonempty signed-distance fields in both shared sheet implementations.
- In the standalone geometry tests, Pawnee mode never calls the Commander Carrot generator; carrot mode still calls it and uses legacy source geometry.
- The fear baseline matches the active source (fear = 0 at the untouched source).
- The 30 original places and nine Main Street business names are retained in indexed metadata, with unassigned positions.

**Not verified:** Running or rendering new films with the real 96969 engine, the Doodle Director, or exact legacy Carrot numerical parity. These dependencies were not supplied, so no new films are asserted to exist. A standalone fake reader is used only in the isolated geometry smoke test, never in the runtime project.

## Follow-on work (separate, not silently added)

A truly interactive environmental simulation would need a grounded mapping of place IDs to drawn or digital coordinates, traversable roads/water and object permanence under changes, plus separately defined effects of an operation on a place (rather than just on its outline). The present repair changes the machine's **source material and observed geometry**, and preserves all existing transformations. It does not invent locations or environmental causality that the drawing and index do not specify.

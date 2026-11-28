# HIGH-LEVEL, OUT-OF-SYSTEM WORK

Doodle interpreter, first version (pawne_engine/doodle_reader).

What it does, with no language model and no training: finds the sheet in a photograph, separates ink from paper, treats every enclosed patch of paper as a place, finds which places share a wall (links) and which sit inside others (containment), groups small marks in a row into writing, names the ink colours, and writes the structure as the JSON the film maker already takes. The same picture always gives the same structure (tested).

What it does not do (measured, not guessed):
- It does not read letters. A shape-matching attempt against the bundled fonts gave noise on the clearest handwritten page (glyph_experiment.py here). Writing is reported only as "writing, N marks" with its position and colour.
- It does not follow lines or arrows between places. Links come only from shared walls; anything left alone is joined to its nearest neighbour ("close by"), which is a weak link.
- Doodles with dense hatching or heavy ink turn into many small places; the node limit (18, most important first) hides the rest.
- Faint show-through from the back of thin paper (page six) is read as ink.

Compare with the hand readings: projects/bird_time_777_two/structures (read by Claude by eye) against projects/bird_time_777_two/interpreter_readings (the interpreter, with overlay pictures showing what each node is). Readouts per page are inside each JSON under "readouts".

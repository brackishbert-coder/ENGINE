# Status of the five projects
HIGH-LEVEL, OUT-OF-SYSTEM WORK

Test suite: 173 tests, all passing.

1. Doodle interpreter: working, limits documented in projects/doodle_reader_notes/NOTES.md.
2. Music composer: working. Seed pieces and structure walks render at peak -0.7 dB. Ear verdict still needed.
3. Remixer: working. On Bird Time 777 it found 190 bars and 15 sections, but the beat spread is 166 ms and the downbeat clarity is 1.31, so the bar lines on that song are loose (the singing drifts). On a steady drum track the tempo is found within 0.04 s per beat. Ear verdict needed.
4. Dimensions: Life in N dimensions, exact lift and lowering, sound. Not yet ported: the search for rules, the film scripts (option_n, np1, machine), the 96969 machine pieces. These stay in the uploads.
5. Map engine: working, physics pinned by tests. Walls are straight segments with a stopping amount; no echoes off walls, and sound does not bend round corners.

6. Cast (new): pawne_engine/cast. Five default characters, plain-text reports, jobs picked up and dropped by each character's own seeded choice. Not yet built: drawn bodies through the doodle reader, the story template with slots, wiring into the film.

7. Story (new): pawne_engine/story. Reads motifs in the six structures, fills the Mad Lib script, gives the cast their events. The interpreter readings of Bird Time 777 give mostly chains and branches (no loops), the hand readings give loops and a tangle: the interpreter cannot yet see closed paths across links.

8. Bodies (new): pawne_engine/cast/body.py. Each character is drawn as a doodle (closed shapes joined by lines), read back through the doodle interpreter, and rigged. Seeded by name, film count, story motif and film seed. Readback is a measurement (see /tmp readout in the test).

10. Theme (new): pawne_engine/theme. Three theme pictures become dials carried across scenes. On Bird Time 777 the film goes from light and cool to dark and warm, and cuts faster as it goes. Not yet wired to the renderer.

11. Pipeline (new): pawne_engine/pipeline wires song, story, theme, bodies, doodle director, map acoustics and cast learning into one command. A 60-second trial and a full 430-second Bird Time 777 film were made. Render speed is about 3 minutes per minute of film and extra workers did not help. Not yet used: the composer (no song given) and dimensions in the film.

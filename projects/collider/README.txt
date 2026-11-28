HIGH-LEVEL, OUT-OF-SYSTEM WORK (Claude, for Wes). Not in-system until Wes says so.
Collider Techno run of the queue government (Pawn-E engine, pawne_engine.queues).
Inputs: pictures/art_1..3 (grumpy guitar, pipe-and-monocle egg, disco-ball map), pictures/page_1..6
(the six green pages, read by pawne_engine.doodle_reader into structures/), story/transmission.txt,
government/grammar_001.bnf (unchanged), Build 10 town and participation space (GPT's), ledger unchanged.
Seed 88, 1488 seconds. Song: audio/song.m4a (382 s) filled with techno, house, ambient, trance remixes.
Re-run: see queue_run/render_all.sh (FROM= TO= picks acts) and the world command in README of the engine.
Credits: Wes (Aaron Wesley Schacht), Claude, GPT (Build 10), Commander Carrot.

Tighter art (second film): photos stood upright (their phone rotation tag was being ignored), art read at 1200 px
(--art-detail 1200) so thin pen lines survive, world rerun at seed 88, art panel drawn with --shape drawn
--likeness 0.9 --colour-likeness 1.0. Acts 2, 5, 6, 8, 11 drawn in halves (queue_run/render_halves.sh) for memory.
First film's acts are in film_v1/. Comparison stills: film/likeness_*.png.
Engine fix found by this run: pieces made during the run had no lock for Ron (queues/ron.py lock_of).

Third film (machines read the art): world rerun (seed 88, --art-detail 1200) with D60-D62; film drawn with --look machines
--canvas one, each act in three pieces (queue_run/render_machines.sh). Second film's acts are in film_v2/, its record in
queue_run/record_tighter_art.json. Decisions D60-D62, C32-C33 added to queue_run/ledger.json.

Fourth film (one pass, engine only): film_v5/Collider_Techno_One_Pass.mp4, made by pawne_engine.queues.stream_film with every
structure page used (D64), one continuous art world (D65), and the engine's compressing H.264 encoder (D66) with rate control aimed
at 470 MB (quantizer 26 to 46, mean 36). The song went in as WAV (converted outside before going in, as allowed). film_v4 holds the
first one-pass film (612 MB, the encoder before motion and rate control).

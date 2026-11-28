HIGH-LEVEL, OUT-OF-SYSTEM WORK
DBT, episode one: Ron Swansong's move-in and the lock game, added on top of the Pawn-E simulation (2026-11-19).
Wes's design: Ron moves into town halfway through the episode and buys a new home from City Hall, built on one of the empty lots. The sixty
pictures sit in the five walkers' queues, each behind a toy lock. Ron starts with nothing and gets the pictures out by playing the lock game.
Nothing here changes the five walkers or sim2.pkl. Everything is an overlay drawn on top of the film, so frames before Ron arrives are unchanged.

Run order (after the older steps in README_DBT_pawnee.txt):
  python3 picture_queues.py      the sixty pictures dealt to the five queues, one toy lock each (writes picture_queues.json, runs its checks)
  python3 ron_move_in.py         Ron's arrival, the deed, the house built in five stages, moving in (ron_plan.pkl, ron_plan.json, checks)
  python3 ron_sprites.py         Ron and the five house stages, drawn with the Doodle Director's pen (ron_sprites.pkl, ron_sheet.png)
  python3 ron_sessions.py        after he moves in, every session at a walker: walk, lock, picture (ron_sessions.pkl, ron_sessions.json, checks)
  python3 keys_and_doors.py      door checks and Ron's key grants on the walkers' own trajectories (keys_and_doors.pkl, keys_and_doors.json, checks)
  python3 film.py render A B OUT the film draws it through ron_overlay.py and picture_strokes.py; render two halves, join with final.wav
  (the pictures are traced into pen strokes and drawn by the Doodle Director the first time they are opened; they are cached in pic_cache/)

What the film shows from the midpoint on: Ron arriving at the Port, the City Hall counter, the SOLD marker, the house going up, Ron moving in,
then 13 sessions. In each, Ron walks beside a walker, tries odd numbers from 3 up against the lock (a wrong guess does nothing), the right
factor opens it, and the front picture is drawn stroke by stroke. Readouts on screen: what Ron is doing, deed, house stage, pictures opened
per walker, guesses made (the real count: how many odd numbers there are from 3 up to the factor).

Keys and doors (added later the same day): nobody holds a key at the start. Every time a walker stands at a building's door (at least 0.4 s) the
door checks: it opens if the walker holds the key for the building's card (buildings sharing a card share the key), and stays shut if not.
Ron grants a key when he opens a picture from that walker's queue: the key for the next building the walker is about to visit whose card the
walker does not yet hold (my reading of 'any key he chooses to give'). Only named granters grant; nothing else does. Inside a building nothing is
shown, since what each building holds is Wes's to say. On screen: a padlock under the walker at each door check (red and shut, or green and open),
the keys each walker holds, and a running count of doors opened and shut. Duck Pond and Nuclear Reactor share one door; a visit there counts as Duck Pond.

Measured in this render: 13 of the 60 pictures opened, 2 or 3 per walker, 295,100 guesses made in all; 182 door checks, 17 opened and 165 shut,
13 keys given by Ron, the first at 12:52 into the film (772.5 s of episode time).

Not built yet: the taught-versus-worked-out learning split, what each building holds, anything inside a building. Ron and his house are Claude's placeholder drawings; a drawing from Wes replaces them.

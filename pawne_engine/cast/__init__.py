# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""The cast. Five default characters (#io+, #io-, #ONE, #ZRO, #TRASH), each with starting jobs, and a plain-text report
that is both what a person reads and what the next film reads. Nothing is locked: a character may hold any number of jobs
(including none), picks up and drops jobs by its own seeded choice after each film, and keeps a history of every change.
The engine ships with empty reports: whatever a character learns belongs to whoever ran the films.

characters.py   the defaults, the report format (read, write), starting a cast
body.py         a character's body: drawn as a doodle, read back through the doodle interpreter, rigged for the film
learning.py     what a film gives back to a character, and the character's own choice of jobs
"""
from .characters import DEFAULT_CAST, JOB_POOL, Report, new_report, read_report, write_report, load_cast, save_cast
from .learning import learn
from .body import draw_body, read_body

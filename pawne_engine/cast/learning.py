# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""After a film each character learns, and then chooses its own jobs. The choice is seeded by the character's name, its
film number and the film's seed, so the same film gives the same cast, and the choice is the character's alone:
the story and the song only supply what it experienced."""
from __future__ import annotations
import zlib
import numpy as np
from .characters import Report, JOB_POOL


def _rng(name, films, seed):
    return np.random.default_rng(zlib.crc32(f"{name}|{films}|{seed}".encode()) & 0xFFFFFFFF)


def learn(report: Report, events: list, seed: int = 0, pool=None) -> Report:
    """`events`: what happened to this character in the film, a list of dicts. Any of these keys:
         job     the job it was doing        result  +1 went well, 0 neither, -1 went badly
         place   where it was                met     names of characters it met
         saw     [(name, job), ...] jobs it watched others do        note   a short thing it carries on
    Returns the updated report (a new object; the old one is untouched). Nobody is forced to keep or take any job."""
    pool = list(pool or JOB_POOL)
    r = Report(**{**report.__dict__, "jobs": list(report.jobs), "liking": dict(report.liking), "met": list(report.met),
                  "places": list(report.places), "carried": list(report.carried), "history": list(report.history)})
    rng = _rng(r.name, r.films, seed)
    r.films += 1
    seen_jobs = []
    for e in events:
        j = e.get("job")
        if j:
            r.liking[j] = r.liking.get(j, 0) + int(np.sign(e.get("result", 0)))
        if e.get("place") and e["place"] not in r.places:
            r.places.append(e["place"])
        for m in e.get("met", []):
            if m != r.name and m not in r.met:
                r.met.append(m)
        for who, job in e.get("saw", []):
            if who != r.name:
                seen_jobs.append((who, job))
        if e.get("note"):
            r.carried = (r.carried + [e["note"]])[-5:]
    # a job it never got to do this film fades a little, so jobs that never come up can be let go (a job done well in place stays liked)
    done = {e.get("job") for e in events if e.get("job")}
    for j in r.jobs:
        if j not in done:
            r.liking[j] = r.liking.get(j, 0) - 1
    # dropping: a job it has not enjoyed goes with some chance that grows as it likes it less; any job can go, even the last
    for j in list(r.jobs):
        like = r.liking.get(j, 0)
        if like < 0 and rng.random() < min(0.9, 0.3 * -like):
            r.jobs.remove(j)
            r.history.append(f"film {r.films}: dropped {j} (it had gone badly or been left alone {-like} more times than it went well)")
    # picking up: a job it watched someone else do, more likely if it liked what it did itself this film
    went_well = sum(1 for e in events if e.get("result", 0) > 0)
    for who, job in seen_jobs:
        if job in r.jobs or job not in pool:
            continue
        if rng.random() < 0.25 + 0.1 * min(went_well, 3):
            r.jobs.append(job); r.liking.setdefault(job, 0)
            r.history.append(f"film {r.films}: picked up {job} (saw {who} do it)")
    # trying something new without being shown it: a small chance, so the character can leave its own path
    if rng.random() < 0.08:
        options = [j for j in pool if j not in r.jobs]
        if options:
            j = options[int(rng.integers(len(options)))]
            r.jobs.append(j); r.liking.setdefault(j, 0)
            r.history.append(f"film {r.films}: tried {j} on its own")
    if not any(h.startswith(f"film {r.films}:") for h in r.history):
        r.history.append(f"film {r.films}: kept {', '.join(r.jobs) if r.jobs else 'no jobs'}")
    return r

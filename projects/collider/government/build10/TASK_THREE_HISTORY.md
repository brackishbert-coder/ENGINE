# Pawn-E Task Three — Actual Simulation Integration

This package is **Task Three only**: the independent modules are integrated at the REAL
`sim2.py` encounter-creation boundary; the original simulator is in `upstream/`
unchanged. A patcher generates an **instrumented copy**, never overwrites the
original. The sim needs all its original asset dependencies when run in full.

## What is connected
- Official five-walker encounter callback (`convos.append(lock)`), actual pair,
  place and midpoint in Pawn-E's 2400 x 3000 world.
- Participation offers remain open until an external occupant supplies a choice;
  optional choice tape is a JSON mapping conversation ordinal to explicitly
  authored `occupant`, `outcome`, `target`, optional `town_addition`.
- Three stable machine identities; public-slot redirect recorded without
  overwriting Object or Path original implementations.
- Axiom registry (all 18, partial source gaps remain visible), Axiom 18's
  nonconsumptive extension cycle, and append-only Remainder included in live host.
- Optional 2-D world rendering uses original `town.py` map with temporary
  additions and three housings; never mutates the source image or actual base PLACES.
- Official `lines.json` can be replayed to show REAL meetings without sim assets.
  This file lacks map coordinates: **no geometric actions are invented from it**.

## Commands
Run from this project directory:

    PYTHONPATH=. python -m unittest discover -s tests -v
    PYTHONPATH=. python examples/replay_official.py
    PYTHONPATH=. python examples/preview.py
    PYTHONPATH=. python -c 'from integration.patch import patch;patch("upstream/film/ep2/sim2.py","work/sim2.py")'

For a fresh complete run: place the generated sim2.py next to an intact original
Pawn-E episode source/assets, set PYTHONPATH to include this project and set
`PAWNE_ENABLE_LIVE=1`. Optional `PAWNE_CHOICE_TAPE` points at a JSON choice file;
`PAWNE_EVENT_OUTPUT` sets the ledger destination. When disabled, the copied
simulator has no extra encounters or choices.

The official original movie with Ron, locks, keys and doors is *not* regenerated
here. Ron's underlying script and behavior are unchanged. This task wires the
simulator encounter hook and can draw 2-D world effects; merging all assets and
validating a complete newly rendered episode is part of Task Four.

**No default reader, no compulsory interpreter, no auto-generated choices,
no world changes from unchosen proposals. No MP4.**

## Verified simulator run (2026-11-20)

A disposable 130-second run of the real `sim2.py` loop with its actual speech
synthesis, five walkers and grammar produced **4 meetings**. Without a choice
tape all 4 offers remained unresolved and no additions occurred. With a
separately supplied, clearly marked example player choice, the simulator
recorded 1 redirect, 1 temporary branch at the meeting's actual 2-D midpoint,
and 3 unresolved meetings. The branch begins at simulation time 8.0833 s and
expires at 46.0833 s. The official source `sim2.py` remained unchanged.

Evidence:
- `output/smoke_live_events.json`: untouched real-simulator choices, four open offers
- `output/sample_participant_choices.json`: explicit example human-authored choice tape
- `output/smoke_live_choice_events.json`: real-simulator run with that one choice
- `output/verified_live_town_effect.png`: original town.py map at t=20, including branch
- `output/verified_live_town_expired.png`: original town.py map at t=60, branch expired
- `output/official_meetings_unresolved.json`: 43 conversations from original episode lines
- `output/smoke_run_log.txt`: real simulation statistics

The 130 s smoke is an intentionally bounded demonstration, **not** a fresh
complete episode or the original Ron-and-keys simulation's full state. The
full-film renderer is still not assembled and this task makes no new MP4.

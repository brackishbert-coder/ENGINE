# GOLD-001 - Frame Rate Benchmark

Status: OPEN - STRETCH GOAL
Priority: Gold / optional
Target: Tonight, November 21, 2026 (America/New_York)
Project: Pawn-E / Doodle Director / Independent MP4 Engine

## Objective
Benchmark how quickly the Doodle Director can render completed drawings and how quickly the independent MP4 engine can encode them. Do not confuse drawing revelation speed, scene frame rate, and rendering throughput.

## Test matrix
- Draw speed = 0: no visible ink (blank).
- Draw speed = finite positive values: progressive ink revelation.
- Draw speed = +infinity: complete drawing appears on the next rendered frame.
- Frame rates: 12, 24, 30, and 60 FPS where supported.
- Use the same fixed-size frames, drawing program, seed, and timing conditions for comparable runs.

## Measure
- Director frame rendering time (milliseconds/frame and achieved frames/second).
- H.264 encode plus MP4 mux throughput (frames/second).
- End-to-end elapsed time, output dimensions, size, and optional audio/video timing check.
- Note the machine, environment, frame count, and any failures.

## Acceptance
Produce reproducible benchmark results and clearly identify the limiting stage. Do not optimize, change the seed interface, or redesign the engine as part of this ticket.

## Scope
Stretch goal only. No action or benchmark performed when ticket is created.

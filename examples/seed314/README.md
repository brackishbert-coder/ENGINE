# Pawn E / seed 314 — 24:48 production

Status: 24:48 MP4 delivered. Important pipeline disclosure:

- The unchanged original Doodle Director source (now in engine_mp4) rendered the actual camera frames. The native `run_engine.py` CLI was run and produced multiple independently verified 48-second segments.
- Its project-authored H.264/AAC encoder could not render the complete 24:48 in the available execution session (extremely slow at the tested settings). Therefore the final full-length timeline was encoded with FFmpeg/libx264 + AAC from Doodle Director's 1240 exported images, not through the original Step 8 CLI. Do not describe final video as entirely encoded by the original CLI.
- Exactly 1488 seconds, 720x480 at 12fps. Most different poses are sampled every 1.2 seconds; the published frame rate includes duplicated frames. It is a low-motion experimental timeline, not a high-frame-rate character animation.
- Seed: 314; 54 original question records unaltered; opening question Q0 remains reserved and unanswered.
- 1240 question exchange events in `events.json`; each has owner/recipient, question reference, original paper/page, operator and destination. Every claim remains OPEN. No externally proven mathematical conclusion is claimed.
- Five actors; three visual actor silhouettes are interpreted from contours extracted from the three art photographs. Original photographs are never shown as frames. Two actors are geometric drawings. Extraction is based on color regions, not semantic character recognition.
- Six structure drawings affect a site-selection feature computed from image edge density; their handwritten semantics are NOT parsed. See structure_features.json. The numerical transform does not establish that they have been fully interpreted.
- The source track the supplied song is decoded to PCM and looped as-is in musical sequence for 24:48. It is not compositionally remixed. AAC conversion was required by the final container.
- The exchange operators are drawn from the original names (say, vet, swap, sew, push, pop, negate), but the event scheduler in this package is a new adapter. The original Pawn E dialogue grammar was NOT executed by the Step 8 render engine. This is NOT a genuine simulation of original BNF self-organization.
- The original environment's full town simulation (DBT) is NOT executed by this package. The new timeline visualizes queue-driven movements on a Director-drawn town layout.

Files:
- `prepare.py`: art traces + six structure features
- `build_events.py`: queue exchange scheduler, event provenance
- `director_input.py`: original Director timeline adapter, without editing Doodle Director
- `render_frames.py`: samples original Director snapshots
- `audio_input.py`: experimental original AAC input adapter
- `render_low.py`: CLI segment test driver
- `frames.log`, `segments.log`, `low.log`: execution evidence
- `queues.json`, `art_strokes.json`, `structure_features.json`, `events.json`: data and audit trail

Final export command:
`ffmpeg -framerate 5/6 -i frames/f%04d.jpg -stream_loop -1 -i song.wav -t 1488 -vf fps=12,format=yuv420p -c:v libx264 -preset veryfast -crf 24 -c:a aac -b:a 192k ...`

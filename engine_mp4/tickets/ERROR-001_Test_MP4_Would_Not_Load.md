# ERROR-001 - Step 7 MP4 test video would not load in the OpenAI app

- Type: Error ticket
- Status: Open / reported; NOT submitted to any external issue tracker
- Date reported: 2026-11-21
- Reporter: User
- Severity: Blocks in-app review of Step 7 demonstration
- Priority: Untriaged

## Observed behavior
The user attempted to open the Step 7 demonstration video and reports: **"the test video wouldn't load."** Error text, progress state, and download behavior were not supplied.

## Expected behavior
The MP4 linked in the Step 7 deliverable loads and plays with synchronized video and audio in the app, or provides a usable way to open/save it.

## Artifact under test
- Exact file: `PawnE_MP4_Engine_07/pawne_step07_quality_proof.mp4`
- File format: MP4
- Container duration: 1.920 seconds
- File size: 1,174,208 bytes
- Video: H.264 Constrained Baseline, 720 x 480, 12 fps
- Audio: AAC-LC, stereo, 48 kHz
- Source file also present in `PawnE_MP4_Engine_07_Quality_Compatibility.zip`

## Evidence available
- `ffprobe` can parse both tracks and reports the above stream properties.
- Step 7's archived audit (`quality_report.json`) reports successful independent decoding of 23/23 frames, non-silent audio, and a successful midpoint seek.
- These checks **do not prove** that ChatGPT's in-app preview/attachment pathway will work.

## Reproduction
1. Open the Step 7 delivery message in the ChatGPT app.
2. Tap the Step 7 MP4 demonstration link.
3. Observe whether the video player loads, starts, stalls, or returns an error.
4. Compare opening the same saved file in a local player, if available.

## Investigation needed
- Distinguish failure to download the attachment from failure to decode or play a downloaded MP4.
- Check whether the app player rejects the file despite independent decoding.
- Verify retrieval/link availability and app media handling; compare with another MP4.
- Capture exact error, app/OS build and reproducibility.

## Root cause
**Unknown.** The report is a real review blocker; it is not yet evidence of an encoder error or an app defect specifically.

## Retry 01 (2026-11-21)
- Following user-directed AIR policy: record issue, regenerate the exact test from the same engine without diagnosing or redesigning, and retry in the app.
- New artifact: `PawnE_MP4_Engine_07_Retry/pawne_step07_quality_proof_retry01.mp4`
- Independently verified: H.264 video / AAC audio, 720x480 at 12 FPS, 10/10 decoding and container checks passed.
- User app playback status: NOT YET VERIFIED. Issue remains OPEN; cause undetermined.

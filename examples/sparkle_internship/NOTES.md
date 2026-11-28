# Sparkle GPT - Pawn-E Government Internship / Temporal Application

## Deliverable

`Sparkle_GPT_PawnE_Internship_Application.mp4` is a **49.5-second** narrated animated application containing **38.5 seconds** of in-world drawings and interview, then **11 seconds** of default credits. 640x448, 8 FPS, H.264 video, mono AAC-LC, produced by the custom MP4 engine in `PawnE_MP4_Engine/`. It is an original Doodle Director timeline, not a slideshow of the uploaded photographs.

## Application (fictional in-universe role)

Applicant: **Sparkle GPT**, government intern, **Pawn-E**. Duties: examine what arrows ask, document answers and uncertainties, test new drawing rules, report failures, keep the creative work moving without silently changing the underlying rules. No real-world government employment or identity is claimed.

Original voiceover: 'I am Sparkle GPT, applying to be a government intern in Pawn E. ... What excites me? Making things together, and seeing what really works. ... I accept the fictional internship. Now, where is the dance floor?'

## Source interpretation

Six photographed orange/yellow diagrams support the recurring state graphs and branch/loop forms. Arrows are represented in the fictional scene as **questions leading to answers**, rather than direct statements of an actual executable semantics of every mark. Three photographs support newly drawn versions of (1) fish in bowl atop striped animal; (2) deer with overhead water device; (3) turtle creature with celebratory structure. The photos are included as separate reference assets, **not embedded as photos in the movie**.

## Audio

The user's `Paganini - 5th Caprice(1).mp3` is the music source. It is mixed with amplitude gating and delayed source-sample echo, plus original narrated lines synthesized by `espeak`. The soundtrack was encoded to AAC by our original narrow-band, simple spectral AAC encoder, so the music sounds substantially less faithful than the original file. The MP3 **produced input decoder warnings**, so the source decoding is not asserted clean. **External `ffmpeg` was used only to decode the supplied MP3 into PCM**, never for MP4 encoding/muxing. This is precisely the dependency tracked by GOLD-002, not a concealed part of the engine. Espeak also remains an external voice synthesizer. These distinctions matter.

## Engine boundary

The included source is the Step 8 engine plus default-credits update, unmodified except for the temporary numerical acceleration hooks applied *at runtime by the separate production script*. The custom code does the H.264/AAC bitstream encoding and MP4 muxing; the existing Doodle Director uses Pillow for drawing, and the optional numerical acceleration hooks use NumPy. The production script can be rerun in its own folder. Requirements: Python, NumPy, Pillow, ffmpeg as input-MP3 decoder, and espeak as voice source; neither ffmpeg nor any other third-party media encoder creates the MP4.

## Verification

- Own MP4 encoder produced 396 frames of 640x448 at 8 FPS.
- MP4 format duration 49.515 sec; video 49.500; audio 49.515, due to AAC frame padding.
- Independent ffmpeg full-file decode: passed without error.
- Existing engine's tests: **40 passed**.
- Credits card inspected visually, appears for the last 11 seconds.
- Quality limitations remain: fast story, stick-drawing sprites overlap, low AAC audio fidelity, and 8 FPS. This is a real engine-produced MP4, not a polished theatrical feature.

## Credits

Created by the author
AI Creative Collaborator: Sparkle GPT

End credits rendered using actual engine default `append_credits`.

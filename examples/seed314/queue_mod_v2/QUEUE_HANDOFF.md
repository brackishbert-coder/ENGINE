# Pawn E — Question Queue Mod v2 (data only)

Seed 314. No engine, BNF, CLI, movement, voice, rendering or music changed. First (Q0) question structure deliberately reserved for the user’s drawing.

## Why the queue changed

The earlier queue contained 54 specific questions but treated a token list as if it were a semantic parse, without evidence-request or authority gates. This revision preserves all 54 questions and their ownership, attaches specific expected evidence, and gives every actor a working set, evidence inbox, unresolved queue, and append-only event fields. These are proposed queue *data contracts*, not grammar rules or executed behavior.

## Actors

- **#io+**: introduce and circulate candidate questions, never install an answer. 10 initial questions.
- **#io-**: check claims under stated assumptions and log counterexamples. 11 initial questions.
- **#ONE**: trace legal or causal paths and preserve histories. 12 initial questions.
- **#ZRO**: compare representations and identify distinctions erased or retained. 11 initial questions.
- **#TRASH**: retain rejected claims, conflicts, and failed attempts as reusable evidence. 10 initial questions.

## Non-negotiable constraints

- Original grammar is authoritative; this queue package invents no grammar productions.
- Source documents provide questions and exact provenance, not predetermined dialogue or outcomes.
- Make statements short enough to exchange, retaining a pointer to the full meaning; do not display whole paragraphs.
- A transferred question is not a verified answer. Keep claims and evidence separate.
- Do not let a participant self-certify its own unchecked claim, directly or through circular relays.
- Preserve independently meaningful OPEN, REJECTED, VERIFIED; a timeout remains OPEN.
- Do not use the rendered movie as a substitute for an actual new character-decision run.
- Keep the town authoritative, and do not convert a proposed interpretation into an automatic world action.
- Use the user-supplied source art as source data, not as pictures substituted for generated characters.
- Keep the exact music input intact unless explicitly instructed to transform it.
- Question transformations must preserve earlier states and counterexamples; never silently overwrite.

## Validation

54/54 original questions unchanged; 5/5 owners retained; 18 questions per PDF; all dependency identifiers resolve; all questions OPEN; no answers added.

## Integration boundary

The original CLI cannot take this queue JSON directly. The original simulation must have a queue consumer wired to its own actors. This patch does not add code or claim that queue consumption has happened.

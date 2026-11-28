# Production Build 1 / 3 — Grammar Learning Bridge

This increment **connects Sheet Engine records to the actual Pawn-E rule-teaching loop**, rather than only counting character meetings. The original simulator and grammar are unchanged. `learning.patch.patch_learning` creates an instrumented COPY.

Every real `tell` and `if return 1/0` now emits a witness: meeting, teller, listener, original grammar rule, listener knowledge before/after, learning outcome, and digest of the actual text told. This doesn't change how the original RNG decides whether a listener learns, doesn't add dialogues, and doesn't resolve the player space. Existing Sheet Engine open interpretation offers remain separate.

Run: `python -m unittest discover -s tests -p "test_*.py"` and `python -m learning.smoke` (native eSpeak required for actual simulator smoke). `learning.smoke` writes evidence to `review/learning_live`.

## Important limitations

This is **observability and a genuine learning-loop attachment**, not new learned dialogue from image observations, and not the full Ron-and-keys production regeneration. Character response-generation, original media rebuilding, and full film are reserved for Build 2. Build 3 will package the complete audited production system. No source art is bundled. No MP4 is claimed.

## Source safety

Upstream `sim2.py` and `grammar_001.bnf` remain immutable; this package copies only runtime dependencies from installment 5. The output log is evidence of a bounded reproduction, not of the full original episode.

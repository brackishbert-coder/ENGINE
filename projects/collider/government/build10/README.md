# Pawn-E — Task Four: Unified Assembly

**One inspectable, runnable package** for the completed architectural core. From this folder:

    python pawne.py verify
    python pawne.py inspect
    python pawne.py demo
    python pawne.py audit
    python pawne.py patch-simulator --dest /tmp/pawne_sim2.py

The last command produces a **copy**, never modifying the preserved original `sim2.py`.
To run full simulation you must supply original upstream episode assets and native audio dependencies, as documented in Task Three. A 130-second live simulator run has previously been verified, and its event evidence is included in `output/`. The entire Ron/keys/doors film has **not** been regenerated. No MP4 is included or generated here.

## What is assembled
- 18 source-aware axioms **embedded** in `registry/axioms.json`, automatically loaded in `LivePawnE`.
- 18 **passive heuristic copies**, attached/detachable via `assembly/PawnEAssembly` and visually wrapped by `PawnE_Heuristic_Weather.html`. Entries flagged partial remain partial. The historical standalone heuristic copy exists only as provenance in previous attempts; the wrapper here uses Task One's better-sourced registry.
- The Object, Path and Inside identities plus their explicit, participant-chosen substitutions. Original Object and Path formulations are preserved in `original_machines/` and not silently invoked as callbacks.
- Open contributor-created audio and structure interpreters, **no default interpretation of inputs**.
- Remainder plus copy/remix/resubmit/test extension cycle; unresolved cases survive.
- Original Pawn-E encounter hook, coordinates and 2-D addition renderer, with evidence of actual short-run integration. The participation layer can leave all encounters unresolved.
- User's **new v42 audio**, **six new source-structure images**, and **three original artworks** in `assets/`; exact byte hashes in `SOURCE_INTEGRITY.json`.

## Audit limitations
This is a verified unified **core package**, not a claim that the fully rendered original 26-minute Ron-and-keys movie can be rebuilt from this folder alone. The original full movie has saved-state, sprite, audio, and picture dependencies not included here; the original Object and Path algorithms are preserved as code but their execution callbacks have not been connected. The art assets have not been turned into live sprites. Audio-to-event and structure-to-state interfaces accept independently authored interpreters, but no canonical interpreters are supplied. These are **explicitly uncompleted optional integrations** rather than automatic or forced choices.

## Integrity
`SOURCE_INTEGRITY.json` checks all included preserved input source files via `python pawne.py audit`. `SHA256SUMS.txt` lists the remaining files (except itself). Original files under `/mnt/data` are not edited by this assembly. Includes original episode source and own tests, small live-smoke evidence, artwork and audio references. All new adapters reside outside original modules.

**The participation space has no default occupant. The remainder has no compulsory resolution.**

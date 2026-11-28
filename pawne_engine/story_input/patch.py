# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""Adds the story to a COPY of the (already Pawn-E-patched) simulator. Refuses if the simulator's layout is not the expected one."""

EDITS = [
    ("START_K = [set(k) for k in K]",
     "import pawne_engine.story_input.runtime as _story\n_story.attach(K, RN, RNG, _pawne_host)\nif _pawne_host is not None: _story.hook_export(_pawne_host)\nNR = len(RN) + _story.count()\nSTART_K = [set(k) for k in K]"),
    ("    seq = RULES[rule]\n    if is_terminal(rule):",
     "    if rule in _story.TEXT:\n        return _story.TEXT[rule], spk_lit(_story.speak(rule))\n    seq = RULES[rule]\n    if is_terminal(rule):"),
    ("            K[b].add(rule); RECENT[b].append(rule); RECENT[b] = RECENT[b][-3:]",
     "            K[b].add(rule); RECENT[b].append(rule); RECENT[b] = RECENT[b][-3:]\n            _story.review(b, t + tt)"),
]


def patch_text(text):
    for old, new in EDITS:
        if text.count(old) != 1:
            raise ValueError("unexpected simulator layout; refusing to patch: " + old[:40])
        text = text.replace(old, new, 1)
    return text

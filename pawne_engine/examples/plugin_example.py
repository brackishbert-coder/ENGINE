# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""An example plugin: a swappable annotator and a swappable style, added without touching the engine.
Run a film with:  python -m pawne_engine.pipeline --plugin examples/plugin_example.py --annotate sizes --style half-time-ghost ...
The annotator is plain arithmetic on the structure (it reads nothing from any one person's drawings): each place gets a size label from its box."""
from pawne_engine.modules import register


@register("annotator", "sizes")
def sizes(picture, structure):
    boxes = [n["box"] for n in structure["nodes"] if "box" in n]
    if not boxes:
        return structure
    areas = sorted((b[2] - b[0]) * (b[3] - b[1]) for b in boxes)
    median = areas[len(areas) // 2]
    out = dict(structure); out["nodes"] = []
    for n in structure["nodes"]:
        n = dict(n)
        if "box" in n:
            a = (n["box"][2] - n["box"][0]) * (n["box"][3] - n["box"][1])
            n["size_label"] = "large" if a > 1.5 * median else "small" if a < 0.5 * median else "middling"
        out["nodes"].append(n)
    return out


register("style", "half-time-ghost", {"about": "a slow ghostly half-time kick under a darkened song",
    "kick": [1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0], "snare": [0] * 8 + [0.6] + [0] * 7, "hat": [], "clap": [],
    "duck": 0.3, "kick_len": 0.3, "kick_low": 45, "drive": 0.5, "tone": -0.4})

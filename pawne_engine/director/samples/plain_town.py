# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""A sample town director: the smallest thing that meets the contract in pawne_engine/director/api.py.

    python3 -m pawne_engine.examples.town_film --out film.mp4 --director pawne_engine/director/samples/plain_town.py

It draws places as boxes and walkers as dots with Pillow, and puts the speaker's line along the bottom.
Copy it and change what you like; the contract is only `specs` and `render(spec, check=False)`.
"""
from PIL import Image, ImageDraw


class PlainTown:
    def __init__(self, town, sim, fps):
        self.town, self.sim = town, sim
        n = sim.pos.shape[1]
        self.specs = [(f, int(round((f + 1) * 1000 / fps)) - int(round(f * 1000 / fps))) for f in range(n)]

    def render(self, f, check=False):
        sim, town = self.sim, self.town
        cx, cy = sim.cam[f]
        x0 = min(max(float(cx) - 360, 0), max(0, town.width - 720))
        y0 = min(max(float(cy) - 240, 0), max(0, town.height - 480))
        im = Image.new("RGB", (720, 480), (0, 0, 0))
        d = ImageDraw.Draw(im)
        for p in town.places:
            d.rectangle([p["x"] - 75 - x0, p["y"] - 38 - y0, p["x"] + 75 - x0, p["y"] + 38 - y0], outline=(57, 255, 20))
            d.text((p["x"] - x0, p["y"] - y0), p["name"], fill=(57, 255, 20), anchor="mm")
        for k, name in enumerate(sim.agents):
            x, y = sim.pos[k, f]
            col = tuple(sim.colours[k]) if k < len(sim.colours) else (255, 255, 255)
            d.ellipse([x - 9 - x0, y - 9 - y0, x + 9 - x0, y + 9 - y0], outline=col, width=3)
        t = f / sim.fps
        for c in sim.conversations:
            for l in c["lines"]:
                if l["t"] <= t < l["t"] + l["dur"]:
                    d.text((360, 455), f'{sim.agents[l["spk"]]}: {l["text"]}', fill=(57, 255, 20), anchor="mm")
        return im


def build_town_director(town, sim, fps=None, credits=None, **options):
    return PlainTown(town, sim, fps or sim.fps)

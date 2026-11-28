# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""Draw frames of a Simulation with Pillow: the town, the walkers, what they carry and what they say."""
from PIL import Image, ImageDraw, ImageFont

from ..font_files import FONT_DIR


class FrameRenderer:
    def __init__(self, town, sim, size=(480, 320), zoom=1.5):
        self.town, self.sim, self.size, self.zoom = town, sim, size, zoom
        self.base = town.static_map()
        self.font = ImageFont.truetype(str(FONT_DIR / "DejaVuSansMono.ttf"), 12)
        self.colours = {}

    def placed_items(self, f):
        """(place index, item index, map x, map y) for objects resting at buildings."""
        out = []
        for pi, item in enumerate(self.sim.placed[:, f]):
            if item >= 0:
                p = self.town.places[pi]
                out.append((pi, int(item), float(p["x"]), float(p["y"])))
        return out

    def frame(self, f, colours=None):
        sim = self.sim; w, h = self.size
        cw, ch = int(w * self.zoom), int(h * self.zoom)
        cx, cy = sim.cam[f]
        x0 = int(min(max(cx - cw / 2, 0), max(0, self.town.width - cw))); y0 = int(min(max(cy - ch / 2, 0), max(0, self.town.height - ch)))
        view = self.base.crop((x0, y0, x0 + cw, y0 + ch)).copy(); d = ImageDraw.Draw(view)
        t = f / sim.fps
        for pi, item, px, py in self.placed_items(f):
            x, y = px - x0, py - y0
            d.ellipse([x - 4, y + 9, x + 4, y + 17], fill=(230, 210, 60), outline=(20, 20, 10))
            d.text((x, y + 20), sim.items[item], fill=(230, 210, 60), font=self.font, anchor="ma")
        for k, name in enumerate(sim.agents):
            x, y = sim.pos[k, f]; x -= x0; y -= y0
            col = (colours or {}).get(k, (57, 255, 20))
            r = 11
            d.ellipse([x - r, y - r, x + r, y + r], fill=(10, 14, 10), outline=col, width=3)
            d.text((x, y - r - 3), name, fill=col, font=self.font, anchor="ms")
            if sim.carry[k, f] >= 0: d.text((x, y + r + 2), sim.items[sim.carry[k, f]], fill=(230, 210, 60), font=self.font, anchor="ma")
        caption = None
        for c in sim.conversations:
            if c["start"] <= t < c["end"]:
                for l in c["lines"]:
                    if l["t"] <= t < l["t"] + l["dur"]: caption = f'{sim.agents[l["spk"]]}: {l["text"]}'
                break
        im = view.resize((w, h), Image.LANCZOS); d2 = ImageDraw.Draw(im)
        if caption:
            d2.rectangle([0, h - 22, w, h], fill=(0, 0, 0)); d2.text((6, h - 18), caption[: w // 7], fill=(57, 255, 20), font=self.font)
        return im
